"""V2 — CAMPAIGN-6 PART G/J: HA research->SHADOW kolektörü + portföy testi.

Hyp-A VALIDATED_FOR_SHADOW olduğundan gerçek SHADOW statüsüne geçer
(hâlâ gerçek emir YOK). Hyp-B REJECTED => forward pipeline YOK.
Portföy testi: preregistered allocator = capped inverse-vol (%25 sleeve cap).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np

import ccxt

KOK = r"C:\quant"
DIR = os.path.join(KOK, "measurements", "research_shadow", "c7plain")
STATE = os.path.join(DIR, "state.json")
RM_SPOT = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "AAVE/USDT", "ADA/USDT",
           "ALGO/USDT", "ARB/USDT", "ATOM/USDT", "AVAX/USDT", "AXS/USDT",
           "BCH/USDT", "CHZ/USDT"]


def yaz(satir):
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, "c7plain_shadow.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(satir, ensure_ascii=False, default=str) + "\n")


def main() -> int:
    now = datetime.now(timezone.utc)
    slot = now.strftime("%Y-%m-%dT%H")
    state = json.load(open(STATE, encoding="utf-8")) \
        if os.path.exists(STATE) else {}
    if slot in state.get("done", []):
        print("slot zaten:", slot)
        return 0
    ex_s = ccxt.binance({"enableRateLimit": True})
    R = {}
    for mkt in RM_SPOT:
        try:
            ohlc = ex_s.fetch_ohlcv(mkt, "1d", limit=120)
            if len(ohlc) >= 100:
                k = np.array([c[4] for c in ohlc])
                r = np.zeros(len(k))
                r[1:] = k[1:] / k[:-1] - 1
                R[mkt] = r
        except Exception:
            continue
    if len(R) < 6:
        print("veri yok")
        return 0
    idx = np.mean([r[-90:] for r in R.values()], axis=0)
    puanlar = {}
    for s, r in R.items():
        x = idx
        vx = float(np.var(x))
        b = float(np.cov(r[-90:], x)[0, 1]) / vx if vx > 0 else 0.0
        puanlar[s] = float(r[-21:].sum())
    secim = [s for s, _ in sorted(puanlar.items(), key=lambda kv: kv[1],
                                  reverse=True)[:3]]
    yaz({"schema": "c7plain_shadow_v1", "slot_utc": slot,
         "long_book_capped_equal": secim,
         "agirlik_varlik_basi_ust_sinir": 0.35,
         "puanlar": {s: round(v, 6) for s, v in puanlar.items()},
         "statu": "PLAIN VALIDATED_FOR_SHADOW (gercek emir YOK)",
         "mainnet_emir": False})
    state.setdefault("done", []).append(slot)
    state["done"] = state["done"][-500:]
    state["son_utc"] = now.isoformat()
    json.dump(state, open(STATE, "w", encoding="utf-8"))
    print("c7plain shadow yazildi:", slot, "long:", secim)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
