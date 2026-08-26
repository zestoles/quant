# Is the frozen gate even passable?

**Measured:** 2026-08-26 · **Script:** `scripts/112_gate_fizibilite.py`
· **Raw:** `measurements/gate_fizibilite.json`

---

## The question behind the question

The project's forward-evidence gate required **30 calendar days** of live
observation before it would rule on a strategy. Asked whether that could be
shortened, the honest answer is: shortening a frozen threshold *is* threshold
loosening, and the project's own rule (`K9`) forbids changing thresholds after
results are visible.

But there is a better question:

> Even after waiting 30 days, **can this gate be passed at all?**

If the frozen thresholds are almost never satisfied — even on historical data
the strategy was validated on — then waiting produces nothing, and the problem
is the gate, not the calendar.

## Method

Run the frozen engine and the passive benchmark over the out-of-sample period,
then slide windows of various lengths across it and apply the gate's measurable
thresholds to each window. Report how often each one passes.

No configuration file is modified. This measures; it does not change anything.

## Result

Pass rate across rolling OOS windows:

| window | selection > 0 | drawdown | benchmark floor | model deviation ≤ 5pp | **all together** |
|---|---|---|---|---|---|
| 14 days | 45.6% | 99.4% | — | 2.0% / 43.0% | **1.2% / 17.2%** |
| **30 days** | 45.9% | 97.7% | — | 2.7% / 31.0% | **1.8% / 14.0%** |
| 60 days | 43.4% | 82.8% | — | 3.4% / 16.5% | **2.2% / 8.8%** |
| 90 days | 44.1% | 62.9% | — | 2.5% / 10.8% | **1.4% / 5.7%** |
| 180 days | 50.6% | 27.0% | — | 4.4% / 9.6% | **1.7% / 3.2%** |

*(where two numbers appear, they are the two possible readings of the
model-deviation threshold — see below)*

Two things fall out:

**1. Waiting longer makes it worse, not better.** The all-together pass rate
falls from 17.2% at 14 days to 3.2% at 180 days. The drawdown constraint
tightens as windows lengthen, while selection value does not improve. This is
not a "let it ripen" situation.

**2. The binding constraint is a statistical error in the gate's design.**

## The design error

The threshold `max_model_vs_forward_deviation_pp: 5.0` compares the model's
predicted return against realised forward return, and the sibling carry gate
defines the same threshold on an **annualised** basis.

Annualising a 30-day window multiplies by ~12 — and multiplies the noise by 12
as well. Requiring an annualised 30-day figure to land within ±5 points of a
23.5-point prediction is asking a coin to land on its edge. Historical pass
rate under that reading: **2.7%**.

Under the alternative reading — compare within the window, no annualisation —
the pass rate is **31%**.

The two readings differ by more than 10×. Picking the favourable one after
seeing that the strict one fails would be exactly the threshold-mining the
project exists to prevent, so the gate now **reports both** and leaves the
interpretation flagged as an open human decision.

## What was done about it

The decision taken was to **redesign the gate** rather than reinterpret it —
legitimate here because *no forward results existed yet* (one day of data).
`K9` forbids loosening a threshold after seeing the outcome; it does not
require keeping a threshold that is provably mis-specified before any outcome
exists.

That redesign was overtaken by events: the cost bug (see
[`COST_BUG.md`](COST_BUG.md)) rejected the momentum engine on its own
backtest, before any forward evidence was needed. The gate question became
moot for that engine.

---

## Transferable lesson

A gate is a measuring instrument and deserves the same scepticism as the thing
it measures. Two questions to ask of any acceptance criterion before you rely
on it:

1. **What is its pass rate on data where the answer is already known?** If a
   good strategy fails it 98% of the time, it is not a gate, it is a lottery.
2. **Does it annualise a short window anywhere?** If so, check what that does
   to the noise before trusting the bound.
