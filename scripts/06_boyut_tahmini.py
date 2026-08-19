"""ADIM 3 ÖN ADIMI — indirme boyutu tahmini.

Tam indirmeye BAŞLAMADAN önce ne kadar yer kaplayacağını ölçer.

İki bileşen:
  1. **Sıkıştırılmış toplam** — tahmin değil, ÖLÇÜM. Binance ve KuCoin S3
     listelemesi her nesnenin `Size` alanını döndürür, dolayısıyla tek istekle
     kesin toplam alınır. Gate.io listeleme sunmadığı için `HEAD` ile
     `Content-Length` toplanır.
  2. **Parquet oranı** — varsayım değil, ÖLÇÜM. Temsili dosyalar gerçekten
     indirilip açılır, projenin kullanacağı şemayla parquet'e yazılır ve
     oran ölçülür.

Çıktı:
    measurements/06_boyut_tahmini.json
    reports/02_boyut_tahmini.md

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\06_boyut_tahmini.py
"""

from __future__ import annotations

import gzip
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from quant import config as konfig
from quant import logging_setup, provenance, sonda

SCRIPT_ADI = "06_boyut_tahmini"
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

S = requests.Session()
S.headers.update({"User-Agent": sonda.KULLANICI_AJANI})

# Parquet oranı ölçümü için indirilecek temsili dosyalar.
# Erken / orta / geç dönem seçildi: sıkıştırma oranı volatiliteyle değişir.
ORNEK_AYLAR = ["2018-06", "2022-06", "2026-06"]


def s3_nesneler(taban: str, prefix: str) -> list[dict[str, Any]]:
    """S3 listelemesi — anahtar ve BOYUT birlikte.

    SAYFALAMA UYARISI (acı deneyimle öğrenildi):
      * `NextContinuationToken` KuCoin kovasında dönmüyor -> listeleme sessizce
        ilk 1000 nesnede kesiliyordu ve arşiv "2024'te durmuş" gibi görünüyordu.
      * `start-after` de aynı kovada YOK SAYILIYOR -> aynı 1000 nesne sonsuza
        kadar dönüyor, sonsuz döngü.
      * `marker` (S3 v1) her iki kovada da doğru ilerliyor.

    Bu yüzden `marker` kullanılır ve ilerlemenin durduğu SESSİZCE kabul edilmez;
    RuntimeError fırlatılır. Eksik veriyle devam etmektense durmak yeğdir.
    """
    out: list[dict[str, Any]] = []
    son = ""
    tur = 0
    while True:
        tur += 1
        u = f"{taban}?delimiter=/&max-keys=1000&prefix={prefix}"
        if son:
            u += f"&marker={requests.utils.quote(son, safe='')}"
        kok = ET.fromstring(S.get(u, timeout=40).text)
        parti = kok.findall(".//s3:Contents", NS)
        if not parti:
            return out
        for c in parti:
            out.append({"anahtar": c.findtext("s3:Key", namespaces=NS),
                        "boyut": int(c.findtext("s3:Size", namespaces=NS) or 0)})
        yeni_son = out[-1]["anahtar"]
        if yeni_son == son:
            raise RuntimeError(
                f"S3 sayfalaması ilerlemiyor (prefix={prefix!r}, tur={tur}, "
                f"son anahtar={son!r}). Kova 'marker' parametresini de yok "
                "sayıyor olabilir. Eksik veriyle devam edilmiyor.")
        son = yeni_son
        if len(parti) < 1000:
            return out
        if tur > 500:
            raise RuntimeError(f"S3 listelemesi 500 turu aştı: {prefix!r}")


def mb(b: float) -> float:
    return round(b / 1024 / 1024, 1)


def gb(b: float) -> float:
    return round(b / 1024 / 1024 / 1024, 2)


# --------------------------------------------------------------------------
#  Sıkıştırılmış toplamlar
# --------------------------------------------------------------------------

