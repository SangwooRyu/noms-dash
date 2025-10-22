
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
    start = time.time()
    result_writer.write_first(start)
    await comm_manager.start()

    producer_task = asyncio.create_task(
        process_frames(comm_manager, renderer)
    )
    consumer_task = asyncio.create_task(
        render_frames(comm_manager, renderer, config.TOTAL_FRAMES_TO_PLAY)
    )

    await consumer_task
    producer_task.cancel()

    await comm_manager.stop()
    renderer.stop()

    del comm_manager
    del renderer

    print('[Client] Finishing VV Client')

async def process_frames(comm_manager, renderer):
    pending_data = None
    pending_dsize = None
    # frame_duration = 1 / comm_manager.target_fps # config.MAX_FPS
    while True:
        # start_time = time.time()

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

        # elapsed_time = time.time() - start_time
        # sleep_time = frame_duration - elapsed_time
        # if sleep_time > 0:
        #     await asyncio.sleep(sleep_time)
        # else:
        await asyncio.sleep(0)

async def render_frames(comm_manager, renderer, total_frames_to_play):
    frame_duration = 1 / comm_manager.target_fps # config.MAX_FPS
    while True:
        start_time = time.time()
        render_info = renderer.render()

        if render_info and render_info['frame_nr'] == 0:
            comm_manager.notify_start()
        
        if render_info and render_info['frame_nr'] > total_frames_to_play:
            break

        elapsed_time = time.time() - start_time
        sleep_time = frame_duration - elapsed_time
        if sleep_time > 0:
            await asyncio.sleep(sleep_time)
        else:
            await asyncio.sleep(0)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", type=str, default=None, help="Tag for the experiment")

    args = parser.parse_args()

    config = Config()
    config.TAG = args.tag

    asyncio.run(main(config))