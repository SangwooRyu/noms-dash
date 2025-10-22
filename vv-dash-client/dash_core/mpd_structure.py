
class Representation:
    def __init__(self, rep_id, bandwidth, segment_list_set, frame_template_url):
        self.id = rep_id
        self.bandwidth = bandwidth
        self.frame_template_url = frame_template_url
        self.segment_list_set = segment_list_set
        # segment_list_set is set of segment_list
        # Access by segmentSize key, for example self.segment_list_set[30]
        # segment_list example: [{'media': '...', 'start': 0, 'duration': 60}, ...]

    def get_segment_list(self, key):
        return self.segment_list_set[key]