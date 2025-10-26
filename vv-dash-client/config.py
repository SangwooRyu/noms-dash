
# config.py
class Config:
    HEADLESS = True

    TOTAL_FRAMES_TO_PLAY = 1800 #  4500 = 5 times of 900 frame video
    TIMEOUT_SECONDS = 10.0 # timeout on the end of the video

    # Target data name to receive
    TARGET_DATA = 'phil9'
    MAX_FPS = 60 # renderer will try to play in MAX_FPS
    TARGET_BUFFER_SECOND = 15 # in second. So final buffer size will be MAX_FPS * TARGET_BUFFER_SECOND
    SAFETY_FRAMES = 30 # When flushing the buffer, leave SAFETY_FRAMES and empty after that.

    MAX_COMPRESSED_FRAME_SIZE = 5 * 1024 * 1024 # 3 MB, phil9 draco compressd file is near 2 MB (Microsoft Voxelized Upper Bodies - A Voxelized Point Cloud Dataset)
    MAX_DECODED_FRAME_SIZE = 20 * 1024 * 1024 # 10 MB, phil9 uncompressd file is near 8 MB (Microsoft Voxelized Upper Bodies - A Voxelized Point Cloud Dataset)
    # MAX_FRAME_SIZE = 20 * 1024 * 1024

    WEB_PROTOCOL = 'http' # http or https
    SERVER_IP = 'server' # {IP}
    DASH_PORT = 9000 # int

    WILL_USE_BW_TRACE = True
    PIPE_PATH = '/signals/start_pipe' # To signal to network emulator

    # Interaction Threshold
    CAM_TRANSL_THRES = 100.0
    CAM_ROT_THRES = 15.0

    # ABR Config
    ABR_MODE = 'THROUGHPUT' # 'HYBRID' or 'THROUGHPUT' or 'BUFFER' or 'CUSTOM'
    USE_FIXED_QUALITY = -1 # -1 to auto, else 0, 1, 2, 3
    USE_FIXED_SEGMENT = 300 # 0 to auto, else 30, 120 or 300
    INTERACTION_COOLDOWN = 5.0
    CAM_UPDATE_INTERVAL = 0.5
    FPS_WARNING = 25
    FPS_DANGER = 20  # FPS below this is considered severe bottleneck
    FPS_DROP_THRESHOLD = 5.0

    # Decoder Config
    NUM_DECODE_PROCESS = 4

    # Renderer Config
    BBOX_UPDATE_INTERVAL = 30 # frame. Required when HEADLESS = False
    DECODE_BUFFER_SIZE = 16
    RENDER_BUFFER_SIZE = 16
    FPS_TICK = 1.0

    USE_ZOOM_SIMUL = False
    ZOOM_SIMUL_TRACE = '/app/zoom_simul_trace/default.txt'