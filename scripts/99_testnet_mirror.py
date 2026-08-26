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
from quant.v2 import motor_spec as ms

KOK = r"C:\quant"
LED = os.path.join(KOK, "measurements", "testnet_mirror",
                   "execution_ledger.jsonl")
STATE = os.path.join(KOK, "measurements", "testnet_mirror", "state.json")
ETIKET = "EXECUTION PLUMBING EVIDENCE — NOT MARKET EDGE EVIDENCE"


def intent_id(o: dict) -> str:
    """Slot icindeki KIMLIK. Miktar/fiyat DAHIL DEGILDIR.

    Bunlar artik canli fiyattan turetiliyor; hash'e dahil olsalardi ayni slot
    icinde yeniden calistirma her seferinde YENI bir intent_id uretir ve
    dedup calismayip IKINCI bir gercek emir gonderilirdi.
    """
    ham = "|".join([o["engine"], o["slot_utc"], o["symbol"], o["side"]])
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


def calisma_sermayesi() -> float:
    """config.yaml'daki gercek calisma sermayesi (Faz-6: 75 USDT)."""
    import yaml
    cfg = yaml.safe_load(open(os.path.join(KOK, "config", "config.yaml"),
                              encoding="utf-8"))

    def bul(d):
        if isinstance(d, dict):
            if "calisma_sermaye_usdt" in d:
                return float(d["calisma_sermaye_usdt"])
            for v in d.values():
                r = bul(v)
                if r is not None:
                    return r
        return None
    return bul(cfg) or 75.0


def boyutla(ex, sembol: str, hedef_notional: float) -> dict:
    """Hedef notional'i borsa lot/notional kurallarina uyan miktara cevirir.

    Eski kod HER varlik icin sabit `quantity=0.001` ve sahte
    `intended_price=100.0` kullaniyordu. Sonuclari:
      * BTC'de 0.001 ~ 78 USDT (tesadufen gecerdi), ZEC'de 0.001 ~ 0.78 USDT
        -> her saat `Filter failure: NOTIONAL` (fiilen yasandi).
      * `intended_price=100` sahte oldugu icin kayma/sapma olcumu anlamsizdi
        (dolan fiyat 78521'e karsi "hedef 100").
      * Boyut gercek strateji notional'ini temsil etmedigi icin maliyet
        kalibrasyonu bu veriden TURETILEMEZDI -- ki esigin tek varlik sebebi o.
    """
    m = ex.market(sembol)
    t = ex.fetch_ticker(sembol)
    fiyat = float(t["last"] or t["close"])
    min_not = float(((m.get("limits") or {}).get("cost") or {}).get("min")
                    or 5.0)
    notional = max(hedef_notional, min_not)
    ham_miktar = notional / fiyat
    miktar = float(ex.amount_to_precision(sembol, ham_miktar))
    if miktar * fiyat < min_not:       # asagi yuvarlama esigin altina dusurduyse
        adim = m["precision"]["amount"]
        adim = float(adim) if isinstance(adim, (int, float)) else 0.0
        miktar = float(ex.amount_to_precision(sembol, ham_miktar + (adim or 0)))
    return {"miktar": miktar, "fiyat": fiyat,
            "notional": round(miktar * fiyat, 4),
            "min_notional": min_not,
            "yeterli": miktar * fiyat >= min_not}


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
        "symbol": o["symbol"],          # reconcile bunu okuyor; eksikti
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

    # ESKI KOD IKI AGIR HATA TASIYORDU (ikisi de yalnizca gercek kimlik
    # bilgisi varken calisan yoldaydi, yani tam ise yarayacagi anda patlardi):
    #
    #  1. `satirlar[n] = ...` — `n` ESLESEN KAYIT SAYACIYDI, satirin konumu
    #     degil. Ilk uzlastirma dosyanin BIRINCI satirinin uzerine yaziyordu.
    #  2. Dosyayi yerinde yeniden yaziyordu. Bu hash-ZINCIRLI append-only bir
    #     kanit dosyasidir; bir satiri degistirmek ondan sonraki tum prev_sha
    #     degerlerini gecersiz kilar.
    #
    # Dogrusu: gecmis ASLA degistirilmez. Uzlastirma YENI bir satir olarak
    # eklenir ve ilgili intent'e `intent_id` ile atifta bulunur.
    acik = {}
    for satir in open(LED, encoding="utf-8"):
        if not satir.strip():
            continue
        o = json.loads(satir)
        iid = o.get("intent_id")
        if not iid:
            continue
        if o.get("schema") == "recon_v1":
            acik.pop(o.get("ref_intent_id"), None)      # zaten uzlastirilmis
        elif (o.get("mode") == "TESTNET"
                and o.get("reconciliation") == "PENDING_NEXT_CYCLE"
                and o.get("exchange_order_id")):
            acik[iid] = o

    n, hata = 0, []
    for iid, o in list(acik.items())[-50:]:
        sembol = o.get("symbol")
        if not sembol:
            # eski satirlarda `symbol` alani yoktu; uydurma yapilmaz
            hata.append(f"{iid}: symbol alani yok (eski sema)")
            continue
        try:
            emir = ex.fetch_order(o["exchange_order_id"],
                                  ccxt_sembol(sembol))
        except Exception as e:
            hata.append(f"{iid}: {type(e).__name__}")
            continue
        ev.append_hashed(LED, {
            "schema": "recon_v1",
            "utc": datetime.now(timezone.utc).isoformat(),
            "intent_id": f"RECON-{iid}",
            "ref_intent_id": iid,
            "symbol": o["symbol"],
            "exchange_order_id": o["exchange_order_id"],
            "fill_state": emir.get("status"),
            "filled_qty": emir.get("filled"),
            "avg_fill": emir.get("average"),
            "kayit_edilen_fill": o.get("avg_fill"),
            "sapma_bps": (
                None if not (emir.get("average") and o.get("avg_fill"))
                else round((emir["average"] / o["avg_fill"] - 1) * 10_000, 3)),
            "reconciliation": "MATCHED",
            "etiket": ETIKET,
        })
        n += 1
    return {"reconciled": n, "hata": hata}


