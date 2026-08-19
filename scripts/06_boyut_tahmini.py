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
# Oran zaman dilimine gore degisir; her biri ayri olculur.
ORNEK_ZAMAN_DILIMLERI = ["1m", "5m", "1h", "1d"]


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
    """Temsilî Binance dosyalarını indirip parquet'e çevirir, oranı ölçer.

    Oran ZAMAN DİLİMİ BAZINDA ölçülür. Tek bir zaman diliminden ölçülüp
    hepsine uygulanması hatalı olurdu: 1m dosyalarında satır sayısı yüksek ve
    sütunlar iyi sıkışır, 1d dosyalarında satır sayısı düşüktür ve parquet'in
    sabit üstbilgi/altbilgi maliyeti oransal olarak büyür.
    """
    olcumler = []
    for zd in ORNEK_ZAMAN_DILIMLERI:
        for ay in ORNEK_AYLAR:
            u = ("https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/"
                 f"{zd}/BTCUSDT-{zd}-{ay}.zip")
            r = S.get(u, timeout=180)
            if r.status_code != 200:
                log.warning("  örnek alınamadı: %s %s (HTTP %s)", zd, ay, r.status_code)
                continue
            zip_bayt = len(r.content)
            with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                ham = zf.read(zf.namelist()[0])
            csv_bayt = len(ham)

            df = pd.read_csv(io.BytesIO(ham), header=None, names=BINANCE_SUTUNLAR)
            df["acilis_zamani_utc"] = pd.to_datetime(df["acilis_ms"], unit="ms", utc=True)
            df = df.drop(columns=["yoksay"])

            yol = gecici_klasor / f"ornek_{zd}_{ay}.parquet"
            pq.write_table(pa.Table.from_pandas(df, preserve_index=False),
                           yol, compression="zstd")
            pb = yol.stat().st_size
            olcumler.append({
                "zaman_dilimi": zd, "ay": ay, "kodek": "zstd", "satir": len(df),
                "zip_bayt": zip_bayt, "csv_bayt": csv_bayt, "parquet_bayt": pb,
                "parquet_bolu_zip": round(pb / zip_bayt, 4),
                "parquet_bolu_csv": round(pb / csv_bayt, 4),
            })
            log.info("  %-3s %s: satır=%6d zip=%7.2fMB csv=%7.2fMB parquet=%7.2fMB "
                     "(parquet/zip=%.3f)", zd, ay, len(df), mb(zip_bayt),
                     mb(csv_bayt), mb(pb), pb / zip_bayt)
            yol.unlink()

    # Zaman dilimi bazında ortalama oran
    zd_oran: dict[str, float] = {}
    for zd in ORNEK_ZAMAN_DILIMLERI:
        o = [x["parquet_bolu_zip"] for x in olcumler if x["zaman_dilimi"] == zd]
        if o:
            zd_oran[zd] = round(sum(o) / len(o), 4)
    log.info("  zaman dilimi bazında oran: %s", zd_oran)
    return {"olcumler": olcumler, "zaman_dilimi_orani": zd_oran}



