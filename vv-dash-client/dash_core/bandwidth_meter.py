

class BandwidthMeter:
    def __init__(self, alpha=0.5):
        self.alpha = alpha
        self.bandwidth_bps = 100_000_000 # 100 Mbps

        self.alpha_up = 0.5
        self.alpha_down = 0.5
        self.min_bytes = 256_000
        self.min_duration = 0.10
        self.max_inc = 1.5
        self.max_dec = 0.50

        self.MAX_BPS_CAP = 1_000_000_000

    def update(self, current_bps):
        if current_bps > 0:
            if self.bandwidth_bps is None:
                self.bandwidth_bps = current_bps
            else:
                self.bandwidth_bps = (self.alpha * current_bps) + \
                                     ((1 - self.alpha) * self.bandwidth_bps)
            
            # print(f"[BW Meter] Current: {current_bps/1e6:.2f} Mbps, "
            #       f"Smoothed Avg: {self.get_bandwidth_bps()/1e6:.2f} Mbps")

    # To prevent spike due to very short download (makes high bps)
    def _trust(self, bytes_downloaded: int, duration_s: float) -> float:
        w_bytes = min(1.0, bytes_downloaded / (self.min_bytes * 4))
        w_time  = min(1.0, duration_s / (self.min_duration * 5))
        return max(0.2, 0.5 * (w_bytes + w_time))
    
    def update_adaptive(self, bytes_downloaded: int, duration_s: float):
        if duration_s <= 0 or bytes_downloaded <= 0:
            return

        current_bps = 8.0 * bytes_downloaded / duration_s

        current_bps_capped = min(current_bps, self.MAX_BPS_CAP)
        
        if self.bandwidth_bps is None:
            self.bandwidth_bps = current_bps
        else:
            self.bandwidth_bps = (self.alpha * current_bps_capped) + \
                                     ((1 - self.alpha) * self.bandwidth_bps)

    def get_bandwidth_bps(self):
        return self.bandwidth_bps if self.bandwidth_bps is not None else 0