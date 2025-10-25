
import time
import math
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

        self.init_renderer()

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

        self.last_second_frame_ts = deque()
        self.last_time = time.time()
        self.prev_render_info = {
            'frame_nr': -1,
            'rendered_bps': 0.0,
            'rendered_segment_nr': -1,
            'rendered_segment_size': 0,
            'rendering_buffer_size': 0,
            'render_fps': 0.0,
            'render_timestamp': -1
        }


    def _worker_error_callback(self, in_shm_name, out_shm_name, error):
        self.in_buffer_pool.put(in_shm_name)
        self.out_buffer_pool.put(out_shm_name)

    def __del__(self):
        self.stop()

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

    # Get from decoding queue and render
    def render(self):
        render_info = {
            'frame_nr': -1,
            'rendered_bps': self.prev_render_info['rendered_bps'],
            'rendered_segment_nr': self.prev_render_info['rendered_segment_nr'],
            'rendered_segment_size': self.prev_render_info['rendered_segment_size'],
            'rendering_buffer_size': self.prev_render_info['rendering_buffer_size'],
            'render_fps': self.prev_render_info['render_fps'],
            'render_timestamp': self.prev_render_info['render_timestamp'],
        }
        qsize = self.decoding_q.qsize()
        render_info['rendering_buffer_size'] = qsize
        if qsize > 0:
            pcd_info = self.decoding_q.get()
            shm_from_worker = None
            pcd_array = None
            pcd_array_nd = None

            try:
                if pcd_info.get('error'):
                    print(f"[Render Error] Worker failed: {pcd_info['error']}")
                    return render_info
                shm_from_worker = mp.shared_memory.SharedMemory(name=pcd_info['out_shm'])
                pcd_array = np.frombuffer(shm_from_worker.buf, dtype=pcd_info['dtype'])[:pcd_info['arrlen']]
                pcd_array_nd = pcd_array.reshape(pcd_info['shape'])
                self.pcd_to_render.points = o3d.utility.Vector3dVector(np.ascontiguousarray(pcd_array_nd[:, :3]))
                self.pcd_to_render.colors = o3d.utility.Vector3dVector(np.ascontiguousarray(pcd_array_nd[:, 3:]))
                self.update_scene(pcd_info['frame_idx'])
                end_ts = time.time()

                result_record = {k: v for k, v in pcd_info.items() if k != 'out_shm'}
                result_record.update({
                    'end_ts': end_ts,
                })
                self.result_writer.write_record_frame(result_record)
                self.fps_tick(end_ts)

                render_info['frame_nr'] = pcd_info['frame_nr']
                render_info['rendered_bps'] = pcd_info['media_bps']
                render_info['rendered_segment_nr'] = pcd_info['segment_nr']
                render_info['rendered_segment_size'] = pcd_info['segment_size']
                render_info['rendering_buffer_size'] = qsize
                render_info['render_fps'] = self.get_fps()
                render_info['render_timestamp'] = end_ts

            except Exception as e:
                print(f"[Render Error] Main render loop error: {e}")
            finally:
                if pcd_array_nd is not None:
                    del pcd_array_nd
                if pcd_array is not None:
                    del pcd_array

                if shm_from_worker:
                    shm_from_worker.close()

                if pcd_info and pcd_info.get('out_shm'):
                    self.out_buffer_pool.put(pcd_info['out_shm'])
        else:
            render_info['render_fps'] = self.get_fps()

        self.prev_render_info = render_info
        return render_info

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

    def update_scene(self, idx):
        self.renderer.scene.remove_geometry("pcd")
        self.renderer.scene.add_geometry("pcd", self.pcd_to_render, self.material)
        
        if self.zoom_simul_now:
            self.simulate_zoom()

        # Render to image
        img = self.renderer.render_to_image()

        # To check render
        # o3d.io.write_image(f"/app/frame/frame{str(idx).zfill(4)}.png", img, 9)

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

    def get_fps(self):          
        now = time.time()
        while self.last_second_frame_ts and now - self.last_second_frame_ts[0] > self.config.FPS_TICK:
            self.last_second_frame_ts.popleft()

        if len(self.last_second_frame_ts) <= 1:
            return 0.0

        return len(self.last_second_frame_ts) / (self.last_second_frame_ts[-1] - self.last_second_frame_ts[0])
    
    def get_status(self):
        ext = self.get_view()
        fps = self.get_fps()
        d_buf_size = self.in_buffer_pool.qsize()
        r_buf_size = self.out_buffer_pool.qsize()

        return ext, fps, d_buf_size, r_buf_size

    def stop(self):
        if self.decoding_pool:
            self.decoding_pool.close()
            self.decoding_pool.join()
        if self.decoding_manager:
            self.decoding_manager.shutdown()
        if self.smm:
            self.smm.shutdown()

        self.renderer = None
        self.smm = None
        self.decoding_pool = None
        self.decoding_manager = None