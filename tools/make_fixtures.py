"""Reference values from stockpyl (Snyder and Shen), an independent inventory library.

    pip install stockpyl && python tools/make_fixtures.py
"""

import json
import random
from pathlib import Path

from stockpyl.eoq import economic_order_quantity_with_all_units_discounts, economic_production_quantity
from stockpyl.loss_functions import standard_normal_loss
from stockpyl.newsvendor import newsvendor_normal_explicit
from stockpyl.ss import s_s_discrete_exact

rng = random.Random(2)
out = {"ss": [], "discounts": [], "epq": [], "newsvendor": [], "loss": []}
for _ in range(30):                     # no lead time: stockpyl's function has none
    c = [rng.choice([0.5, 1, 2, 4, 7, 12, 20, 33]), rng.choice([2, 8, 20, 64, 150]), rng.choice([0.2, 1, 3]), rng.choice([2, 5, 9, 30])]
    s, S, g = s_s_discrete_exact(c[2], c[3], c[1], True, c[0])
    out["ss"].append({"case": c, "s": int(s), "S": int(S), "cost": float(g)})
for _ in range(40):
    demand, fixed, rate = rng.uniform(200, 5000), rng.uniform(5, 200), rng.uniform(0.05, 0.4)
    breaks = [0] + sorted(rng.sample(range(50, 3000), rng.randint(1, 3)))
    prices = [rng.uniform(5, 50)]
    for _ in breaks[1:]:
        prices.append(prices[-1] * rng.uniform(0.85, 0.99))
    q, _, g = economic_order_quantity_with_all_units_discounts(fixed, rate, demand, breaks, prices)
    out["discounts"].append({"case": [demand, fixed, rate, [[max(b, 1), p] for b, p in zip(breaks, prices)]], "q": q, "cost": g})
for _ in range(20):
    demand = rng.uniform(100, 5000)
    c = [demand, demand * rng.uniform(1.1, 6), rng.uniform(5, 200), rng.uniform(0.1, 10)]
    out["epq"].append({"case": c, "q": economic_production_quantity(c[2], c[3], c[0], c[1])[0]})
for _ in range(20):
    mean, cost = rng.uniform(50, 500), rng.uniform(2, 20)
    c = [mean, mean * rng.uniform(0.05, 0.3), cost * rng.uniform(1.1, 4), cost, cost * rng.uniform(0, 0.9)]
    q, profit = newsvendor_normal_explicit(c[2], c[3], c[4], c[0], c[1])
    out["newsvendor"].append({"case": c, "q": q, "profit": profit})
out["loss"] = [[z / 4, standard_normal_loss(z / 4)[0]] for z in range(-16, 17)]
path = Path(__file__).resolve().parent.parent / "tests" / "fixtures.json"
path.write_text(json.dumps(out, separators=(",", ":")) + "\n")
print({k: len(v) for k, v in out.items()}, path)
