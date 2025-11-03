
import numpy as np
import matplotlib.pyplot as plt


colors = ['#8CA1CC', '#FDB462', '#DEBBCE', '#D9E3DB']
hatches = ['//', '\\\\', '..', 'xx']

scenarios = ['Scenario 3\n(Stable+Interaction)',  'Scenario 4\n(Dynamic+Interaction)']

s1 = [27.70736003, 14.06111109]
s4 = [32.69472575, 15.57821393]
s10 = [38.79214025, 22.93307543]
sd = [5.38767155, 3.801694473]

bar_width = 0.2
x = np.arange(len(scenarios))

fig, ax1 = plt.subplots(figsize=(6, 4))

plt.bar(x - 1.5*bar_width, s1, width=bar_width, label='Fixed-1s', color=colors[0], hatch=hatches[0], edgecolor="black")
plt.bar(x - 0.5*bar_width, s4, width=bar_width, label='Fixed-4s', color=colors[1], hatch=hatches[1], edgecolor="black")
plt.bar(x + 0.5*bar_width, s10, width=bar_width, label='Fixed-10s', color=colors[2], hatch=hatches[2], edgecolor="black")
plt.bar(x + 1.5*bar_width, sd, width=bar_width, label='Adaptive-Segment (Proposed)', color=colors[3], hatch=hatches[3], edgecolor="black")

x_labels = ['Fixed-1s', 'Fixed-4s', 'Fixed-10s', 'Adaptive-\nSegment (Proposed)']
y_values = [s1, s4, s10, sd]

plt.xticks(x, scenarios, fontsize=14)
plt.xlabel('Scenario', fontsize=16, labelpad=10)
plt.ylabel('Response Latency (s)', fontsize=16, labelpad=10)
fig.subplots_adjust(left=0.25, right=0.95, top=0.9, bottom=0.25)
ax1.tick_params(axis='both', which='major', labelsize=14)

plt.legend(bbox_to_anchor=(0.5, 1.0), loc='lower center', fontsize=14, frameon=False, ncol=2)
# plt.bar(x_labels, y_values, color=colors, hatch=hatches, edgecolor="black")

fig.tight_layout(rect=[0, 0, 1, 1])
plt.savefig(f'fig/eval_compare/eval_interaction.png')
plt.clf()

