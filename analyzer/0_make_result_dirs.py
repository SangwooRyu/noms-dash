
import os

dirs = [
    "fig",
    "fig/scenario",
    "fig/eval_scenario",
    "fig/eval_compare"
]

for d in dirs:
    os.makedirs(d, exist_ok=True)