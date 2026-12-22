"""The cheapest (s, S) policy, exactly: the algorithm of Zheng and Federgruen (1991).

Demand per period is Poisson. Every period costs h per unit in stock and p per unit
owed, every order costs K. When the stock position is at or below s, order up to S.
"""

from __future__ import annotations

import math


def poisson(mean: float, tail: float = 1e-15) -> list[float]:
    """Probabilities 0, 1, 2 ... until the rest is below `tail`."""
    out, k = [], 0
    while True:
        out.append(math.exp(k * math.log(mean) - mean - math.lgamma(k + 1)))
        if k > mean and out[-1] < tail * 1e-2:
            return out
        k += 1


class Costs:
    def __init__(self, mean: float, order_cost: float, holding: float, penalty: float, lead: int = 0):
        if min(mean, order_cost, holding, penalty) <= 0 or lead < 0:
            raise ValueError("demand and costs must be positive")
        self.K, self.h, self.p = order_cost, holding, penalty
        self.one = poisson(mean)
        self.mean_total = mean * (lead + 1)                     # demand until the next order can arrive
        self.total = poisson(self.mean_total)
        self.m, self.M = [1 / (1 - self.one[0])], [0.0, 1 / (1 - self.one[0])]

    def period(self, y: int) -> float:
        """Expected holding and shortage cost of a period that starts from stock position y."""
        left = sum((y - d) * f for d, f in enumerate(self.total[:max(y, 0)]))      # E[(y - D)+]
        return self.h * left + self.p * (self.mean_total - y + left)

    def _renewals(self, n: int):
        """m[j]: expected number of periods spent j below S before the next order; M: their running sum."""
        while len(self.m) < n:
            j = len(self.m)
            self.m.append(self.m[0] * sum(self.one[i] * self.m[j - i] for i in range(1, min(j, len(self.one) - 1) + 1)))
            self.M.append(self.M[-1] + self.m[-1])

    def policy(self, s: int, S: int) -> float:
        """Average cost per period of the policy (s, S)."""
        if S <= s:
            raise ValueError("S must be above s")
        n = S - s
        self._renewals(n)
        return (self.K + sum(self.m[j] * self.period(S - j) for j in range(n))) / self.M[n]


def best_policy(costs: Costs) -> tuple[int, int, float]:
    """The optimal s and S and their cost per period."""
    G, c = costs.period, costs.policy
    y = 0
    while G(y + 1) < G(y):
        y += 1
    S = y
    s = y - 1
    while c(s, S) > G(s):
        s -= 1
    best = c(s, S)
    candidate = S + 1
    while G(candidate) <= best:
        if c(s, candidate) < best:
            S = candidate
            while c(s, S) <= G(s + 1):
                s += 1
            best = c(s, S)
        candidate += 1
    return s, S, best