def binance_boyut(kaynak: dict, log) -> dict[str, Any]:
    taban = kaynak["listeleme_url"]
    sonuc: dict[str, Any] = {"kombinasyonlar": {}, "toplam_zip_bayt": 0,
                             "toplam_checksum_bayt": 0, "dosya_sayisi": 0}
    for piyasa, p in kaynak["piyasalar"].items():
        for sem in kaynak["semboller"]:
            for zd in kaynak["zaman_dilimleri"]:
                nes = s3_nesneler(taban, f"{p['yol']}/{sem}/{zd}/")
                zipler = [n for n in nes if n["anahtar"].endswith(".zip")]
                cks = [n for n in nes if n["anahtar"].endswith(".CHECKSUM")]
                zb = sum(n["boyut"] for n in zipler)
                cb = sum(n["boyut"] for n in cks)
                sonuc["kombinasyonlar"][f"{piyasa}|{sem}|{zd}"] = {
                    "dosya": len(zipler), "zip_bayt": zb, "zip_mb": mb(zb),
                    "checksum_bayt": cb}
                sonuc["toplam_zip_bayt"] += zb
                sonuc["toplam_checksum_bayt"] += cb
                sonuc["dosya_sayisi"] += len(zipler) + len(cks)
                log.info("  %-12s %-8s %-3s : %3d dosya %8.1f MB",
                         piyasa, sem, zd, len(zipler), mb(zb))

    # Aylık arşivin bittiği aydan sonrası günlük dosyalarla tamamlanıyor
    gunluk_toplam = 0
    gunluk_sayi = 0
    for piyasa, p in kaynak["piyasalar"].items():
        gyol = p["yol"].replace("/monthly/", "/daily/")
        for sem in kaynak["semboller"]:
            for zd in kaynak["zaman_dilimleri"]:
                nes = s3_nesneler(taban, f"{gyol}/{sem}/{zd}/")
                # yalnızca son aya ait olanlar gerekiyor; hepsini saymak yerine
                # son 60 günü temsilî al
                zipler = sorted((n for n in nes if n["anahtar"].endswith(".zip")),
                                key=lambda n: n["anahtar"])[-60:]
                gunluk_toplam += sum(n["boyut"] for n in zipler)
                gunluk_sayi += len(zipler)
    sonuc["gunluk_tamamlayici"] = {"dosya": gunluk_sayi, "bayt": gunluk_toplam,
                                   "mb": mb(gunluk_toplam),
                                   "not": "aylık arşiv sonrası son 60 gün"}
    log.info("  günlük tamamlayıcı: %d dosya %.1f MB", gunluk_sayi, mb(gunluk_toplam))
    return sonuc


def kucoin_boyut(kaynak: dict, log) -> dict[str, Any]:
    taban = "https://historical-data.kucoin.com"
    sonuc: dict[str, Any] = {"kombinasyonlar": {}, "toplam_zip_bayt": 0,
                             "toplam_checksum_bayt": 0, "dosya_sayisi": 0}
    for piyasa, p in kaynak["piyasalar"].items():
        sonek = p.get("sembol_soneki", "")
        for sem in kaynak["semboller"]:
            s = sem + sonek
            for zd in kaynak["zaman_dilimleri"]:
                nes = s3_nesneler(taban, f"{p['yol']}/{s}/{zd}/")
                zipler = [n for n in nes if n["anahtar"].endswith(".zip")]
                cks = [n for n in nes if n["anahtar"].endswith(".CHECKSUM")]
                zb = sum(n["boyut"] for n in zipler)
                sonuc["kombinasyonlar"][f"{piyasa}|{s}|{zd}"] = {
                    "dosya": len(zipler), "zip_bayt": zb, "zip_mb": mb(zb),
                    "checksum_bayt": sum(n["boyut"] for n in cks)}
                sonuc["toplam_zip_bayt"] += zb
                sonuc["toplam_checksum_bayt"] += sum(n["boyut"] for n in cks)
                sonuc["dosya_sayisi"] += len(zipler) + len(cks)
                log.info("  %-12s %-9s %-3s : %5d dosya %8.1f MB",
                         piyasa, s, zd, len(zipler), mb(zb))
    return sonuc


