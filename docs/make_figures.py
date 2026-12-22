"""Regenerate docs/stock.png:  python docs/make_figures.py"""

import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from example import textbook  # noqa: E402
from stockpolicy import fill_rate, lead_time_demand, plan_shelf, read_csv, simulate  # noqa: E402

plans = plan_shelf(read_csv(str(ROOT / "examples" / "shelf.csv")))
p = plans[0]
i = p.item
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 2, figsize=(13.2, 4.8), gridspec_kw={"width_ratios": [1.15, 1]})

run = simulate(p.reorder, p.quantity, i.demand, i.sd, i.lead, i.lead_sd, seed=6, keep=125)
a = ax[0]
days = range(1, 126)
a.plot(days, run.trace, color="#c2410c", lw=1.8)
a.fill_between(days, 0, [min(v, 0) for v in run.trace], color="#c2410c", alpha=0.35)
a.axhline(p.reorder, color="#2f6db5", ls="--", lw=1.3)
a.axhline(0, color="#888", lw=0.8)
a.set_xlim(0, 125)
a.set_xlabel("working days")
a.set_ylabel("sheets in stock")
a.set_title(f"{i.name}: order {p.quantity} when {p.reorder} are left", loc="left", fontsize=11)
a.grid(alpha=0.25)

a = ax[1]
m, sd = lead_time_demand(i.demand, i.sd, i.lead, i.lead_sd)
m0, sd0 = lead_time_demand(i.demand, i.sd, i.lead, i.lead_sd, daily_check=False)
points = list(range(12, 37))
a.plot(points, [100 * fill_rate(s, p.quantity, m0, sd0) for s in points], color="#7d828b", ls="--", lw=1.8, label="textbook formula")
a.plot(points, [100 * fill_rate(s, p.quantity, m, sd) for s in points], color="#2f6db5", lw=1.8, label="with the daily check")
a.plot(points, [100 * simulate(s, p.quantity, i.demand, i.sd, i.lead, i.lead_sd).fill_rate for s in points], "o", ms=5, color="#c2410c",
       label="1000 simulated years")
a.axhline(100 * i.fill, color="#888", lw=0.8)
for s, c in ((textbook(i, p.quantity), "#7d828b"), (p.reorder, "#2f6db5")):
    a.axvline(s, color=c, lw=1, ls=":")
a.set_xlabel("reorder point")
a.set_ylabel("served from the shelf [%]")
a.set_title("The textbook formula promises more than it delivers", loc="left", fontsize=11)
a.set_ylim(86, 100.3)
a.legend(frameon=False, loc="lower right")
a.grid(alpha=0.25)
fig.tight_layout()
fig.savefig(ROOT / "docs" / "stock.png", dpi=100, facecolor="white")
