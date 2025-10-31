
import time
import math
import threading
from collections import deque
import numpy as np
import open3d as o3d
import open3d.visualization.rendering as rendering

import multiprocessing as mp
from multiprocessing.managers import SharedMemoryManager
from functools import partial
import queue

from draco import decode_draco_mp

# I seperatly implemented this because renderer api is slightly different
# Most part is same except render
class HeadlessRenderer:
    def __init__(self, config=None, result_writer=None):
        self.config = config
        self.result_writer = result_writer

        self.renderer = None
        self.pcd_to_render = None
        self.material = None
        self.intrinsic = None
        self.extrinsic = None

        # self.init_renderer()

        self.zoom_simul_trace = []
        self.zoom_simul_index = 0
        self.zoom_simul_now = False
        self.zoom_delta = 0.0
        if config.USE_ZOOM_SIMUL:
            self.load_zoom_simul_trace(self.config.ZOOM_SIMUL_TRACE)

        self.use_view_trace = False
        self.frame_count = 0

        self.decoding_manager = mp.Manager()
        self.decoding_q = self.decoding_manager.Queue()
        self.decoding_pool = mp.Pool(processes=4)

        self.smm = SharedMemoryManager()
        self.smm.start() # Start Shared Memory Manager

        self.buffers = {}     # Dict to hold main process's SHM objects

        self.in_buffer_pool = self.decoding_manager.Queue()
        for _ in range(config.DECODE_BUFFER_SIZE):
            shm_in = self.smm.SharedMemory(size=self.config.MAX_COMPRESSED_FRAME_SIZE)
            self.buffers[shm_in.name] = shm_in
            self.in_buffer_pool.put(shm_in.name)

        self.out_buffer_pool = self.decoding_manager.Queue()
        for _ in range(config.RENDER_BUFFER_SIZE):
            shm_out = self.smm.SharedMemory(size=self.config.MAX_DECODED_FRAME_SIZE)
            self.buffers[shm_out.name] = shm_out
            self.out_buffer_pool.put(shm_out.name)

        self._stop_event = threading.Event()
        self._info_lock = threading.Lock()
        self._render_thread = threading.Thread(target=self._render_loop, daemon=True)

        self.target_fps = self.config.MAX_FPS
        self.last_second_frame_ts = deque()
        self.last_time = time.time()
        self.prev_render_info = {
            'frame_nr': -1,
            'rendered_bps': 0.0,
            'rendered_segment_nr': -1,
            'rendered_segment_size': 0,
            'rendering_buffer_size': 0,
            'render_fps': 0.0,
            'render_timestamp': -1,
            'extrinsic': None
        }

        self._render_thread.start()

    def _worker_error_callback(self, in_shm_name, out_shm_name, error):
        self.in_buffer_pool.put(in_shm_name)
        self.out_buffer_pool.put(out_shm_name)

    def __del__(self):
        pass

    def set_target_fps(self, fps):
        self.target_fps = fps

    # Add to decoding queue
    def decode(self, data, data_size):
        in_shm_name = None
        out_shm_name = None

        try:
            in_shm_name = self.in_buffer_pool.get_nowait()
            out_shm_name = self.out_buffer_pool.get_nowait()
        except queue.Empty:
            if in_shm_name:
                self.in_buffer_pool.put(in_shm_name)
            return False

        try:
            shm_in = self.buffers[in_shm_name]
            shm_in.buf[:data_size] = data['data'][:data_size]

            metadata = {k: v for k, v in data.items() if k != 'data'}

            error_callback_with_args = partial(
                self._worker_error_callback, 
                in_shm_name, 
                out_shm_name
            )

            res = self.decoding_pool.apply_async(
                decode_draco_mp, 
                args=(
                    in_shm_name, 
                    out_shm_name,
                    metadata,
                    self.in_buffer_pool,
                    self.decoding_q
                ),
                error_callback=error_callback_with_args
            )
        except Exception as e:
            self.in_buffer_pool.put(in_shm_name)
            self.out_buffer_pool.put(out_shm_name)

        return True
    
    def _render_loop(self):
        try:
            self.init_renderer()
            print('[RenderThread] OffscreenRenderer initialized.')
        except Exception as e:
            print(f"[RenderThread] Failed to initialize renderer: {e}")
            return
        cumulative_wait_time = 0.0
        loop_start_time = time.monotonic()
        while not self._stop_event.is_set():
            pcd_info = None

            wait_start = time.monotonic()
            last_render_time = 0.0

            try:
                qsize = self.decoding_q.qsize()
                pcd_info = self.decoding_q.get(timeout=0.01)

                wait_end = time.monotonic()
                cumulative_wait_time += (wait_end - wait_start)

            except queue.Empty:
                wait_end = time.monotonic()
                cumulative_wait_time += (wait_end - wait_start)
                last_render_time = 0.0
                with self._info_lock:
                    current_fps = self.get_fps_internal()
                    self.prev_render_info['render_fps'] = current_fps
                    self.prev_render_info['rendering_buffer_size'] = qsize

                    self.prev_render_info['render_wait_ts'] = cumulative_wait_time
                    self.prev_render_info['render_time'] = last_render_time
                continue

            shm_from_worker = None
            pcd_array = None
            pcd_array_nd = None

            try:
                if pcd_info.get('error'):
                    print(f"[RenderThread] Worker failed: {pcd_info['error']}")
                    continue

                shm_from_worker = mp.shared_memory.SharedMemory(name=pcd_info['out_shm'])
                pcd_array = np.frombuffer(shm_from_worker.buf, dtype=pcd_info['dtype'])[:pcd_info['arrlen']]
                pcd_array_nd = pcd_array.reshape(pcd_info['shape'])

                render_start = time.time()
                self.pcd_to_render.points = o3d.utility.Vector3dVector(np.ascontiguousarray(pcd_array_nd[:, :3]))
                self.pcd_to_render.colors = o3d.utility.Vector3dVector(np.ascontiguousarray(pcd_array_nd[:, 3:]))
                self.update_scene(pcd_info['frame_idx'])

                end_ts = time.time()

                last_render_time = (end_ts - render_start)

                result_record = {k: v for k, v in pcd_info.items() if k != 'out_shm'}
                result_record.update({'end_ts': end_ts, 'render_wait_ts': cumulative_wait_time})
                self.result_writer.write_record_frame(result_record)

                with self._info_lock:
                    self.fps_tick(end_ts)
                    current_fps = self.get_fps_internal()
                    
                    render_info = {
                        'frame_nr': pcd_info['frame_nr'],
                        'rendered_bps': pcd_info['media_bps'],
                        'rendered_segment_nr': pcd_info['segment_nr'],
                        'rendered_segment_size': pcd_info['segment_size'],
                        'rendering_buffer_size': qsize,
                        'render_fps': current_fps,
                        'render_timestamp': end_ts,
                        'extrinsic': self.get_view()
                    }
                    self.prev_render_info = render_info

            except Exception as e:
                print(f"[RenderThread] Render loop error: {e}")
            finally:
                if pcd_array_nd is not None: del pcd_array_nd
                if pcd_array is not None: del pcd_array
                if shm_from_worker: shm_from_worker.close()
                if pcd_info and pcd_info.get('out_shm'):
                    self.out_buffer_pool.put(pcd_info['out_shm'])

            target_frame_duration = 1 / self.target_fps
            loop_end_time = time.monotonic()
            elapsed_time = loop_end_time - loop_start_time
            sleep_time = target_frame_duration - elapsed_time

            if sleep_time > 0:
                time.sleep(sleep_time)

            loop_start_time = time.monotonic()
            
            cumulative_wait_time = 0.0
        
        # 3. 루프 종료 후 정리
        print("[RenderThread] Loop stopped. Cleaning up renderer.")
        self.renderer = None # 렌더러 객체 해제

    def init_renderer(self, width=1280, height=720):
        print('[Client] Initializing Renderer..')
        # o3d.utility.set_verbosity_level(o3d.utility.VerbosityLevel.Debug)

        self.renderer = rendering.OffscreenRenderer(width, height)
        self.renderer.scene.set_background([1.0, 1.0, 1.0, 1.0])
        self.renderer.scene.view.set_post_processing(False)

        self.pcd_to_render = o3d.geometry.PointCloud()
        view_dummy = np.array([[1.0, 0.0, 0.0, -255],
                            [0.0, 0.0, -1.0, 255],
                            [0.0, 1.0, 0.0, 400],
                            [0.0, 0.0, 0.0, 1.0]])
        
        # Computed in the same way as the intrinsic used by default in o3d.visualization.Visualizer()
        fov = 60
        fov_radians = math.radians(fov)
        focal_length = (height / 2) / math.tan(fov_radians / 2)
        self.intrinsic = o3d.camera.PinholeCameraIntrinsic(width, height, focal_length, focal_length, width / 2 - 0.5, height / 2 - 0.5)
        self.extrinsic = view_dummy

        self.material = o3d.visualization.rendering.MaterialRecord()
        self.material.shader = "defaultUnlit"
        self.material.point_size = 5

        self.renderer.scene.add_geometry("pcd", self.pcd_to_render, self.material)
        img = self.renderer.render_to_image() # Dummy render
        self.renderer.setup_camera(self.intrinsic, view_dummy)
        with self._info_lock:
            self.prev_render_info['extrinsic'] = self.get_view()

    def update_scene(self, idx):
        self.renderer.scene.remove_geometry("pcd")
        self.renderer.scene.add_geometry("pcd", self.pcd_to_render, self.material)
        
        if self.zoom_simul_now:
            self.simulate_zoom()

        # Render to image
        img = self.renderer.render_to_image()

        # To check render
        # o3d.io.write_image(f"./frame/frame{str(idx).zfill(4)}.png", img, 9)

        self.frame_count += 1

    def set_zoom_simul_now(self, use=True, d=5.0):
        self.zoom_simul_now = use
        self.zoom_delta = d

    def simulate_zoom(self):
        new_extrinsic = np.array(self.extrinsic)
        new_extrinsic[2][3] += self.zoom_delta
        self.extrinsic = new_extrinsic
        self.renderer.setup_camera(self.intrinsic, new_extrinsic)

    def load_zoom_simul_trace(self, filename):
        data = []
        with open(filename, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) == 3:
                    time = int(parts[0])
                    use_zoom_simul = parts[1].lower() == "true"
                    d = float(parts[2])
                    data.append([time, use_zoom_simul, d])
        self.zoom_simul_trace = data

    def check_zoom_simul(self, global_start_ts):
        now = time.time()
        td = now - global_start_ts
        if self.zoom_simul_index < len(self.zoom_simul_trace) and td > self.zoom_simul_trace[self.zoom_simul_index][0]:
            _, use_zoom_simul, d = self.zoom_simul_trace[self.zoom_simul_index]
            self.set_zoom_simul_now(use_zoom_simul, d)
            self.zoom_simul_index += 1

    def set_view(self, extrinsic):
        self.renderer.setup_camera(self.intrinsic, extrinsic)
    
    def get_view(self):
        extrinsic = self.renderer.scene.camera.get_model_matrix()
        
        return extrinsic
    
    def fps_tick(self, end_ts):
        self.last_second_frame_ts.append(end_ts)

        while self.last_second_frame_ts and end_ts - self.last_second_frame_ts[0] > self.config.FPS_TICK:
            self.last_second_frame_ts.popleft()

    def get_fps_internal(self):          
        now = time.time()
        while self.last_second_frame_ts and now - self.last_second_frame_ts[0] > self.config.FPS_TICK:
            self.last_second_frame_ts.popleft()

        if len(self.last_second_frame_ts) <= 1:
            return 0.0

        return len(self.last_second_frame_ts) / (self.last_second_frame_ts[-1] - self.last_second_frame_ts[0])
    
    def get_status(self):
        with self._info_lock:
            ext = self.prev_render_info['extrinsic'].copy()
            fps = self.get_fps_internal()
        d_buf_size = self.in_buffer_pool.qsize()
        r_buf_size = self.out_buffer_pool.qsize()

        return ext, fps, d_buf_size, r_buf_size
    
    def get_latest_render_info(self):
        with self._info_lock:
            return self.prev_render_info.copy()

    def stop(self):
        self._stop_event.set()
        if self._render_thread:
            self._render_thread.join()

        if self.decoding_pool:
            self.decoding_pool.close()
            self.decoding_pool.join()
        if self.decoding_manager:
            self.decoding_manager.shutdown()
        if self.smm:
            self.smm.shutdown()

        self.smm = None
        self.decoding_pool = None
        self.decoding_manager = None
