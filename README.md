# quant — a research record of what *didn't* work, and how we found out

*Türkçe okuyucular: [README_TR.md](README_TR.md) — orijinal Türkçe belge.*

> **This is not a profitable trading bot. Do not run it with real money.**
>
> It is the full, auditable record of ~1,200 systematic trading experiments —
> almost all of which failed — plus the infrastructure built to stop the
> researcher from fooling himself. The most useful things here are the
> **negative results** and the **two backtest bugs that made losing strategies
> look profitable.**

---

## Why this repo might be worth your time

Most public quant repos show you a strategy with a beautiful equity curve.
This one shows you the graveyard, with autopsies.

Three things here are genuinely uncommon:

### 1. Two real backtest bugs, both of which manufactured fake profit

**Bug #1 — the position was never applied to returns.** (Phase 3)
`maliyet_uygula()` failed to multiply position by return, so what was actually
measured was *buy-and-hold minus costs*. Excess Sharpe was therefore
structurally `<= 0` **by construction**. The conclusion drawn from it — "no
parameter point beat buy-and-hold" — was not a measurement, it was a tautology.
Found, fixed, 232 trials re-run.

**Bug #2 — transaction costs were never charged.** (found 2026-08-26)
The momentum engine computed turnover as:

```python
turnover = abs(sum(w_new[s] - w_old[s] for s in ...))    # abs of the SUM
```

Portfolio weights always sum to 1, so this is **zero on every full rebalance**:

| | value | cost charged |
|---|---|---|
| `abs(sum(Δw))` — what the code did | 0.0 | **0.00%** |
| `sum(abs(Δw))` — correct | 2.0 | 0.30% |

Over a ~9-year weekly-rebalanced backtest, total fees charged were **0.15%** —
i.e. the initial entry only.

Because the bug was in the *formula* and not the *rate*, the cost-sensitivity
analysis was also vacuous: multiplying the cost rate by 10× changed the result
by **zero**. The campaign's headline robustness claim — *"breakeven ≥ 3× base
cost"* — could not possibly have shown degradation.

With costs correctly applied:

| | OOS CAGR |
|---|---|
| As reported (cost inert) | 13.66% |
| Corrected, at the contract's own 0.15%/leg | **5.36%** |
| Corrected, at 2× | −2.35% |
| Equal-weight passive benchmark | −6.94% |

True breakeven: **1.69×**. The strategy's own preregistered rejection criterion
was `breakeven < 2x`, so the engine is **rejected by its own contract** once
costs are real.

Reproducible: [`scripts/114_maliyet_hatasi_denetimi.py`](scripts/114_maliyet_hatasi_denetimi.py)
(the audit re-implements the engine and proves bit-exact fidelity — `0.000000`
difference — before changing a single variable).

### 2. ~1,200 documented failures

Four strategy families were tested across 1,132 trials in Phase 2–3, both long
and short, then 82 more in the V2 campaigns:

| Family | Idea | Outcome |
|---|---|---|
| Trend following | buy strength, exit weakness | **rejected** |
| Mean reversion | buy dips | eliminated |
| Cointegration | trade the spread between two assets | eliminated |
| Cross-sectional momentum | buy the strongest names | **rejected** |

Thresholds were frozen *before* results were seen and were never loosened
afterwards. Every trial is counted in an append-only ledger; no experiment can
run without drawing a token from it.

Negative results are almost never published in this field. They are the bulk of
what is here.

### 3. Anti-self-deception infrastructure

The machinery matters more than any single strategy:

- **Provenance** — every output file gets a `.meta.json` sidecar: the exact
  command, git commit, full config copy, input/output sha256s, package versions.
- **Kill-resistant evidence** — append-only JSONL, `os.fsync` after every line,
  hash-chained (`prev_sha`). Tampering is detectable; history is never rewritten.
- **Trial ledger** — no experiment runs without a token. Multiple-testing
  burden is carried forward across campaigns and applied via a deflated Sharpe.
- **Preregistration** — hypothesis, universe, cost model, rejection and
  promotion criteria are frozen and fingerprinted before any run.
- **Fail-closed gates** — a threshold that cannot be measured blocks `PASS`.
  It never silently defaults to "fine".
- **A written catalogue of every silent failure encountered** (`K1–K9` rules,
  `S1–S21` incidents) in `docs/sessiz_hata_kurallari.md`.

---

## What actually survived

One strategy: **cash-and-carry**.

Buy spot, short the perpetual future in the same size. Direction cancels out;
the position collects the funding rate that perpetual longs pay shorts. It is
**yield harvesting, not alpha** — you are being paid to take the other side of
leveraged demand.

