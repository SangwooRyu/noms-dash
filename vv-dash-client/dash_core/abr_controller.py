
import time
import asyncio
import numpy as np
from dash_core.mpd_structure import Representation

class ABRController:
    def __init__(self, config, representations):
        self.config = config
        self.reps = sorted(representations, key=lambda r: r.bandwidth)
        
        self.use_fixed_quality = self.config.USE_FIXED_QUALITY

        self.prev_fps = 30.0

        self.fps_warning = self.config.FPS_WARNING
        self.fps_drop_threshold = self.config.FPS_DROP_THRESHOLD

        self.prev_dec_buf_level = 0.0
        self.prev_ren_buf_level = 0.0

        self.last_selected_rep_id = self.reps[0].id

        self.buffer_thres_abr = [0, 0.2, 0.5, 0.7]
        self.buffer_thres_seg = [0, 0.3, 0.5, 0.8]

    def select_representation_by_throughput(self, current_bandwidth_bps):
        if self.use_fixed_quality >= 0:
            rep = self.reps[self.use_fixed_quality]
            self.last_selected_rep_id = rep.id
            return rep

        usable_bandwidth = current_bandwidth_bps * 0.95
        
        best_rep = self.reps[0]
        for rep in self.reps:
            if rep.bandwidth <= usable_bandwidth:
                best_rep = rep
            else:
                break
        
        # print(f"  [ABR Ctrl] Usable BW: {usable_bandwidth/1e6:.2f} Mbps -> "
        #       f"Selected Quality: '{best_rep.id}' ({best_rep.bandwidth/1e6:.2f} Mbps)")
        self.last_selected_rep_id = best_rep.id
        return best_rep
    
    def select_representation_by_buffer(self, download_buf_level):
        if self.use_fixed_quality >= 0:
            rep = self.reps[self.use_fixed_quality]
            self.last_selected_rep_id = rep.id
            return rep
        
        best_rep = self.reps[0]
        for i, rep in enumerate(self.reps):
            required_buffer_ratio = self.buffer_thres_abr[i]
            if download_buf_level >= required_buffer_ratio:
                best_rep = rep
            else:
                break

        self.last_selected_rep_id = best_rep.id
        return best_rep

    def select_representation_hybrid(self, current_bandwidth_bps, download_buf_level):
        if self.use_fixed_quality >= 0:
            rep = self.reps[self.use_fixed_quality]
            self.last_selected_rep_id = rep.id
            return rep

        usable_bandwidth = current_bandwidth_bps * 0.95
        rep_throughput = self.reps[0]
        for rep in self.reps:
            if rep.bandwidth <= usable_bandwidth:
                rep_throughput = rep
            else:
                break
        
        rep_buffer = self.reps[0]
        for i, rep in enumerate(self.reps):
            required_buffer_ratio = self.buffer_thres_abr[i]
            if download_buf_level >= required_buffer_ratio:
                rep_buffer = rep
            else:
                break
       
        if rep_throughput.bandwidth <= rep_buffer.bandwidth:
            best_rep = rep_throughput
        else:
            best_rep = rep_buffer

        self.last_selected_rep_id = best_rep.id
        return best_rep
        
    def select_representation_custom(self, current_bandwidth_bps, current_fps, download_buf_level, dec_buf_level, ren_buf_level, state):
        # print(current_bandwidth_bps/1e6, current_fps, download_buf_level, dec_buf_level, ren_buf_level)

        if self.use_fixed_quality >= 0:
            rep = self.reps[self.use_fixed_quality]
            self.last_selected_rep_id = rep.id
            return rep

        # Calculate delta of decoding and rendering buffer
        self.prev_dec_buf_level = dec_buf_level
        self.prev_ren_buf_level = ren_buf_level

        fps_diff = self.prev_fps - current_fps
        self.prev_fps = current_fps

        # Signals
        fps_low = current_fps < self.fps_warning
        fps_drop = fps_diff > self.fps_drop_threshold
        low_buffer = download_buf_level < self.buffer_thres_abr[0]

        # In interaction mode, give more weights to FPS
        if state == 'INTERACTION':
            if fps_low or fps_drop:
                self.last_selected_rep_id = self.reps[0].id
                return self.reps[0]
        else:
            if fps_low or fps_drop or low_buffer:
                rep = self.get_lower_representation()
                self.last_selected_rep_id = rep.id
                return rep

        # Default: Improve if bandwidth enough, stay if not
        higher_rep = self.get_higher_representation()
        current_rep = self.reps[int(self.last_selected_rep_id)]

        if current_rep.id == higher_rep.id:
             return current_rep
        
        usable_bandwidth = current_bandwidth_bps * 0.8 
        if higher_rep.bandwidth <= usable_bandwidth:
            self.last_selected_rep_id = higher_rep.id
            return higher_rep
        else:
            return current_rep

    def select_representation_by_level(self, level):
        return self.reps[level]
    
    def get_lower_representation(self):
        current_rep_id = int(self.last_selected_rep_id)
        current_rep_id -= 1
        if current_rep_id < 0:
            current_rep_id = 0
        return self.reps[current_rep_id]
    
    def get_higher_representation(self):
        current_rep_id = int(self.last_selected_rep_id)
        current_rep_id += 1
        if current_rep_id >= len(self.reps):
            current_rep_id = len(self.reps) - 1
        return self.reps[current_rep_id]
    
    def get_last_selected_representation(self):
         return self.reps[int(self.last_selected_rep_id)]
    
