"""A whole shelf: order quantity, reorder point and ABC class for a list of items."""

from __future__ import annotations

import csv
from dataclasses import dataclass

from .formulas import DAYS, cycle_cost, eoq, fill_rate, lead_time_demand, reorder_point


MAX_VALUE = 1e9                      # units, days or money; a larger number in the file is a slip


@dataclass(frozen=True)
class Item:
    name: str
    demand: float                    # units per day
    sd: float                        # its standard deviation
    price: float                     # per unit
    order_cost: float                # per order, whatever its size
    lead: int                        # days
    lead_sd: float = 0.0
    fill: float = 0.98               # target share served from the shelf
    holding_rate: float = 0.20       # cost of holding stock for a year, as a share of its price

    @property
    def yearly_value(self) -> float:
        return self.demand * DAYS * self.price


@dataclass(frozen=True)
class Plan:
    item: Item
    quantity: int
    reorder: int
    safety: float                    # stock left on average when a delivery comes
    fill: float                      # expected fill rate after rounding
    orders: float                    # per year
    stock_value: float               # average money on the shelf
    cost: float                      # orders + holding, per year
    group: str = ""                  # A, B or C


def plan(item: Item, daily_check: bool = True) -> Plan:
    h = item.holding_rate * item.price
    yearly = item.demand * DAYS
    best = eoq(yearly, item.order_cost, h)
    if not best <= MAX_VALUE:
        raise ValueError(f"{item.name}: the price or the holding cost is too small to work out an order quantity")
    q = max(1, round(best))
    m, sd = lead_time_demand(item.demand, item.sd, item.lead, item.lead_sd, daily_check)
    s = max(0, -int(-reorder_point(q, m, sd, fill=item.fill) // 1))                  # rounded up
    safety = s - m
    return Plan(item, q, s, safety, fill_rate(s, q, m, sd), yearly / q, (safety + q / 2) * item.price,
                cycle_cost(q, yearly, item.order_cost, h) + h * safety)


def plan_shelf(items) -> list[Plan]:
    """Plans for all items, most valuable first. A: the items that make up the first 80 % of
    the yearly value, B: up to 95 %, C: the rest."""
    plans = sorted((plan(i) for i in items), key=lambda p: -p.item.yearly_value)
    total, done, out = sum(p.item.yearly_value for p in plans), 0.0, []
    for p in plans:
        group = "A" if done < 0.8 * total else "B" if done < 0.95 * total else "C"
        done += p.item.yearly_value
        out.append(Plan(*(getattr(p, f) for f in list(Plan.__dataclass_fields__)[:-1]), group))
    return out


def read_csv(path: str) -> list[Item]:
    """Columns: name, demand, sd, price, order_cost, lead and optionally lead_sd, fill, holding_rate.
    Semicolons and decimal commas also work."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    semicolon = bool(lines) and ";" in lines[0]
    reader = csv.DictReader(lines, delimiter=";" if semicolon else ",", skipinitialspace=True)
    fields = [(n or "").strip().lower() for n in reader.fieldnames or []]
    reader.fieldnames = fields
    missing = [c for c in ("name", "demand", "sd", "price", "order_cost", "lead") if c not in fields]
    if missing:
        raise ValueError(f"{path}: the header row has no column {', '.join(missing)}")
    items = []
    for row in reader:
        if not (row["name"] or "").strip():
            continue
        values = {}
        for k in ("demand", "sd", "price", "order_cost", "lead", "lead_sd", "fill", "holding_rate"):
            text = (row.get(k) or "").strip()
            if text:
                try:
                    values[k] = float(text.replace(",", ".") if semicolon else text)
                except ValueError:
                    raise ValueError(f"{path}, line {reader.line_num}: {k} is {text!r}, not a number") from None
                if not abs(values[k]) <= MAX_VALUE:                # also true for nan
                    raise ValueError(f"{path}, line {reader.line_num}: {k} is {text!r}, not a usable number")
        try:
            values["lead"] = round(values["lead"])
            items.append(Item(row["name"].strip(), **values))
        except (KeyError, TypeError):
            raise ValueError(f"{path}, line {reader.line_num}: a value is missing") from None
    return items