def _oku(yol, v):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def tur_maliyet_probu(ex, sembol: str, notional: float, slot: str) -> dict:
    """AL + hemen SAT: gercek TUR maliyetini olcer ve pozisyonu duz birakir.

    Neden gerekli: `realized_cost_max_mult_of_base` esigi "simule TUR maliyeti
    <= 1.5 x %0.15 bacak" der. Tur maliyeti yalnizca giris+cikis olcularak
    bilinebilir; tek yonlu emir bunu veremez. Ayrica her saat tek yonlu emir
    gondermek testnet portfoyunu surekli kaydirir ve er ya da gec bakiye
    yetersizliginden patlar -- bu da gercek bir yurutme sorunu gibi gorunurdu.
    """
    b = boyutla(ex, sembol, notional)
    if not b["yeterli"]:
        return {"schema": "cost_probe_v1", "slot_utc": slot, "symbol": sembol,
                "gecerli": False,
                "neden": f"notional {b['notional']} < min {b['min_notional']}",
                "etiket": ETIKET}
    orta_once = b["fiyat"]
    t0 = time.time()
    al = ex.create_order(sembol, "market", "buy", b["miktar"], None,
                         {"newOrderRespType": "FULL"})
    al_gecikme = int((time.time() - t0) * 1000)
    dolan = float(al.get("filled") or b["miktar"])
    al_fiyat = float(al.get("average") or orta_once)

    t1 = time.time()
    sat = ex.create_order(sembol, "market", "sell",
                          float(ex.amount_to_precision(sembol, dolan)), None,
                          {"newOrderRespType": "FULL"})
    sat_gecikme = int((time.time() - t1) * 1000)
    sat_fiyat = float(sat.get("average") or orta_once)

    giris = al_fiyat * dolan
    cikis = sat_fiyat * float(sat.get("filled") or dolan)
    tur_maliyet_pct = (giris - cikis) / giris * 100.0 if giris else None

    # KRITIK DURUSTLUK NOTU: Binance testnet KOMISYON ALMIYOR (her islemde
    # fee.cost = 0), oysa piyasa verisi taker %0.10 der. Yani yukaridaki
    # olcum yalnizca SPREAD/KAYMA bilesenidir; donmus maliyet modelinin
    # (%0.10 taker + %0.05 kayma = bacak basi %0.15) komisyon yarisi testnet'te
    # OLCULEMEZ. Ham sayiyi taban ile kiyaslamak "maliyet modelden 160 kat
    # ucuz" gibi SAHTE bir sonuc verir ve esigi haksiz gecirirdi.
    ucret_toplam = 0.0
    ucret_goruldu = False
    for e_ in (al, sat):
        f_ = e_.get("fee") or {}
        if f_.get("cost"):
            ucret_toplam += float(f_["cost"])
            ucret_goruldu = True
    KOMISYON_BACAK = 0.10        # donmus model: taker %0.10
    model_esdeger = (None if tur_maliyet_pct is None
                     else tur_maliyet_pct + 2 * KOMISYON_BACAK)
    return {
        "schema": "cost_probe_v1",
        "utc": datetime.now(timezone.utc).isoformat(),
        "slot_utc": slot, "symbol": sembol, "gecerli": True,
        "hedef_notional_usdt": round(notional, 4),
        "gerceklesen_notional_usdt": round(giris, 4),
        "miktar": dolan,
        "referans_fiyat": orta_once,
        "al_fiyat": al_fiyat, "sat_fiyat": sat_fiyat,
        "al_order_id": al.get("id"), "sat_order_id": sat.get("id"),
        "al_gecikme_ms": al_gecikme, "sat_gecikme_ms": sat_gecikme,
        "olculen_kayma_tur_pct": (None if tur_maliyet_pct is None
                                  else round(tur_maliyet_pct, 5)),
        "borsa_ucreti_gorulen": ucret_toplam,
        "komisyon_temsili": ucret_goruldu,
        "model_esdeger_tur_maliyet_pct": (None if model_esdeger is None
                                          else round(model_esdeger, 5)),
        "taban_tur_maliyet_pct": 0.30,          # 2 bacak x %0.15
        "maliyet_mult_taban": (None if model_esdeger is None
                               else round(model_esdeger / 0.30, 3)),
        "maliyet_kalibrasyonu_gecerli": ucret_goruldu,
        "not": ("gercek fill; pozisyon ayni islemde kapatildi. TESTNET "
                "KOMISYON ALMIYOR -> olculen deger yalnizca kayma/spread'dir; "
                "model_esdeger komisyonu MODELDEN ekler, olcmez. Komisyon "
                "olculmeden maliyet kalibrasyonu TAMAMLANMIS SAYILMAZ."),
        "etiket": ETIKET,
    }


