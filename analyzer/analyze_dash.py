import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


def calculate_average_fps(timestamps):
    if len(timestamps) < 2:
        return 0.0

    total_frames_rendered = len(timestamps) - 1
    total_duration = timestamps[total_frames_rendered] - timestamps[0]

    if total_duration <= 0:
        return 0.0

    return total_frames_rendered / total_duration

server_filename = 'data/251101/server_cpu_usage_251101.csv'

filename = 'data/251101/client_record_thr_s1_0_frame.csv'
filename2 = filename.replace('_frame.csv', '_time.csv')
target_fps = 30

print(f'Target file 1: {filename}')
print(f'Target file 2: {filename2}')

with open(filename) as f:
    first_line = f.readline()

df = pd.read_csv(filename, delimiter=';', skiprows=1)
df.columns = df.columns.str.strip()

global_start_time = float(first_line)
global_end_time = df.iloc[-1]['end_ts']

print(f'Total Running Time: {global_end_time - global_start_time} s')

# Bitrate
bitrates = []
for i in range(len(df['start_ts'])):
    bitrates.append(df['media_bps'][i])

bitrates_np = np.array(bitrates)
print(f'Avg Bitrate: {bitrates_np.mean() / 1000000.0} Mbps')

# FPS
window_sec = 1.0
timestamps = df["end_ts"].to_numpy()
fps_list = np.zeros_like(timestamps, dtype=float)

start_idx = 0
for i, t in enumerate(timestamps):
    while timestamps[start_idx] < t - window_sec:
        start_idx += 1
    fps_list[i] = (i - start_idx + 1) / window_sec

avg_fps = calculate_average_fps(df['end_ts'])
print(f'Avg FPS: {avg_fps}')

# Startup latency
start_up_latency = df.iloc[0]['end_ts'] - global_start_time
print(f'Start Up Latency: {start_up_latency} s')

# Network Stall time
df_t = pd.read_csv(filename2, delimiter=';', skiprows=1)
df_t.columns = df_t.columns.str.strip()

df_t['delta_t'] = df_t['timestamp'].shift(-1) - df_t['timestamp']
df_t_zero = df_t[df_t['download_buffer_size'] == 0].copy()
first_zero_end = df_t_zero.index[0]
while first_zero_end + 1 in df_t_zero.index:
    first_zero_end += 1
df_zero = df_t_zero[df_t_zero.index > first_zero_end]
total_zero_time = df_zero['delta_t'].sum()
print(f'Network stall time: {total_zero_time} s')

# Decoding Stall time
df_sub = df.iloc[1:]
total_decoding_stall = ((df_sub['render_wait_ts'] - 1/target_fps).clip(lower=0)).sum()
print(f'Decoding stall time: {total_decoding_stall} s')

# Num. of Segments
df_unique = df.drop_duplicates(subset='segment_nr', keep='first')
df_unique = df_unique.reset_index(drop=True)
print(f'Number of requests(segments): {len(df_unique)}')

# Interaction Latency
mask = (df['state'] == 'INTERACTION') & (df['state'].shift() != 'INTERACTION')
interaction_starts = df[mask]
interaction_starts = interaction_starts.dropna(subset=['interaction_detect_ts'])
interaction_starts = interaction_starts[interaction_starts['interaction_detect_ts'] != 'None']
interaction_starts = interaction_starts.sort_values('end_ts').drop_duplicates(subset=['interaction_detect_ts'], keep='first')
interaction_starts = interaction_starts.reset_index(drop=True)

interaction_latency = []
for i in range(len(interaction_starts)):
    inter_lat = interaction_starts['end_ts'][i] - float(interaction_starts['interaction_detect_ts'][i])
    interaction_latency.append(inter_lat)

if len(interaction_latency) > 0:
    interaction_latency_np = np.array(interaction_latency)
    print(f'Avg Interaction Latency: {interaction_latency_np.mean()} s')

df_server = pd.read_csv(server_filename)

filtered_df = df_server[
    (df_server['UnixMillis'] >= global_start_time * 1000) &
    (df_server['UnixMillis'] <= global_end_time * 1000)
].reset_index(drop=True)

cpu_mean = filtered_df['CPUPerc'].mean()
print(f'Avg CPU Usage: {cpu_mean} %')

# print(f'For excel paste')
# Bitrate, FPS, Latency, Stall Time, Decode Stall, Num. Requests, CPU usage, Interaction Latency
# print(f'{bitrates_np.mean() / 1000000.0}, {avg_fps}, {start_up_latency}, {total_zero_time}, {total_decoding_stall}, {len(df_unique)}, {cpu_mean}, {interaction_latency_np.mean()}')