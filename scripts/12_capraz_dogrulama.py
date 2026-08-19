"""ADIM 3 — Kaynaklar arası çapraz doğrulama.

Sapmalar SESSİZCE DÜZELTİLMEZ, HİZALANMAZ, ORTALAMASI ALINMAZ. Borsalar arası
gerçek fiyat farkı hata değil veridir.

Sapmalar ÜÇ KATEGORİYE ayrılır:

  **A. Küçük, rastgele dağılmış farklar** — normal borsa farkı. Likidite,
     emir defteri derinliği ve yerel arz/talep farklıdır.

  **B. Belirli tarihlerde kümelenen büyük sapmalar** — borsa kesintisi ya da
     olay şüphesi. Rastgele dağılım yerine belirli günlerde toplanır.

  **C. Sistematik sabit fark** — **EN TEHLİKELİSİ.** Sabit bir kayma ya da
     çarpan, veriye bakınca "makul" görünür ama her sonucu bozar. Format veya
     birim hatası şüphesi. Özel olarak aranır.

Çıktı:
    measurements/12_capraz_dogrulama.json
    reports/04_capraz_dogrulama.md

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\12_capraz_dogrulama.py
"""

from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from quant import config as konfig
from quant import logging_setup, provenance
from quant.dogrulama import yuzdelik

SCRIPT_ADI = "12_capraz_dogrulama"

# Kategori eşikleri (baz puan; 1 bps = %0,01)
BUYUK_SAPMA_BPS = 50.0        # bunun üstü "büyük" sayılır
KUMELENME_KAT = 3.0           # bir günün büyük sapması ortalamanın kaç katıysa küme
SISTEMATIK_MEDYAN_BPS = 5.0   # medyan mutlak sapma bunun üstündeyse sistematik şüphesi
SISTEMATIK_ISARET_ORANI = 0.90  # sapmaların bu oranı aynı yöndeyse sistematik


def _yukle(kok: Path, kaynak: str, piyasa: str, sembol: str, zd: str
           ) -> pd.DataFrame | None:
    y = kok / kaynak / piyasa / sembol / f"{zd}.parquet"
    if not y.is_file():
        return None
    return pd.read_parquet(y)