def gateio_boyut(kaynak: dict, log) -> dict[str, Any]:
    """Gate.io listeleme sunmuyor; HEAD ile Content-Length toplanır."""
    def aylar(bas: str) -> list[str]:
        y, m = int(bas[:4]), int(bas[5:7])
        out = []
        while (y, m) <= (2026, 8):
            out.append(f"{y}{m:02d}")
            m += 1
            if m == 13:
                y, m = y + 1, 1
        return out

    sonuc: dict[str, Any] = {"kombinasyonlar": {}, "toplam_zip_bayt": 0,
                             "toplam_checksum_bayt": 0, "dosya_sayisi": 0}
    for piyasa, p in kaynak["piyasalar"].items():
        for sem in kaynak["semboller"]:
            for zd in kaynak["zaman_dilimleri"]:
                toplam = 0
                adet = 0
                for ay in aylar(p["fiili_baslangic"]):
                    u = (f"{kaynak['taban_url']}{p['yol']}/candlesticks_{zd}"
                         f"/{ay}/{sem}-{ay}.csv.gz")
                    try:
                        r = S.head(u, timeout=20)
                        if r.status_code == 200:
                            toplam += int(r.headers.get("Content-Length") or 0)
                            adet += 1
                    except Exception:
                        pass
                sonuc["kombinasyonlar"][f"{piyasa}|{sem}|{zd}"] = {
                    "dosya": adet, "zip_bayt": toplam, "zip_mb": mb(toplam),
                    "checksum_bayt": 0}
                sonuc["toplam_zip_bayt"] += toplam
                sonuc["dosya_sayisi"] += adet
                log.info("  %-12s %-9s %-3s : %3d dosya %8.1f MB",
                         piyasa, sem, zd, adet, mb(toplam))
    return sonuc


# --------------------------------------------------------------------------
#  Parquet oranı — gerçek dönüşümle ölçülür
# --------------------------------------------------------------------------

BINANCE_SUTUNLAR = ["acilis_ms", "acilis", "yuksek", "dusuk", "kapanis", "hacim",
                    "kapanis_ms", "kote_hacim", "islem_sayisi", "alici_taban",
                    "alici_kote", "yoksay"]


