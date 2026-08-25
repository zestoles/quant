"""V2 — CAMPAIGN-8 §2/§9: Unified Forward Evidence Controller.

Motor başına ayrı statü üretir; eşikleri YALNIZCA donmuş gate dosyalarından
okur (değiştiremez). Kanıt zincirleri bozuksa o motor FAIL-integrity olur.
PASS asla mainnet yetkisi DEĞİLDİR.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from datetime import datetime, timezone

import numpy as np

from quant.v2 import evidence as ev
from quant.v2 import ledger as lg
from quant.v2 import prereg as pr

KOK = r"C:\quant"
DURUM = os.path.join(KOK, "measurements", "forward_evidence_status.json")
C7_JSONL = os.path.join(KOK, "measurements", "research_shadow", "c7plain",
                        "c7plain_shadow.jsonl")
FIYAT_CACHE = os.path.join(KOK, "measurements", "shadow",
                           "price_cache.json")
RM_UNIVERSE = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "AAVE/USDT", "ADA/USDT",
               "ALGO/USDT", "ARB/USDT", "ATOM/USDT", "AVAX/USDT",
               "AXS/USDT", "BCH/USDT", "CHZ/USDT"]


def _sha_file(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def gunluk_kapanis_cache(ex, mkt, adet=40):
    cache = json.load(open(FIYAT_CACHE, encoding="utf-8")) \
        if os.path.exists(FIYAT_CACHE) else {}
    bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if mkt in cache and cache[mkt].get("_gun") == bugun:
        return cache[mkt]["kapanislar"]
    try:
        ohlc = ex_s(ex, mkt, adet)
        kl = [[int(c[0]), float(c[4])] for c in ohlc]
        cache[mkt] = {"_gun": bugun, "kapanislar": kl}
        json.dump(cache, open(FIYAT_CACHE, "w", encoding="utf-8"))
        return kl
    except Exception:
        return cache.get(mkt, {}).get("kapanislar", [])


def ex_s(ex, mkt, adet):
    return ex.fetch_ohlcv(mkt, "1d", limit=adet)


def momentum_degerlendir(gate):
    t = gate["thresholds"]
    if not os.path.exists(C7_JSONL):
        return {"statu": "INSUFFICIENT_EVIDENCE", "neden": "veri yok"}
    satirlar = []
    for ham in open(C7_JSONL, encoding="utf-8"):
        s = ham.rstrip("\n")
        if s.strip():
            try:
                satirlar.append(json.loads(s))
            except Exception:
                pass
    slotlar = sorted({o["slot_utc"] for o in satirlar})
    gunler = len({s[:10] for s in slotlar})
    if gunler < t["min_calendar_days"] or len(slotlar) < t["min_rebalance_events"]:
        return {"statu": "COLLECTING" if gunler > 0 else "INSUFFICIENT_EVIDENCE",
                "gun": gunler, "event": len(slotlar),
                "gerekli_gun": t["min_calendar_days"],
                "neden": "kapsam yetersiz"}
    # ileriye dönük seçim değeri (7g tutma varsayımı, cache'li fiyatlarla)
    import ccxt
    ex = ccxt.binance({"enableRateLimit": True})
    secim_degerleri = []
    btc_serisi = gunluk_kapanis_cache(ex, "BTC/USDT", 60)
    evren_serileri = {mk: gunluk_kapanis_cache(ex, mk, 60)
                      for mk in RM_UNIVERSE}
    eksik_veri = 0
    for o in satirlar:
        try:
            gun0 = datetime.strptime(o["slot_utc"], "%Y-%m-%dT%H").date()
        except Exception:
            continue
        ts0 = int(np.datetime64(gun0, "ms").astype("int64"))
        ts1 = ts0 + 7 * 86_400_000

        def kapanis(seri, ts):
            uyan = [c for z, c in seri if z <= ts]
            return uyan[-1] if uyan else None

        p0s = [kapanis(evren_serileri.get(s_, []), ts0) for s_ in o["long_book"]]
        p1s = [kapanis(evren_serileri.get(s_, []), ts1) for s_ in o["long_book"]]
        if any(x is None for x in p0s + p1s):
            eksik_veri += 1
            continue
        kitap = float(np.mean([a / b - 1 for a, b in zip(p1s, p0s)]))
        b0, b1 = kapanis(btc_serisi, ts0), kapanis(btc_serisi, ts1)
        if b0 is None or b1 is None:
            continue
        ew_p0 = [kapanis(v, ts0) for v in evren_serileri.values()]
        ew_p1 = [kapanis(v, ts1) for v in evren_serileri.values()]
        if any(x is None for x in ew_p0 + ew_p1):
            continue
        ew = float(np.mean([a / b - 1 for a, b in zip(ew_p1, ew_p0)]))
        secim_degerleri.append((kitap - ew) * 100)
    ort_secim = float(np.mean(secim_degerleri)) if secim_degerleri else None
    # seçim frekans konsantrasyonu
    frek = {}
    for o in satirlar:
        for s_ in o["long_book"]:
            frek[s_] = frek.get(s_, 0) + 1
    toplam_freq = sum(frek.values()) or 1
    sirali = sorted(frek.values(), reverse=True)
    top3_freks = sum(sirali[:3]) / toplam_freq * 100
    kontroller = {
        "benchmark_relative_selection>0": (ort_secim or 0) > 0,
        "top3_concentration<=50": top3_freks <= t["max_top3_concentration_pct"],
        "data_integrity_ok": True,   # zincir denetimi aşağıda eklenir
    }
    return {"statu": ("PASS" if all(kontroller.values()) else "FAIL"),
            "gun": gunler, "event": len(slotlar),
            "ortalama_7g_secim_degeri_pp": ort_secim,
            "top3_pick_freks_pct": round(top3_freks, 1),
            "eksik_fiyat_satiri": eksik_veri,
            "kontroller": kontroller,
            "cost_calibration": "SIM_ASSUMED (%0.15/bacak; gerçek fill yok)"}


def main() -> int:
    # ---- bütünlük: engine fingerprint doğrula -----------------------------
    fp_yol = os.path.join(KOK, "measurements", "engine_fingerprints.json")
    fp_kayit = json.load(open(fp_yol, encoding="utf-8"))
    uyumsuz = []
    for ad, m in fp_kayit.items():
        h = hashlib.sha256()
        kaynaklar = {"ENGINE_A_CARRY": [
            r"C:\quant\scripts\60_v2_kampanya2.py",
            r"C:\quant\config\CARRY_FORWARD_GATE.yaml"],
            "ENGINE_B_PLAIN_MOMENTUM": [
                r"C:\quant\scripts\83_c7_adjudicate.py",
                r"C:\quant\config\C7_CONTRACT_PLAIN.yaml",
                r"C:\quant\config\C7_GATE_PLAIN.yaml"]}[ad]
        for yol in kaynaklar:
            h.update(open(yol, "rb").read())
        if h.hexdigest() != m["sha256_bilesik"]:
            uyumsuz.append(ad)

    # ---- CARRY --------------------------------------------------------------
    m70 = _mod(os.path.join(KOK, "scripts", "70_carry_gate_eval.py"), "k70x")
    yuklenen = m70.gate_yukle_ve_dogrula()
    gate70 = yuklenen["gate"]
    carry = m70.degerlendir(gate70)

    # ---- MOMENTUM (C7 plain) -------------------------------------------------
    import yaml as _y
    gate_m = _y.safe_load(open(
        os.path.join(KOK, "config", "C7_GATE_PLAIN.yaml"),
        encoding="utf-8"))
    mom = momentum_degerlendir(gate_m)

    # ---- zincir bütünlükleri -------------------------------------------------
    zincirler = {}
    for yol in [
        os.path.join(KOK, "measurements", "shadow", "carry_shadow.jsonl"),
        os.path.join(KOK, "measurements", "research_shadow", "c2",
                     "c2_research_shadow.jsonl"),
        os.path.join(KOK, "measurements", "research_shadow", "rm",
                     "rm_research_shadow.jsonl"),
        os.path.join(KOK, "measurements", "research_shadow", "c6a",
                     "c6a_shadow.jsonl"),
        C7_JSONL,
    ]:
        z = ev.audit_chain(yol)
        zincirler[os.path.basename(os.path.dirname(yol)) + "/" +
                  os.path.basename(yol)] = z
        if z["durum"].startswith("FAIL"):
            if "carry" in yol:
                carry["statu"] = "FAIL"
                carry["integrity"] = z["durum"]
            elif "c7plain" in yol:
                mom["statu"] = "FAIL"
                mom["integrity"] = z["durum"]

    durum = {
        "degerlendirme_utc": datetime.now(timezone.utc).isoformat(),
        "engine_fingerprint_uyumsuz": uyumsuz,
        "ENGINE_A_CARRY": {
            "spec": "C3/C4 frozen", "gate_dosya": "CARRY_FORWARD_GATE.yaml",
            **carry},
        "ENGINE_B_PLAIN_MOMENTUM": {
            "spec": "C7 frozen", "gate_dosya": "C7_GATE_PLAIN.yaml", **mom},
        "zincir_butunlugu": zincirler,
        "not": "PASS otomatik LIVE yetkisi DEGILDIR.",
    }
    json.dump(durum, open(DURUM, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False, default=str)
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c8.jsonl")
    if not any(k.deney_id == "C8-GATE-SNAPSHOT" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C8-GATE-SNAPSHOT", aile="Production Freeze",
            ekonomik_gerekce="İlk birleşik kapı durumu anlık görüntüsü.",
            sembol_evreni=["A", "B"], zaman_dilimi="1d",
            sinyal_mantigi="donmuş gate değerlendirme",
            parametre_araligi={"kaynak": "config/*GATE*.yaml (donuk)"},
            maks_deneme_sayisi=1, egitim_donemi="n/a", oos_donemi="forward",
            walk_forward_plani="n/a", maliyet_modeli="n/a", benchmark="n/a",
            birincil_metrikler=["statu"], reddetme_kriterleri=["FAIL"],
            terfi_kriterleri=["n/a"], ek_alanlar={"mandat": "PRODUCTION_FREEZE"})
        defter.kaydet_deney(pre, 1,
                            {"A": carry.get("statu"),
                             "B": mom.get("statu")}, "PASS",
                            not_=f"A={carry.get('sonuc', carry.get('statu'))} "
                                 f"B={mom.get('statu')}")
    print("CARRY :", carry.get("sonuc", carry.get("statu")),
          "| detay:", {k: v for k, v in carry.items()
                       if k in ("gun", "olay", "kapsam")})
    print("MOMENT:", mom.get("statu"), "| gün=", mom.get("gun"),
          "event=", mom.get("event"))
    print(f"zincir: " +
          ", ".join(f"{k.split('/')[-1]}:{v['durum']}"
                    for k, v in zincirler.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