Measured over 6.6 years out-of-sample:

| | base cost | **3× cost** | round trips |
|---|---|---|---|
| BTC | 7.25% | **6.27%** | 11 |
| ETH | 7.63% | **7.14%** | 13 |

It survives 3× costs almost unscathed. The reason is turnover: **~2 round trips
per year**, versus momentum's 52 rebalances. Cost robustness is entirely a
turnover story.

And the return tracks the funding rate almost exactly:

| year | BTC net | BTC funding (bps/day) |
|---|---|---|
| 2021 | 34.9% | 8.39 |
| 2023 | 8.0% | 2.15 |
| 2025 | 5.3% | 1.40 |
| 2026 | 0.7% | 0.53 |

That correlation is the point: this is not a fitted pattern, it is an
observable yield. Which also means **when funding is low, carry pays nothing.**

Because the expected return is observable *in advance*,
[`scripts/115_carry_getiri_izleyici.py`](scripts/115_carry_getiri_izleyici.py)
answers "is this worth deploying right now?" arithmetically rather than
statistically: trailing-30d funding → annualised gross, compared against a
break-even built from known quantities (round-trip cost + a risk premium). No
threshold is searched; nothing is added to the trial count.

---

## Honest limitations

- **It has never traded real money.** Mainnet is locked in config
  (`testnet: true`) and every order path is gated behind that plus a manual
  human step. Keep it that way.
- **Paths are hardcoded to `C:\quant`** in ~50 files. This ran on one Windows
  machine and was never made portable. You cannot clone and run it as-is.
- **No market data is included.** None of the five archives used publishes a
  licence next to the data, so redistribution was ruled out — code is shared,
  data is not. You would need to fetch your own.
- **Testnet charges no commission** (`fee = 0` on every fill), so execution
  evidence collected there can measure slippage but *not* the commission half
  of the cost model. The gate reports this rather than pretending otherwise.
- **Counterparty and exchange risk are not priced** in any model here.
- **Most in-repo documentation and all code comments are in Turkish.** This was
  a single-author project written in the author's first language. Translated to
  English here: this README, [`docs/en/STATUS.md`](docs/en/STATUS.md),
  [`docs/en/COST_BUG.md`](docs/en/COST_BUG.md) and
  [`docs/en/GATE_FEASIBILITY.md`](docs/en/GATE_FEASIBILITY.md) — which together
  cover everything a reader needs. Variable names remain Turkish
  (`donusum` = turnover, `agirlik` = weight, `kosu` = run, `esik` = threshold).
- **The system is stopped.** All scheduled tasks were removed before
  publication; nothing runs on clone. Re-registration scripts are in
  `scripts/register_*.ps1` if you want to study them.

---

## Layout

| Path | Contents |
|---|---|
| `src/quant/` | Library: config, logging, provenance, evidence chain, universe |
| `scripts/` | Numbered, ordered executable steps (`00` → `115`) |
| `config/` | Frozen contracts and gates (`*_CONTRACT_*.yaml`, `*_GATE_*.yaml`) |
| `measurements/` | Raw measurement output + `.meta.json` provenance sidecars |
| `reports/` | Human-readable reports, including failure autopsies |
| `docs/` | Rules, design constraints, incident catalogue, status |

**English documents** (start here):

- [`docs/en/STATUS.md`](docs/en/STATUS.md) — what survived, what didn't, and why
- [`docs/en/COST_BUG.md`](docs/en/COST_BUG.md) — the cost bug autopsy
- [`docs/en/GATE_FEASIBILITY.md`](docs/en/GATE_FEASIBILITY.md) — measuring whether a
  frozen acceptance gate is even passable

Turkish originals (longer, authoritative):

- `docs/GECERLI_DURUM.md` — binding status document
- `docs/sessiz_hata_kurallari.md` — silent-failure rules (K1–K9) and the
  incident catalogue (S1–S21)
- `docs/PROJE_KURALLARI.md` — decision record, including the Phase 3 closure

---

## If you take one thing from this

A backtest that shows profit is a claim, not evidence. This repo contains two
separate bugs that each turned a losing strategy into a winning-looking one,
and neither was caught by review — they were caught by *measuring whether the
measurement worked*.

Before trusting any equity curve, including your own:

1. Multiply your cost rate by 10. Did the result change? If not, your cost
   model is inert.
2. Check that position actually multiplies return.
3. Count your trials. All of them, including the ones you abandoned.

---

## Licence

MIT for the code in this repository — see [`LICENSE`](LICENSE).
Third-party dependency licences are listed in [`LICENSES.md`](LICENSES.md).
Market data is **not** included and must not be redistributed.
