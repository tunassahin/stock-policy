# stock-policy — when to reorder, and how much?

![tests](https://github.com/tunassahin/stock-policy/actions/workflows/tests.yml/badge.svg)

A small, tested Python library for the two questions behind every shelf: **how much to order** (EOQ, quantity discounts, production batches, one-off orders) and **when to order** (reorder points for a target service level). Every policy can be run through a day-by-day simulation, which is where it gets interesting: the textbook reorder point misses its own target, and the library shows why and corrects it.

No dependencies. Try it in the browser at [tunasahin.com/projects/stock-policy](https://tunasahin.com/projects/stock-policy/): enter one item, or paste its past daily demand, and see a simulated year. The page runs a JavaScript port that sees the same random demand for the same seed.

![half a year of stock, and the fill rate promised and reached for each reorder point](docs/stock.png)

*Left: 3 mm steel sheet, ordered 85 at a time when 26 are left. Right: what the formulas promise for each reorder point, and what 1000 simulated years deliver.*

## The worked example

Ten items of a metal workshop ([`examples/shelf.csv`](examples/shelf.csv)), stock checked once a day, a target share of the demand to be served straight from the shelf. `python example.py`:

| Item | Target | Textbook reorder point | Reached | With the daily check | Reached |
|---|---|---|---|---|---|
| steel sheet 3 mm | 98 % | 23 | 96.5 % | **26** | **97.9 %** |
| aluminium bar 40 mm | 98 % | 38 | 96.7 % | **43** | **98.1 %** |
| cutting disc 125 mm | 98 % | 22 | 96.8 % | **29** | **98.2 %** |
| bearing 6204 | 99 % | 23 | 98.2 % | **27** | **98.9 %** |
| screw M8×30 | 99 % | 598 | 98.3 % | **716** | **99.0 %** |

**The textbook formula misses its target on all ten items, with 17 to 85 % more shortages than the target allows.** It assumes the order goes out at the very moment the stock hits the reorder point. A shelf that is checked in the evening has already dropped below it, on average by E[D²] / 2E[D], more than half a day's demand. Adding that undershoot to the demand the reorder point has to cover brings the simulation to within 0.3 points of the formula for every item.

The order quantity is far less sensitive: ordering 1.5 times the EOQ costs only 8 % more, twice the EOQ 25 %.

## What's inside

| Module | Contents |
|---|---|
| [`stockpolicy/formulas.py`](stockpolicy/formulas.py) | EOQ, production batches, all-units quantity discounts, the newsvendor, demand during a random lead time with the undershoot, fill rate, reorder point for a fill rate or a cycle service level |
| [`stockpolicy/simulate.py`](stockpolicy/simulate.py) | Day-by-day simulation with gamma-distributed or past demand, random lead times and backorders |
| [`stockpolicy/exact.py`](stockpolicy/exact.py) | The cheapest (s, S) policy for Poisson demand, exactly (Zheng and Federgruen, 1991) |
| [`stockpolicy/shelf.py`](stockpolicy/shelf.py) | A plan for a whole CSV of items, with ABC classes |

## Verification (tests)

- The exact algorithm reproduces nine rows of **Zheng and Federgruen's published table** (s, S and the cost to three decimals), agrees with [stockpyl](https://github.com/LarrySnyder/stockpyl) on 30 random cases and with a brute-force search over all nearby policies, and its cost matches a 300 000-day simulation within 1 %.
- Quantity discounts, production batches, the newsvendor and the normal loss function match stockpyl on 113 cases; the discounts also match a search over every order quantity.
- The mean and the deviation of the undershoot and of the lead-time demand match random sampling.
- For all ten items the simulated fill rate is within 0.4 points of the corrected formula and the average stock within 4 %; the textbook reorder point falls short every time.
- A case without randomness is checked by hand, day by day.
- With S − s set to the EOQ, the cost stays within 3.5 % of the exact optimum when an order covers at least four days.

## Usage

```bash
pip install -r requirements.txt
python example.py
python -m stockpolicy examples/shelf.csv --check      # the whole shelf, with 1000 simulated years per item
pytest                                                # 134 tests, ~15 s
python docs/make_figures.py                           # regenerate the figure
```

```python
from stockpolicy import DAYS, eoq, lead_time_demand, reorder_point, simulate

q = round(eoq(4 * DAYS, order_cost=45, holding=0.20 * 62))       # 85
m, sd = lead_time_demand(mean=4, sd=2.6, lead=5, lead_sd=1)
s = reorder_point(q, m, sd, fill=0.98)                           # 25.9
print(simulate(26, q, 4, 2.6, lead=5, lead_sd=1).fill_rate)      # 0.979
```

The CSV needs the columns name, demand and sd (per working day), price, order_cost and lead (days); lead_sd, fill and holding_rate are optional.

## Limits

- Each item is planned alone: no shared orders, minimum order values, budget or shelf space.
- Demand is steady apart from its randomness: no trend, no seasons. Shortages are delivered later, not lost.
- The reorder point treats the demand to be covered as normal. That tail is too thin when the standard deviation is well above the mean (at twice the mean, a 98 % target gives 97 %) or the target is above 99 %; trust the simulation there.
- The numbers in the example are invented; order and holding costs of a real shelf have to be estimated, and the EOQ is only as good as they are. Its flat cost curve helps.

MIT licence.
