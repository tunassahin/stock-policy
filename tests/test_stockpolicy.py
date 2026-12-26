import json
import math
import random
import statistics
from pathlib import Path

import pytest

from stockpolicy import (DAYS, Costs, Item, Rng, best_policy, cdf, cycle_cost, eoq, eoq_discounts, epq, expected_short,
                         fill_rate, lead_time_demand, loss, newsvendor, plan, plan_shelf, ppf, read_csv, reorder_point, simulate)

ROOT = Path(__file__).resolve().parent.parent
FIX = json.loads((ROOT / "tests" / "fixtures.json").read_text())           # from stockpyl, see tools/make_fixtures.py


# --- formulas -----------------------------------------------------------------------

def test_normal_functions():
    for p in (1e-9, 0.02, 0.5, 0.9, 0.999999):
        assert cdf(ppf(p)) == pytest.approx(p, rel=1e-9)
        assert ppf(p) == pytest.approx(statistics.NormalDist().inv_cdf(p), abs=1e-8)
    for z, g in FIX["loss"]:
        assert loss(z) == pytest.approx(g, abs=1e-12)
    h = 1e-3                                                               # and by its definition
    assert loss(0.7) == pytest.approx(sum((k * h) * math.exp(-0.5 * (0.7 + k * h) ** 2) for k in range(12000)) * h / math.sqrt(2 * math.pi), rel=1e-5)


def test_eoq_is_the_minimum_of_the_cost_curve():
    q = eoq(1200, 45, 12)
    assert q == pytest.approx(math.sqrt(2 * 1200 * 45 / 12))
    assert 45 * 1200 / q == pytest.approx(12 * q / 2)                      # both halves of the cost are equal
    assert all(cycle_cost(q, 1200, 45, 12) <= cycle_cost(q * f, 1200, 45, 12) for f in (0.5, 0.9, 1.1, 2))
    assert cycle_cost(2 * q, 1200, 45, 12) == pytest.approx(1.25 * cycle_cost(q, 1200, 45, 12))


@pytest.mark.parametrize("f", FIX["epq"])
def test_production_batches_match_stockpyl(f):
    assert epq(*f["case"]) == pytest.approx(f["q"], rel=1e-9)


@pytest.mark.parametrize("f", FIX["discounts"])
def test_quantity_discounts_match_stockpyl_and_a_brute_force_search(f):
    demand, fixed, rate, prices = f["case"]
    q, cost = eoq_discounts(demand, fixed, rate, prices)
    assert (q, cost) == pytest.approx((f["q"], f["cost"]), rel=1e-9)
    price = lambda x: [p for b, p in prices if b <= x][-1]
    assert cost <= min(cycle_cost(x, demand, fixed, rate * price(x)) + demand * price(x) for x in range(1, 6000)) + 1e-9


@pytest.mark.parametrize("f", FIX["newsvendor"])
def test_newsvendor_matches_stockpyl(f):
    q, profit = newsvendor(*f["case"])
    assert q == pytest.approx(f["q"], rel=1e-7) and profit == pytest.approx(f["profit"], rel=1e-7)


def test_reorder_point_reaches_its_target():
    for q, m, sd in ((50, 20, 6), (5, 20, 6), (400, 3, 4)):
        for fill in (0.8, 0.95, 0.999):
            s = reorder_point(q, m, sd, fill=fill)
            assert fill_rate(s, q, m, sd) == pytest.approx(fill, abs=1e-9)
        assert cdf((reorder_point(q, m, sd, cycle=0.9) - m) / sd) == pytest.approx(0.9)
    assert reorder_point(100, 20, 6, fill=0.98) < reorder_point(10, 20, 6, fill=0.98)     # big orders need less safety
    assert expected_short(5, 10, 8, 0) == 3


def test_lead_time_demand_by_sampling():
    """Mean and deviation of demand over a random lead time, plus the undershoot, against random draws."""
    rng, mean, sd, lead, lead_sd = Rng(5), 4.0, 5.0, 6, 1.5
    draw = lambda: sd * sd / mean * rng.gamma((mean / sd) ** 2)
    totals = [sum(draw() for _ in range(max(0, round(lead + lead_sd * rng.normal())))) for _ in range(60000)]
    m, s = lead_time_demand(mean, sd, lead, lead_sd, daily_check=False)
    assert statistics.fmean(totals) == pytest.approx(m, rel=0.01) and statistics.stdev(totals) == pytest.approx(s, rel=0.015)
    unders = []                                                            # how far below a level the stock lands
    for _ in range(40000):
        level = 60 + 40 * rng.uniform()
        while level > 0:
            level -= draw()
        unders.append(-level)
    m1, s1 = lead_time_demand(mean, sd, lead, lead_sd)
    assert statistics.fmean(unders) == pytest.approx(m1 - m, rel=0.02)
    assert statistics.stdev(unders) ** 2 == pytest.approx(s1 ** 2 - s ** 2, rel=0.05)


