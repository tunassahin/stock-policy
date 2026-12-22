"""Command line:  python -m stockpolicy examples/shelf.csv [--check]"""

from __future__ import annotations

import argparse
import sys

from . import plan_shelf, read_csv, simulate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m stockpolicy", description="Order quantities and reorder points for a list of items.")
    p.add_argument("csv")
    p.add_argument("--check", action="store_true", help="simulate 1000 years of every item and show the fill rate it reaches")
    a = p.parse_args(argv)
    try:
        plans = plan_shelf(read_csv(a.csv))
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    print(f"{'':3s}{'item':28s}{'order':>8s}{'when at':>9s}{'orders/yr':>11s}{'on the shelf':>14s}{'cost/yr':>9s}{'target':>9s}"
          + (f"{'simulated':>11s}" if a.check else ""))
    for q in plans:
        i = q.item
        line = f"{q.group:3s}{i.name:28s}{q.quantity:8d}{q.reorder:9d}{q.orders:11.1f}{q.stock_value:14.0f}{q.cost:9.0f}{100 * i.fill:8.1f}%"
        if a.check:
            line += f"{100 * simulate(q.reorder, q.quantity, i.demand, i.sd, i.lead, i.lead_sd).fill_rate:10.2f}%"
        print(line)
    print(f"\naverage money on the shelf {sum(q.stock_value for q in plans):.0f}, ordering and holding {sum(q.cost for q in plans):.0f} a year")
    return 0


if __name__ == "__main__":
    sys.exit(main())
