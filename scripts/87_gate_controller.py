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
from quant.v2 import motor_spec as ms
from quant.v2 import prereg as pr
from quant.v2 import yurutme as yur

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


def _kitap(o):
    """Kanıt satırındaki seçim listesi.

    S1: bu modül `o["long_book"]` okuyordu; kolektörler (80/85)
    `long_book_capped_equal` yazıyor -> KeyError. Diğer tüketiciler (95, 99,
    100) fallback ile yamalanmış, KARAR VEREN bu modül atlanmıştı. Hata
    `min_calendar_days` erken dönüşünce maskeleniyordu: kanıtın tamamlandığı
    gün, yani kapının ilk kez gerçekten çalışacağı anda patlayacaktı.
    """
    return o.get("long_book_capped_equal") or o.get("long_book") or []


def _slot_an(o):
    try:
        return datetime.strptime(o["slot_utc"], "%Y-%m-%dT%H").replace(
            tzinfo=timezone.utc)
    except Exception:
        return None


def _rebalans_olaylari(satirlar, rebal_gun):
    """Saatlik slot akışından spec'in rebalans takvimini türetir.

    S3: `min_rebalance_events` eşiği C7 spec'inin `rebal_gun: 7`'sini varsayar
    (>=4 olay ~ 28 gün). Controller `len(slotlar)` sayıyordu; bunlar SAATLİK
    slotlar olduğu için eşik 4 SAATTE doluyordu. Ayrıca her saatlik satır
    bağımsız gözlem sayıldığından aynı gün 24 kez ağırlıklanıyordu.

    Her rebalans kovasının ilk satırı = o rebalansın seçim anı.
    """
    tarihli = [(a, o) for a, o in ((_slot_an(o), o) for o in satirlar) if a]
    if not tarihli:
        return []
    tarihli.sort(key=lambda p: p[0])
    t0 = tarihli[0][0].date()
    kovalar = {}
    for a, o in tarihli:
        kovalar.setdefault((a.date() - t0).days // max(1, int(rebal_gun)), o)
    return [kovalar[k] for k in sorted(kovalar)]


def momentum_degerlendir(gate, rebal_gun=7):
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
    # Kolektör ölçemediği gözlemi `gecerli: false` olarak yazar (fail-closed).
    # Bunlar zincirde durur ama KANIT SAYILMAZ.
    ham_satir = len(satirlar)
    satirlar = [o for o in satirlar if o.get("gecerli", True)]
    gecersiz = ham_satir - len(satirlar)
    if not satirlar:
        return {"statu": "INSUFFICIENT_EVIDENCE", "gecersiz_satir": gecersiz,
                "neden": "geçerli gözlem yok"}

    slotlar = sorted({o["slot_utc"] for o in satirlar})
    gunler = len({s[:10] for s in slotlar})
    # Kolektör rebalans takvimini artık kendisi kaydediyor (`rebalans: true`).
    # Kayıtlı takvim varsa o kullanılır; yoksa slot akışından türetilir.
    kayitli = [o for o in satirlar if o.get("rebalans") is True]
    olaylar = kayitli if kayitli else _rebalans_olaylari(satirlar, rebal_gun)

    # Donmuş eşiklerden shadow verisiyle ÖLÇÜLEMEYENLER. Bunlar sessizce
    # atlanamaz (K1). Eşikler DEĞİŞTİRİLMEZ; ölçülemeyen bir eşik varken
    # statü PASS olamaz (fail-closed).
    # Fill gerektiren eşikler artık sabit bir "ölçülemez" listesinden değil,
    # YÜRÜTME KANITINDAN türetilir (testnet mirror ledger'ı). Testnet açıldıkça
    # bu liste kendiliğinden kısalır; açılmadıkça kısalmaz.
    yd = yur.durum()
    olculemeyen = {}
    if not yd["maliyet"]["gecerli"]:
        olculemeyen["cost_calibration_max_mult_of_base"] = (
            yd["maliyet"].get("neden") or "maliyet kalibrasyonu yok")
    if not yd["mutabakat"]["gecerli"]:
        olculemeyen["recon_tol_per_event_frac"] = (
            yd["mutabakat"].get("neden") or "mutabakat kaydı yok")
    olculemeyen["max_model_vs_forward_deviation_pp"] = \
        "modelin ileri-getiri serisi üretilmiyor"
    # `benchmark_relative_floor` C7 dosyasında muğlak yorumlanmıştı
    # ("EW-passive forward getirisi katkisi"). Aynı sürüm ailesindeki
    # C6_GATE_HA.yaml aynı eşiği açıkça tanımlıyor:
    #   "EW-passive forward getirinin en az %80'i"
    # Bu tanım uygulanır; eşik DEĞİŞTİRİLMEDİ.
    olculemeyen = {k: v for k, v in olculemeyen.items() if k in t}

    if gunler < t["min_calendar_days"] or \
            len(olaylar) < t["min_rebalance_events"]:
        return {"statu": "COLLECTING" if gunler > 0 else "INSUFFICIENT_EVIDENCE",
                "gun": gunler, "slot": len(slotlar),
                "rebalans_olayi": len(olaylar),
                "gerekli_gun": t["min_calendar_days"],
                "gerekli_rebalans_olayi": t["min_rebalance_events"],
                "olculemeyen_esikler": olculemeyen,
                "neden": "kapsam yetersiz"}

    # --- bayatlık: eşik tanımlıydı ama hiç değerlendirilmiyordu (TK-1) ----
    anlar = sorted(a for a in (_slot_an(o) for o in satirlar) if a)
    max_bosluk = max(((anlar[i + 1] - anlar[i]).total_seconds() / 3600.0
                      for i in range(len(anlar) - 1)), default=0.0)
    if "max_stale_gap_hours" in t and max_bosluk > t["max_stale_gap_hours"]:
        return {"statu": "INSUFFICIENT_EVIDENCE",
                "gun": gunler, "rebalans_olayi": len(olaylar),
                "max_bosluk_saat": round(max_bosluk, 1),
                "izin_verilen_bosluk_saat": t["max_stale_gap_hours"],
                "olculemeyen_esikler": olculemeyen,
                "neden": "kanıt zincirinde eşik üstü boşluk"}

    # --- ileriye dönük değerlendirme: REBALANS BAŞINA bir gözlem ---------
    import ccxt
    ex = ccxt.binance({"enableRateLimit": True})
    # S2 kalıntısı: evren artık ikinci bir sabit-kodlu listeden değil, kanıt
    # satırının kendi skorladığı sembollerden türetilir.
    evren = sorted({s_ for o in satirlar for s_ in (o.get("puanlar") or {})}) \
        or list(RM_UNIVERSE)
    evren_serileri = {mk: gunluk_kapanis_cache(ex, mk, 60) for mk in evren}

    def kapanis(seri, ts):
        uyan = [c for z, c in seri if z <= ts]
        return uyan[-1] if uyan else None

    def olgun(seri, ts):
        """Serinin ts'i FİİLEN kapsayıp kapsamadığı.

        K1: `kapanis()` ts geleceğe düşünce sessizce en son fiyatı döndürür;
        bu, vadesi dolmamış bir tutma penceresi için %0 getiri UYDURUR.
        Vadesi dolmamış olay değerlendirmeye alınmaz, sayılır.
        """
        return bool(seri) and max(z for z, _ in seri) >= ts

    secim_degerleri = []
    kitap_getirileri = []
    ew_getirileri = []
    varlik_kar = {}
    eksik_veri = 0
    olgunlasmamis = 0
    esit_agirlik_dusus = 0
    for o in olaylar:
        a0 = _slot_an(o)
        kitap_sembolleri = _kitap(o)
        if a0 is None or not kitap_sembolleri:
            eksik_veri += 1
            continue
        ts0 = int(np.datetime64(a0.date(), "ms").astype("int64"))
        ts1 = ts0 + int(rebal_gun) * 86_400_000
        ilgili = set(kitap_sembolleri) | set(evren)
        if not all(olgun(evren_serileri.get(s_, []), ts1) for s_ in ilgili):
            olgunlasmamis += 1
            continue
        p0s = [kapanis(evren_serileri.get(s_, []), ts0)
               for s_ in kitap_sembolleri]
        p1s = [kapanis(evren_serileri.get(s_, []), ts1)
               for s_ in kitap_sembolleri]
        ew_p0 = [kapanis(evren_serileri.get(s_, []), ts0) for s_ in evren]
        ew_p1 = [kapanis(evren_serileri.get(s_, []), ts1) for s_ in evren]
        if any(x is None for x in p0s + p1s + ew_p0 + ew_p1):
            eksik_veri += 1
            continue
        tekil = [b / a - 1.0 for a, b in zip(p0s, p1s)]
        # Ağırlık: doğrulanmış koşu (79.ha_kosu) açgözlü tavan doldurma
        # kullanır (0.35/0.35/0.30), EŞİT AĞIRLIK DEĞİL. Kolektör bunu satıra
        # yazar; yazmamışsa eşit ağırlığa düşülür ve bu durum sayılır.
        agir = o.get("agirliklar") or {}
        if agir and all(s_ in agir for s_ in kitap_sembolleri):
            w = [float(agir[s_]) for s_ in kitap_sembolleri]
        else:
            w = [1.0 / len(tekil)] * len(tekil)
            esit_agirlik_dusus += 1
        tw = sum(w) or 1.0
        kitap = float(sum(wi * ri for wi, ri in zip(w, tekil)) / tw)
        ew = float(np.mean([b / a - 1.0 for a, b in zip(ew_p0, ew_p1)]))
        secim_degerleri.append((kitap - ew) * 100.0)
        kitap_getirileri.append(kitap)
        ew_getirileri.append(ew)
        for s_, r_, wi in zip(kitap_sembolleri, tekil, w):
            varlik_kar[s_] = varlik_kar.get(s_, 0.0) + r_ * wi / tw

    ort_secim = float(np.mean(secim_degerleri)) if secim_degerleri else None
    ort_kitap = float(np.mean(kitap_getirileri)) if kitap_getirileri else None

    # forward düşüş: rebalans zincirinin bileşik eğrisi
    dd_pct = None
    if kitap_getirileri:
        eq = np.cumprod([1.0 + r for r in kitap_getirileri])
        zirve = np.maximum.accumulate(eq)
        dd_pct = float(np.max((zirve - eq) / zirve) * 100.0)

    # S3b: sözleşme kriteri "top3 varlık KÂR PAYI >= %50" bir kâr payıdır.
    # Controller bunu SEÇİM FREKANSI olarak uyguluyordu; top-3 seçen bir
    # strateji için frekans konsantrasyonu yapısal olarak ~%100 çıkar, yani
    # kapı kriterle ilgisiz bir sebeple FAIL verirdi.
    pozitif = {s_: v for s_, v in varlik_kar.items() if v > 0}
    toplam_kar = sum(pozitif.values())
    top3_kar_payi = (sum(sorted(pozitif.values(), reverse=True)[:3])
                     / toplam_kar * 100.0) if toplam_kar > 0 else None

    ort_ew = float(np.mean(ew_getirileri)) if ew_getirileri else None

    # --- model sapması: donmuş C7 tahmini vs gerçekleşen ------------------
    model_sapma_yillik = model_sapma_pencere = model_secim_yillik = None
    try:
        _c7 = json.load(open(os.path.join(KOK, "measurements",
                                          "campaign7.json"), encoding="utf-8"))
        model_secim_yillik = (_c7["PLAIN"]["oos_cagr_pct"]
                              - _c7["EW_PASSIVE"]["oos_cagr_pct"])
        if ort_secim is not None and kitap_getirileri:
            _yil_kat = 365.0 / (rebal_gun * len(kitap_getirileri))
            _gerc_pencere = ort_secim * len(kitap_getirileri)
            _gerc_yillik = _gerc_pencere * _yil_kat
            model_sapma_yillik = abs(model_secim_yillik - _gerc_yillik)
            model_sapma_pencere = abs(model_secim_yillik / _yil_kat
                                      - _gerc_pencere)
    except Exception:
        pass
    zemin = t.get("benchmark_relative_floor")
    kontroller = {
        "OOS_net>0": None if ort_kitap is None else ort_kitap > 0,
        "OOS_net>EW_passive": None if ort_secim is None else ort_secim > 0,
        "benchmark_relative_floor":
            None if (ort_kitap is None or ort_ew is None or zemin is None)
            else ort_kitap >= float(zemin) * ort_ew,
        "top3_kar_payi<%50":
            None if top3_kar_payi is None
            else top3_kar_payi < t["max_top3_concentration_pct"],
        "forward_DD<=esik":
            None if dd_pct is None
            else dd_pct <= t["max_forward_drawdown_pct"],
        "bayatlik_ok": max_bosluk <= t.get("max_stale_gap_hours", float("inf")),
    }
    basarisiz = [k for k, v in kontroller.items() if v is False]
    olculemez = [k for k, v in kontroller.items() if v is None]

    if basarisiz:
        statu = "FAIL"
    elif olculemez or olculemeyen:
        statu = "INSUFFICIENT_EVIDENCE"
    else:
        statu = "PASS"

    return {"statu": statu,
            "gun": gunler, "slot": len(slotlar),
            "rebalans_olayi": len(olaylar),
            "degerlendirilen_olay": len(kitap_getirileri),
            "ortalama_rebalans_secim_degeri_pp": ort_secim,
            "ortalama_rebalans_kitap_getirisi": ort_kitap,
            "ortalama_rebalans_ew_getirisi": ort_ew,
            "model_beklenen_secim_yillik_pp": model_secim_yillik,
            "model_sapma_yillik_pp": model_sapma_yillik,
            "model_sapma_pencere_pp": model_sapma_pencere,
            "gecersiz_satir": gecersiz,
            "esit_agirliga_dusulen_olay": esit_agirlik_dusus,
            "forward_dd_pct": dd_pct,
            "top3_kar_payi_pct": (None if top3_kar_payi is None
                                  else round(top3_kar_payi, 1)),
            "max_bosluk_saat": round(max_bosluk, 1),
            "evren_boyutu": len(evren),
            "eksik_fiyat_olayi": eksik_veri,
            "olgunlasmamis_olay": olgunlasmamis,
            "kontroller": kontroller,
            "basarisiz_kontroller": basarisiz,
            "olculemeyen_kontroller": olculemez,
            "olculemeyen_esikler": olculemeyen,
            "yurutme_kaniti": yd,
            "cost_calibration": (
                "OLCULDU" if yd["maliyet"]["gecerli"]
                else "SIM_ASSUMED: " + str(yd["maliyet"].get("neden")))}


def main() -> int:
    # ---- bütünlük: engine fingerprint doğrula -----------------------------
    fp_yol = os.path.join(KOK, "measurements", "engine_fingerprints.json")
    fp_kayit = json.load(open(fp_yol, encoding="utf-8"))
    uyumsuz = []
    for ad, m in fp_kayit.items():
        # Kaynak listesi TEK YERDE (motor_spec); eskiden burada ayrıca sabit
        # kodluydu ve forward kolektörü kapsamıyordu.
        if ms.bilesik_sha(ad) != m["sha256_bilesik"]:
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
          "rebalans=", mom.get("rebalans_olayi"),
          "slot=", mom.get("slot"),
          "| ölçülemeyen eşik=", len(mom.get("olculemeyen_esikler") or {}))
    print(f"zincir: " +
          ", ".join(f"{k.split('/')[-1]}:{v['durum']}"
                    for k, v in zincirler.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
