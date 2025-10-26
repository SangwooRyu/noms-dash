
import os

class ResultWriter:
    def __init__(self, config=None):
        self.config = config
        self.tag = config.TAG if config.TAG is not None else 'default'
        
        result_dir = './result'
        os.makedirs(result_dir, exist_ok=True)

        file_idx = 0 # in case same filename exist
        target_filename = f'{result_dir}/client_record_{self.tag}_{file_idx}_frame.csv'
        
        while os.path.exists(target_filename):
            file_idx += 1
            target_filename = f'{result_dir}/client_record_{self.tag}_{file_idx}_frame.csv'

        # Frame Record
        self.filename_frame = target_filename
        try:
            self.file_handle_frame = open(self.filename_frame, 'w')
        except IOError as e:
            print(f"[Client] Error opening result file: {e}")
            self.file_handle_frame = None

        # Time Record
        self.filename_time = target_filename.replace('_frame.csv', '_time.csv')
        try:
            self.file_handle_time = open(self.filename_time, 'w')
        except IOError as e:
            print(f"[Client] Error opening result file: {e}")
            self.file_handle = None

        # What to write
        self.frame_record_key = [
            'frame_nr', 'frame_idx', 'frame_len',
            'estimated_bw', 'download_bps', 'media_bps',
            'quality', 'segment_nr', 'segment_size',
            'start_ts', 'download_ts', 'wait_start_ts',
            'decode_start_ts', 'decode_end_ts', 'end_ts',
            'render_wait_ts', 'interaction_detect_ts', 'state'
        ]

        self.time_record_key = [
            'timestamp', 'download_buffer_size', 'rendering_buffer_size',
            'estimated_bw', 'selected_quality', 'selected_bps', 'selected_segment_size',
            'rendered_frame_nr', 'rendered_bps', 'rendered_segment_nr', 'rendered_segment_size', 'render_fps', 'render_timestamp'
        ]

    def write_first(self, time):
        if self.file_handle_frame:
            # Start time
            line = f"{time}\n"
            self.file_handle_frame.write(line)
            self.file_handle_frame.flush()

            # header
            line = ""
            for k in self.frame_record_key:
                line += f"{k};"
            line += "\n"
            self.file_handle_frame.write(line)
            self.file_handle_frame.flush()
            
        if self.file_handle_time:
            # Start time
            line = f"{time}\n"
            self.file_handle_time.write(line)
            self.file_handle_time.flush()

            # header
            line = ""
            for k in self.time_record_key:
                line += f"{k};"
            line += "\n"
            self.file_handle_time.write(line)
            self.file_handle_time.flush() 

    def write_record_frame(self, data):
        if self.file_handle_frame:
            line = ""
            for k in self.frame_record_key:
                line += f"{data[k]};"
            line += "\n"
            
            self.file_handle_frame.write(line)
            self.file_handle_frame.flush()

    def write_record_time(self, data):
        if self.file_handle_time:
            line = ""
            for k in self.time_record_key:
                line += f"{data[k]};"
            line += "\n"
            self.file_handle_time.write(line)
            self.file_handle_time.flush()

    def close(self):
        if self.file_handle_frame:
            self.file_handle_frame.close()
            self.file_handle_frame = None

        if self.file_handle_time:
            self.file_handle_time.close()
            self.file_handle_time = None