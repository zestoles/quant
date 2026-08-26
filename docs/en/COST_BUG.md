# The cost bug: how a losing strategy looked profitable for months

**Found:** 2026-08-26 · **Reproducible audit:** `scripts/114_maliyet_hatasi_denetimi.py`

This is the second bug of its kind in this project. Both manufactured fake
profit. Neither was caught by code review — both were caught by *measuring
whether the measurement worked*.

---

## The bug

`79_c6_adjudicate.ha_kosu` is the engine behind **both** momentum adjudications
(C6 residual and C7 plain). It computed portfolio turnover like this:

```python
turnover = abs(sum(w_new.get(s, 0) - w_old.get(s, 0) for s in ...))
#              ^^^ absolute value of the SUM
```

Portfolio weights always sum to 1. So for any full rebalance, the differences
cancel:

```
{A: .35, B: .35, C: .30}  ->  {D: .35, E: .35, F: .30}

abs(sum(Δw)) = |1 - 1| = 0.0     ->  cost charged: 0.00%
sum(abs(Δw)) = 2.0               ->  correct cost: 0.30%
```

The correct form is `sum(abs(...))`. Over a ~9-year, weekly-rebalanced
backtest, total fees charged were **0.15%** — the initial entry from cash, and
nothing after.

## Why nobody noticed

The bug lived in the **formula**, not the **rate**. That made the entire
cost-sensitivity analysis vacuous. Measured:

| cost rate | OOS CAGR | total fees |
|---|---|---|
| 0.15% | 13.66% | 0.15% |
| 0.30% | 13.66% | 0.30% |
| 0.45% | 13.66% | 0.45% |
| 1.50% | 13.66% | 1.50% |

Multiplying the cost rate by **ten** changed the result by **zero**. The
campaign's headline robustness claim — *"breakeven ≥ 3× base cost"* — was
produced by an analysis that was structurally incapable of showing degradation.

This is the part worth internalising. A sensitivity analysis that cannot fail
is not evidence; it is decoration.

## Establishing fidelity before claiming anything

Before reporting corrected numbers, the audit re-implements the engine and
proves it reproduces the original **bit-exactly**, so that the turnover formula
is the *only* variable:

```
79.ha_kosu (original)          OOS CAGR 13.6582%
audit re-implementation        OOS CAGR 13.6582%
difference                     0.000000 points
```

A first attempt differed by 0.90 points — the re-implementation had omitted a
candidate filter (the engine requires ≥30 days inside the 90-day beta window
even in the control arm). Numbers were not reported until that difference
reached zero.

## Corrected results

| cost multiple | rate | OOS CAGR | total fees |
|---|---|---|---|
| 0.5× | 0.075% | 9.43% | 29.2% |
| **1.0×** | **0.150%** | **5.36%** | **58.5%** |
| 1.5× | 0.225% | 1.43% | 87.7% |
| 2.0× | 0.300% | −2.35% | 116.9% |
| 3.0× | 0.450% | −9.51% | 175.4% |

Equal-weight passive benchmark over the same period: **−6.94%**.

**True breakeven: ~1.69×** base cost — not the ≥3.0× that was claimed.

## The verdict comes from the contract, not from us

`config/C7_CONTRACT_PLAIN.yaml` lists its own rejection criteria, frozen before
any result was seen:

```yaml
rejection_criteria:
  - "OOS net <= EW_passive OOS"
  - "OOS net <= 0"
  - "breakeven < 2x"          # <-- triggered
  - "top3 varlik kar payi >= %50"
```

`1.69 < 2.0` → **rejected**. No externally imposed threshold was needed; the
strategy fails the bar it set for itself, once costs are actually charged.

The engine's `VALIDATED_FOR_SHADOW` status was suspended and the finding
recorded in the research ledger as `C8-MALIYET-HATASI`.

## Scope

- **Affected:** C7 plain momentum, C6 residual momentum (both use `ha_kosu`).
- **Not affected:** the carry engine. `60_v2_kampanya2.carry_kosu2` charges cost
  directly on every state transition (`eq *= (1 - cf)`), and this was verified
  empirically — changing the cost rate *does* change its result — rather than
  assumed from reading the code.

## The earlier bug, for completeness

Phase 3 had a different one: `maliyet_uygula()` failed to multiply position by
return. What was actually being measured was *buy-and-hold minus costs*, so
excess Sharpe was structurally `<= 0` **by construction**. The conclusion drawn
from it — "no parameter point beat buy-and-hold" — was a tautology, not a
measurement. It was found, fixed, and 232 trials were re-run.

Two independent cost bugs in one project, both flattering. That frequency is
not bad luck; cost handling is simply where backtests fail quietly.

---

## Three checks worth stealing

1. **Multiply your cost rate by 10.** If the result doesn't move, your cost
   model is inert.
2. **Verify position actually multiplies return.** Print gross vs net for a
   single period by hand.
3. **Count your trials — all of them,** including the ones you abandoned
   halfway. Then apply a deflated Sharpe.
