"""V2 — CAMPAIGN-PRD §2/§3: TESTNET MIRROR + EXECUTION COMPARISON LEDGER.

Akış: Frozen Strategy → Shadow Decision → canonical OrderIntent → RiskCore
→ TESTNET MIRROR → exchange testnet. Asla mainnet.

Kimlik bilgileri YALNIZCA env'den: BINANCE_TESTNET_KEY / BINANCE_TESTNET_SECRET.
Yoksa mod = DRY_RUN (intent + ledger kaydı, exchange çağrısı YOK) — dürüst
kayıt: accepted=False, reason=CREDENTIALS_UNAVAILABLE.

Ledger: measurements/testnet_mirror/execution_ledger.jsonl (hash-zincirli,
araştırma kayıtlarından AYRI). Etiket zorunlu:
EXECUTION PLUMBING EVIDENCE — NOT MARKET EDGE EVIDENCE
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

from quant.v2 import evidence as ev

KOK = r"C:\quant"
LED = os.path.join(KOK, "measurements", "testnet_mirror",
                   "execution_ledger.jsonl")
STATE = os.path.join(KOK, "measurements", "testnet_mirror", "state.json")
ETIKET = "EXECUTION PLUMBING EVIDENCE — NOT MARKET EDGE EVIDENCE"


def intent_id(o: dict) -> str:
    ham = "|".join([o["engine"], o["slot_utc"], o["symbol"], o["side"],
                    str(o["quantity"]), str(o["intended_price"])])
    return "OI-" + hashlib.sha256(ham.encode()).hexdigest()[:16]


def order_intent(engine: str, slot_utc: str, symbol: str, side: str,
                 quantity: float, intended_price: float,
                 riskcore_ok: bool = True) -> dict:
    o = {"engine": engine, "slot_utc": slot_utc, "symbol": symbol,
         "side": side, "quantity": round(quantity, 8),
         "intended_price": round(intended_price, 8),
         "riskcore": "PASS" if riskcore_ok else "BLOCKED"}
    o["intent_id"] = intent_id(o)
    return o


def ccxt_sembol(sym: str) -> str:
    """"BTCUSDT" -> "BTC/USDT". Zaten bolu iceriyorsa dokunmaz."""
    if "/" in sym:
        return sym
    for kot in ("USDT", "BUSD", "USDC", "BTC", "ETH"):
        if sym.endswith(kot) and len(sym) > len(kot):
            return f"{sym[:-len(kot)]}/{kot}"
    return sym


def riskcore_degerlendir(o: dict, equity_usdt: float) -> dict:
    """Deterministik RiskCore: kill-switch + sermaye yeterliliği."""
    blok = []
    if equity_usdt <= 0:
        blok.append("equity<=0")
    if o["quantity"] * o["intended_price"] > equity_usdt:
        blok.append("notional>equity")
    return {"result": "BLOCKED" if blok else "PASS", "reasons": blok}


def mirror(o: dict, risk: dict) -> dict:
    """OrderIntent'i testnet'e yansıtır (cred varsa) ya da DRY_RUN kaydeder."""
    st = _oku(STATE, {"gorulen": {}})
    if o["intent_id"] in st["gorulen"]:
        return {"intent_id": o["intent_id"], "accepted": False,
                "reason": "DUPLICATE_PREVENTED", "etiket": ETIKET}
    key = os.environ.get("BINANCE_TESTNET_KEY")
    sec = os.environ.get("BINANCE_TESTNET_SECRET")
    kayit = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "intent_id": o["intent_id"], "engine": o["engine"],
        "strategy_fingerprint_ref": "engine_fingerprints.json",
        "shadow_signal": o["slot_utc"], "target": o["side"],
        "intended_price": o["intended_price"],
        "intended_quantity": o["quantity"],
        "riskcore": risk["result"],
        "etiket": ETIKET,
    }
    if risk["result"] == "BLOCKED":
        kayit.update({"accepted": False, "reason": "RISKCORE_BLOCKED"})
    elif not (key and sec):
        kayit.update({"accepted": False,
                      "reason": "CREDENTIALS_UNAVAILABLE (DRY_RUN)",
                      "mode": "DRY_RUN"})
    else:
        try:
            import ccxt
            ex = ccxt.binance({"apiKey": key, "secret": sec,
                               "enableRateLimit": True})
            ex.set_sandbox_mode(True)
            t0 = time.time()
            # ccxt imzasi: create_order(symbol, type, side, amount, price, params)
            # Eski kod ucuncu argumana HER kosulda None geciyordu
            # (`None if side=="BUY" else None`), yani zorunlu `side` hic
            # verilmiyordu; yon sadece params icine konmustu. Ayrica sembol
            # bicimi motorlar arasinda tutarsizdi (MOMENTUM'da "BTC/USDT",
            # CARRY'de ham "BTCUSDT"). Ikisi de ancak gercek kimlik bilgisi
            # eklendiginde patlardi -- yani tam ise yarayacagi anda.
            emir = ex.create_order(ccxt_sembol(o["symbol"]), "market",
                                   o["side"].lower(), o["quantity"], None,
                                   {"newOrderRespType": "FULL"})
            gecikme_ms = int((time.time() - t0) * 1000)
            kayit.update({
                "mode": "TESTNET",
                "accepted": True,
                "client_order_id": emir.get("clientOrderId"),
                "exchange_order_id": emir.get("id"),
                "fill_state": emir.get("status"),
                "filled_qty": emir.get("filled"),
                "avg_fill": emir.get("average"),
                "latency_ms": gecikme_ms,
                "reconciliation": "PENDING_NEXT_CYCLE",
            })
        except Exception as e:
            kayit.update({"accepted": False, "mode": "TESTNET",
                          "reason": f"EXCHANGE_ERROR: {str(e)[:140]}"})
    kayit["restart_safe_identity"] = kayit["intent_id"]
    ev.append_hashed(LED, kayit)
    st["gorulen"][o["intent_id"]] = True
    st["gorulen"] = dict(list(st["gorulen"].items())[-500:])
    json.dump(st, open(STATE, "w", encoding="utf-8"))
    return kayit


def reconcile_once():
    """Son TESTNET emirlerini borsadan yeniden çekip uzlaştırır."""
    key = os.environ.get("BINANCE_TESTNET_KEY")
    if not (key and os.environ.get("BINANCE_TESTNET_SECRET")):
        return {"reconciled": 0, "reason": "CREDENTIALS_UNAVAILABLE"}
    import ccxt
    ex = ccxt.binance({"apiKey": key,
                       "secret": os.environ["BINANCE_TESTNET_SECRET"],
                       "enableRateLimit": True})
    ex.set_sandbox_mode(True)
    n = 0
    satirlar = open(LED, encoding="utf-8").read().splitlines()
    for s in satirlar[-50:]:
        o = json.loads(s)
        if o.get("mode") == "TESTNET" and \
                o.get("reconciliation") == "PENDING_NEXT_CYCLE" and \
                o.get("exchange_order_id"):
            try:
                emir = ex.fetch_order(o["exchange_order_id"],
                                      o["symbol"])
                o["fill_state"] = emir.get("status")
                o["filled_qty"] = emir.get("filled")
                o["avg_fill"] = emir.get("average")
                o["reconciliation"] = "MATCHED"
                satirlar[n] = json.dumps(o, ensure_ascii=False)
                n += 1
            except Exception:
                pass
    open(LED, "w", encoding="utf-8").write(
        "\n".join(satirlar) + ("\n" if satirlar else ""))
    return {"reconciled": n}


def _oku(yol, v):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def main() -> int:
    # Örnek: son momentum gözleminden hipotetik intent (yalnızca plumbing)
    mom = son_satir(os.path.join(KOK, "measurements", "research_shadow",
                                 "c7plain", "c7plain_shadow.jsonl"))
    if not mom:
        print("momentum gözlemi yok")
        return 1
    slot = mom["slot_utc"]
    intents = []
    for i, mkt in enumerate(mom.get("long_book_capped_equal", [])[:1]):
        intents.append(order_intent("MOMENTUM", slot, mkt.replace("/", ""),
                                    "BUY", 0.001, 100.0))
    intents.append(order_intent("CARRY", slot, "BTCUSDT", "SELL", 0.001,
                                100.0))
    sonuc = []
    for o in intents:
        risk = riskcore_degerlendir(o, equity_usdt=75.0)
        kayit = mirror(o, risk)
        sonuc.append({"intent": o["intent_id"], "engine": o["engine"],
                      "accepted": kayit.get("accepted"),
                      "reason": kayit.get("reason"),
                      "mode": kayit.get("mode", "—")})
    rec = reconcile_once()
    print(json.dumps({"sonuc": sonuc, "reconcile": rec,
                      "etiket": ETIKET}, indent=1, ensure_ascii=False))
    return 0


def son_satir(yol):
    try:
        ss = [s.strip() for s in open(yol, encoding="utf-8") if s.strip()]
        return json.loads(ss[-1])
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
