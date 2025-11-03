import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from utils import get_bw_df_stable

files = [
    'data/251101/client_record_thr_s3_0_time.csv',
    'data/251101/client_record_thr_s3_1_time.csv',
    'data/251101/client_record_thr_s3_2_time.csv',
    'data/251101/client_record_thr_s3_3_time.csv'
]

# plt.rcParams['font.weight'] = 'bold'
# plt.rcParams['axes.labelweight'] = 'bold'
# plt.rcParams['axes.titleweight'] = 'bold'
# plt.rcParams['legend.fontweight'] = 'bold'

plt.rcParams.update({
    'font.size': 8,
    'axes.titlesize': 9,
    'axes.labelsize': 8,
    'legend.fontsize': 7,
    'xtick.labelsize': 7,
    'ytick.labelsize': 7,
    'pdf.fonttype': 42,
    'ps.fonttype': 42
})

fig, axes = plt.subplots(1, 4, figsize=(7.0, 2.0), dpi=400, sharey=True)
plt.subplots_adjust(wspace=0.30, hspace=0.0)

colors = ['#8CA1CC', '#FDB462', '#DEBBCE', '#D9E3DB']
color_map = {30: colors[0], 120: colors[1], 300: colors[2]}
line_styles = {
    'actual': dict(label='Actual Bandwidth',   drawstyle='steps-post', linewidth=1.2, color='black', alpha=0.8, zorder=5),
    'estim':  dict(label='Estimated Bandwidth',drawstyle='steps-post', linewidth=1.0, color='green', linestyle='--', alpha=0.8, zorder=4),
    'chosen': dict(label='Chosen Bitrate',     drawstyle='steps-post', linewidth=1.0, color='red',   linestyle='-.', zorder=3)
}
patches = [mpatches.Patch(color=c, alpha=0.35, label=f'{int(k/30)}s-segment') for k, c in color_map.items()]
patches.append(mpatches.Patch(facecolor='none', edgecolor='gray', hatch='////', label='Interaction'))

for ax, (idx, filename) in zip(axes, enumerate(files)):
    with open(filename) as f:
        first_line = f.readline()
    df = pd.read_csv(filename, delimiter=';', skiprows=1)
    df.columns = df.columns.str.strip()

    global_start_time = float(first_line)
    df['timestamp']      = df['timestamp'] - global_start_time
    df['estimated_bw']   = df['estimated_bw'] / 1e6
    df['selected_bps']   = df['selected_bps'] / 1e6
    df['rendered_bps']   = df['rendered_bps'] / 1e6

    for i in range(len(df) - 1):
        seg_size = df.loc[i, 'selected_segment_size']
        color = color_map.get(seg_size, None)
        if color is not None:
            ax.axvspan(df.loc[i, 'timestamp'], df.loc[i+1, 'timestamp'],
                       facecolor=color, alpha=0.30, zorder=0)
            
    highlight_zones = [(10, 20), (30, 50), (70, 80), (90, 110)]
    if idx == 3:
        highlight_zones = highlight_zones[:-1]

    for start, end in highlight_zones:
        ax.axvspan(
            start, end,
            facecolor='none',
            edgecolor='gray',
            hatch='////',
            linewidth=0.0,
            alpha=0.4
        )

    end_t = df['timestamp'].iloc[-1]
    df_bw = get_bw_df_stable(end_t)

    l1, = ax.plot(df_bw['time'], df_bw['bw'], **line_styles['actual'])
    l2, = ax.plot(df['timestamp'], df['estimated_bw'], **line_styles['estim'])
    l3, = ax.plot(df['timestamp'], df['selected_bps'], **line_styles['chosen'])

    ax.set_xlabel('Time (s)')
    ax.set_ylim(0, 1100)
    ax.grid(True, linestyle='--', linewidth=0.5, alpha=0.6)


axes[0].set_title(f'Fixed-1s')
axes[1].set_title(f'Fixed-4s')
axes[2].set_title(f'Fixed-10s')
axes[3].set_title(f'Adaptive-Segment\n(Proposed)')

axes[0].set_ylabel('Bitrate (Mbps)')

legend1 = fig.legend(
    [axes[0].lines[0], axes[0].lines[1], axes[0].lines[2]],
    ['Actual Bandwidth', 'Estimated Bandwidth', 'Chosen Bitrate'],
    bbox_to_anchor=(0.5, 0.05),
    loc='upper center',
    ncol=3,
    frameon=False
)

legend2 = fig.legend(
    patches,
    ['1s-segment', '4s-segment', '10s-segment', 'Interaction'],
    bbox_to_anchor=(0.5, -0.03),
    loc='upper center',
    ncol=4,
    frameon=False
)

plt.tight_layout()
# plt.savefig('fig/eval_scenario/eval_S3.pdf', bbox_inches='tight')
plt.savefig('fig/eval_scenario/eval_S3.png', dpi=600, bbox_inches='tight')
plt.close(fig)