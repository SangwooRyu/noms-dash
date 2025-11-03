
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from utils import get_bw_df_dynamic

files = [
    'data/251031/client_record_thr_s2_0_time.csv',
    'data/251031/client_record_thr_s2_1_time.csv',
    'data/251031/client_record_thr_s2_2_time.csv',
    'data/client_record_thr_s2_4_time.csv'
]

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

for ax, (idx, filename) in zip(axes, enumerate(files)):
    with open(filename) as f:
        first_line = f.readline()

    df = pd.read_csv(filename, delimiter=';', skiprows=1)
    df.columns = df.columns.str.strip()

    global_start_time = float(first_line)
    global_end_time = df.iloc[-1]['render_timestamp']

    df['timestamp'] = df['timestamp'] - global_start_time
    df['estimated_bw'] = df['estimated_bw'] / 1000000.0
    df['selected_bps'] = df['selected_bps'] / 1000000.0
    df['rendered_bps'] = df['rendered_bps'] / 1000000.0

    for i in range(len(df) - 1):
        seg_size = df.loc[i, 'selected_segment_size']
        color = color_map.get(seg_size, None)
        if color is not None:
            ax.axvspan(df.loc[i, 'timestamp'], df.loc[i+1, 'timestamp'],
                        facecolor=color, alpha=0.30, zorder=0)

    line1, = ax.plot(df['timestamp'], df['download_buffer_size'], color='blue', label='Download Buffer Level')

    ax.set_xlabel('Time (s)')
    ax.set_ylim(bottom=0, top=500)
    ax.grid(True, linestyle='--', linewidth=0.5, alpha=0.6)

axes[0].set_title(f'Fixed-1s')
axes[1].set_title(f'Fixed-4s')
axes[2].set_title(f'Fixed-10s')
axes[3].set_title(f'Adaptive-Segment\n(Proposed)')

axes[0].set_ylabel('Download Buffer')

legend = fig.legend(
    [line1] + patches,
    ['Buffer Level', '1s-segment', '4s-segment', '10s-segment'],
    bbox_to_anchor=(0.5, 0.05),
    loc='upper center',
    ncol=4,
    frameon=False
)

plt.tight_layout()
# plt.savefig('fig/eval_scenario/eval_S2_buf.pdf', bbox_inches='tight')
plt.savefig('fig/eval_scenario/eval_S2_buf.png', dpi=600, bbox_inches='tight')
plt.close(fig)