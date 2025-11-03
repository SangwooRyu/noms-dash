
import pandas as pd

def get_bw_df_stable(max_experiment_time):
    bw_cycle= [
        (1000, 10),
    ]

    bw_pattern = []
    current_time = 0.0
    cycle_index = 0

    while current_time <= max_experiment_time:
        bw, duration = bw_cycle[cycle_index % len(bw_cycle)]

        bw_pattern.append((current_time, bw))

        current_time += duration
        cycle_index += 1

    last_bw = bw_pattern[-1][1]
    bw_pattern.append((max_experiment_time + 1, last_bw))

    bw_df = pd.DataFrame(bw_pattern, columns=['time', 'bw'])

    return bw_df

def get_bw_df_dynamic(max_experiment_time):
    # bw_cycle= [
    #     (100, 10), # For 10s, 100M
    #     (200, 5),  # For 5s, 200M
    #     (400, 5),  # For 5s, 400M
    #     (600, 5)   # For 5s, 600M (Total 25s per cycle)
    # ]

    bw_cycle= [
        (600, 5),
        (400, 5),
        (200, 5),
        (100, 10)
    ]

    bw_pattern = []
    current_time = 0.0
    cycle_index = 0

    while current_time <= max_experiment_time:
        bw, duration = bw_cycle[cycle_index % len(bw_cycle)]

        bw_pattern.append((current_time, bw))

        current_time += duration
        cycle_index += 1

    last_bw = bw_pattern[-1][1]
    bw_pattern.append((max_experiment_time + 1, last_bw))

    bw_df = pd.DataFrame(bw_pattern, columns=['time', 'bw'])

    return bw_df