"""Day-by-day simulation, to see whether a policy does what its formula promised."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


class Rng:
    """mulberry32, as in the browser version."""

    def __init__(self, seed: int):
        self.a = seed & 0xFFFFFFFF
        self.spare = None

    def uniform(self) -> float:
        self.a = (self.a + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.a
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296

    def normal(self) -> float:
        """Box-Muller, two at a time."""
        if self.spare is not None:
            z, self.spare = self.spare, None
            return z
        r = math.sqrt(-2 * math.log(1 - self.uniform()))
        a = 2 * math.pi * self.uniform()
        self.spare = r * math.sin(a)
        return r * math.cos(a)

    def gamma(self, shape: float) -> float:
        """Marsaglia and Tsang (2000), scale 1."""
        if shape < 1:
            u = 1 - self.uniform()
            return self.gamma(shape + 1) * u ** (1 / shape)
        d = shape - 1 / 3
        c = 1 / math.sqrt(9 * d)
        while True:
            x = self.normal()
            v = (1 + c * x) ** 3
            if v > 0 and math.log(1 - self.uniform()) < 0.5 * x * x + d - d * v + d * math.log(v):
                return d * v


def demand_source(rng: Rng, mean: float, sd: float, history=None):
    """Daily demand: gamma distributed (never negative, a tail to the right), or drawn from past days."""
    if history:
        return lambda: history[math.floor(rng.uniform() * len(history))]
    if sd == 0:
        return lambda: mean
    shape, scale = (mean / sd) ** 2, sd * sd / mean
    return lambda: scale * rng.gamma(shape)


@dataclass
class Run:
    days: int
    fill_rate: float                 # share of the demand served from the shelf on the day
    cycle_service: float             # share of the deliveries that came before anything was missing
    stock: float                     # average stock at the end of the day
    orders: int
    out_days: int                    # days that ended with an empty shelf and customers waiting
    trace: list[float] = field(default_factory=list)     # stock (negative: owed) at the end of each day


def simulate(s: float, q: float, mean: float, sd: float, lead: int, lead_sd: float = 0.0, days: int = 250_000, seed: int = 1,
             history=None, keep: int = 0) -> Run:
    """Order q (or a multiple) at the end of a day on which stock + on order is at or below s.

    An order placed today arrives in the morning, `lead` full days later. What is missing
    is delivered later (backordered), not lost.
    """
    if q <= 0 or lead < 0 or lead != int(lead) or days < 1:
        raise ValueError("the order quantity must be positive and the lead time a whole number of days")
    rng = Rng(seed)
    demand = demand_source(rng, mean, sd, history)
    net, position = s + q, s + q                    # stock minus what is owed; the same plus what is on order
    due: dict[int, float] = {}
    asked = late = stock = 0.0
    orders = arrivals = clean = out = 0
    trace = []
    for day in range(days):
        if day in due:
            arrivals += 1
            clean += net >= 0
            net += due.pop(day)
        d = demand()
        asked += d
        late += min(d, max(d - max(net, 0.0), 0.0))
        net -= d
        position -= d
        stock += max(net, 0.0)
        out += net < 0
        if position <= s:
            n = math.floor((s - position) / q) + 1
            wait = lead if lead_sd == 0 else max(0, math.floor(lead + lead_sd * rng.normal() + 0.5))
            due[day + 1 + wait] = due.get(day + 1 + wait, 0.0) + n * q
            position += n * q
            orders += 1
        if day < keep:
            trace.append(net)
    return Run(days, 1 - late / asked if asked else 1.0, clean / arrivals if arrivals else 1.0, stock / days, orders, out, trace)
