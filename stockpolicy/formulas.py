"""The classic formulas: how much to order and when.

Demand is per day, money in any currency. `holding` is the cost of keeping one unit for
a year, usually a percentage of its price (capital, space, scrap).
"""

from __future__ import annotations

import math

DAYS = 250                          # working days in a year


# --- normal distribution ------------------------------------------------------------

def pdf(z: float) -> float:
    return math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)


def cdf(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def ppf(p: float) -> float:
    """Inverse of cdf."""
    if not 0 < p < 1:
        raise ValueError("a probability must be between 0 and 1")
    return _bisect(lambda z: cdf(z) - p, -40.0, 40.0)


def loss(z: float) -> float:
    """E[(Z - z)+]: how far a standard normal variable is above z on average."""
    return pdf(z) - z * cdf(-z)


def _bisect(f, lo: float, hi: float) -> float:
    """Zero of an increasing function."""
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --- how much -----------------------------------------------------------------------

def _positive(**values):
    for k, v in values.items():
        if not v > 0:
            raise ValueError(f"{k.replace('_', ' ')} must be positive")


def eoq(yearly_demand: float, order_cost: float, holding: float) -> float:
    """Economic order quantity (Harris, 1913): the order cost and the holding cost are equal."""
    _positive(yearly_demand=yearly_demand, order_cost=order_cost, holding_cost=holding)
    return math.sqrt(2 * yearly_demand * order_cost / holding)


def cycle_cost(q: float, yearly_demand: float, order_cost: float, holding: float) -> float:
    """Orders plus average cycle stock, per year."""
    return order_cost * yearly_demand / q + holding * q / 2


def epq(yearly_demand: float, yearly_rate: float, setup_cost: float, holding: float) -> float:
    """Batch size when the batch arrives at a finite rate, as from your own machine."""
    if yearly_rate <= yearly_demand:
        raise ValueError("the machine must make more than the demand")
    return eoq(yearly_demand, setup_cost, holding * (1 - yearly_demand / yearly_rate))


def eoq_discounts(yearly_demand: float, order_cost: float, holding_rate: float, prices) -> tuple[float, float]:
    """All-units quantity discounts. prices: [(from quantity, unit price), ...].

    Returns (order quantity, yearly cost including the goods). For each price the best
    quantity is its EOQ, moved up to where that price starts; if the EOQ is already past
    the next price break, the cheaper price beats it and it can be ignored.
    """
    prices = sorted(prices)
    if not prices or prices[0][0] > 1 or any(b[1] >= a[1] for a, b in zip(prices, prices[1:])):
        raise ValueError("start with a price from quantity 1, and lower it at every break")
    best = None
    for i, (start, price) in enumerate(prices):
        q = max(eoq(yearly_demand, order_cost, holding_rate * price), start)
        if i + 1 < len(prices) and q >= prices[i + 1][0]:
            continue
        cost = cycle_cost(q, yearly_demand, order_cost, holding_rate * price) + yearly_demand * price
        if best is None or cost < best[1]:
            best = (q, cost)
    return best


def newsvendor(mean: float, sd: float, price: float, cost: float, salvage: float = 0.0) -> tuple[float, float]:
    """One order, one season, normal demand. Returns (quantity, expected profit).

    Order until the chance of selling the last unit equals (cost - salvage) / (price - salvage).
    """
    if not salvage < cost < price:
        raise ValueError("the price must be above the cost, and the cost above the salvage value")
    _positive(sd=sd)
    z = ppf((price - cost) / (price - salvage))
    q = mean + z * sd
    sold = mean - sd * loss(z)
    return q, price * sold + salvage * (q - sold) - cost * q


# --- when ---------------------------------------------------------------------------

def lead_time_demand(mean: float, sd: float, lead: float, lead_sd: float = 0.0, daily_check: bool = True) -> tuple[float, float]:
    """Mean and standard deviation of the demand that the reorder point has to cover.

    The textbook value is the demand during the lead time. It assumes that the order goes
    out at the very moment the stock hits the reorder point. If the stock is looked at
    once a day, it has already dropped below that by the undershoot U, and so U has to be
    covered as well: E[U] = E[D^2] / 2E[D] and E[U^2] = E[D^3] / 3E[D], with the third
    moment of a gamma-distributed daily demand.
    """
    if mean <= 0 or sd < 0 or lead < 0 or lead_sd < 0:
        raise ValueError("the demand must be positive, and the lead time and the deviations not negative")
    m, v = mean * lead, lead * sd ** 2 + (mean * lead_sd) ** 2
    if daily_check:
        u = (mean ** 2 + sd ** 2) / (2 * mean)
        third = mean ** 3 + 3 * mean * sd ** 2 + 2 * sd ** 4 / mean
        m, v = m + u, v + third / (3 * mean) - u ** 2
    return m, math.sqrt(v)


def expected_short(s: float, q: float, m: float, sd: float) -> float:
    """Units per order cycle that are not on the shelf when asked for."""
    if sd == 0:
        return max(m - s, 0.0) - max(m - s - q, 0.0)
    return sd * (loss((s - m) / sd) - loss((s + q - m) / sd))


def fill_rate(s: float, q: float, m: float, sd: float) -> float:
    """Share of the demand served straight from the shelf, for lead-time demand (m, sd)."""
    return 1 - expected_short(s, q, m, sd) / q


def reorder_point(q: float, m: float, sd: float, fill: float | None = None, cycle: float | None = None) -> float:
    """Reorder point for a target fill rate, or for a target chance of no shortage per order cycle."""
    if (fill is None) == (cycle is None):
        raise ValueError("give either a fill rate or a cycle service level")
    if cycle is not None:
        return m + ppf(cycle) * sd
    if not 0 < fill < 1:
        raise ValueError("the fill rate must be between 0 and 1")
    return _bisect(lambda s: fill_rate(s, q, m, sd) - fill, m - q - 10 * sd, m + 10 * sd)