class DualAdaptationEngine:
    def __init__(self, config, repres, client_ref):
        self.config = config
        self.repres = repres
        self.client = client_ref

        self.use_fixed_segment = self.config.USE_FIXED_SEGMENT

        self.abr_mode = config.ABR_MODE
        self.abr_controller = ABRController(config, repres)
        self.last_selected_seg_size = 30

        self.interaction_thres = {
            'trans_speed': self.config.CAM_TRANSL_THRES,
            'rot_speed': self.config.CAM_ROT_THRES,
        }

        self.current_state = 'STARTUP' # 'STARTUP' or 'INTERACTION' or 'VOD'
        self.watcher_task = None

        # Metrics
        self.cur_cam_metric = None
        self.cur_fps = 0.0
        self.cur_dec_buf_ratio = 0
        self.cur_ren_buf_ratio = 0

        # For helper
        self.cam_update_interval = self.config.CAM_UPDATE_INTERVAL
        self.cam_last_update_time = 0
        self.prev_extrinsic = None
        self.prev_distance = None

        self.last_interaction_time = None
        self.interaction_cooldown = self.config.INTERACTION_COOLDOWN
        self.fps_warning = self.config.FPS_WARNING
        self.fps_danger = self.config.FPS_DANGER

        self.force_down_switch = False

    def start_watcher(self):
        if self.watcher_task is None:
            self.watcher_task = asyncio.create_task(self._watcher_task())

    async def stop_watcher(self):
        if self.watcher_task:
            self.watcher_task.cancel()
            try:
                await self.watcher_task
            except asyncio.CancelledError:
                pass
            self.watcher_task = None
    
    def notify_playback_started(self):
        if self.current_state == "STARTUP":
            self.current_state = "VOD"

    async def _watcher_task(self):
        time_canceled = 0
        last_check_time = time.time()
        last_check_bytes = 0
        is_first_throughput_check = True
        
        while True:
            try:
                is_interacting = self.check_interaction(self.cur_cam_metric)
                if is_interacting:
                    self.last_interaction_time = time.time()
                    if self.current_state != "INTERACTION":
                        task_to_cancel = self.client.get_current_download_task()
                        if task_to_cancel:
                            task_to_cancel.cancel()

                elif self.current_state != "STARTUP" and self.current_state != "INTERACTION":
                    buf_size = self.client.get_buffer_size()
                    now = time.time()
                    
                    # Cancel using estimated download time
                    # remaining_buffer_sec = buf_size / self.client.target_fps # Can run slower due to low fps, but conservative
                    # download_progress = self.client.get_current_download_progress()
                    # if download_progress and (now - last_check_time >= 0.5):
                    #     current_bytes = download_progress['bytes_downloaded']

                    #     current_throughput_bps = 0.0
                    #     if is_first_throughput_check:
                    #         current_throughput_bps = download_progress['bytes_downloaded'] / download_progress['time_elapsed']
                    #         is_first_throughput_check = False
                    #     else:
                    #         time_diff = now - last_check_time
                    #         bytes_diff = current_bytes - last_check_bytes
                    #         if time_diff > 0:
                    #             current_throughput_bps = bytes_diff / time_diff
                        
                    #     last_check_time = now
                    #     last_check_bytes = current_bytes

                    #     if current_throughput_bps > 0:
                    #         bytes_remaining = download_progress['total_size'] - download_progress['bytes_downloaded']
                    #         estimated_remaining_time_sec = bytes_remaining / current_throughput_bps

                    #         if 0.7 * estimated_remaining_time_sec > remaining_buffer_sec and now - time_canceled > 5:
                    #             task_to_cancel = self.client.get_current_download_task()
                    #             if task_to_cancel:
                    #                 task_to_cancel.cancel()
                    #                 time_canceled = now
                    #                 self.force_down_switch = True

                    #                 last_check_time = now
                    #                 last_check_bytes = 0
                    #                 is_first_throughput_check = True

                    # elif not download_progress:
                    #     last_check_time = now
                    #     last_check_bytes = 0
                    #     is_first_throughput_check = True
                    
                    # Cancel using buffer level
                    buffer_level = buf_size / self.client.max_buf_size
                    if buffer_level < 0.2 and now - time_canceled > 5 and self.client.last_selected_segment_len != 30:
                        task_to_cancel = self.client.get_current_download_task()
                        if task_to_cancel:
                            task_to_cancel.cancel()
                            time_canceled = now
                            self.force_down_switch = True

                await asyncio.sleep(0.1)
                
            except asyncio.CancelledError:
                print('Error on Cancel')
                break
            except Exception as e:
                print('Exception', e)
                await asyncio.sleep(1)

    # Main functions
    # Return: target segment size, need_flush_buffer, current_state
    def decide_segment_size(self, download_buffer_level):
        now = time.time()
        need_flush = False

        # Interacting mode
        is_interacting = self.check_interaction(self.cur_cam_metric)
        if is_interacting:
            self.last_interaction_time = now
            if self.current_state != 'INTERACTION':
                print('[Client] Convert to INTERACTION mode!')
                self.current_state = 'INTERACTION'
                if self.use_fixed_segment == 0:
                    self.client.change_max_buf_size(0.1 * self.config.TARGET_BUFFER_SECOND)
                need_flush = True
        elif self.current_state == 'INTERACTION':
            idle_time = now - self.last_interaction_time

            if idle_time >= self.interaction_cooldown:
                print('[Client] Convert to VOD mode!')
                self.current_state = 'VOD'
                if self.use_fixed_segment == 0:
                    self.client.change_max_buf_size(self.config.TARGET_BUFFER_SECOND)
                self.last_interaction_time = None
    
        if self.use_fixed_segment > 0:
            return self.use_fixed_segment, need_flush, self.current_state

        if self.current_state == 'STARTUP':
            return 30, False, self.current_state
        
        if self.current_state == 'INTERACTION':
            return 30, need_flush, self.current_state

        # Probably VOD mode
        # print(self.cur_fps, download_buffer_level, self.cur_dec_buf_ratio, self.cur_ren_buf_ratio)
        # buffer level is low
        if download_buffer_level < self.abr_controller.buffer_thres_seg[1]:
            return 30, False, self.current_state
        
        # if self.cur_fps < self.fps_warning:
        #     return 120, False, self.current_state
        
        # Buffer level is high
        if download_buffer_level > self.abr_controller.buffer_thres_seg[3]:
            return 300, False, self.current_state

        # Normal
        return 120, False, self.current_state
    
    def get_next_decision(self, current_bandwidth_bps, buffer_size):
        download_buffer_ratio = buffer_size / self.client.max_buf_size
        chosen_s_size, need_flush, current_state = self.decide_segment_size(download_buffer_ratio)

        if self.force_down_switch and chosen_s_size >= self.last_selected_seg_size:
            if chosen_s_size == 300:
                chosen_s_size = 120
            elif chosen_s_size == 120:
                chosen_s_size = 30
            self.force_down_switch = False

        if self.abr_mode == 'HYBRID':
            chosen_representation = self.abr_controller.select_representation_hybrid(current_bandwidth_bps, download_buffer_ratio)
        elif self.abr_mode == 'BUFFER':
            chosen_representation = self.abr_controller.select_representation_by_buffer(download_buffer_ratio)
        elif self.abr_mode == 'CUSTOM':
            chosen_representation = self.abr_controller.select_representation_custom(current_bandwidth_bps, 
                                                                                    self.cur_fps, 
                                                                                    download_buffer_ratio, 
                                                                                    self.cur_dec_buf_ratio, 
                                                                                    self.cur_ren_buf_ratio,
                                                                                    current_state)
        else: # Default Throughput based
            chosen_representation = self.abr_controller.select_representation_by_throughput(current_bandwidth_bps)

        self.last_selected_seg_size = chosen_s_size
        # last selected representation is stored by abr_controller

        return chosen_s_size, chosen_representation, need_flush, current_state
    
    def get_status(self):
        rep = self.abr_controller.get_last_selected_representation()
        status = {}
        status['cur_quality'] = rep.id
        status['cur_media_bps'] = rep.bandwidth
        status['cur_segment_size'] = self.last_selected_seg_size

        return status

    # Helper Functions
    def update_client_status(self, ext, fps, d_buf_size, r_buf_size):
        cam_updated, cam_metric = self.cam_movement_update(ext)
        if cam_updated:
            self.cur_cam_metric = cam_metric
        self.cur_fps = fps
        self.cur_dec_buf_ratio = d_buf_size / self.config.DECODE_BUFFER_SIZE
        self.cur_ren_buf_ratio = r_buf_size / self.config.RENDER_BUFFER_SIZE

    def check_interaction(self, cam_metric):
        if cam_metric is None:
            return False
        
        trans_speed = cam_metric.get('trans_speed', 0)
        rot_speed = cam_metric.get('rot_speed', 0)

        if (trans_speed > self.interaction_thres['trans_speed'] or
                rot_speed > self.interaction_thres['rot_speed']):
            return True
        return False  
    
    def cam_movement_update(self, extrinsic):
        current_time = time.time()

        if current_time - self.cam_last_update_time < self.cam_update_interval:
            return False, {}
        
        if self.prev_extrinsic is None:
            self.last_update_time = current_time
            self.prev_extrinsic = extrinsic
            return False, {}
        
        dt = current_time - self.cam_last_update_time
        
        R_cur = extrinsic[:3, :3]
        t_cur = extrinsic[:3, 3]
        eye_cur = -np.dot(R_cur.T, t_cur)

        R_prev = self.prev_extrinsic[:3, :3]
        t_prev = self.prev_extrinsic[:3, 3]
        eye_prev = -np.dot(R_prev.T, t_prev)

        delta_R = np.dot(R_cur, R_prev.T)
        trace = np.trace(delta_R)
        theta_rad = np.arccos(np.clip((trace - 1) / 2.0, -1.0, 1.0))
        rot_speed = np.degrees(theta_rad) / dt

        move_dist = np.linalg.norm(eye_cur - eye_prev)
        trans_speed = move_dist / dt

        # print(f"Trans: {trans_speed:6.1f} u/s | Rot: {rot_speed:6.1f} deg/s")

        self.cam_last_update_time = current_time
        self.prev_extrinsic = extrinsic

        return True, {
            'trans_speed': trans_speed,
            'rot_speed': rot_speed
        }
