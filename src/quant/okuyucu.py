"""Ham arşiv dosyalarını okur ve KANONİK şemaya çevirir.

Bu modül, üç kaynağın birbirinden farklı biçimlerini tek bir şemada buluşturur.
Farklar `reports/01_veri_kaynaklari.md`'de canlı veriyle doğrulanmıştır ve
`config/config.yaml` içinde makinece okunabilir biçimde durur.

`docs/sessiz_hata_kurallari.md` gereği:

  * **K2 — zaman birimi VARSAYILMAZ.** Her kaynağın birimi config'den okunur ve
    okunan değerin makul bir tarihe denk geldiği FİİLEN doğrulanır. Saniye ile
    milisaniyeyi karıştırmak, veriyi 1970'e ya da 55000 yılına taşır ve
    sonrasında hiçbir kontrol bunu yakalayamaz.
  * **K3 — sütun sırası tesadüfe bırakılmaz.** Sıra config'den gelir; kod
    "üçüncü sütun kapanıştır" gibi bir varsayım yapmaz.
  * **K1 — boş dosya sessizce geçilmez.** Sıfır satırlı bir arşiv "sorun yok"
    değildir; ayrı bir durum olarak raporlanır.

KANONİK ŞEMA (tüm kaynaklar için aynı):

    acilis_zamani_ms   int64                epoch milisaniye, UTC
    acilis_zamani_utc  datetime64[ms, UTC]  aynı değerin okunabilir hâli
    acilis             float64
    yuksek             float64
    dusuk              float64
    kapanis            float64
    hacim              float64              TABAN varlık cinsinden (BTC, ETH)
    kaynak             string
    piyasa             string
    sembol             string               kanonik: BTCUSDT / ETHUSDT
    zaman_dilimi       string
"""

from __future__ import annotations

import gzip
import io
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

# Kanonik sembol adı: kaynakların kendi yazımları buraya indirgenir.
SEMBOL_ESLEME = {
    "BTC_USDT": "BTCUSDT", "ETH_USDT": "ETHUSDT",     # Gate.io
    "BTCUSDTM": "BTCUSDT", "ETHUSDTM": "ETHUSDT",     # KuCoin vadeli
}

KANONIK_SUTUNLAR = [
    "acilis_zamani_ms", "acilis_zamani_utc",
    "acilis", "yuksek", "dusuk", "kapanis", "hacim",
    "kaynak", "piyasa", "sembol", "zaman_dilimi",
]

# Makul tarih aralığı. Zaman birimi yanlış yorumlanırsa değer bu aralığın
# DIŞINA düşer ve hata fırlatılır — sessizce yanlış tarihli veri üretilmez.
EN_ERKEN_MS = 1_262_304_000_000    # 2010-01-01
EN_GEC_MS = 2_524_608_000_000      # 2050-01-01

