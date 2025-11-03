
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from utils import get_bw_df_dynamic


fig, ax1 = plt.subplots(figsize=(6, 3))
ax1.set_xlabel('Time (s)', fontsize=16, labelpad=10)
ax1.set_ylabel('Bandwidth (Mbps)', fontsize=16, labelpad=10)
ax1.tick_params(axis='both', which='major', labelsize=14)
ax1.set_ylim(bottom=0, top=800)
fig.subplots_adjust(left=0.25, right=0.95, top=0.9, bottom=0.25)

highlight_zones = [(10, 20), (30, 50), (70, 80), (90, 110)]
for i, (start, end) in enumerate(highlight_zones):
    ax1.axvspan(
        start, end,
        facecolor='none',
        edgecolor='gray',
        hatch='////',
        linewidth=0.0,
        alpha=0.4,
        label='Interaction' if i == 0 else None
    )

# S3
df_bw = get_bw_df_dynamic(120)
line1, = ax1.plot(df_bw['time'], df_bw['bw'],
                    drawstyle='steps-post', 
                    linewidth=3, 
                    color='black', 
                    alpha=0.7,
                    zorder=5)

ax1.legend(loc='lower right', fontsize=14)

fig.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig('fig/scenario/S4.png')
plt.clf()