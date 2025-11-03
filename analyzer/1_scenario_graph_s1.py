
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from utils import get_bw_df_stable


fig, ax1 = plt.subplots(figsize=(6, 3))
ax1.set_xlabel('Time (s)', fontsize=16, labelpad=10)
ax1.set_ylabel('Bandwidth (Mbps)', fontsize=16, labelpad=10)
ax1.tick_params(axis='both', which='major', labelsize=14)
ax1.set_ylim(bottom=800, top=1100)
fig.subplots_adjust(left=0.25, right=0.95, top=0.9, bottom=0.25)

# S1
df_bw = get_bw_df_stable(120)

line1, = ax1.plot(df_bw['time'], df_bw['bw'],
                    drawstyle='steps-post', 
                    linewidth=3, 
                    color='black', 
                    alpha=0.7,
                    zorder=5)

fig.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig('fig/scenario/S1.png')
plt.clf()
