"""Dönüşüm sonrası otomatik sağlık kapıları.

`docs/sessiz_hata_kurallari.md` **K7**: dış kaynakların biçimi zamanla değişir.
S10 (Binance'in milisaniyeden mikrosaniyeye geçişi) **gözle** yakalandı — veri
2024-12'de bitiyordu, oysa 2026-07'ye kadar dosya indirilmişti. Bu modül o
kontrolü **otomatik kapıya** çevirir; bir daha gözle fark etmeye bırakılmaz.

İki kapı:

  1. **Kapsam kapısı** — indirilen dosyaların kapsadığı dönem ile verinin
     fiilen kapsadığı dönem karşılaştırılır. Ayrıca beklenen mum sayısı
     hesaplanıp gerçekleşenle kıyaslanır.

  2. **Ölçek kapısı** — fiyat ve hacim sütunlarında **ani büyüklük sıçraması**
     aranır. Zaman damgasında birim değiştiyse fiyat/hacim tarafında da ölçek
     değişmiş olabilir (ondalık hassasiyet, taban/kote hacim). Piyasa bir günde
     iki katına çıkabilir; **bin katına çıkamaz.** Bin kat sıçrama piyasa
     hareketi değil, biçim değişikliğidir.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

ARALIK_MS = {"1m": 60_000, "5m": 300_000, "1h": 3_600_000, "1d": 86_400_000}

# Bir dönemden diğerine medyan büyüklük bu kattan fazla değişirse biçim
# değişikliğinden şüphelenilir. Piyasa hareketiyle karışmayacak kadar büyük
# seçildi: BTC'nin en sert günü bile 2 katı geçmedi.
OLCEK_SICRAMA_KATI = 50.0

# Fiyatın ortalama ondalık hane sayısı bu kadar değişirse biçim değişikliğinden
# şüphelenilir. Piyasa hareketi ondalık hassasiyeti değiştirmez; yalnızca veri
# kaynağı ya da işlem hattı değişince değişir.
HASSASIYET_SICRAMA_HANE = 2.0


def _donem_normalle(d: str) -> tuple[str, bool] | None:
    """Dönem etiketini ISO tarihe ve 'günlük mü' bayrağına çevirir.

    Tanınan biçimler:
        'YYYY-MM-DD' -> günlük dosya
        'YYYY-MM'    -> aylık dosya (Binance)
        'YYYYMM'     -> aylık dosya (Gate.io)

    Tanınmayan biçim None döner ve çağıran taraf bunu HATA sayar; sessizce
    tahmin edilmez.
    """
    import re
    d = str(d).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return d, True
    if re.fullmatch(r"\d{4}-\d{2}", d):
        return d + "-01", False
    if re.fullmatch(r"\d{6}", d):
        return f"{d[:4]}-{d[4:]}-01", False
    return None


def _ms_to_utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def kapsam_kapisi(df: pd.DataFrame, zd: str, donemler: list[str],
                  birimler: list[str]) -> dict[str, Any]:
    """İndirilen dönemler ile verinin fiili kapsamını karşılaştırır.

    `donemler`  : indirilen dosyaların dönem etiketleri ('2026-07', '2026-08-17')
    `birimler`  : her dosyanın birimi ('aylik' | 'gunluk')

    S10'un imzası tam olarak buydu: 108 aylık + 17 günlük dosya indirilmişti
    ama veri 2024-12'de bitiyordu. Kapı bunu yakalar.
    """
    if df.empty or not donemler:
        return {"gecti": False, "sebep": "veri veya dönem listesi boş"}

    fiili_ilk_ms = int(df["acilis_zamani_ms"].iloc[0])
    fiili_son_ms = int(df["acilis_zamani_ms"].iloc[-1])

    # --- indirilen dosyalardan BEKLENEN kapsam ---
    # Dönem etiketleri kaynağa göre farklı biçimde: Binance aylık 'YYYY-MM',
    # Binance/KuCoin günlük 'YYYY-MM-DD', Gate.io aylık 'YYYYMM'.
    # Uzunluk sezgisiyle tahmin ETMEK yerine biçim açıkça tanınır (K3).
    normal = [_donem_normalle(d) for d in donemler]
    if any(n is None for n in normal):
        bilinmeyen = [d for d, n in zip(donemler, normal) if n is None]
        return {"gecti": False,
                "sebep": f"tanınmayan dönem etiketi biçimi: {bilinmeyen[:3]}"}
    normal.sort()
    en_erken, en_erken_gunluk = normal[0]
    en_gec, en_gec_gunluk = normal[-1]

    bek_ilk = pd.Timestamp(en_erken, tz="UTC")
    if en_gec_gunluk:
        bek_son = pd.Timestamp(en_gec, tz="UTC") + pd.Timedelta(days=1)
    else:
        bek_son = (pd.Timestamp(en_gec, tz="UTC")
                   + pd.offsets.MonthEnd(1) + pd.Timedelta(days=1))

    fiili_ilk = pd.Timestamp(fiili_ilk_ms, unit="ms", tz="UTC")
    fiili_son = pd.Timestamp(fiili_son_ms, unit="ms", tz="UTC")

    # Toleranslar: ilk dosya ayın ortasında başlayabilir (sembolün listelenme
    # tarihi), son mum ise son günün son mumu olur.
    aralik = ARALIK_MS.get(zd, 3_600_000)
    bas_sapma_gun = (fiili_ilk - bek_ilk).total_seconds() / 86400
    son_sapma_gun = (bek_son - fiili_son).total_seconds() / 86400

    # SON tarafı katı: veri, indirilen son dönemin sonuna yakın bitmeli.
    # 3 günden fazla erken bitiyorsa bir şey ters demektir (S10'un imzası).
    son_tolerans_gun = 3.0
    son_ok = son_sapma_gun <= son_tolerans_gun

    # --- beklenen mum sayısı ---
    kapsanan_ms = fiili_son_ms - fiili_ilk_ms
    beklenen_mum = int(kapsanan_ms // aralik) + 1
    fiili_mum = int(len(df))
    kapsama_orani = fiili_mum / beklenen_mum if beklenen_mum else 0.0

    return {
        "gecti": bool(son_ok),
        "beklenen_ilk_utc": bek_ilk.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "beklenen_son_utc": bek_son.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fiili_ilk_utc": _ms_to_utc(fiili_ilk_ms),
        "fiili_son_utc": _ms_to_utc(fiili_son_ms),
        "baslangic_sapmasi_gun": round(bas_sapma_gun, 2),
        "bitis_sapmasi_gun": round(son_sapma_gun, 2),
        "bitis_tolerans_gun": son_tolerans_gun,
        "indirilen_dosya": len(donemler),
        "en_gec_donem": en_gec,
        "beklenen_mum_araliktan": beklenen_mum,
        "fiili_mum": fiili_mum,
        "kapsama_orani": round(kapsama_orani, 6),
        "sebep": None if son_ok else (
            f"Veri {_ms_to_utc(fiili_son_ms)} tarihinde bitiyor ama en geç "
            f"indirilen dönem {en_gec}. Aradaki fark {son_sapma_gun:.1f} gün. "
            "Bu, dosyaların bir kısmının okunamadığına ya da biçim "
            "değişikliğine işaret eder (bkz. S10)."),
    }


def olcek_kapisi(df: pd.DataFrame, sutunlar: tuple[str, ...] =
                 ("acilis", "yuksek", "dusuk", "kapanis", "hacim")
                 ) -> dict[str, Any]:
    """Fiyat/hacim sütunlarında ani büyüklük sıçraması arar.

    Yöntem: her sütun ay ay gruplanır, ayın medyanı alınır ve ardışık ayların
    medyan oranına bakılır. Oran `OLCEK_SICRAMA_KATI` katını aşarsa biçim
    değişikliğinden şüphelenilir.

    Neden medyan: tek bir uç değer (flash crash, hatalı tick) ortalamayı
    kaydırır, medyanı kaydırmaz. Aranan şey tek bir satır değil, **tüm
    sütunun ölçeğinin** değişmesi.
    """
    if df.empty:
        return {"gecti": True, "sicramalar": [], "not": "veri yok"}

    g = df.copy()
    g["_ay"] = pd.to_datetime(g["acilis_zamani_ms"], unit="ms", utc=True
                              ).dt.strftime("%Y-%m")

    sicramalar: list[dict[str, Any]] = []
    aylik_medyanlar: dict[str, dict[str, float]] = {}

    for s in sutunlar:
        if s not in g.columns:
            continue
        # Sıfır ve negatifler oran hesabını bozar; medyan için pozitifler alınır.
        pozitif = g[g[s] > 0]
        if pozitif.empty:
            continue
        med = pozitif.groupby("_ay")[s].median().sort_index()
        aylik_medyanlar[s] = {k: float(v) for k, v in med.items()}
        if len(med) < 2:
            continue
        oran = med / med.shift(1)
        for ay, o in oran.dropna().items():
            if o >= OLCEK_SICRAMA_KATI or o <= 1.0 / OLCEK_SICRAMA_KATI:
                onceki_ay = med.index[med.index.get_loc(ay) - 1]
                sicramalar.append({
                    "sutun": s,
                    "ay": str(ay),
                    "onceki_ay": str(onceki_ay),
                    "onceki_medyan": float(med.loc[onceki_ay]),
                    "medyan": float(med.loc[ay]),
                    "oran": round(float(o), 4),
                    "yorum": ("Ölçek sıçraması. Piyasa hareketi bu büyüklükte "
                              "olamaz; birim/taban değişikliği şüphesi."),
                })

    # --- İkinci dedektör: ONDALIK HASSASİYET değişimi ---
    # Büyüklük oranı, ölçek değişimini her zaman yakalamaz: aynı süreksizlik
    # BTC'de 15 kat, ETH'de 77 kat çıktı ve yalnızca ikincisi eşiği aştı.
    # Ondalık hane sayısındaki sıçrama ise ÇOK daha temiz bir sinyaldir —
    # piyasa hareketinin ondalık hassasiyetle hiçbir ilgisi yoktur.
    hassasiyet_sicramalari: list[dict[str, Any]] = []
    for s in ("acilis", "kapanis"):
        if s not in g.columns:
            continue
        hane = (g[s].astype(str).str.split(".").str[1].str.len().fillna(0))
        med = hane.groupby(g["_ay"]).mean().sort_index()
        if len(med) < 2:
            continue
        fark = med.diff()
        for ay, f in fark.dropna().items():
            if abs(f) >= HASSASIYET_SICRAMA_HANE:
                onceki_ay = med.index[med.index.get_loc(ay) - 1]
                hassasiyet_sicramalari.append({
                    "sutun": s,
                    "ay": str(ay),
                    "onceki_ay": str(onceki_ay),
                    "onceki_ortalama_hane": round(float(med.loc[onceki_ay]), 2),
                    "ortalama_hane": round(float(med.loc[ay]), 2),
                    "fark_hane": round(float(f), 2),
                    "yorum": ("Ondalık hassasiyet sıçraması. Fiyatın ondalık "
                              "hane sayısı piyasa hareketiyle değişmez; bu, "
                              "verinin farklı bir kaynaktan/işlem hattından "
                              "geldiğine işaret eder."),
                })

    return {
        "gecti": not (sicramalar or hassasiyet_sicramalari),
        "esik_kat": OLCEK_SICRAMA_KATI,
        "esik_hane": HASSASIYET_SICRAMA_HANE,
        "sicrama_sayisi": len(sicramalar),
        "sicramalar": sicramalar[:20],
        "hassasiyet_sicrama_sayisi": len(hassasiyet_sicramalari),
        "hassasiyet_sicramalari": hassasiyet_sicramalari[:20],
        "aylik_medyan_ornegi": {
            s: dict(list(v.items())[:3] + list(v.items())[-3:])
            for s, v in aylik_medyanlar.items()
        },
    }