def karsilastir(a: pd.DataFrame, b: pd.DataFrame, ad_a: str, ad_b: str,
                log) -> dict[str, Any]:
    """İki kaynağın kesişen dönemindeki kapanış farklarını inceler."""
    ac = a[["acilis_zamani_ms", "kapanis", "hacim"]].rename(
        columns={"kapanis": "kapanis_a", "hacim": "hacim_a"})
    bc = b[["acilis_zamani_ms", "kapanis", "hacim"]].rename(
        columns={"kapanis": "kapanis_b", "hacim": "hacim_b"})
    # Geri doldurulmuş satırlar ayrı işaretlenir ama ÇIKARILMAZ.
    if "geri_doldurulmus" in a.columns:
        ac["geri_a"] = a["geri_doldurulmus"].to_numpy()
    if "geri_doldurulmus" in b.columns:
        bc["geri_b"] = b["geri_doldurulmus"].to_numpy()

    m = ac.merge(bc, on="acilis_zamani_ms", how="inner")
    if m.empty:
        return {"kesisen_mum": 0, "not": "kesişen dönem yok"}

    m["zaman_utc"] = pd.to_datetime(m["acilis_zamani_ms"], unit="ms", utc=True)
    # Sapma baz puan cinsinden, YÖNLÜ (işaret korunur — sistematik farkı görmek için)
    orta = (m["kapanis_a"] + m["kapanis_b"]) / 2
    m["sapma_bps"] = (m["kapanis_a"] - m["kapanis_b"]) / orta * 10_000
    m["mutlak_bps"] = m["sapma_bps"].abs()

    sapmalar = m["sapma_bps"].to_numpy()
    mutlak = m["mutlak_bps"].to_numpy()

    # ---------- KATEGORİ C: SİSTEMATİK SABİT FARK ----------
    # İki imza aranır:
    #   1. Sapmaların ezici çoğunluğu AYNI YÖNDE (sabit kayma)
    #   2. İki serinin ORANI neredeyse sabit (sabit çarpan)
    pozitif_oran = float((sapmalar > 0).mean())
    ayni_yon_orani = max(pozitif_oran, 1 - pozitif_oran)
    medyan_yonlu = float(np.median(sapmalar))
    medyan_mutlak = float(np.median(mutlak))

    oran = m["kapanis_a"] / m["kapanis_b"]
    oran_medyan = float(oran.median())
    oran_degisim_katsayisi = float(oran.std() / abs(oran.mean())) if len(oran) > 1 else 0.0

    sistematik_kayma = (ayni_yon_orani >= SISTEMATIK_ISARET_ORANI
                        and medyan_mutlak >= SISTEMATIK_MEDYAN_BPS)
    # Sabit çarpan: oran 1'den belirgin uzak ve neredeyse hiç değişmiyor
    sabit_carpan = (abs(oran_medyan - 1.0) > 0.001
                    and oran_degisim_katsayisi < 0.01)

    sistematik = {
        "supheli": bool(sistematik_kayma or sabit_carpan),
        "ayni_yon_orani": round(ayni_yon_orani, 4),
        "medyan_yonlu_bps": round(medyan_yonlu, 4),
        "medyan_mutlak_bps": round(medyan_mutlak, 4),
        "oran_medyani": round(oran_medyan, 8),
        "oran_degisim_katsayisi": round(oran_degisim_katsayisi, 6),
        "sabit_kayma_supheli": bool(sistematik_kayma),
        "sabit_carpan_supheli": bool(sabit_carpan),
        "yorum": None,
    }
    if sabit_carpan:
        sistematik["yorum"] = (
            f"İki serinin oranı neredeyse sabit ({oran_medyan:.6f}, değişim "
            f"katsayısı {oran_degisim_katsayisi:.2e}). Bu, piyasa farkı değil "
            "BİRİM veya ÖLÇEK farkıdır — format hatası şüphesi.")
    elif sistematik_kayma:
        sistematik["yorum"] = (
            f"Sapmaların %{ayni_yon_orani * 100:.1f}'i aynı yönde ve medyan "
            f"mutlak sapma {medyan_mutlak:.2f} bps. Bir borsanın sürekli "
            "diğerinden pahalı/ucuz olması mümkündür ama bu oran, sistematik "
            "bir kaymaya da işaret edebilir.")

    # ---------- KATEGORİ B: TARİHTE KÜMELENME ----------
    m["gun"] = m["zaman_utc"].dt.strftime("%Y-%m-%d")
    buyuk = m[m["mutlak_bps"] >= BUYUK_SAPMA_BPS]
    gunluk_buyuk = buyuk.groupby("gun").size().sort_values(ascending=False)
    gunluk_toplam = m.groupby("gun").size()
    ortalama_gunluk_buyuk = float(gunluk_buyuk.mean()) if len(gunluk_buyuk) else 0.0

    kumeler = []
    for gun, adet in gunluk_buyuk.head(30).items():
        toplam = int(gunluk_toplam.get(gun, 0))
        if (ortalama_gunluk_buyuk > 0 and adet >= ortalama_gunluk_buyuk * KUMELENME_KAT
                and adet >= 3):
            g = buyuk[buyuk["gun"] == gun]
            kumeler.append({
                "gun": str(gun),
                "buyuk_sapma_adedi": int(adet),
                "o_gunku_mum": toplam,
                "oran": round(adet / max(1, toplam), 4),
                "medyan_sapma_bps": round(float(g["sapma_bps"].median()), 2),
                "maks_mutlak_bps": round(float(g["mutlak_bps"].max()), 2),
            })

    # ---------- KATEGORİ A: RASTGELE KÜÇÜK FARKLAR ----------
    kucuk = m[m["mutlak_bps"] < BUYUK_SAPMA_BPS]

    dagilim = {
        f"p{p:g}": yuzdelik(mutlak.tolist(), p)
        for p in (50, 75, 90, 95, 99, 99.9)
    }

    # Geri doldurulmuş dönemde sapma AYRI raporlanır
    geri_ayrinti = None
    if "geri_a" in m.columns or "geri_b" in m.columns:
        maske = np.zeros(len(m), dtype=bool)
        if "geri_a" in m.columns:
            maske |= m["geri_a"].fillna(False).to_numpy()
        if "geri_b" in m.columns:
            maske |= m["geri_b"].fillna(False).to_numpy()
        if maske.any():
            geri_ayrinti = {
                "mum": int(maske.sum()),
                "medyan_mutlak_bps": round(float(np.median(mutlak[maske])), 3),
                "normal_donem_medyan_bps": (
                    round(float(np.median(mutlak[~maske])), 3)
                    if (~maske).any() else None),
                "not": ("Geri doldurulmuş dönem AYRI ölçüldü; ortalamaya "
                        "karıştırılmadı."),
            }

    return {
        "kesisen_mum": int(len(m)),
        "kesisen_ilk_utc": str(m["zaman_utc"].min()),
        "kesisen_son_utc": str(m["zaman_utc"].max()),
        "mutlak_sapma_bps_dagilimi": dagilim,
        "ortalama_mutlak_bps": round(float(mutlak.mean()), 4),
        "kategori_a_kucuk_rastgele": {
            "mum": int(len(kucuk)),
            "oran": round(len(kucuk) / len(m), 6),
            "medyan_bps": round(float(kucuk["mutlak_bps"].median()), 4)
            if len(kucuk) else None,
            "yorum": "Normal borsa farkı: likidite ve yerel arz/talep farklıdır.",
        },
        "kategori_b_kumelenme": {
            "buyuk_sapma_esigi_bps": BUYUK_SAPMA_BPS,
            "buyuk_sapma_mum": int(len(buyuk)),
            "buyuk_sapma_orani": round(len(buyuk) / len(m), 6),
            "kume_sayisi": len(kumeler),
            "kumeler": kumeler[:15],
            "yorum": ("Belirli günlerde toplanan büyük sapmalar borsa kesintisi "
                      "veya olay şüphesidir; rastgele dağılmış farklardan "
                      "ayrılmalıdır."),
        },
        "kategori_c_sistematik": sistematik,
        "geri_doldurulmus_donem": geri_ayrinti,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zaman-dilimi", nargs="*", default=["1h", "1d"])
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kok = cfg.yol("islenmis_veri")

    # Kaynakların kendi sembol yazımları farklı; kanonik sembolle eşleştir.
    kaynak_sembol = {"binance": ["BTCUSDT", "ETHUSDT"],
                     "kucoin": ["BTCUSDT", "ETHUSDT"],
                     "gateio": ["BTC_USDT", "ETH_USDT"]}
    kanonik = {"BTCUSDT": "BTCUSDT", "ETHUSDT": "ETHUSDT",
               "BTC_USDT": "BTCUSDT", "ETH_USDT": "ETHUSDT"}

    sonuclar: dict[str, Any] = {}
    log.info("=" * 78)
    log.info("ÇAPRAZ DOĞRULAMA — sapmalar düzeltilmez, kategorilere ayrılır")
    log.info("=" * 78)

    for piyasa in ("spot", "usdt_vadeli"):
        for kan_sem in ("BTCUSDT", "ETHUSDT"):
            for zd in args.zaman_dilimi:
                yuklu: dict[str, pd.DataFrame] = {}
                for kaynak, semboller in kaynak_sembol.items():
                    for s in semboller:
                        if kanonik[s] != kan_sem:
                            continue
                        df = _yukle(kok, kaynak, piyasa, s, zd)
                        if df is not None and not df.empty:
                            yuklu[kaynak] = df
                if len(yuklu) < 2:
                    continue
                for a, b in combinations(sorted(yuklu), 2):
                    etiket = f"{piyasa}|{kan_sem}|{zd}|{a}-vs-{b}"
                    r = karsilastir(yuklu[a], yuklu[b], a, b, log)
                    sonuclar[etiket] = r
                    if r.get("kesisen_mum", 0) == 0:
                        continue
                    sis = r["kategori_c_sistematik"]
                    log.info("  %-46s kesişen=%6d  medyan|Δ|=%6.2f bps  "
                             "büyük=%5d  küme=%2d  sistematik=%s",
                             etiket, r["kesisen_mum"],
                             r["mutlak_sapma_bps_dagilimi"]["p50"],
                             r["kategori_b_kumelenme"]["buyuk_sapma_mum"],
                             r["kategori_b_kumelenme"]["kume_sayisi"],
                             "ŞÜPHELİ" if sis["supheli"] else "yok")
                    if sis["supheli"]:
                        log.error("    KATEGORİ C: %s", sis["yorum"])

    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "zaman_dilimleri": args.zaman_dilimi,
        "esikler": {
            "buyuk_sapma_bps": BUYUK_SAPMA_BPS,
            "kumelenme_kat": KUMELENME_KAT,
            "sistematik_medyan_bps": SISTEMATIK_MEDYAN_BPS,
            "sistematik_isaret_orani": SISTEMATIK_ISARET_ORANI,
        },
        "cift_sayisi": len(sonuclar),
        "sistematik_supheli": [a for a, v in sonuclar.items()
                               if v.get("kategori_c_sistematik", {}).get("supheli")],
        "karsilastirmalar": sonuclar,
    }
    hedef = cfg.yol("olcumler") / "12_capraz_dogrulama.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Kaynaklar arası çapraz doğrulama",
        parametreler={"zaman_dilimleri": args.zaman_dilimi,
                      "esikler": ozet["esikler"], "tam_config": cfg.ham},
        cikti=hedef))

    log.info("=" * 78)
    log.info("%d çift karşılaştırıldı", len(sonuclar))
    if ozet["sistematik_supheli"]:
        log.error("SİSTEMATİK FARK ŞÜPHESİ olan %d çift: %s",
                  len(ozet["sistematik_supheli"]), ozet["sistematik_supheli"][:5])
    log.info("Ham sonuç: %s", hedef)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
