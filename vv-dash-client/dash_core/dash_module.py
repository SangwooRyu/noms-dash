
import time
import aiohttp
import asyncio

import io
import struct

from collections import deque

from dash_core.abr_controller import DualAdaptationEngine
from dash_core.bandwidth_meter import BandwidthMeter

class DashModule:
    def __init__(self, config):
        self.config = config

        self.representations = []
        self.adaptation_engine = None
        self.bandwidth_meter = None
        self.total_num_frames = 0
        self.loop = True

        self.session = None
        self.download_task = None
        self.download_buf = deque()
        self.is_running = False # Download_task is running or not

        self.current_download_task_handle = None

        self.last_downloaded_frame_nr = -1
        self.target_fps = self.config.MAX_FPS
        self.max_buf_size = self.config.MAX_FPS * self.config.TARGET_BUFFER_SECOND
        self.use_fixed_segment = self.config.USE_FIXED_SEGMENT

        self.last_selected_segment_len = 30
        self.current_progress = {
            "total_size": 0,
            "bytes_downloaded": 0,
            "start_time": 0
        }
        self.data_buffer = bytearray()
        
    def set_content_info(self, representations, total_num_frames, target_fps):
        self.total_num_frames = total_num_frames
        self.target_fps = target_fps
        self.max_buf_size = target_fps * self.config.TARGET_BUFFER_SECOND
    
        self.representations = representations
        self.adaptation_engine = DualAdaptationEngine(self.config, self.representations, self)

    async def start_dash(self, start_frame_nr=0):
        # Run download thread
        if not self.is_running:
            self.bandwidth_meter = BandwidthMeter()
            self.download_task = asyncio.create_task(self.download_worker(start_frame_nr=start_frame_nr))

            if self.use_fixed_segment == 0:
                self.adaptation_engine.start_watcher()
        else:
            print('[Client] DASH download task already running!')
        
    async def stop_dash(self):
        if self.is_running and self.download_task:
            print('[Client] Trying to stop DASH download task..')
            self.is_running = False
            await self.adaptation_engine.stop_watcher()

            if self.use_fixed_segment == 0:
                self.download_task.cancel()

            try:
                await self.download_task
            except asyncio.CancelledError:
                pass

            print('[Client] DASH download task completed!')
        else:
            print('[Client] No DASH download task running!')

    def notify_start(self):
        if self.adaptation_engine.current_state == "STARTUP":
            self.adaptation_engine.notify_playback_started()

    def get_status(self):
        adapt_status = self.adaptation_engine.get_status()
        status = {
            'download_buffer_size': self.get_buffer_size(),
            'estimated_bw': self.get_current_bps(),
            'selected_quality': adapt_status['cur_quality'],
            'selected_bps': adapt_status['cur_media_bps'],
            'selected_segment_size': adapt_status['cur_segment_size'],
        }
        return status

    def get_next_frame(self):
        if self.download_buf:
            data = self.download_buf.popleft()
            return data, len(data['data'])
        return None, 0
    
    def get_current_download_task(self):
        return self.current_download_task_handle
    
    def get_current_download_progress(self):
        if not self.current_download_task_handle or self.current_progress["start_time"] == 0:
             return None
        return {
            "total_size": self.current_progress["total_size"],
            "bytes_downloaded": self.current_progress["bytes_downloaded"],
            "time_elapsed": time.time() - self.current_progress["start_time"]
        }
    
    def get_next_frame_nr(self):
        if self.download_buf:
            return self.download_buf[0]['frame_nr']
        return -1
    
    def get_last_downloaded_frame_nr(self):
        return self.last_downloaded_frame_nr
    
    def get_current_bps(self):
        current_bandwidth = self.bandwidth_meter.get_bandwidth_bps()
        return current_bandwidth
    
    def change_max_buf_size(self, second):
        self.max_buf_size = self.target_fps * second
    
    def get_buffer_size(self):
        if self.download_buf:
            return len(self.download_buf)
        else:
            return 0
    
    def clear_buffer(self):
        if self.download_buf:
            self.download_buf.clear()

    def update_client_status(self, ext, fps, d_buf_size, r_buf_size):
        self.adaptation_engine.update_client_status(ext, fps, d_buf_size, r_buf_size)

    def _find_segment_for_frame(self, segments_list, frame_nr):
        for segment_info in segments_list:
            start_frame = segment_info['startNumber'] 
            duration = segment_info['duration']
            end_frame = start_frame + duration
            if frame_nr >= start_frame and frame_nr < end_frame:
                return segment_info

        return None

    def unpack_and_process_sync(
            self,
            data, 
            f_start_ts, 
            download_end, 
            current_bandwidth, 
            segment_bps, 
            selected_rep, 
            selected_s_size, 
            seg_nr, 
            next_timeline_frame_nr, 
            frame_nr_start,
            interaction_detect_ts,
            state):
        INT_SIZE = struct.calcsize('i') # 4
        frame_packs = []
        
        with io.BytesIO(data) as f:
            read_header = f.read(12)
            unpacked_header = struct.unpack('<3i', read_header)
            start_nr = unpacked_header[0]
            num_frames = unpacked_header[1]

            header_offsets_size = INT_SIZE * num_frames
            header_offsets_format = f'<{num_frames}i'
            read_header_offsets = f.read(header_offsets_size)
            unpacked_header_offsets = struct.unpack(header_offsets_format, read_header_offsets)
            
            current_frame_nr = frame_nr_start
                  
            for i in range(num_frames):
                cur_frame_idx = start_nr + i
                if cur_frame_idx < next_timeline_frame_nr:
                    continue

                f.seek(unpacked_header_offsets[i])

                start_offset = unpacked_header_offsets[i]
                if i < num_frames - 1:
                    end_offset = unpacked_header_offsets[i+1]
                    # target_frame_len = end_offset - start_offset
                    frame_data = data[start_offset:end_offset]
                else:
                    frame_data = data[start_offset:]

                frame_pack = {
                    'start_ts': f_start_ts, 
                    'download_ts': download_end,
                    'interaction_detect_ts': interaction_detect_ts,
                    'frame_nr': current_frame_nr, # download_worker의 frame_nr을 대체
                    'frame_idx': cur_frame_idx,
                    'frame_len': len(frame_data),
                    'estimated_bw': current_bandwidth,
                    'download_bps': segment_bps,
                    'media_bps': selected_rep.bandwidth,
                    'quality': selected_rep.id,
                    'segment_size': selected_s_size,
                    'segment_nr': seg_nr,
                    'buf_len': len(self.download_buf),
                    'state': state,
                    'protocol':'dash',
                    'data': frame_data
                }
                frame_packs.append(frame_pack)
                current_frame_nr += 1

            next_timeline_frame_nr_result = start_nr + num_frames
            last_downloaded_frame_nr_result = current_frame_nr
            
            return frame_packs, next_timeline_frame_nr_result, last_downloaded_frame_nr_result
    
    async def download_worker(self, start_frame_nr=0):
        print('[Client] DASH download worker started!')

        self.is_running = True
        sever_addr = f'{self.config.WEB_PROTOCOL}://{self.config.SERVER_IP}:{self.config.DASH_PORT}'
        wait_time = 0.1

        frame_nr = start_frame_nr # current processing frame nr
        next_timeline_frame_nr = frame_nr % self.total_num_frames # next frame nr that need to download
        seg_nr = 0 # To track number of segment

        interaction_detect_ts = None

        async with aiohttp.ClientSession(read_bufsize=1_000_000_000) as session: # read_bufsize is type int
            try:
                while self.is_running:
                    current_buffered_frames = self.get_buffer_size()
                    if current_buffered_frames < self.max_buf_size:
                        f_start_ts = time.time()

                        # Get Representation Level
                        current_bandwidth = self.bandwidth_meter.get_bandwidth_bps()
                        selected_s_size, selected_rep, need_flush, state = self.adaptation_engine.get_next_decision(current_bandwidth, len(self.download_buf))
                        self.last_selected_segment_len = selected_s_size

                        if need_flush:
                            interaction_detect_ts = time.time()
                            if self.use_fixed_segment == 0:
                                while len(self.download_buf) > self.config.SAFETY_FRAMES:
                                    self.download_buf.pop()

                                if self.download_buf:
                                    continue

                                last_kept_frame_pack = self.download_buf[-1]
                                frame_nr = last_kept_frame_pack["frame_nr"] + 1
                                next_timeline_frame_nr = last_kept_frame_pack['frame_idx'] + 1
                                next_timeline_frame_nr = next_timeline_frame_nr % self.total_num_frames

                        segment_info = self._find_segment_for_frame(selected_rep.get_segment_list(selected_s_size), next_timeline_frame_nr)

                        if segment_info is None:
                            if self.loop:
                                next_timeline_frame_nr = next_timeline_frame_nr % self.total_num_frames
                                continue
                            else:
                                break

                        segment_url = segment_info['media']

                        # Download segment
                        full_url = f"{sever_addr}/{segment_url.lstrip('/')}"
                        download_start = time.time()

                        try:
                            async with session.get(full_url) as response:
                                response.raise_for_status()

                                self.data_buffer.clear() 
                                total_size = int(response.headers.get('Content-Length', 0))
                                self.current_progress = {
                                    "total_size": total_size,
                                    "bytes_downloaded": 0,
                                    "start_time": download_start
                                }
                                chunk_size = 65536 # 64KB

                                # Instead of read all using resopnse.content.read(), read by chunk to monitor download status
                                async def _read_chunks():
                                    try:
                                        async for chunk in response.content.iter_chunked(chunk_size):
                                            self.data_buffer.extend(chunk)
                                            self.current_progress["bytes_downloaded"] += len(chunk)
                                            await asyncio.sleep(0)
                                        return bytes(self.data_buffer)
                                    finally:
                                        self.current_progress["start_time"] = 0
                                        self.current_download_task_handle = None

                                download_task = asyncio.create_task(_read_chunks())
                                self.current_download_task_handle = download_task

                                data = await download_task 

                                self.current_progress["start_time"] = 0
                                self.current_download_task_handle = None
                        except aiohttp.ClientError as e:
                            print(f"[Client] Download error: {e}")
                            self.current_progress["start_time"] = 0
                            self.current_download_task_handle = None
                            await asyncio.sleep(1)
                            continue
                        except asyncio.CancelledError:
                            self.current_progress["start_time"] = 0
                            self.current_download_task_handle = None
                            continue

                        download_end = time.time()

                        # Update Bandwidth Meter
                        download_time = download_end - download_start
                        if download_time > 0:
                            segment_bps = (len(data) * 8) / download_time
                            # self.bandwidth_meter.update(segment_bps)
                            self.bandwidth_meter.update_adaptive(len(data), download_time)
                        else:
                            segment_bps = 0

                        # Unpack segment
                        try:
                            results = await asyncio.to_thread(
                                self.unpack_and_process_sync, 
                                data, f_start_ts, download_end, current_bandwidth, 
                                segment_bps, selected_rep, selected_s_size, 
                                seg_nr, next_timeline_frame_nr, frame_nr, interaction_detect_ts, state
                            )
                            frame_packs, next_timeline_frame_nr_result, self.last_downloaded_frame_nr = results

                            for frame_pack in frame_packs:
                                self.download_buf.append(frame_pack)
                                frame_nr += 1
                                await asyncio.sleep(0)

                            seg_nr += 1
                            next_timeline_frame_nr = next_timeline_frame_nr_result        
                            interaction_detect_ts = None              
                        except struct.error as e:
                            print(f"[Client] Error unpacking segment: {e}")
                        except Exception as e:
                             print(f"[Client] General error during unpack: {e}")
                    else:
                        await asyncio.sleep(wait_time)

            except asyncio.CancelledError:
                print('[Client] Download worker stop requested!')
            finally:
                self.is_running = False
                print('[Client] DASH download task stopped!')