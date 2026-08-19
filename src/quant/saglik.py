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
                  birimler: list[str], okunamayan: int = 0,
                  toplam_dosya: int | None = None) -> dict[str, Any]:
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

    # BAŞLANGIÇ tarafı da kapıdır. Yalnızca bitişe bakmak, serinin BAŞININ
    # kırpıldığı durumu kaçırıyordu: KuCoin vadeli 1d'de 782/1325 dosya
    # okunamamış, veri 2 yıl geç başlamıştı ve kapı GEÇMİŞTİ.
    bas_tolerans_gun = 35.0     # ilk dosya ayın ortasında başlayabilir
    bas_ok = bas_sapma_gun <= bas_tolerans_gun

    # Okunamayan dosya oranı ayrı bir kapıdır.
    toplam = toplam_dosya if toplam_dosya is not None else (len(donemler) + okunamayan)
    okunamayan_orani = okunamayan / max(1, toplam)
    okuma_ok = okunamayan_orani <= 0.01

    # --- beklenen mum sayısı ---
    kapsanan_ms = fiili_son_ms - fiili_ilk_ms
    beklenen_mum = int(kapsanan_ms // aralik) + 1
    fiili_mum = int(len(df))
    kapsama_orani = fiili_mum / beklenen_mum if beklenen_mum else 0.0

    sebepler = []
    if not son_ok:
        sebepler.append(
            f"Veri {_ms_to_utc(fiili_son_ms)} tarihinde bitiyor ama en geç "
            f"indirilen dönem {en_gec}; fark {son_sapma_gun:.1f} gün "
            "(bkz. S10).")
    if not bas_ok:
        sebepler.append(
            f"Veri {_ms_to_utc(fiili_ilk_ms)} tarihinde BAŞLIYOR ama en erken "
            f"indirilen dönem {en_erken}; fark {bas_sapma_gun:.1f} gün. "
            "Serinin başı kırpılmış olabilir.")
    if not okuma_ok:
        sebepler.append(
            f"Dosyaların %{okunamayan_orani * 100:.1f}'i okunamadı "
            f"({okunamayan}/{toplam}). Biçim değişikliği şüphesi (K7).")

    return {
        "gecti": bool(son_ok and bas_ok and okuma_ok),
        "baslangic_kapisi_gecti": bool(bas_ok),
        "bitis_kapisi_gecti": bool(son_ok),
        "okuma_kapisi_gecti": bool(okuma_ok),
        "okunamayan_dosya": int(okunamayan),
        "okunamayan_orani": round(okunamayan_orani, 6),
        "baslangic_tolerans_gun": bas_tolerans_gun,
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
        "sebep": " | ".join(sebepler) if sebepler else None,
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


# ---------------------------------------------------------------------------
#  Geri doldurma (backfill) tespiti
# ---------------------------------------------------------------------------

# Erken dönemde aranan süreksizlik imzası. Borsaların ilk aylarında veri
# genellikle başka bir kaynaktan geri doldurulur ve aynı üretim hattından
# gelmez. Bu, veriyi geçersiz kılmaz ama AYRI ELE ALINMASINI gerektirir.
GERI_DOLDURMA_ARAMA_ORANI = 0.30    # serinin ilk %30'unda aranır
GERI_DOLDURMA_MIN_BOSLUK_KAT = 5    # normal aralığın kaç katı boşluk şüpheli
GERI_DOLDURMA_MIN_SATIR = 20        # bundan az satırı kapsayan sınır gürültüdür
GERI_DOLDURMA_PENCERE = 60          # sınırın iki yanında karşılaştırılan satır


def geri_doldurma_tespit(df: pd.DataFrame, zd: str) -> dict[str, Any]:
    """Serinin erken döneminde 'farklı kaynak' sınırı arar.

    Üç bağımsız işaret birlikte değerlendirilir:

      1. **Zaman boşluğu** — normal mum aralığının katbekat üstünde bir atlama.
      2. **Ondalık hassasiyet değişimi** — fiyatın ondalık hane sayısı sıçrar.
      3. **Hacim ölçeği değişimi** — hacim medyanı katbekat değişir.

    Tek başına boşluk, borsanın kapalı olduğu anlamına da gelebilir. Boşluk
    ile birlikte hassasiyet veya ölçek değişimi varsa, bu **üretim hattı
    değişikliğidir**: sınırın öncesi başka bir yerden gelmiştir.

    Sınır bulunursa, öncesindeki satırlar "geri doldurulmuş" sayılır.
    """
    bos = {"tespit_edildi": False, "sinir_ms": None, "sinir_utc": None,
           "geri_doldurulmus_satir": 0, "isaretler": []}
    if df.empty or len(df) < 30:
        return bos

    aralik = ARALIK_MS.get(zd)
    if not aralik:
        return bos

    ms = df["acilis_zamani_ms"].to_numpy()
    arama_sonu = max(10, int(len(df) * GERI_DOLDURMA_ARAMA_ORANI))
    farklar = np.diff(ms[:arama_sonu])
    if len(farklar) == 0:
        return bos

    # TÜM aday boşluklar değerlendirilir, yalnızca en büyüğü değil.
    # Kaynak sınırı her zaman en büyük boşluk olmak zorunda değil; belirleyici
    # olan boşluğa BİÇİM DEĞİŞİKLİĞİNİN eşlik etmesidir.
    adaylar = [i for i, f in enumerate(farklar)
               if f >= aralik * GERI_DOLDURMA_MIN_BOSLUK_KAT]
    if not adaylar:
        return bos

    def hane(seri: pd.Series) -> float:
        return float(seri.astype(str).str.split(".").str[1].str.len()
                     .fillna(0).mean())

    def degerlendir(bosluk_i: int) -> dict[str, Any]:
        sinir_idx = bosluk_i + 1
        isaretler = [{
            "isaret": "zaman_boslugu",
            "bosluk_ms": int(farklar[bosluk_i]),
            "bosluk_gun": round(float(farklar[bosluk_i]) / 86_400_000, 2),
            "normal_aralik_ms": aralik,
            "kat": round(float(farklar[bosluk_i]) / aralik, 1),
        }]
        # Süreksizlik YEREL bir olaydır: sınırın hemen iki yanına bakılır.
        # Geniş pencere, ondalık ortalamasını seyreltip sinyali gizliyordu
        # (ETH 1d'de 268 satırlık pencere sıçramayı kaybediyordu).
        pencere = GERI_DOLDURMA_PENCERE
        once = df.iloc[max(0, sinir_idx - pencere):sinir_idx]
        sonra = df.iloc[sinir_idx:sinir_idx + pencere]
        if once.empty or sonra.empty:
            return {"sinir_idx": sinir_idx, "isaretler": isaretler, "bicim": False}

        for s_ in ("acilis", "kapanis"):
            if s_ not in df.columns:
                continue
            h1, h2 = hane(once[s_]), hane(sonra[s_])
            if abs(h2 - h1) >= HASSASIYET_SICRAMA_HANE:
                isaretler.append({"isaret": "ondalik_hassasiyet", "sutun": s_,
                                  "once_ortalama_hane": round(h1, 2),
                                  "sonra_ortalama_hane": round(h2, 2)})

        if "hacim" in df.columns:
            o1 = once[once["hacim"] > 0]["hacim"]
            o2 = sonra[sonra["hacim"] > 0]["hacim"]
            if len(o1) and len(o2):
                h1, h2 = float(o1.median()), float(o2.median())
                if h1 > 0 and h2 > 0:
                    oran = h2 / h1
                    if oran >= OLCEK_SICRAMA_KATI or oran <= 1 / OLCEK_SICRAMA_KATI:
                        isaretler.append({"isaret": "hacim_olcegi",
                                          "once_medyan": h1, "sonra_medyan": h2,
                                          "oran": round(oran, 6)})

        bicim = any(i["isaret"] != "zaman_boslugu" for i in isaretler)
        return {"sinir_idx": sinir_idx, "isaretler": isaretler, "bicim": bicim}

    degerlendirmeler = [degerlendir(i) for i in adaylar]
    # Biçim işareti taşıyan ve YETERLİ satır kapsayan adaylar
    gecerli = [d_ for d_ in degerlendirmeler
               if d_["bicim"] and d_["sinir_idx"] >= GERI_DOLDURMA_MIN_SATIR]

    if not gecerli:
        en_buyuk = max(degerlendirmeler, key=lambda d_: d_["sinir_idx"])
        return {**bos, "isaretler": en_buyuk["isaretler"],
                "aday_bosluk_sayisi": len(adaylar),
                "not": ("Erken dönemde boşluk var ama ona eşlik eden biçim "
                        "değişikliği yok (ya da çok az satırı kapsıyor); "
                        "geri doldurma sayılmadı — borsa kapalı olabilir.")}

    # Birden fazla geçerli aday varsa EN GEÇ olanı seçilir: geri doldurulmuş
    # bölge, son kaynak değişikliğine kadar uzanır.
    secilen = max(gecerli, key=lambda d_: d_["sinir_idx"])
    sinir_idx = secilen["sinir_idx"]
    sinir_ms = int(ms[sinir_idx])
    return {
        "tespit_edildi": True,
        "sinir_ms": sinir_ms,
        "sinir_utc": _ms_to_utc(sinir_ms),
        "geri_doldurulmus_satir": int(sinir_idx),
        "geri_doldurulmus_oran": round(sinir_idx / len(df), 6),
        "aday_bosluk_sayisi": len(adaylar),
        "gecerli_aday_sayisi": len(gecerli),
        "isaretler": secilen["isaretler"],
        "yorum": ("Sınırdan önceki satırlar farklı bir kaynaktan/üretim "
                  "hattından geri doldurulmuş görünüyor. Veri silinmedi; "
                  "`geri_doldurulmus` sütunuyla işaretlendi ve araştırmada "
                  "ayrı ele alınmalıdır."),
    }
