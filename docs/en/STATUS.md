# Status at publication

**Frozen:** 2026-08-26 · **Turkish original (authoritative, longer):**
[`../GECERLI_DURUM.md`](../GECERLI_DURUM.md)

> **The system is stopped.** All scheduled tasks were removed before
> publication. Nothing runs on clone. It never traded real money: mainnet was
> locked in config (`testnet: true`) for the entire life of the project.

---

## Engines

| Engine | Status | Why |
|---|---|---|
| **Plain momentum** (C7) | **Rejected** | Breakeven 1.69× vs its own contract's `breakeven < 2x` rejection criterion, once transaction costs were actually charged. See [`COST_BUG.md`](COST_BUG.md). |
| **Residual momentum** (C6) | **Suspended** | Same engine (`ha_kosu`), same cost bug. |
| **Cash-and-carry** | **Works** — yield, not alpha | 6.6-year OOS: BTC 7.25%, ETH 7.63%; survives 3× costs at 6.27% / 7.14%. ~2 round trips per year. |
| **Funding dispersion** (C2) | Effectively dead | Research only; never produced a decision. |

## What carry actually is

Buy spot, short the perpetual future in the same size. Price direction cancels
out. The position collects the funding rate that perpetual longs pay shorts.

This is **being paid to take the other side of leveraged demand** — a yield, not
a predictive edge. Its return tracks the funding rate almost exactly:

| year | BTC net | BTC funding (bps/day) |
|---|---|---|
| 2020 | 16.8% | 4.71 |
| 2021 | 34.9% | 8.39 |
| 2022 | 3.4% | 1.14 |
| 2023 | 8.0% | 2.15 |
| 2024 | 12.1% | 3.27 |
| 2025 | 5.3% | 1.40 |
| 2026 | 0.7% | 0.53 |

That correlation is the reassurance *and* the warning. It is not a fitted
pattern — but when funding is low, it pays nothing. In Feb–Apr 2026 funding
went negative and the signal correctly sat in cash (2026 time-in-position: 60%,
versus 100% in 2025).

## Cost robustness is entirely a turnover story

| | round trips / year | breakeven |
|---|---|---|
| Momentum | ~52 | **1.69×** |
| Carry | ~2 | beyond 3× |

The same cost model kills one and barely touches the other. This is the single
most useful number in the repository.

## Why the frozen gate could not settle it

Three of the gate's thresholds require **real fills** and cannot be measured in
shadow mode. A fourth was statistically mis-specified — see
[`GATE_FEASIBILITY.md`](GATE_FEASIBILITY.md).

Testnet does not help with cost calibration: Binance testnet charges **zero
commission** (`fee = 0` on every fill), so it can measure slippage but not the
commission half of the model. The evidence collector records
`komisyon_temsili: false` rather than reporting a flattering number.

## Audit trail

The forward-evidence layer was rebuilt during the handover audit. Roughly 30
defects were found, of which the sharpest pattern was **code that would fail at
exactly the moment it first mattered**:

- The gate read a key the collectors never wrote (`KeyError`), masked by an
  early return — it would have crashed on day 30, when evidence completed.
- Two carry-gate thresholds were hardcoded to passing constants (`1.0`, `0.0`)
  behind `TODO` comments, so the gate could return `PASS` without measuring
  them.
- The testnet order call passed `None` for ccxt's required `side` argument on
  every path — it could only fail once real credentials existed.
- Collectors hardcoded a 12-symbol universe that was the alphabetical head of
  the contractually-required 45-symbol point-in-time pool, truncated at `CHZ`.

Details in the Turkish status document and in the commit history.

## Honest limitations

- Never traded real money; keep it that way.
- Paths hardcoded to `C:\quant` in ~50 files. Not portable.
- No market data included — none of the five source archives publishes a
  licence, so redistribution was ruled out.
- Counterparty and exchange risk are not priced in any model here.
- Code comments and variable names are Turkish.
- At the capital this ran on (75 USDT), carry's current rate yields roughly
  **3.5 USDT per year**. The strategy is sound; the scale was not.