def main() -> int:
    mom = son_satir(os.path.join(KOK, "measurements", "research_shadow",
                                 "c7plain", "c7plain_shadow.jsonl"))
    if not mom:
        print("momentum gözlemi yok")
        return 1
    slot = mom["slot_utc"]
    sermaye = calisma_sermayesi()

    key = os.environ.get("BINANCE_TESTNET_KEY")
    sec = os.environ.get("BINANCE_TESTNET_SECRET")
    ex = None
    if key and sec:
        import ccxt
        ex = ccxt.binance({"apiKey": key, "secret": sec,
                           "enableRateLimit": True})
        ex.set_sandbox_mode(True)
        ex.load_markets()

    # Boyutlar GERCEK strateji notional'indan turer (eski kod her varlik icin
    # sabit 0.001 adet ve sahte 100 USDT fiyat kullaniyordu).
    #   momentum : sermaye x varlik agirligi (0.35)
    #   carry    : sermaye / sermaye-C (1.40) -> bacak basi notional
    hedefler = []
    kitap = mom.get("long_book_capped_equal") or []
    agirliklar = list(ms.agirlik_ver(list(range(len(kitap))), 0.35).values())         if kitap else []
    for mkt, w in list(zip(kitap, agirliklar))[:1]:
        hedefler.append(("MOMENTUM", ccxt_sembol(mkt), "BUY", sermaye * w))
    hedefler.append(("CARRY", "BTC/USDT", "SELL", sermaye / 1.40))

    intents, sonuc = [], []
    for motor, sembol, yon, notional in hedefler:
        if ex is None:
            intents.append(order_intent(motor, slot, sembol, yon, 0.0, 0.0))
            continue
        b = boyutla(ex, sembol, notional)
        if not b["yeterli"]:
            # K1: sessizce atlama; gerekcesiyle kaydet
            ev.append_hashed(LED, {
                "schema": "sizing_v1", "utc": datetime.now(
                    timezone.utc).isoformat(),
                "slot_utc": slot, "engine": motor, "symbol": sembol,
                "accepted": False,
                "reason": (f"NOTIONAL_ALTINDA: {b['notional']} < "
                           f"{b['min_notional']}"),
                "etiket": ETIKET})
            sonuc.append({"engine": motor, "accepted": False,
                          "reason": "NOTIONAL_ALTINDA"})
            continue
        intents.append(order_intent(motor, slot, sembol, yon,
                                    b["miktar"], b["fiyat"]))

    for o in intents:
        risk = riskcore_degerlendir(o, equity_usdt=sermaye)
        kayit = mirror(o, risk)
        sonuc.append({"intent": o["intent_id"], "engine": o["engine"],
                      "accepted": kayit.get("accepted"),
                      "reason": kayit.get("reason"),
                      "mode": kayit.get("mode", "—")})

    # --- maliyet kalibrasyonu: tur maliyeti (giris+cikis) -----------------
    probe = None
    if ex is not None and kitap:
        try:
            probe = tur_maliyet_probu(ex, ccxt_sembol(kitap[0]),
                                      sermaye * (agirliklar[0] if agirliklar
                                                 else 0.35), slot)
            ev.append_hashed(LED, probe)
        except Exception as e:
            probe = {"schema": "cost_probe_v1", "gecerli": False,
                     "neden": f"{type(e).__name__}: {str(e)[:120]}",
                     "slot_utc": slot, "etiket": ETIKET}
            ev.append_hashed(LED, probe)

    rec = reconcile_once()
    print(json.dumps({"sonuc": sonuc, "reconcile": rec,
                      "maliyet_probu": (None if not probe else {
                          k: probe.get(k) for k in
                          ("gecerli", "symbol", "gerceklesen_notional_usdt",
                           "olculen_kayma_tur_pct", "komisyon_temsili",
                           "model_esdeger_tur_maliyet_pct",
                           "maliyet_mult_taban",
                           "maliyet_kalibrasyonu_gecerli", "neden")}),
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
