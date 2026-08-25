"""V2 — CAMPAIGN-5 PART G: RESEARCH FORWARD SHADOW kolektörü.

İki donmuş sözleşmenin (config/C5_CONTRACT_*.yaml) canlı gözlem modu.
VALIDATED_FOR_SHADOW DEĞİLDİR; yalnızca gerçekten yeni forward veri toplar.
Gerçek emir gönderme yolu YOKTUR (yalnızca public REST okuma + JSONL yazma).
Idempotent: her UTC saati için tek kayıt (dedup anahtarı).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np

import ccxt

KOK = r"C:\quant"
DIR = os.path.join(KOK, "measurements", "research_shadow")
STATE = os.path.join(DIR, "state.json")

C2_EVREN = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT",
            "LINKUSDT", "LTCUSDT", "TRXUSDT", "DOTUSDT", "NEARUSDT"]
RM_SPOT = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "AAVE/USDT", "ADA/USDT",
           "ALGO/USDT", "AR B/USDT".replace(" ", ""), "ATOM/USDT",
           "AVAX/USDT", "AXS/USDT", "BCH/USDT", "CHZ/USDT"]
RM_SHORTABLE = {"BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"}


def _oku(yol, varsayilan):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return varsayilan


def yaz(klasor, ad, satir):
    os.makedirs(klasor, exist_ok=True)
    with open(os.path.join(klasor, ad), "a", encoding="utf-8") as f:
        f.write(json.dumps(satir, ensure_ascii=False, default=str) + "\n")


def c2_gozlem(ex, slot, state):
    veriler = []
    for s in C2_EVREN:
        try:
            pi = ex.fapiPublicGetPremiumIndex({"symbol": s})
            hist = ex.fetch_funding_rate_history(s, limit=42)
            oranlar = [float(h["fundingRate"]) for h in hist[-14:]]
            if len(oranlar) < 7:
                continue
            veriler.append((s, float(np.mean(oranlar)),
                            float(pi["lastFundingRate"]),
                            int(pi["nextFundingTime"])))
        except Exception:
            continue
    if len(veriler) < 2:
        return
    veriler.sort(key=lambda x: x[1])
    uzun, kisa = veriler[0], veriler[-1]
    yaz(os.path.join(DIR, "c2"), "c2_research_shadow.jsonl", {
        "schema": "c2_research_shadow_v1", "slot_utc": slot,
        "uzun_leg": uzun[0], "kisa_leg": kisa[0],
        "uzun_14g_ort_funding": uzun[1], "kisa_14g_ort_funding": kisa[1],
        "dispersion_yillik_pct": round((kisa[1] - uzun[1]) * 3 * 365 * 100, 2),
        "tum_ranks": [(s, round(f, 6)) for s, f, _, _ in veriler],
        "hipotetik_maliyet_bacak_pct": 0.15,
        "mainnet_emir": False})
    state.setdefault("done", []).append("c2:" + slot)


def rm_gozlem(ex_spot, ex_perp, slot, state):
    kapanislar = {}
    for mkt in RM_SPOT:
        try:
            ohlc = ex_spot.fetch_ohlcv(mkt, "1d", limit=120)
            if len(ohlc) >= 100:
                kapanislar[mkt] = np.array([c[4] for c in ohlc])
        except Exception:
            continue
    if len(kapanislar) < 6:
        return
    R = {}
    for s, k in kapanislar.items():
        r = np.zeros(len(k))
        r[1:] = k[1:] / k[:-1] - 1
        R[s] = r
    idx = np.mean([r[-90:] for r in R.values()], axis=0)
    puanlar = {}
    betalar = {}
    for s, r in R.items():
        x = idx
        vx = float(np.var(x))
        b = float(np.cov(r[-90:], x)[0, 1]) / vx if vx > 0 else 0.0
        betalar[s] = b
        rez = r[-21:] - b * idx[-21:]
        puanlar[s] = float(rez.sum())
    sirala = sorted(puanlar.items(), key=lambda kv: kv[1])
    shorts = [s for s, _ in sirala[:3]
              if s.split("/")[0] + "USDT" in RM_SHORTABLE][:3]
    longs = [s for s, _ in reversed(sirala[-3:])]
    yaz(os.path.join(DIR, "rm"), "rm_research_shadow.jsonl", {
        "schema": "rm_research_shadow_v1", "slot_utc": slot,
        "long_book": longs, "short_book": shorts,
        "puanlar": {s: round(v, 6) for s, v in puanlar.items()},
        "betalar": {s: round(b, 3) for s, b in betalar.items()},
        "not": "short yalnizca gercek perp+fund olanlarda",
        "mainnet_emir": False})
    state.setdefault("done", []).append("rm:" + slot)


def main() -> int:
    os.makedirs(DIR, exist_ok=True)
    now = datetime.now(timezone.utc)
    slot = now.strftime("%Y-%m-%dT%H")
    state = _oku(STATE, {})
    if "c2:" + slot in state.get("done", []) and \
            "rm:" + slot in state.get("done", []):
        print("bu slot zaten yazildi:", slot)
        return 0
    ex_p = ccxt.binanceusdm({"enableRateLimit": True})
    ex_s = ccxt.binance({"enableRateLimit": True})
    if "c2:" + slot not in state.get("done", []):
        c2_gozlem(ex_p, slot, state)
    if "rm:" + slot not in state.get("done", []):
        rm_gozlem(ex_s, ex_p, slot, state)
    state["son_kosultma_utc"] = now.isoformat()
    state["done"] = state.get("done", [])[-500:]
    json.dump(state, open(STATE, "w", encoding="utf-8"))
    print("research-shadow yazildi:", slot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
