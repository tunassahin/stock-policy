"""Does the textbook reorder point keep its promise? And how good is a rule of thumb?"""

import math
from pathlib import Path

from stockpolicy import DAYS, cycle_cost, eoq, lead_time_demand, plan_shelf, read_csv, reorder_point, simulate

HERE = Path(__file__).resolve().parent


def textbook(item, q):
    """The reorder point without the undershoot, rounded up."""
    m, sd = lead_time_demand(item.demand, item.sd, item.lead, item.lead_sd, daily_check=False)
    return max(0, math.ceil(reorder_point(q, m, sd, fill=item.fill)))


def main():
    plans = plan_shelf(read_csv(str(HERE / "examples" / "shelf.csv")))
    print("Fill rate reached in 1000 simulated years, stock checked once a day\n")
    print(f"{'item':28s}{'target':>8s}{'textbook':>16s}{'with undershoot':>20s}")
    for p in plans:
        i = p.item
        s0 = textbook(i, p.quantity)
        a, b = (simulate(s, p.quantity, i.demand, i.sd, i.lead, i.lead_sd).fill_rate for s in (s0, p.reorder))
        print(f"{i.name:28s}{100 * i.fill:7.0f}%{s0:7d}{100 * a:8.2f}%{p.reorder:11d}{100 * b:8.2f}%")

    i = plans[0].item
    yearly, h = i.demand * DAYS, i.holding_rate * i.price
    q = eoq(yearly, i.order_cost, h)
    print(f"\n{i.name}: EOQ {q:.0f}, ordering and holding {cycle_cost(q, yearly, i.order_cost, h):.0f} a year")
    for f in (0.5, 0.7, 1.5, 2.0):
        print(f"  order {f:3.1f} x EOQ: {100 * (cycle_cost(f * q, yearly, i.order_cost, h) / cycle_cost(q, yearly, i.order_cost, h) - 1):+.0f} %")


if __name__ == "__main__":
    main()