def binance_parquet_orani(log, gecici_klasor) -> dict[str, Any]:
    """Temsilî Binance 1m dosyalarını indirip parquet'e çevirir, oranı ölçer."""
    olcumler = []
    for ay in ORNEK_AYLAR:
        u = ("https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1m/"
             f"BTCUSDT-1m-{ay}.zip")
        r = S.get(u, timeout=180)
        if r.status_code != 200:
            log.warning("  örnek ay alınamadı: %s (HTTP %s)", ay, r.status_code)
            continue
        zip_bayt = len(r.content)
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            ham = zf.read(zf.namelist()[0])
        csv_bayt = len(ham)

        df = pd.read_csv(io.BytesIO(ham), header=None, names=BINANCE_SUTUNLAR)
        # Projenin kullanacağı şema: zaman damgaları ayrıca UTC sütunu olarak
        df["acilis_zamani_utc"] = pd.to_datetime(df["acilis_ms"], unit="ms", utc=True)
        df = df.drop(columns=["yoksay"])

        for kodek in ["zstd", "snappy"]:
            yol = gecici_klasor / f"ornek_{ay}_{kodek}.parquet"
            pq.write_table(pa.Table.from_pandas(df, preserve_index=False),
                           yol, compression=kodek)
            olcumler.append({
                "ay": ay, "kodek": kodek, "satir": len(df),
                "zip_bayt": zip_bayt, "csv_bayt": csv_bayt,
                "parquet_bayt": yol.stat().st_size,
                "parquet_bolu_zip": round(yol.stat().st_size / zip_bayt, 3),
                "parquet_bolu_csv": round(yol.stat().st_size / csv_bayt, 3),
            })
            log.info("  %s %-7s: satır=%6d zip=%7.1fMB csv=%7.1fMB parquet=%7.1fMB "
                     "(parquet/zip=%.2f)", ay, kodek, len(df), mb(zip_bayt),
                     mb(csv_bayt), mb(yol.stat().st_size),
                     yol.stat().st_size / zip_bayt)
            yol.unlink()
    return {"olcumler": olcumler}


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kaynaklar = {k["id"]: k for k in cfg.al("veri.kaynaklar")}

    gecici = cfg.yol("olcumler") / "boyut_tahmini_gecici"
    gecici.mkdir(parents=True, exist_ok=True)

    # Kısmi sonuç dosyası: ölçüm süreç öldürülse bile baştan başlamaz.
    # (Makine gece kapandığı için bu gerçek bir risk.)
    kismi_yol = gecici / "kismi_sonuc.json"
    if kismi_yol.is_file():
        sonuc = json.loads(kismi_yol.read_text(encoding="utf-8"))
        log.info("Kısmi sonuç bulundu, tamamlanmış bölümler atlanacak: %s",
                 list(sonuc.get("kaynaklar", {})))
    else:
        sonuc = {"uretildi_utc": provenance.simdi_utc(), "kaynaklar": {}}

    def kaydet() -> None:
        provenance.atomik_yaz(
            kismi_yol, json.dumps(sonuc, ensure_ascii=False, indent=2).encode("utf-8"))

    for ad, baslik, fn in [
        ("binance", "BINANCE (birincil)", lambda: binance_boyut(kaynaklar["binance"], log)),
        ("kucoin", "KUCOIN (denetçi)", lambda: kucoin_boyut(kaynaklar["kucoin"], log)),
        ("gateio", "GATE.IO (denetçi, yalnızca 1h+1d)",
         lambda: gateio_boyut(kaynaklar["gateio"], log)),
    ]:
        if ad in sonuc["kaynaklar"]:
            log.info("%s zaten ölçülmüş, atlanıyor.", baslik)
            continue
        log.info("=" * 74)
        log.info("%s — sıkıştırılmış toplam", baslik)
        log.info("=" * 74)
        sonuc["kaynaklar"][ad] = fn()
        kaydet()

    if "parquet_orani" not in sonuc:
        log.info("=" * 74)
        log.info("PARQUET ORANI — gerçek dönüşümle ölçülüyor")
        log.info("=" * 74)
        sonuc["parquet_orani"] = binance_parquet_orani(log, gecici)
        kaydet()

    # --- Toplam çıkarım -----------------------------------------------------
    zstd = [o for o in sonuc["parquet_orani"]["olcumler"] if o["kodek"] == "zstd"]
    oran = (sum(o["parquet_bolu_zip"] for o in zstd) / len(zstd)) if zstd else None
    ham_toplam = sum(sonuc["kaynaklar"][k]["toplam_zip_bayt"]
                     + sonuc["kaynaklar"][k]["toplam_checksum_bayt"]
                     for k in sonuc["kaynaklar"])
    ham_toplam += sonuc["kaynaklar"]["binance"]["gunluk_tamamlayici"]["bayt"]
    parquet_toplam = ham_toplam * oran if oran else None

    sonuc["ozet"] = {
        "ham_arsiv_bayt": ham_toplam,
        "ham_arsiv_gb": gb(ham_toplam),
        "parquet_zip_orani_zstd": round(oran, 3) if oran else None,
        "parquet_tahmini_bayt": int(parquet_toplam) if parquet_toplam else None,
        "parquet_tahmini_gb": gb(parquet_toplam) if parquet_toplam else None,
        "toplam_disk_gb": gb(ham_toplam + (parquet_toplam or 0)),
        "not": ("Ham arşivler dönüşümden sonra SAKLANIR (veri.ham_arsivleri_sakla), "
                "bu yüzden toplam disk = ham + parquet."),
        "dosya_sayisi": sum(sonuc["kaynaklar"][k]["dosya_sayisi"] for k in sonuc["kaynaklar"]),
    }

    ham = cfg.yol("olcumler") / "06_boyut_tahmini.json"
    provenance.atomik_yaz(ham, json.dumps(sonuc, ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(ham, provenance.kunye(
        script=SCRIPT_ADI, aciklama="İndirme boyutu tahmini",
        parametreler={"ornek_aylar": ORNEK_AYLAR, "tam_config": cfg.ham}, cikti=ham))

    log.info("=" * 74)
    log.info("ÖZET")
    log.info("  ham arşiv        : %8.2f GB (%d dosya)",
             sonuc["ozet"]["ham_arsiv_gb"], sonuc["ozet"]["dosya_sayisi"])
    log.info("  parquet/zip oranı: %8.3f  (gerçek dönüşümle ölçüldü, zstd)", oran or -1)
    log.info("  parquet tahmini  : %8.2f GB", sonuc["ozet"]["parquet_tahmini_gb"] or -1)
    log.info("  TOPLAM DİSK      : %8.2f GB", sonuc["ozet"]["toplam_disk_gb"])
    log.info("=" * 74)
    log.info("Ham sonuç: %s", ham)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