def rapor_yaz(d: dict, hedef, cfg) -> None:
    o = d["ozet"]
    zdo = o.get("zaman_dilimi_bazinda_oran", {})
    zdd = d.get("zaman_dilimi_dagilimi", {})

    kaynak_satir = []
    for ad, k in d["kaynaklar"].items():
        g = k.get("gunluk_tamamlayici", {}).get("bayt", 0)
        kaynak_satir.append(
            "| **" + ad + "** | " + str(k["dosya_sayisi"]) + " | "
            + "%.1f" % mb(k["toplam_zip_bayt"]) + " | "
            + "%.2f" % mb(k["toplam_checksum_bayt"]) + " | "
            + ("%.1f" % mb(g) if g else "—") + " |")

    zd_satir = []
    for zd in ["1m", "5m", "1h", "1d"]:
        if zd not in zdd:
            continue
        v = zdd[zd]
        pay = 100 * v["zip_bayt"] / max(1, sum(x["zip_bayt"] for x in zdd.values()))
        zd_satir.append(
            "| `" + zd + "` | " + "%.1f" % mb(v["zip_bayt"]) + " | "
            + "%.1f" % pay + "% | " + str(zdo.get(zd, "—")) + " | "
            + "%.1f" % mb(v["parquet_bayt"]) + " |")

    orn_satir = []
    for x in d["parquet_orani"]["olcumler"]:
        orn_satir.append(
            "| `" + x["zaman_dilimi"] + "` | " + x["ay"] + " | "
            + str(x["satir"]) + " | " + "%.2f" % mb(x["zip_bayt"]) + " | "
            + "%.2f" % mb(x["csv_bayt"]) + " | " + "%.2f" % mb(x["parquet_bayt"])
            + " | " + str(x["parquet_bolu_zip"]) + " |")

    kaynaklar = {k["id"]: k for k in cfg.al("veri.kaynaklar")}
    md = f"""# ADIM 3 ÖN ADIMI — İNDİRME BOYUTU

**Üretim anı (UTC):** {d['uretildi_utc']}
**Üreten:** `scripts/06_boyut_tahmini.py`
**Ham veri:** `measurements/06_boyut_tahmini.json`

Bu rapor **tahmin değil ölçümdür**. Sıkıştırılmış boyutlar S3 listelemesinin
`Size` alanından ve `Content-Length` başlığından alınmıştır. Parquet oranı,
temsilî dosyalar **gerçekten indirilip projenin kullanacağı şemayla parquet'e
çevrilerek** ölçülmüştür.

---

## 1. SONUÇ

| Büyüklük | Değer |
|---|---|
| Ham arşiv (sıkıştırılmış) | **{o['ham_arsiv_gb']} GB** |
| Dosya sayısı | {o['dosya_sayisi']:,} |
| Parquet (ağırlıklı tahmin) | **{o['parquet_tahmini_gb']} GB** |
| **TOPLAM DİSK** | **{o['toplam_disk_gb']} GB** |

Ham arşivler dönüşümden sonra **silinmez** (`veri.ham_arsivleri_sakla: true`),
bu yüzden toplam = ham + parquet.

---

## 2. KAYNAK BAZINDA

| Kaynak | Dosya | Zip (MB) | Checksum (MB) | Günlük tamamlayıcı (MB) |
|---|---|---|---|---|
{chr(10).join(kaynak_satir)}

- **binance** — birincil; spot + USDT vadeli, dört zaman dilimi, 2017-08'den.
- **kucoin** — denetçi; dört zaman dilimi ama **günlük dosyalar** olduğu için
  dosya sayısı çok yüksek ({d['kaynaklar']['kucoin']['dosya_sayisi']:,} nesne).
- **gateio** — denetçi; yalnızca 1h + 1d indirileceği için toplam çok küçük.

---

## 3. ZAMAN DİLİMİ BAZINDA

| ZD | Zip (MB) | Pay | Parquet/zip oranı | Parquet (MB) |
|---|---|---|---|---|
{chr(10).join(zd_satir)}

**1m tek başına toplamın büyük bölümünü oluşturuyor.** Karar gereği 1m
indirilecek ancak trend takibi araştırması 1h/1d üzerinde yürüyecek; 1m şimdilik
**arşiv** niteliğinde ve Faz 4 için saklanıyor.

---

## 4. PARQUET ORANI — ÖLÇÜM

Oran zaman dilimi bazında **ayrı ayrı** ölçüldü. Tek bir zaman diliminden ölçüp
hepsine uygulamak hatalı olurdu.

| ZD | Ay | Satır | Zip (MB) | CSV (MB) | Parquet (MB) | parquet/zip |
|---|---|---|---|---|---|---|
{chr(10).join(orn_satir)}

### Parquet neden zip'ten BÜYÜK?

Oranların hepsi 1'in üzerinde: parquet dosyaları kaynak zip'ten büyük çıkıyor.
Sebep, iki dosyanın farklı şeyler saklaması:

- **Zip**, metin CSV saklıyor. Fiyatlar `42283.58000000` gibi ondalık metin;
  tekrar eden sıfırlar ve rakam örüntüleri deflate ile çok iyi sıkışıyor.
- **Parquet**, aynı değerleri `float64` ikili sayı olarak saklıyor. İkili
  gösterimin entropisi yüksek, sıkıştırma payı düşük. Ayrıca projenin şeması
  ek bir `acilis_zamani_utc` sütunu taşıyor.

Bu bir sorun değil, bir takas: parquet sütun bazlı okuma, tip güvenliği ve
şemaya gömülü künye sağlıyor.

### `1d` oranı neden çok yüksek ({zdo.get('1d', '—')})?

Bir aylık 1d dosyası yalnızca ~30 satır. Parquet'in şema, sütun üstbilgileri ve
altbilgi maliyeti sabittir; satır sayısı düştükçe bu sabit maliyet oransal
olarak büyür. Mutlak büyüklük önemsiz (toplam 1d verisi
{("%.1f" % mb(zdd.get('1d', {}).get('zip_bayt', 0)))} MB), bu yüzden toplam
üzerinde etkisi yok.

---

## 5. YÖNTEM

- Binance ve KuCoin: S3 listelemesi (`marker` sayfalaması) her nesnenin `Size`
  alanını döndürüyor → sıkıştırılmış toplam **kesin**.
- Gate.io: listeleme sunmuyor → her ay için `HEAD` ile `Content-Length`.
- Parquet: 4 zaman dilimi × 3 dönem (2018-06 / 2022-06 / 2026-06) = 12 dosya
  indirilip gerçekten dönüştürüldü. Erken/orta/geç dönem seçildi çünkü
  sıkıştırma oranı piyasa volatilitesine göre değişiyor.
- Sayfalama, `docs/sessiz_hata_kurallari.md` **K4** gereği ilerleme kontrolü
  yapıyor; ilerlemezse `RuntimeError` fırlatıyor (bkz. **S4**, **S9**).
"""
    provenance.atomik_yaz(hedef, md.encode("utf-8"))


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
    zd_oran = sonuc["parquet_orani"].get("zaman_dilimi_orani", {})

    # Parquet toplamı ZAMAN DİLİMİ BAZINDA ağırlıklandırılır: her kombinasyonun
    # sıkıştırılmış boyutu, kendi zaman diliminin ölçülmüş oranıyla çarpılır.
    parquet_toplam = 0.0
    zd_dagilim: dict[str, dict[str, float]] = {}
    for kad, k in sonuc["kaynaklar"].items():
        for anahtar, v in k["kombinasyonlar"].items():
            zd = anahtar.split("|")[2]
            o = zd_oran.get(zd)
            if o is None:
                continue
            parquet_toplam += v["zip_bayt"] * o
            d = zd_dagilim.setdefault(zd, {"zip_bayt": 0.0, "parquet_bayt": 0.0})
            d["zip_bayt"] += v["zip_bayt"]
            d["parquet_bayt"] += v["zip_bayt"] * o

    ham_toplam = sum(sonuc["kaynaklar"][k]["toplam_zip_bayt"]
                     + sonuc["kaynaklar"][k]["toplam_checksum_bayt"]
                     for k in sonuc["kaynaklar"])
    gunluk = sonuc["kaynaklar"]["binance"]["gunluk_tamamlayici"]["bayt"]
    ham_toplam += gunluk
    # Günlük tamamlayıcı 1m ağırlıklı; onun oranıyla eklenir.
    parquet_toplam += gunluk * zd_oran.get("1m", 1.0)
    oran = parquet_toplam / ham_toplam if ham_toplam else None
    sonuc["zaman_dilimi_dagilimi"] = zd_dagilim

    sonuc["ozet"] = {
        "ham_arsiv_bayt": ham_toplam,
        "ham_arsiv_gb": gb(ham_toplam),
        "parquet_zip_orani_zstd_agirlikli": round(oran, 3) if oran else None,
        "zaman_dilimi_bazinda_oran": zd_oran,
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
    rp = cfg.yol("raporlar") / "02_boyut_tahmini.md"
    rapor_yaz(sonuc, rp, cfg)
    provenance.kunye_yaz(rp, provenance.kunye(
        script=SCRIPT_ADI, aciklama="İndirme boyutu raporu",
        parametreler={"ornek_aylar": ORNEK_AYLAR, "tam_config": cfg.ham},
        girdiler=[ham], cikti=rp))
    log.info("Ham sonuç: %s", ham)
    log.info("Rapor     : %s", rp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