# Birim tespiti için ham değer aralıkları. 2010–2050 penceresinde bu aralıklar
# ÇAKIŞMAZ, dolayısıyla tespit belirsiz değildir.
BIRIM_ARALIKLARI = {
    "saniye":      (EN_ERKEN_MS // 1000,        EN_GEC_MS // 1000),
    "milisaniye":  (EN_ERKEN_MS,                EN_GEC_MS),
    "mikrosaniye": (EN_ERKEN_MS * 1000,         EN_GEC_MS * 1000),
    "nanosaniye":  (EN_ERKEN_MS * 1_000_000,    EN_GEC_MS * 1_000_000),
}

BIRIM_CARPANI_MS = {
    "saniye": 1000, "milisaniye": 1, "mikrosaniye": 1 / 1000,
    "nanosaniye": 1 / 1_000_000,
}


class BicimHatasi(ValueError):
    """Ham dosya beklenen biçimde değil. Sessizce geçilmez."""


def _ham_metin(yol: Path) -> str:
    """Zip veya gzip arşivinden metni çıkarır. K5: kodlama açık."""
    if yol.suffix == ".zip":
        with zipfile.ZipFile(yol) as zf:
            adlar = zf.namelist()
            if not adlar:
                raise BicimHatasi(f"zip boş: {yol.name}")
            return zf.read(adlar[0]).decode("utf-8", errors="strict")
    if yol.name.endswith(".csv.gz"):
        return gzip.decompress(yol.read_bytes()).decode("utf-8", errors="strict")
    raise BicimHatasi(f"bilinmeyen arşiv türü: {yol.name}")


def _sayi_mi(alan: str) -> bool:
    try:
        float(alan)
        return True
    except ValueError:
        return False


def baslik_tespit(satirlar: list[str], beklenen: bool) -> tuple[bool, bool]:
    """Başlık satırını DOSYA BAZINDA tespit eder.

    Neden yapılandırmaya güvenilmiyor: Binance USDT vadeli arşivleri 2022-01'den
    itibaren CSV başlığı eklemiş; 2021-12 ve öncesi başlıksız. Tek bir
    `baslik_satiri` bayrağı, aynı kaynağın yarısını bozardı.

    Dönüş: (başlık_var, beklenenle_uyuşuyor_mu)
    """
    if not satirlar:
        return beklenen, True
    ilk_alan = satirlar[0].split(",")[0].strip()
    var = not _sayi_mi(ilk_alan)
    return var, (var == bool(beklenen))


def birim_tespit(ilk_deger: float, beklenen: str) -> tuple[str, bool]:
    """Zaman birimini BÜYÜKLÜKTEN tespit eder.

    Neden yapılandırmaya güvenilmiyor: Binance spot arşivleri 2025-01'den
    itibaren zaman damgalarını MİKROSANİYE'ye çevirmiş; 2024-12 ve öncesi
    milisaniye. Tek bir `zaman_birimi` değeri, aynı kaynağın son iki yılını
    56.000 yılına taşırdı.

    Dönüş: (tespit_edilen_birim, beklenenle_uyuşuyor_mu)
    """
    for birim, (alt, ust) in BIRIM_ARALIKLARI.items():
        if alt <= ilk_deger <= ust:
            return birim, (birim == beklenen)
    raise BicimHatasi(
        f"zaman damgası hiçbir bilinen birime uymuyor: {ilk_deger!r} "
        f"(2010–2050 penceresinde saniye/ms/µs/ns aralıklarının dışında)")


def _zaman_ms(seri: pd.Series, beklenen_birim: str, yol: Path
              ) -> tuple[pd.Series, dict[str, Any]]:
    """Zaman damgasını milisaniyeye çevirir; birimi tespit eder ve DOĞRULAR (K2)."""
    ham = pd.to_numeric(seri, errors="coerce")
    if ham.isna().any():
        raise BicimHatasi(f"zaman sütununda sayıya çevrilemeyen değer: {yol.name}")

    birim, uyusuyor = birim_tespit(float(ham.iloc[0]), beklenen_birim)
    carpan = BIRIM_CARPANI_MS[birim]
    ms = (ham * carpan).round().astype("int64")

    # K2: tespit doğru mu — sonucu FİİLEN sına.
    en_kucuk, en_buyuk = int(ms.min()), int(ms.max())
    if not (EN_ERKEN_MS <= en_kucuk and en_buyuk <= EN_GEC_MS):
        raise BicimHatasi(
            f"{yol.name}: zaman damgaları makul aralığın dışında "
            f"({pd.to_datetime(en_kucuk, unit='ms', utc=True)} .. "
            f"{pd.to_datetime(en_buyuk, unit='ms', utc=True)}); "
            f"tespit edilen birim {birim!r}")

    return ms, {"tespit_edilen_birim": birim,
                "yapilandirmadaki_birim": beklenen_birim,
                "uyusuyor": uyusuyor}


def oku(yol: Path, kaynak_cfg: dict[str, Any], etiketler: dict[str, str],
        rapor: dict[str, Any] | None = None) -> pd.DataFrame:
    """Tek bir ham arşiv dosyasını kanonik şemaya çevirir.

    `rapor` verilirse, dosya bazında tespit edilen başlık/birim bilgisi oraya
    yazılır. Bu bilgi sessizce yutulmaz; künyeye taşınır.
    """
    metin = _ham_metin(yol)
    satirlar = [s for s in metin.splitlines() if s.strip()]

    baslik_var, baslik_uyusuyor = baslik_tespit(
        satirlar, bool(kaynak_cfg.get("baslik_satiri")))
    if baslik_var:
        satirlar = satirlar[1:]
    if not satirlar:
        # K1: boş dosya "sorun yok" değildir.
        raise BicimHatasi(f"dosyada hiç veri satırı yok: {yol.name}")

    sutunlar = kaynak_cfg["sutunlar"]
    ayrilmis = [s.split(",") for s in satirlar]
    genislik = {len(x) for x in ayrilmis}
    if len(genislik) != 1:
        raise BicimHatasi(
            f"{yol.name}: satırların sütun sayısı tutarsız: {sorted(genislik)}")
    n = genislik.pop()
    eksik_sutunlar: list[str] = []
    if n < len(sutunlar):
        # Eksik olanlar SONDAKİ sütunlarsa veri okunabilir; eksik sütun NaN
        # olur ve durum KAYDA GEÇER. Bu, KuCoin vadeli 1d dosyalarında
        # gerçekleşti: başlık 6 sütun ilan ediyor ama 2025-02-21 öncesi veri
        # satırlarında hacim yok (5 alan). Başlık YALAN SÖYLÜYOR.
        eksik_sutunlar = sutunlar[n:]
        zorunlu = {"acilis", "yuksek", "dusuk", "kapanis"}
        if zorunlu & set(eksik_sutunlar):
            raise BicimHatasi(
                f"{yol.name}: {n} sütun var, ZORUNLU sütunlar eksik: "
                f"{sorted(zorunlu & set(eksik_sutunlar))}")
        ayrilmis = [x + [None] * (len(sutunlar) - n) for x in ayrilmis]
        n = len(sutunlar)

    df = pd.DataFrame(ayrilmis, columns=sutunlar + [f"_ek{i}" for i in
                                                    range(n - len(sutunlar))])

    # --- zaman ---
    zaman_sutunu = "acilis_ms" if "acilis_ms" in sutunlar else "zaman_s"
    ms, birim_bilgi = _zaman_ms(df[zaman_sutunu], kaynak_cfg["zaman_birimi"], yol)

    if rapor is not None:
        rapor["eksik_sutunlar"] = eksik_sutunlar
        rapor["baslik_var"] = baslik_var
        rapor["baslik_yapilandirmayla_uyusuyor"] = baslik_uyusuyor
        rapor.update(birim_bilgi)

    # --- fiyat/hacim ---
    hacim_sutunu = "taban_hacim" if "taban_hacim" in sutunlar else "hacim"
    cikti = pd.DataFrame({
        "acilis_zamani_ms": ms,
        "acilis_zamani_utc": pd.to_datetime(ms, unit="ms", utc=True),
        "acilis": pd.to_numeric(df["acilis"], errors="coerce"),
        "yuksek": pd.to_numeric(df["yuksek"], errors="coerce"),
        "dusuk": pd.to_numeric(df["dusuk"], errors="coerce"),
        "kapanis": pd.to_numeric(df["kapanis"], errors="coerce"),
        "hacim": pd.to_numeric(df[hacim_sutunu], errors="coerce"),
    })

    # --- ters kronolojik kaynakları düzelt (KuCoin) ---
    if kaynak_cfg.get("ters_kronolojik"):
        cikti = cikti.iloc[::-1].reset_index(drop=True)
    # Yapılandırma ne derse desin, sıralamayı FİİLEN doğrula ve gerekirse düzelt.
    if not cikti["acilis_zamani_ms"].is_monotonic_increasing:
        cikti = cikti.sort_values("acilis_zamani_ms").reset_index(drop=True)

    # --- etiketler ---
    sem = etiketler["sembol"]
    cikti["kaynak"] = etiketler["kaynak"]
    cikti["piyasa"] = etiketler["piyasa"]
    cikti["sembol"] = SEMBOL_ESLEME.get(sem, sem)
    cikti["zaman_dilimi"] = etiketler["zaman_dilimi"]
    for s in ("kaynak", "piyasa", "sembol", "zaman_dilimi"):
        cikti[s] = cikti[s].astype("string")

    return cikti[KANONIK_SUTUNLAR]

def piyasa_bicimi(kaynak_cfg: dict[str, Any], piyasa: str) -> dict[str, Any]:
    """Kaynak düzeyindeki biçimi, piyasa düzeyindeki geçersiz kılmalarla birleştirir.

    K7: aynı borsa farklı piyasalarda farklı biçim kullanabilir. KuCoin spot
    saniye + O-C-H-L sırası kullanırken, vadeli milisaniye + O-H-L-C kullanıyor
    ve hacmi KONTRAT cinsinden veriyor. Tek bir kaynak biçimi varsaymak, aynı
    borsanın yarısını okunamaz hale getiriyordu.
    """
    birlesik = dict(kaynak_cfg)
    p = (kaynak_cfg.get("piyasalar") or {}).get(piyasa) or {}
    ozel = p.get("bicim") or {}
    birlesik.update(ozel)
    birlesik["_piyasa_ozel_bicim"] = bool(ozel)
    return birlesik
