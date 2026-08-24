"""V2 — TRUE FORWARD SHADOW kolektörü (Campaign-3).

Gerçek emir YOK; yalnızca public mainnet verisinden gözlem+simülasyon.
- Idempotent: aynı funding olayı tek kez yazılır (dedup anahtarı).
- Catch-up: başlangıçta son 3 funding olayını geri doldurur (reboot toleransı).
- Ox Alpha yokken de çalışır: Windows Scheduled Task ile saatlik tetiklenir
  (bkz. scripts/register_carry_shadow_task.ps1); heartbeat + gap tespiti.
Historical/backtest kayıtlarından TAMAMEN AYRIDIR (measurements/shadow/).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import ccxt

SEMBOLLER = ["BTCUSDT", "ETHUSDT"]          # yalnızca VALIDATED_FOR_SHADOW adayları
SLIP = 0.0005                                # bacak başı kayma varsayımı
FEE = 0.0010                                 # bacak başı taker
SERMAYE_B = 2.00                             # ayrik model
SERMAYE_C = 1.40                             # gercekci model (perp marj 0.30)
KOK = r"C:\quant"
JSONL = os.path.join(KOK, "measurements", "shadow", "carry_shadow.jsonl")
HEARTBEAT = os.path.join(KOK, "measurements", "shadow", "heartbeat.json")
STATE = os.path.join(KOK, "measurements", "shadow", "state.json")


def _oku_json(yol, varsayilan):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return varsayilan


def gozlem_yaz(satir: dict) -> None:
    os.makedirs(os.path.dirname(JSONL), exist_ok=True)
    with open(JSONL, "a", encoding="utf-8") as f:
        f.write(json.dumps(satir, ensure_ascii=False, default=str) + "\n")


def toplu_gozlem(ex_s, ex_p, sym: str, state: dict) -> int:
    n = 0
    # premiumIndex: mark price / index price / son funding / sonraki funding zamanı
    pi = ex_p.fapiPublicGetPremiumIndex({"symbol": sym})
    mark = float(pi["markPrice"])
    index = float(pi["indexPrice"])
    funding_rate = float(pi["lastFundingRate"])
    next_fts = int(pi["nextFundingTime"])
    anahtar = f"{sym}:{next_fts}"
    if state.get("son_gorulen", {}).get(anahtar):
        return 0                                   # zaten yazildi (idempotent)

    tk_s = ex_s.fetchTicker(sym)
    bt = ex_p.fapiPublicGetTickerBookTicker({"symbol": sym})
    s_bid, s_ask = float(tk_s["bid"]), float(tk_s["ask"])
    p_bid, p_ask = float(bt["bidPrice"]), float(bt["askPrice"])

    # Simülasyon: LONG spot (ask'tan al) + SHORT perp (bid'e sat)
    giris_spot = s_ask * (1 + SLIP)
    giris_perp = p_bid * (1 - SLIP)
    ucret_toplam = FEE * (giris_spot + giris_perp)      # notional=1+1
    basis = giris_perp / giris_spot - 1.0
    nakit_akisi_proj = funding_rate                      # 8h, short perp pozitifse alır
    sermaye_gerekli_B = SERMAYE_B
    sermaye_gerekli_C = SERMAYE_C
    marj_tampon_C = SERMAYE_C - 1.0 - 0.10              # rezerv haric tampon

    gozlem_yaz({
        "schema": "carry_shadow_v1",
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "sembol": sym,
        "funding_next_ts": next_fts,
        "dedup_key": anahtar,
        "spot_bid": s_bid, "spot_ask": s_ask,
        "perp_bid": p_bid, "perp_ask": p_ask,
        "mark_price": mark, "index_price": index,
        "current_funding_rate": funding_rate,
        "basis": basis,
        "sim_giris_spot": giris_spot, "sim_giris_perp": giris_perp,
        "sim_ucret_toplam": ucret_toplam,
        "sim_slippage_bacak": SLIP, "sim_fee_bacak": FEE,
        "proj_funding_cashflow_8h": nakit_akisi_proj,
        "sermaye_gerekli_modelB": sermaye_gerekli_B,
        "sermaye_gerekli_modelC": sermaye_gerekli_C,
        "marj_tampon_modelC": marj_tampon_C,
        "mainnet_emir": False,
    })
    state.setdefault("son_gorulen", {})[anahtar] = True
    state["son_gorulen"] = dict(list(state["son_gorulen"].items())[-200:])
    return 1


def catchup(ex_p, sym: str, state: dict) -> int:
    """Reboot/ariza sonrasi boslugu kapat: son 3 funding olayini geri doldur."""
    try:
        hist = ex_p.fetchFundingRateHistory(symbol=sym, limit=3)
    except Exception:
        return 0
    n = 0
    for r in reversed(hist):
        anahtar = f"{sym}:hist:{int(r['timestamp'])}"
        if state.get("son_gorulen", {}).get(anahtar):
            continue
        gozlem_yaz({
            "schema": "carry_shadow_v1_backfill",
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "sembol": sym, "funding_ts": int(r["timestamp"]),
            "dedup_key": anahtar,
            "realized_funding_rate": float(r["fundingRate"]),
            "mainnet_emir": False,
        })
        state.setdefault("son_gorulen", {})[anahtar] = True
        n += 1
    return n


def main() -> int:
    ex_s = ccxt.binance({"enableRateLimit": True})
    ex_p = ccxt.binanceusdm({"enableRateLimit": True})
    state = _oku_json(STATE, {})
    yazilan = 0
    hata = []
    for sym in SEMBOLLER:
        try:
            yazilan += catchup(ex_p, sym, state)
        except Exception as e:
            hata.append(f"{sym} catchup: {e}")
        try:
            yazilan += toplu_gozlem(ex_s, ex_p, sym, state)
        except Exception as e:
            hata.append(f"{sym} gozlem: {e}")
    state["son_kosultma_utc"] = datetime.now(timezone.utc).isoformat()
    os.makedirs(os.path.dirname(HEARTBEAT), exist_ok=True)
    json.dump(state, open(STATE, "w", encoding="utf-8"))
    json.dump({"son_kosultma_utc": state["son_kosultma_utc"],
               "yeni_kayit": yazilan, "hata": hata},
              open(HEARTBEAT, "w", encoding="utf-8"))
    print(f"shadow: yeni={yazilan} hata={len(hata)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
