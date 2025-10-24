
import argparse

import time
import asyncio
import signal

from config import Config
from renderer import Renderer
from renderer_headless import HeadlessRenderer
from comm_manager import CommManager
from result_writer import ResultWriter

async def main(config):
    print("[Client] Starting VV Client")

    # Communication Manager
    result_writer = ResultWriter(config)
    comm_manager = CommManager(config, result_writer)

    if config.HEADLESS:
        renderer = HeadlessRenderer(config, result_writer)
    else:
        renderer = Renderer(config, result_writer)

    def handler(signum, frame):
        print('[Client] Cleaning Resources..')
        del renderer
        print('[Client] Exit Renderer!')
    signal.signal(signal.SIGINT, handler)

    status = await comm_manager.load_comm_modules()
    if not status:
        exit()
    global_start_ts = time.time()
    result_writer.write_first(global_start_ts)
    await comm_manager.start()

    pending_data = None
    pending_dsize = None
    frame_duration = 1 / comm_manager.target_fps # config.MAX_FPS
    while True:
        start_time = time.time()

        if pending_data is None:
            data, dsize = comm_manager.get_next_frame()
            if data:
                data['wait_start_ts'] = time.time()
                pending_data = data
                pending_dsize = dsize

        if pending_data:
            decode_success = renderer.decode(pending_data, pending_dsize)
            if decode_success:
                pending_data = None
                pending_dsize = None

        ext, fps, d_buf_size, r_buf_size = renderer.get_status()
        comm_manager.update_client_status(ext, fps, d_buf_size, r_buf_size)

        if config.USE_ZOOM_SIMUL:
            renderer.check_zoom_simul(global_start_ts)

        render_info = renderer.render()

        if render_info and render_info['frame_nr'] == 0:
            comm_manager.notify_start()
        
        if render_info and render_info['frame_nr'] > config.TOTAL_FRAMES_TO_PLAY:
            break

        elapsed_time = time.time() - start_time
        sleep_time = frame_duration - elapsed_time
        if sleep_time > 0:
            await asyncio.sleep(sleep_time)
        else:
            await asyncio.sleep(0)

    await comm_manager.stop()
    renderer.stop()

    del comm_manager
    del renderer

    print('[Client] Finishing VV Client')

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", type=str, default=None, help="Tag for the experiment")

    args = parser.parse_args()

    config = Config()
    config.TAG = args.tag

    asyncio.run(main(config))