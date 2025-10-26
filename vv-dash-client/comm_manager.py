
import os
import time
import aiohttp
import xml.etree.ElementTree as ET

from dash_core.dash_module import DashModule
from dash_core.mpd_structure import Representation

# Manage communication
class CommManager:
    def __init__(self, config, result_writer=None):
        self.config = config
        self.result_writer = result_writer

        self.dash_module = None

        self.target_fps = config.MAX_FPS
        self.total_num_frames = 0
        self.latest_returned_frame_nr = -1

    # Load communication Modules and load content info (mpd)
    async def load_comm_modules(self):
        print('[Client] Loading communication modules..')
        self.load_dash_module()
        status = await self.download_mpd()
        self.pipe_wait()
        return status

    # Download MPD
    async def download_mpd(self):
        print('[Client] Downloading MPD file..')
        target_data = self.config.TARGET_DATA
        server_addr = f'{self.config.WEB_PROTOCOL}://{self.config.SERVER_IP}:{self.config.DASH_PORT}'

        async with aiohttp.ClientSession() as session:
            try:
                manifest_url = f'{server_addr}/{target_data}/manifest.mpd'
                async with session.get(manifest_url) as response:
                    response.raise_for_status()
                    manifest_text = await response.text()
            except aiohttp.ClientConnectorError:
                print(f"Connection failed. Is the server running at {server_addr}?")
                return False
            
            namespaces = {'ns': 'urn:mpeg:dash:schema:mpd:2011'}
            root = ET.fromstring(manifest_text)
            period_node = root.find('ns:Period', namespaces)
            adapt_node = period_node.find('ns:AdaptationSet', namespaces)

            representations = []
            for rep_node in adapt_node.findall('ns:Representation', namespaces):
                rep_id = rep_node.get('id')
                bandwidth = int(rep_node.get('bandwidth'))
                template = rep_node.find('ns:FrameTemplate', namespaces).get('media')

                segment_set = {}
                for segment_list_node in rep_node.findall('ns:SegmentList', namespaces):
                    s_size_str = segment_list_node.get('segmentSize')
                    if s_size_str is None:
                        continue

                    mode_key = int(s_size_str)

                    segments = []
                    for seg_url_node in segment_list_node.findall('ns:SegmentUrl', namespaces):
                        segment_info = {
                            'media': seg_url_node.get('media'),
                            'startNumber': int(seg_url_node.get('startNumber')),
                            'duration': int(seg_url_node.get('duration'))
                        }
                        segments.append(segment_info)
                    segment_set[mode_key] = segments

                rep_instance = Representation(rep_id, bandwidth, segment_set, template)
                representations.append(rep_instance)

            if not representations:
                print("No representations found in manifest.")
                return False
            
            self.target_fps = int(root.get('mediaFPS'))
            self.total_num_frames =  int(root.get('mediaDuration'))
            self.dash_module.set_content_info(representations, self.total_num_frames, self.target_fps)
            print('[Client] MPD file downloaded and content info is successfully parsed!')
            return True

    # Functions for DASH
    def load_dash_module(self):
        self.dash_module = DashModule(self.config)

    # Functions for management
    async def start(self, start_frame_nr=0):
        await self.dash_module.start_dash(start_frame_nr)
        self.pipe_signal()

    async def stop(self):
        await self.dash_module.stop_dash()

    def notify_start(self):
        self.dash_module.notify_start()

    def pipe_wait(self):
        if self.config.WILL_USE_BW_TRACE:
            while not os.path.exists(self.config.PIPE_PATH):
                print("[Client] Waiting for the PIPE")
                time.sleep(0.1)

    def pipe_signal(self):
        if self.config.WILL_USE_BW_TRACE:
            with open(self.config.PIPE_PATH, 'w') as f:
                f.write("Start\n")
            
    def update_client_status(self, ext, fps, d_buf_size, r_buf_size):
        self.dash_module.update_client_status(ext, fps, d_buf_size, r_buf_size)
    
    def get_target_fps(self):
        return self.target_fps
    
    def get_current_bps(self):
        bps = self.dash_module.get_current_bps()
        return bps
       
    def get_network_metric(self):
        mbps = self.get_current_bps() / 1000000.0
        return {
            'throughput': mbps,
        }
    
    def _get_last_downloaded_frame_nr(self, mode):
        frame_nr = self.dash_module.get_last_downloaded_frame_nr()
        return frame_nr
    
    def get_comm_status(self):
        status = self.dash_module.get_status()

        return status

    def get_next_frame(self):
        data = None
        dsize = 0

        data, dsize = self.dash_module.get_next_frame()
        return data, dsize