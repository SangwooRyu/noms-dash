
import os

class ResultWriter:
    def __init__(self, config=None):
        self.config = config
        self.tag = config.TAG if config.TAG is not None else 'default'
        
        result_dir = '/app/result'
        os.makedirs(result_dir, exist_ok=True)

        file_idx = 0 # in case same filename exist
        target_filename = f'{result_dir}/client_record_{self.tag}_{file_idx}.csv'
        
        while os.path.exists(target_filename):
            file_idx += 1
            target_filename = f'{result_dir}/client_record_{self.tag}_{file_idx}.csv'

        self.filename = target_filename

        with open(self.filename, 'w') as dr:
            dr.write(f"frame_nr;frame_idx;frame_len;estimated_bw;download_bitrate;media_bitrate;quality;seg_nr;seg_len;buf_len;protocol;start_ts;download_ts;wait_start_ts;dec_start_ts;dec_end_ts;end_ts;interaction_detect_ts;state;\n")

    def write_first(self, time):
        line = f"-1;;;;;;;;;;;{time};;;;;;;;\n"
        with open(self.filename, 'a') as rw:
            rw.write(line)

    def write_record(self, data):
        line = f"{data['frame_nr']};{data['frame_idx']};{data['frame_len']};{data['estimated_bw']};{data['download_bps']};{data['media_bps']};{data['quality']};{data['segment_nr']};{data['segment_size']};{data['buf_len']};{data['protocol']};{data['req_start_ts']};{data['req_end_ts']};{data['wait_start_ts']};{data['decode_start_ts']};{data['decode_end_ts']};{data['end_ts']};{data['interaction_detect_ts']};{data['state']};\n"
        with open(self.filename, 'a') as rw:
            rw.write(line)