# --- the exact optimum --------------------------------------------------------------

@pytest.mark.parametrize("mean, s, S, cost", [
    (10, 6, 40, 35.022), (15, 10, 49, 42.698), (20, 14, 62, 49.173), (25, 19, 56, 54.262), (30, 23, 66, 57.819),
    (35, 28, 77, 61.215), (40, 33, 87, 64.512), (45, 37, 97, 67.776), (50, 42, 108, 70.975)])
def test_published_table(mean, s, S, cost):
    """Zheng and Federgruen (1991), Table I: K = 64, h = 1, p = 9."""
    a, b, c = best_policy(Costs(mean, 64, 1, 9))
    assert (a, b) == (s, S) and c == pytest.approx(cost, abs=6e-4)


@pytest.mark.parametrize("f", FIX["ss"])
def test_optimal_policy_matches_stockpyl(f):
    s, S, cost = best_policy(Costs(*f["case"]))
    assert (s, S) == (f["s"], f["S"]) and cost == pytest.approx(f["cost"], rel=1e-6)


def test_no_other_policy_is_cheaper():
    for case in ((3, 20, 1, 9, 2), (7, 5, 1, 4, 0), (1, 50, 0.5, 20, 5)):
        c = Costs(*case)
        s, S, cost = best_policy(c)
        assert cost == pytest.approx(min(c.policy(a, b) for a in range(s - 8, s + 9) for b in range(max(a + 1, S - 25), S + 26)))


def test_exact_cost_matches_a_simulation():
    rng, mean, K, h, p, lead = random.Random(3), 3.0, 20.0, 1.0, 9.0, 2
    s, S, cost = best_policy(Costs(mean, K, h, p, lead))
    net, pipe, total, n = S, [0] * lead, 0.0, 300_000
    for _ in range(n):
        if net + sum(pipe) <= s:
            pipe.append(S - net - sum(pipe))
            total += K
        else:
            pipe.append(0)
        net += pipe.pop(0)
        k, limit, u = 0, math.exp(-mean), rng.random()                     # Poisson, Knuth's method
        while u > limit:
            k, u = k + 1, u * rng.random()
        net -= k
        total += h * net if net > 0 else -p * net
    assert total / n == pytest.approx(cost, rel=0.01)


def test_eoq_is_a_good_order_size_even_when_demand_is_random():
    """With S - s = EOQ and the best s for it, the cost is close to the optimum, once an order
    covers several days."""
    gaps = []
    for mean, K, p, lead in ((1, 20, 9, 2), (2, 64, 9, 5), (5, 200, 25, 2), (10, 200, 9, 0), (0.5, 20, 25, 1)):
        c = Costs(mean, K, 1, p, lead)
        s, S, cost = best_policy(c)
        q = round(eoq(mean, K, 1))
        assert q >= 4 * mean
        gaps.append(min(c.policy(a, a + q) for a in range(s - 12, s + 13)) / cost - 1)
    assert 0 <= min(gaps) and max(gaps) < 0.035


# --- simulation ---------------------------------------------------------------------

def test_random_number_generators():
    r = Rng(12345)
    assert [r.uniform() for _ in range(3)] == pytest.approx([0.9797282677609473, 0.3067522644996643, 0.484205421525985], abs=1e-15)
    for shape in (0.3, 1.0, 7.5):
        x = [r.gamma(shape) for _ in range(60000)]
        assert statistics.fmean(x) == pytest.approx(shape, rel=0.03) and statistics.variance(x) == pytest.approx(shape, rel=0.06)


def test_steady_demand_by_hand():
    """10 a day, order 50 at 30, two days: the stock runs 80 .. 10 and back, nothing is ever short."""
    run = simulate(30, 50, 10, 0, 2, days=1000, keep=12)
    assert run.trace == [70, 60, 50, 40, 30, 20, 10, 50, 40, 30, 20, 10]
    assert run.fill_rate == 1 and run.cycle_service == 1 and run.orders == 200 and run.out_days == 0
    short = simulate(10, 50, 10, 0, 2, days=1000)                          # ten units short on one day of every five
    assert short.fill_rate == pytest.approx(0.8, abs=0.002) and short.out_days == pytest.approx(200, abs=2) and short.cycle_service == pytest.approx(0, abs=0.01)


