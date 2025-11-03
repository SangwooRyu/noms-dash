
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from utils import get_bw_df_stable

filename = 'data/251101/client_record_thr_s3_3_time.csv'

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

fig, ax = plt.subplots(figsize=(3.4, 2.2), dpi=400)

colors = ['#8CA1CC', '#FDB462', '#DEBBCE', '#D9E3DB']
color_map = {30: colors[0], 120: colors[1], 300: colors[2]}
line_styles = {
    'actual': dict(label='Actual Bandwidth',   drawstyle='steps-post', linewidth=1.2, color='black', alpha=0.8, zorder=5),
    'estim':  dict(label='Estimated Bandwidth',drawstyle='steps-post', linewidth=1.0, color='green', linestyle='--', alpha=0.8, zorder=4),
    'chosen': dict(label='Chosen Bitrate',     drawstyle='steps-post', linewidth=1.0, color='red',   linestyle='-.', zorder=3)
}
patches = [mpatches.Patch(color=c, alpha=0.35, label=f'{int(k/30)}s-segment') for k, c in color_map.items()]
patches.append(mpatches.Patch(facecolor='none', edgecolor='gray', hatch='////', label='Interaction'))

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

highlight_zones = [(10, 20), (30, 50), (70, 80)]
for start, end in highlight_zones:
    ax.axvspan(
        start, end,
        facecolor='none',
        edgecolor='gray', 
        hatch='////',
        linewidth=0.0, 
        alpha=0.4
    )

# Draw: Time-DownloadBuffer
ax.set_xlabel('Time (s)')
ax.set_ylabel('Download Buffer')
ax.tick_params(axis='both', which='major')
ax.set_ylim(bottom=0, top=500)

line1, = ax.plot(df['timestamp'], df['download_buffer_size'], color='blue', label='Download Buffer Level')
ax.set_ylabel('Download Buffer\n(Num. of Frames)')
ax.tick_params(axis='y')

legend1 = fig.legend(
    [line1, patches[-1]],
    ['Buffer Level', 'Interaction'],
    bbox_to_anchor=(0.5, 0.05),
    loc='upper center',
    ncol=2,
    frameon=False
)

legend2 = fig.legend(
    patches[:-1],
    ['1s-segment', '4s-segment', '10s-segment'],
    bbox_to_anchor=(0.5, -0.03),
    loc='upper center',
    ncol=3,
    frameon=False
)

plt.tight_layout()
# plt.savefig('fig/eval_scenario/eval_S3_buf.pdf', bbox_inches='tight')
plt.savefig('fig/eval_scenario/eval_S3_buf.png', dpi=600, bbox_inches='tight')
plt.close(fig)