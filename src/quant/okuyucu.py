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


def _zaman_ms(seri: pd.Series, birim: str, yol: Path) -> pd.Series:
    """Zaman damgasını milisaniyeye çevirir ve MAKUL olduğunu doğrular (K2)."""
    ham = pd.to_numeric(seri, errors="coerce")
    if ham.isna().any():
        raise BicimHatasi(f"zaman sütununda sayıya çevrilemeyen değer: {yol.name}")

    if birim == "milisaniye":
        ms = ham.astype("int64")
    elif birim == "saniye":
        ms = (ham.astype("int64") * 1000)
    elif birim == "mikrosaniye":
        ms = (ham.astype("int64") // 1000)
    else:
        raise BicimHatasi(f"bilinmeyen zaman birimi: {birim!r}")

    # K2: birim doğru mu — sonucu FİİLEN sına.
    en_kucuk, en_buyuk = int(ms.min()), int(ms.max())
    if not (EN_ERKEN_MS <= en_kucuk and en_buyuk <= EN_GEC_MS):
        raise BicimHatasi(
            f"{yol.name}: zaman damgaları makul aralığın dışında "
            f"({pd.to_datetime(en_kucuk, unit='ms', utc=True)} .. "
            f"{pd.to_datetime(en_buyuk, unit='ms', utc=True)}). "
            f"Yapılandırmadaki birim {birim!r} yanlış olabilir.")
    return ms


def oku(yol: Path, kaynak_cfg: dict[str, Any], etiketler: dict[str, str]
        ) -> pd.DataFrame:
    """Tek bir ham arşiv dosyasını kanonik şemaya çevirir."""
    metin = _ham_metin(yol)
    satirlar = [s for s in metin.splitlines() if s.strip()]
    if kaynak_cfg.get("baslik_satiri"):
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
    if n < len(sutunlar):
        raise BicimHatasi(
            f"{yol.name}: {n} sütun var, yapılandırma {len(sutunlar)} bekliyor")

    df = pd.DataFrame(ayrilmis, columns=sutunlar + [f"_ek{i}" for i in
                                                    range(n - len(sutunlar))])

    # --- zaman ---
    zaman_sutunu = "acilis_ms" if "acilis_ms" in sutunlar else "zaman_s"
    ms = _zaman_ms(df[zaman_sutunu], kaynak_cfg["zaman_birimi"], yol)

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