def test_reaching_the_target_needs_the_undershoot():
    """The point of the library: the textbook reorder point misses, the corrected one doesn't."""
    for item in read_csv(str(ROOT / "examples" / "shelf.csv")):
        p = plan(item)
        run = simulate(p.reorder, p.quantity, item.demand, item.sd, item.lead, item.lead_sd)
        assert run.fill_rate == pytest.approx(p.fill, abs=0.004)
        assert run.stock == pytest.approx(p.safety + p.quantity / 2, rel=0.04)
        m, sd = lead_time_demand(item.demand, item.sd, item.lead, item.lead_sd, daily_check=False)
        s = max(0, math.ceil(reorder_point(p.quantity, m, sd, fill=item.fill)))
        assert simulate(s, p.quantity, item.demand, item.sd, item.lead, item.lead_sd).fill_rate < item.fill - 0.005


def test_past_days_can_be_replayed():
    run = simulate(12, 40, 0, 0, 3, days=60_000, history=[0, 0, 2, 5, 1, 9])
    assert 0.9 < run.fill_rate < 1 and run.orders == pytest.approx(60_000 * (17 / 6) / 40, rel=0.02)


# --- the shelf ----------------------------------------------------------------------

def test_plan_and_abc_groups():
    plans = plan_shelf(read_csv(str(ROOT / "examples" / "shelf.csv")))
    values = [p.item.yearly_value for p in plans]
    assert values == sorted(values, reverse=True) and [p.group for p in plans] == sorted(p.group for p in plans)
    assert {p.group for p in plans} == {"A", "B", "C"}
    for p in plans:
        assert p.fill >= p.item.fill - 1e-9 and p.orders == pytest.approx(p.item.demand * DAYS / p.quantity)
        m, sd = lead_time_demand(p.item.demand, p.item.sd, p.item.lead, p.item.lead_sd)
        assert p.reorder == 0 or fill_rate(p.reorder - 1, p.quantity, m, sd) < p.item.fill     # one less is not enough


def test_csv_errors_and_european_files(tmp_path):
    f = tmp_path / "a.csv"
    f.write_bytes("\ufeffName;Demand;Sd;Price;Order_cost;Lead\r\nbolt;1,5;1,2;0,40;12;3\r\n;;;;;\r\n".encode())
    assert read_csv(str(f)) == [Item("bolt", 1.5, 1.2, 0.4, 12, 3)]
    f.write_text("name,demand,sd,price,order_cost,lead\nbolt,1.5,x,0.4,12,3\n")
    with pytest.raises(ValueError, match="line 2: sd"):
        read_csv(str(f))
    f.write_text("name,demand\nbolt,1\n")
    with pytest.raises(ValueError, match="no column sd"):
        read_csv(str(f))
    f.write_text("name,demand,sd,price,order_cost,lead\nbolt,1.5,,0.4,12,3\n")
    with pytest.raises(ValueError, match="missing"):
        read_csv(str(f))


def test_bad_input_is_refused():
    for call in (lambda: eoq(0, 1, 1), lambda: epq(10, 5, 1, 1), lambda: newsvendor(10, 2, 5, 6), lambda: ppf(1),
                 lambda: eoq_discounts(100, 10, 0.2, [(1, 5), (50, 6)]), lambda: reorder_point(10, 5, 1),
                 lambda: reorder_point(10, 5, 1, fill=1), lambda: simulate(5, 0, 1, 1, 2), lambda: simulate(5, 5, 1, 1, 2.5),
                 lambda: Costs(1, 0, 1, 1), lambda: Costs(1, 1, 1, 1).policy(3, 3), lambda: lead_time_demand(0, 1, 1)):
        with pytest.raises(ValueError):
            call()


def test_command_line(capsys):
    from stockpolicy.__main__ import main
    assert main([str(ROOT / "examples" / "shelf.csv")]) == 0
    assert "steel sheet 3 mm" in capsys.readouterr().out
    assert main(["nothing.csv"]) == 2


@pytest.mark.parametrize("bad", ["nan", "inf", "-inf", "1e308", "9" * 30])
def test_a_number_that_cannot_be_real_is_refused(tmp_path, bad):
    good = ["bolt", "1.5", "1", "0.4", "12", "3"]
    for i in range(1, 6):
        row = [*good[:i], bad, *good[i + 1:]]
        (tmp_path / "x.csv").write_text("name,demand,sd,price,order_cost,lead\n" + ",".join(row) + "\n")
        with pytest.raises(ValueError, match="usable number"):
            read_csv(str(tmp_path / "x.csv"))


def test_a_price_of_almost_nothing_is_refused():
    with pytest.raises(ValueError, match="too small"):
        plan(Item("bolt", 1.5, 1, 1e-320, 12, 3))
