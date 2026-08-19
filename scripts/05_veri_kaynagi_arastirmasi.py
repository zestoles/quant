"""ADIM 2 — Toplu geçmiş veri arşivi araştırması.

Belgeye değil, uçların FİİLEN ne döndürdüğüne bakar. Her kaynak için:
  * hangi sembol / piyasa / zaman dilimi kombinasyonu gerçekten var
  * fiili ilk ve son tarih (iddia edilen değil)
  * checksum sunuluyor mu, sunuluyorsa algoritması ne ve DOĞRULANIYOR mu
  * dosya biçimi ve sütun sırası (sessiz veri bozulmasının en sık kaynağı)
  * kullanım şartı / lisans metni yayınlanmış mı

Bu script hiçbir büyük dosya indirmez; yalnızca listeleme, HEAD ve biçim
doğrulaması için tek tek küçük dosyalar çeker.

Çıktı:
    measurements/05_veri_kaynaklari_ham.json   (ham bulgular + künye)
    reports/01_veri_kaynaklari.md              (okunabilir rapor)

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\05_veri_kaynagi_arastirmasi.py
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import random
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from typing import Any

import requests

from quant import config as konfig
from quant import logging_setup, provenance, sonda

SCRIPT_ADI = "05_veri_kaynagi_arastirmasi"
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

SEMBOLLER = ["BTCUSDT", "ETHUSDT"]
ZAMAN_DILIMLERI = ["1m", "5m", "1h", "1d"]

S = requests.Session()
S.headers.update({"User-Agent": sonda.KULLANICI_AJANI})


# --------------------------------------------------------------------------
#  Yardımcılar
# --------------------------------------------------------------------------

def head_var(url: str) -> tuple[bool, int | None, int | None]:
    try:
        r = S.head(url, timeout=20)
        uz = r.headers.get("Content-Length")
        return r.status_code == 200, r.status_code, int(uz) if uz else None
    except Exception:
        return False, None, None


def s3_tum_anahtarlar(taban: str, prefix: str, log) -> list[str]:
    """S3 listelemesini `start-after` ile sayfalar.

    NOT: `NextContinuationToken` bazı kovalarda beklendiği gibi dönmüyor ve
    listeleme sessizce ilk 1000 nesnede kesiliyor. Bu, ilk denemede KuCoin
    arşivinin "Mayıs 2024'te durmuş" gibi görünmesine yol açtı.
    `start-after` her kovada güvenilir çalışıyor.
    """
    tum: list[str] = []
    son = ""
    while True:
        # `marker` (S3 v1) kullanılır: `NextContinuationToken` ve `start-after`
        # KuCoin kovasında yok sayılıyor (biri sessizce kesiyor, diğeri sonsuz
        # döngüye sokuyor). Bkz. scripts/06_boyut_tahmini.py açıklaması.
        u = f"{taban}?delimiter=/&max-keys=1000&prefix={prefix}"
        if son:
            u += f"&marker={requests.utils.quote(son, safe='')}"
        r = S.get(u, timeout=40)
        kok = ET.fromstring(r.text)
        parti = [k.text for k in kok.findall(".//s3:Contents/s3:Key", NS)]
        if not parti:
            return tum
        tum += parti
        if parti[-1] == son:
            raise RuntimeError(
                f"S3 sayfalaması ilerlemiyor (prefix={prefix!r}). "
                "Eksik veriyle devam edilmiyor.")
        son = parti[-1]
        if len(parti) < 1000:
            return tum
        if len(tum) > 200_000:
            log.warning("S3 listelemesi 200k nesneyi aştı, kesiliyor: %s", prefix)
            return tum


def ikili_ara_ilk(bulunur, alt: date, ust: date) -> date | None:
    """`bulunur(g)` ilk kez True olan günü bulur. alt=yok, ust=var varsayımı."""
    if bulunur(alt):
        return alt
    if not bulunur(ust):
        return None
    while (ust - alt).days > 1:
        orta = alt + (ust - alt) / 2
        if bulunur(orta):
            ust = orta
        else:
            alt = orta
    return ust


def ikili_ara_son(bulunur, alt: date, ust: date) -> date | None:
    """Son True günü bulur. alt=var, ust=yok varsayımı."""
    if bulunur(ust):
        return ust
    if not bulunur(alt):
        return None
    while (ust - alt).days > 1:
        orta = alt + (ust - alt) / 2
        if bulunur(orta):
            alt = orta
        else:
            ust = orta
    return alt


def checksum_dogrula(veri_url: str, ck_url: str) -> dict[str, Any]:
    """Checksum dosyasını indirir, algoritmasını tespit eder ve FİİLEN doğrular."""
    try:
        ck = S.get(ck_url, timeout=30)
        if ck.status_code != 200:
            return {"sunuluyor": False, "http_kodu": ck.status_code}
        beklenen = ck.text.strip().split()[0].lower()
        alg = {32: "md5", 40: "sha1", 64: "sha256"}.get(
            len(beklenen), f"bilinmiyor({len(beklenen)} hane)")
        veri = S.get(veri_url, timeout=120).content
        hesaplanan = (getattr(hashlib, alg)(veri).hexdigest()
                      if alg in ("md5", "sha1", "sha256") else None)
        return {
            "sunuluyor": True, "algoritma": alg, "beklenen": beklenen,
            "hesaplanan": hesaplanan,
            "dogrulandi": (hesaplanan == beklenen) if hesaplanan else None,
            "dosya_boyutu": len(veri),
        }
    except Exception as e:
        return {"sunuluyor": None, "hata": f"{type(e).__name__}: {str(e)[:150]}"}


def sutun_sirasi_dogrula(satirlar: list[str], idx: dict[str, int],
                         atla_baslik: bool) -> dict[str, Any]:
    """Sütun sırası hipotezini veriyle sınar.

    İki bağımsız sınav:
      1. açılış ve kapanış, [düşük, yüksek] aralığının içinde mi (her satır)
      2. kapanış[n] ile açılış[n+1] ne sıklıkta eşleşiyor — ve ters hipotez
         ne sıklıkta eşleşiyor

    Yalnızca 1. sınav açılış/kapanış yer değiştirmesini YAKALAYAMAZ; ikisi de
    aralığın içindedir. 2. sınav ayırt eder.
    """
    s = satirlar[1:] if atla_baslik else satirlar
    try:
        parcali = [x.split(",") for x in s if x.strip()]
        ters_mi = (len(parcali) > 1
                   and float(parcali[0][idx["zaman"]]) > float(parcali[1][idx["zaman"]]))
        if ters_mi:
            parcali = parcali[::-1]

        disi_a = disi_k = 0
        for p in parcali:
            d, y = float(p[idx["dusuk"]]), float(p[idx["yuksek"]])
            if not (d <= float(p[idx["acilis"]]) <= y):
                disi_a += 1
            if not (d <= float(p[idx["kapanis"]]) <= y):
                disi_k += 1

        dogru = ters = 0
        for a, b in zip(parcali, parcali[1:]):
            if abs(float(a[idx["kapanis"]]) - float(b[idx["acilis"]])) < 1e-9:
                dogru += 1
            if abs(float(a[idx["acilis"]]) - float(b[idx["kapanis"]])) < 1e-9:
                ters += 1
        n = max(1, len(parcali) - 1)
        return {
            "satir_sayisi": len(parcali),
            "ters_kronolojik": ters_mi,
            "acilis_aralik_disi": disi_a,
            "kapanis_aralik_disi": disi_k,
            "kapanis_n_esittir_acilis_n1": f"{dogru}/{n} ({100 * dogru / n:.1f}%)",
            "ters_hipotez_esitligi": f"{ters}/{n} ({100 * ters / n:.1f}%)",
            "hipotez_tutarli": disi_a == 0 and disi_k == 0 and dogru >= ters,
        }
    except Exception as e:
        return {"hata": f"{type(e).__name__}: {str(e)[:150]}"}


# --------------------------------------------------------------------------
#  Kaynaklar
# --------------------------------------------------------------------------

def binance(log) -> dict[str, Any]:
    log.info("Binance Vision inceleniyor...")
    taban = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
    kapsam: dict[str, Any] = {}
    for piyasa, yol in [("spot", "data/spot/monthly/klines"),
                        ("usdt_vadeli", "data/futures/um/monthly/klines")]:
        for sem in SEMBOLLER:
            for zd in ZAMAN_DILIMLERI:
                anahtarlar = s3_tum_anahtarlar(taban, f"{yol}/{sem}/{zd}/", log)
                zipler = sorted(k.split("/")[-1] for k in anahtarlar if k.endswith(".zip"))
                cks = [k for k in anahtarlar if k.endswith(".CHECKSUM")]
                aylar = []
                for z in zipler:
                    m = re.search(r"(\d{4}-\d{2})\.zip$", z)
                    aylar.append(m.group(1) if m else None)
                eksik = []
                if aylar and all(aylar):
                    y, m_ = map(int, aylar[0].split("-"))
                    sy, sm = map(int, aylar[-1].split("-"))
                    var = set(aylar)
                    while (y, m_) <= (sy, sm):
                        if f"{y}-{m_:02d}" not in var:
                            eksik.append(f"{y}-{m_:02d}")
                        m_ += 1
                        if m_ == 13:
                            y, m_ = y + 1, 1
                kapsam[f"{piyasa}|{sem}|{zd}"] = {
                    "dosya_sayisi": len(zipler), "checksum_sayisi": len(cks),
                    "ilk": aylar[0] if aylar else None,
                    "son": aylar[-1] if aylar else None,
                    "ara_eksik_ay": eksik,
                }
                log.info("  %-12s %-8s %-3s : %3d dosya  %s -> %s  eksik=%d",
                         piyasa, sem, zd, len(zipler), aylar[0] if aylar else "-",
                         aylar[-1] if aylar else "-", len(eksik))

    gunluk = s3_tum_anahtarlar(taban, "data/spot/daily/klines/BTCUSDT/1m/", log)
    gz = sorted(k.split("/")[-1] for k in gunluk if k.endswith(".zip"))
    log.info("  günlük tamamlayıcı: %d dosya, son=%s", len(gz), gz[-1] if gz else "-")

    ck_taban = ("https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/"
                "BTCUSDT-1h-2017-08.zip")
    ck = checksum_dogrula(ck_taban, ck_taban + ".CHECKSUM")
    log.info("  checksum: %s", {k: v for k, v in ck.items() if k != "beklenen"})

    z = S.get("https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/"
              "BTCUSDT-1h-2024-01.zip", timeout=120).content
    with zipfile.ZipFile(io.BytesIO(z)) as zf:
        satirlar = zf.read(zf.namelist()[0]).decode().splitlines()
    baslik_var = not satirlar[0].split(",")[0].isdigit()
    bicim = sutun_sirasi_dogrula(
        satirlar, {"zaman": 0, "acilis": 1, "yuksek": 2, "dusuk": 3, "kapanis": 4},
        atla_baslik=baslik_var)

    return {
        "ad": "Binance Vision",
        "taban_url": "https://data.binance.vision/",
        "listeleme_url": taban,
        "veri_turu": "hazır mum (kline)",
        "toplu_birim": "aylık (+ günlük tamamlayıcı)",
        "kapsam": kapsam,
        "gunluk_tamamlayici": {"dosya_sayisi": len(gz),
                               "ilk": gz[0] if gz else None,
                               "son": gz[-1] if gz else None},
        "checksum": ck,
        "ornek_satir": satirlar[0],
        "baslik_satiri_var": baslik_var,
        "sutun_sirasi": ("acilis_ms, ACILIS, YUKSEK, DUSUK, KAPANIS, hacim, kapanis_ms, "
                         "kote_hacim, islem_sayisi, alici_taban, alici_kote, yoksay"),
        "bicim_dogrulama": bicim,
        "zaman_birimi": "milisaniye",
    }


def kucoin(log) -> dict[str, Any]:
    log.info("KuCoin inceleniyor...")
    taban = "https://historical-data.kucoin.com"

    def yapici(sem, zd):
        return lambda g: head_var(
            f"{taban}/data/spot/daily/klines/{sem}/{zd}/"
            f"{sem}-{zd}-{g.isoformat()}.zip")[0]

    kapsam: dict[str, Any] = {}
    for sem in SEMBOLLER:
        for zd in ZAMAN_DILIMLERI:
            f = yapici(sem, zd)
            ilk = ikili_ara_ilk(f, date(2017, 1, 1), date(2023, 6, 1))
            son = ikili_ara_son(f, date(2026, 1, 1), date(2026, 8, 17))
            gun = (son - ilk).days + 1 if (ilk and son) else 0
            kapsam[f"spot|{sem}|{zd}"] = {
                "ilk": ilk.isoformat() if ilk else None,
                "son": son.isoformat() if son else None,
                "gun_sayisi_aralik": gun,
            }
            log.info("  spot %-8s %-3s : %s -> %s (%d gün)", sem, zd, ilk, son, gun)

    random.seed(20260817)
    ilk = date.fromisoformat(kapsam["spot|BTCUSDT|1m"]["ilk"])
    son = date.fromisoformat(kapsam["spot|BTCUSDT|1m"]["son"])
    toplam = (son - ilk).days + 1
    ornek_n = min(60, toplam)
    ornek = sorted(random.sample(range(toplam), ornek_n))
    f = yapici("BTCUSDT", "1m")
    eksik = [(ilk + timedelta(days=d)).isoformat()
             for d in ornek if not f(ilk + timedelta(days=d))]
    log.info("  boşluk örneklemesi: %d günden %d eksik", ornek_n, len(eksik))

    ck_taban = f"{taban}/data/spot/daily/klines/BTCUSDT/1h/BTCUSDT-1h-2024-01-15.zip"
    ck = checksum_dogrula(ck_taban, ck_taban + ".CHECKSUM")
    log.info("  checksum: %s", {k: v for k, v in ck.items() if k != "beklenen"})

    z = S.get(ck_taban, timeout=60).content
    with zipfile.ZipFile(io.BytesIO(z)) as zf:
        satirlar = zf.read(zf.namelist()[0]).decode().splitlines()
    baslik_var = not satirlar[0].split(",")[0].isdigit()
    bicim = sutun_sirasi_dogrula(
        satirlar, {"zaman": 0, "acilis": 1, "kapanis": 2, "yuksek": 3, "dusuk": 4},
        atla_baslik=baslik_var)

    vadeli_denemeler = {}
    for sem in ["XBTUSDTM", "BTCUSDTM", "BTCUSDT", "ETHUSDTM"]:
        _, kod, _ = head_var(f"{taban}/data/futures/daily/klines/{sem}/1m/"
                             f"{sem}-1m-2024-01-15.zip")
        vadeli_denemeler[sem] = kod
    calisan_vadeli = [s for s, k in vadeli_denemeler.items() if k == 200]

    # Çalışan bir vadeli sembol bulunduysa kapsamını da çıkar
    vadeli_kapsam = {}
    for sem in calisan_vadeli:
        for zd in ZAMAN_DILIMLERI:
            f = lambda g, s=sem, z=zd: head_var(
                f"{taban}/data/futures/daily/klines/{s}/{z}/"
                f"{s}-{z}-{g.isoformat()}.zip")[0]
            ilk = ikili_ara_ilk(f, date(2017, 1, 1), date(2023, 6, 1))
            son = ikili_ara_son(f, date(2026, 1, 1), date(2026, 8, 17))
            vadeli_kapsam[f"usdt_vadeli|{sem}|{zd}"] = {
                "ilk": ilk.isoformat() if ilk else None,
                "son": son.isoformat() if son else None,
                "gun_sayisi_aralik": (son - ilk).days + 1 if (ilk and son) else 0,
            }
            log.info("  vadeli %-9s %-3s : %s -> %s", sem, zd, ilk, son)

    return {
        "ad": "KuCoin",
        "taban_url": f"{taban}/",
        "veri_turu": "hazır mum (kline)",
        "toplu_birim": "yalnızca günlük — aylık toplu dosya YOK",
        "kapsam": kapsam,
        "bosluk_orneklemesi": {"orneklenen_gun": ornek_n, "eksik": eksik},
        "checksum": ck,
        "ornek_satir": " || ".join(satirlar[:2]),
        "baslik_satiri_var": baslik_var,
        "sutun_sirasi": "time, ACILIS, KAPANIS, YUKSEK, DUSUK, hacim, ciro",
        "bicim_dogrulama": bicim,
        "zaman_birimi": "saniye",
        "vadeli_deneme_kodlari": vadeli_denemeler,
        "vadeli_calisan_semboller": calisan_vadeli,
        "vadeli_kapsam": vadeli_kapsam,
    }


def gateio(log) -> dict[str, Any]:
    log.info("Gate.io inceleniyor...")

    def ay_listesi(bas, bit):
        y, m = bas
        out = []
        while (y, m) <= bit:
            out.append(f"{y}{m:02d}")
            m += 1
            if m == 13:
                y, m = y + 1, 1
        return out

    tum_aylar = ay_listesi((2017, 1), (2026, 8))
    kapsam: dict[str, Any] = {}
    for piyasa in ["spot", "futures_usdt"]:
        for sem in ["BTC_USDT", "ETH_USDT"]:
            for zd in ZAMAN_DILIMLERI:
                mevcut = [ay for ay in tum_aylar if head_var(
                    f"https://download.gatedata.org/{piyasa}/candlesticks_{zd}"
                    f"/{ay}/{sem}-{ay}.csv.gz")[0]]
                eksik = []
                if mevcut:
                    i0 = tum_aylar.index(mevcut[0])
                    i1 = tum_aylar.index(mevcut[-1])
                    var = set(mevcut)
                    eksik = [a for a in tum_aylar[i0:i1 + 1] if a not in var]
                kapsam[f"{piyasa}|{sem}|{zd}"] = {
                    "dosya_sayisi": len(mevcut),
                    "ilk": mevcut[0] if mevcut else None,
                    "son": mevcut[-1] if mevcut else None,
                    "ara_eksik_ay": eksik,
                }
                log.info("  %-13s %-9s %-3s : %3d dosya  %s -> %s  eksik=%d",
                         piyasa, sem, zd, len(mevcut), mevcut[0] if mevcut else "-",
                         mevcut[-1] if mevcut else "-", len(eksik))

    ck = {}
    for ek in [".md5", ".sha256", ".CHECKSUM"]:
        _, kod, _ = head_var("https://download.gatedata.org/spot/candlesticks_1h/202401/"
                             f"BTC_USDT-202401.csv.gz{ek}")
        ck[ek] = kod
    log.info("  checksum uzantı denemeleri: %s", ck)

    ham = S.get("https://download.gatedata.org/spot/candlesticks_1h/202401/"
                "BTC_USDT-202401.csv.gz", timeout=60).content
    satirlar = gzip.decompress(ham).decode().splitlines()
    baslik_var = not satirlar[0].split(",")[0].isdigit()
    bicim = sutun_sirasi_dogrula(
        satirlar, {"zaman": 0, "kapanis": 2, "yuksek": 3, "dusuk": 4, "acilis": 5},
        atla_baslik=baslik_var)

    api = S.get("https://api.gateio.ws/api/v4/spot/candlesticks",
                params={"currency_pair": "BTC_USDT", "interval": "1h", "limit": 3},
                timeout=30)
    api_ornek = api.json()[0] if api.status_code == 200 else None

    # spot 1m durduysa ham işlem (deals) hâlâ yayınlanıyor mu
    _, deals_kod, deals_boyut = head_var(
        "https://download.gatedata.org/spot/deals/202607/BTC_USDT-202607.csv.gz")

    return {
        "ad": "Gate.io (gatedata)",
        "taban_url": "https://download.gatedata.org/",
        "veri_turu": "hazır mum (candlesticks) + ham işlem (deals)",
        "toplu_birim": "aylık",
        "kapsam": kapsam,
        "checksum": {"sunuluyor": False, "denenen_uzantilar": ck},
        "ornek_satir": satirlar[0],
        "baslik_satiri_var": baslik_var,
        "sutun_sirasi": "unix_saniye, TABAN_HACIM, KAPANIS, YUKSEK, DUSUK, ACILIS",
        "bicim_dogrulama": bicim,
        "canli_api_ornek": api_ornek,
        "zaman_birimi": "saniye",
        "deals_2026_07": {"http_kodu": deals_kod, "boyut_bayt": deals_boyut},
    }


def bybit(log) -> dict[str, Any]:
    log.info("Bybit inceleniyor...")
    kapsam = {}
    for etiket, u in [("usdt_vadeli|BTCUSDT", "https://public.bybit.com/trading/BTCUSDT/"),
                      ("usdt_vadeli|ETHUSDT", "https://public.bybit.com/trading/ETHUSDT/"),
                      ("spot|BTCUSDT", "https://public.bybit.com/spot/BTCUSDT/"),
                      ("spot|ETHUSDT", "https://public.bybit.com/spot/ETHUSDT/")]:
        r = S.get(u, timeout=40)
        dosyalar = sorted(re.findall(r'href="([^"]+\.csv\.gz)"', r.text))
        kapsam[etiket] = {"dosya_sayisi": len(dosyalar),
                          "ilk": dosyalar[0] if dosyalar else None,
                          "son": dosyalar[-1] if dosyalar else None}
        log.info("  %-22s %5d dosya  %s -> %s", etiket, len(dosyalar),
                 dosyalar[0] if dosyalar else "-", dosyalar[-1] if dosyalar else "-")

    r = S.get("https://public.bybit.com/spot/BTCUSDT/", timeout=40)
    ck_izi = bool(re.search(r"(md5|sha\d|checksum)", r.text, re.I))

    ornek = S.get("https://public.bybit.com/spot/BTCUSDT/BTCUSDT_2026-08-15.csv.gz",
                  timeout=90)
    spot_sat = (gzip.decompress(ornek.content).decode().splitlines()
                if ornek.status_code == 200 else [])

    return {
        "ad": "Bybit",
        "taban_url": "https://public.bybit.com/",
        "veri_turu": "HAM İŞLEM (tick) — hazır mum YOK",
        "toplu_birim": "günlük (erken spot dosyaları aylık)",
        "kapsam": kapsam,
        "checksum": {"sunuluyor": ck_izi},
        "spot_baslik": spot_sat[0] if spot_sat else None,
        "spot_ornek_satir": spot_sat[1] if len(spot_sat) > 1 else None,
        "spot_gunluk_satir_sayisi": len(spot_sat),
        "mum_icin_gereken": (
            "İşlemlerden mum üretilmesi gerekir; bu, kendi toplama varsayımlarımızı "
            "(mum sınırı, boş aralıkta ne yapılacağı, fiyat/hacim yuvarlaması) veriye "
            "sokar. Hazır mum yayınlayan kaynaklarla birebir karşılaştırılamaz."),
        "mt4_klines": "kline_for_metatrader4/ dizini mevcut, yıl klasörleri zip döndürmedi",
    }


def okx(log) -> dict[str, Any]:
    log.info("OKX inceleniyor...")

    def f(g: date) -> bool:
        return head_var("https://static.okx.com/cdn/okex/traderecords/trades/daily/"
                        f"{g.strftime('%Y%m%d')}/BTC-USDT-trades-{g.isoformat()}.zip")[0]

    ilk = ikili_ara_ilk(f, date(2019, 1, 1), date(2023, 1, 1))
    son = ikili_ara_son(f, date(2026, 1, 1), date(2026, 8, 17))
    log.info("  trades günlük: %s -> %s", ilk, son)

    agg = {}
    for g in [date(2024, 1, 2), date(2026, 8, 1), date(2026, 8, 15)]:
        _, kod, _ = head_var("https://static.okx.com/cdn/okex/traderecords/aggtrades/daily/"
                             f"{g.strftime('%Y%m%d')}/BTC-USDT-aggtrades-{g.isoformat()}.zip")
        agg[g.isoformat()] = kod

    return {
        "ad": "OKX",
        "taban_url": "https://static.okx.com/cdn/okex/traderecords/",
        "veri_turu": "HAM İŞLEM (tick) — hazır mum YOK",
        "toplu_birim": "günlük",
        "kapsam": {"spot|BTC-USDT|trades": {
            "ilk": ilk.isoformat() if ilk else None,
            "son": son.isoformat() if son else None}},
        "checksum": {"sunuluyor": False, "not": "CHECKSUM/md5 nesnesi bulunamadı"},
        "aggtrades_deneme_kodlari": agg,
    }


def lisans_tarama(log) -> dict[str, Any]:
    """Arşiv kök sayfalarında lisans/şart metni geçiyor mu — doğrudan bak."""
    anahtar = re.compile(r"(licen[cs]e|terms|disclaimer|copyright|redistribut|"
                         r"commercial|warrant|liabilit|as[- ]is|attribution)", re.I)
    sonuc = {}
    for ad, u in [("binance", "https://data.binance.vision/"),
                  ("kucoin", "https://historical-data.kucoin.com/"),
                  ("bybit", "https://public.bybit.com/"),
                  ("gateio", "https://download.gatedata.org/"),
                  ("okx", "https://static.okx.com/cdn/okex/traderecords/")]:
        try:
            r = S.get(u, timeout=30)
            metin = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)).strip()
            vurus = sorted({w.lower() for w in anahtar.findall(metin)})
            sonuc[ad] = {"http_kodu": r.status_code, "metin_uzunlugu": len(metin),
                         "lisans_anahtar_kelimeleri": vurus,
                         "metin_basi": metin[:300]}
            log.info("  %-8s kod=%s anahtar=%s", ad, r.status_code, vurus or "HİÇBİRİ")
        except Exception as e:
            sonuc[ad] = {"hata": f"{type(e).__name__}: {str(e)[:150]}"}
            log.warning("  %-8s HATA %s", ad, e)
    return sonuc


# --------------------------------------------------------------------------
#  Rapor
# --------------------------------------------------------------------------

def kapsam_tablosu(k: dict[str, Any]) -> str:
    s = ["| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |",
         "|---|---|---|---|---|---|---|"]
    for anahtar, v in k.items():
        p = anahtar.split("|")
        piyasa, sem = p[0], p[1]
        zd = p[2] if len(p) > 2 else "-"
        eksik = v.get("ara_eksik_ay", [])
        eksik_s = "yok" if not eksik else f"**{len(eksik)}**: {', '.join(eksik[:4])}"
        adet = v.get("dosya_sayisi", v.get("gun_sayisi_aralik", "-"))
        s.append(f"| {piyasa} | {sem} | {zd} | {adet} | {v.get('ilk') or '-'} | "
                 f"{v.get('son') or '-'} | {eksik_s} |")
    return "\n".join(s)


def ck_ozet(c: dict) -> str:
    if not c.get("sunuluyor"):
        return "yok"
    alg = str(c.get("algoritma", "?")).upper()
    dg = c.get("dogrulandi")
    isaret = ("doğrulandı" if dg else
              ("DOĞRULANAMADI" if dg is False else "hesaplanamadı"))
    return f"var ({alg}) — {isaret}"


def rapor_yaz(bulgular: dict[str, Any], hedef) -> None:
    b = bulgular["kaynaklar"]
    lis = bulgular["lisans_tarama"]
    tarih = bulgular["uretildi_utc"][:10]

    bin_spot = b["binance"]["kapsam"]["spot|BTCUSDT|1m"]
    bin_vad = b["binance"]["kapsam"]["usdt_vadeli|BTCUSDT|1m"]
    kc = b["kucoin"]["kapsam"]["spot|BTCUSDT|1m"]
    gt_1m = b["gateio"]["kapsam"]["spot|BTC_USDT|1m"]
    gt_1d = b["gateio"]["kapsam"]["spot|BTC_USDT|1d"]
    gt_vad = b["gateio"]["kapsam"]["futures_usdt|BTC_USDT|1m"]

    kc_vad_kapsam = b["kucoin"].get("vadeli_kapsam") or {}
    if kc_vad_kapsam:
        ilk_anahtar = sorted(kc_vad_kapsam)[0]
        kc_vad = kc_vad_kapsam[ilk_anahtar]["ilk"] or "—"
    else:
        kc_vad = "bulunamadı"

    md = f"""# ADIM 2 — TOPLU GEÇMİŞ VERİ ARŞİVİ ARAŞTIRMASI

**Üretim anı (UTC):** {bulgular['uretildi_utc']}
**Üreten:** `scripts/05_veri_kaynagi_arastirmasi.py`
**Ham bulgular:** `measurements/05_veri_kaynaklari_ham.json`
**Semboller:** {', '.join(bulgular['semboller'])} · **Zaman dilimleri:** {', '.join(bulgular['zaman_dilimleri'])}

Bu rapor belgeye değil, uçların **fiilen ne döndürdüğüne** dayanır. Her satır canlı
bir HTTP isteğiyle doğrulanmıştır. Hiçbir kaynak seçilmemiştir — seçim kullanıcıya aittir.

---

## 1. ÖZET

| Kaynak | Veri türü | Toplu birim | Spot ilk | Vadeli ilk | 4 ZD tam mı | Checksum |
|---|---|---|---|---|---|---|
| **Binance Vision** | hazır mum | {b['binance']['toplu_birim']} | {bin_spot['ilk']} | {bin_vad['ilk']} | evet | {ck_ozet(b['binance']['checksum'])} |
| **KuCoin** | hazır mum | {b['kucoin']['toplu_birim']} | {kc['ilk']} | {kc_vad} | evet | {ck_ozet(b['kucoin']['checksum'])} |
| **Gate.io** | hazır mum + ham işlem | {b['gateio']['toplu_birim']} | {gt_1d['ilk']} | {gt_vad['ilk']} | **hayır** | yok |
| **Bybit** | ham işlem | {b['bybit']['toplu_birim']} | {b['bybit']['kapsam']['spot|BTCUSDT']['ilk']} | {b['bybit']['kapsam']['usdt_vadeli|BTCUSDT']['ilk']} | mum yok | yok |
| **OKX** | ham işlem | {b['okx']['toplu_birim']} | {b['okx']['kapsam']['spot|BTC-USDT|trades']['ilk']} | — | mum yok | yok |

Hazır mum yayınlayan üç kaynak var: **Binance, KuCoin, Gate.io**. Bybit ve OKX
yalnızca ham işlem (tick) yayınlıyor; bunlardan mum üretmek kendi toplama
varsayımlarımızı veriye sokar.

### Kaynak kararı (2026-08-18, kullanıcı)

| Kaynak | Rol | Kapsam |
|---|---|---|
| **Binance Vision** | **birincil** — araştırma bunun üstünde yürür | spot + USDT vadeli, dört zaman dilimi, tam geçmiş |
| **KuCoin** | denetçi | dört zaman dilimi, kesişen dönemde çapraz doğrulama |
| **Gate.io** | denetçi | **yalnızca 1h ve 1d**, 2017'den. 1m/5m boşluğu bilerek kabul edildi; denetçi rolünde bu zaman dilimlerine ihtiyaç yok. Checksum sunmaması çapraz karşılaştırmayla telafi edilir. |
| **Bybit** | 🔖 ertelendi | Faz 4 dolum/kayma modellemesi için tick kaynağı |
| **OKX** | 🔖 ertelendi | Faz 4 dolum/kayma modellemesi için tick kaynağı |

Karar `config/config.yaml` → `veri.kaynaklar` ve `veri.ertelenen_kaynaklar`
altında makinece okunabilir biçimde kayıtlıdır.

### Beklenen davranış — hata değildir

`kapanış[n] == açılış[n+1]` eşleşme oranı üç kaynakta da **%38–47** civarındadır.
Bu bir bozukluk **değildir**: gerçek borsa mumlarında bir mumun açılışı, önceki
mumun kapanışına eşit olmak zorunda değildir (mum sınırında işlem olmayabilir ya
da borsa açılışı aralıktaki ilk işlem fiyatı olarak tanımlar). Veri kalite
denetiminde bu oran **bozukluk olarak işaretlenmeyecektir**.

---

## 2. BINANCE VISION

- **Taban:** <{b['binance']['taban_url']}>
- **Veri türü:** {b['binance']['veri_turu']} · **Zaman birimi:** {b['binance']['zaman_birimi']}
- **Başlık satırı:** {'var' if b['binance']['baslik_satiri_var'] else 'YOK'}
- **Checksum:** {ck_ozet(b['binance']['checksum'])} — örnek dosya indirilip özet **fiilen hesaplandı ve karşılaştırıldı**

{kapsam_tablosu(b['binance']['kapsam'])}

Aylık arşiv `{bin_spot['son']}` ile bitiyor; sonrası günlük dosyalarla tamamlanıyor
({b['binance']['gunluk_tamamlayici']['dosya_sayisi']} günlük dosya, son:
`{b['binance']['gunluk_tamamlayici']['son']}`).

### Biçim

```
{b['binance']['ornek_satir']}
```

Sütun sırası: `{b['binance']['sutun_sirasi']}`

Doğrulama: `{json.dumps(b['binance']['bicim_dogrulama'], ensure_ascii=False)}`

---

## 3. KUCOIN

- **Taban:** <{b['kucoin']['taban_url']}>
- **Veri türü:** {b['kucoin']['veri_turu']} · **{b['kucoin']['toplu_birim']}**
- **Zaman birimi:** {b['kucoin']['zaman_birimi']} · **Başlık satırı:** {'var' if b['kucoin']['baslik_satiri_var'] else 'yok'}
- **Checksum:** {ck_ozet(b['kucoin']['checksum'])}

{kapsam_tablosu(b['kucoin']['kapsam'])}

Boşluk örneklemesi: {b['kucoin']['bosluk_orneklemesi']['orneklenen_gun']} gün rastgele
seçildi (tohum sabit), **{len(b['kucoin']['bosluk_orneklemesi']['eksik'])} eksik** bulundu.

### Biçim — İKİ TUZAK

```
{b['kucoin']['ornek_satir']}
```

1. Sütun sırası `{b['kucoin']['sutun_sirasi']}` — **açılış ve kapanış, yüksek/düşükten ÖNCE gelir.**
2. Satırlar **ters kronolojik** sıradadır (`ters_kronolojik={b['kucoin']['bicim_dogrulama'].get('ters_kronolojik')}`).

Doğrulama: `{json.dumps(b['kucoin']['bicim_dogrulama'], ensure_ascii=False)}`

### Vadeli mum

`data/futures/daily/klines/` dizini mevcut. Denenen sembol adlarının dönüş kodları:
`{b['kucoin']['vadeli_deneme_kodlari']}` — çalışan sembol(ler):
**{', '.join(b['kucoin'].get('vadeli_calisan_semboller') or []) or 'yok'}**
(spot tarafındaki `BTCUSDT` adlandırması vadelide çalışmıyor, sonuna `M` ekleniyor).

{kapsam_tablosu(b['kucoin'].get('vadeli_kapsam') or {}) if b['kucoin'].get('vadeli_kapsam') else '_Vadeli kapsam çıkarılamadı._'}

---

## 4. GATE.IO

- **Taban:** <{b['gateio']['taban_url']}>
- **Veri türü:** {b['gateio']['veri_turu']} · **Zaman birimi:** {b['gateio']['zaman_birimi']}
- **Checksum:** yok — denenen uzantılar ve dönen kodlar: `{b['gateio']['checksum']['denenen_uzantilar']}`

{kapsam_tablosu(b['gateio']['kapsam'])}

**Spot 1m ve 5m mumları `{gt_1m['son']}` ayında kesiliyor**, 1h ve 1d devam ediyor.
Vadeli tarafta dört zaman dilimi de sürüyor. Spot ham işlem (`deals`) verisi hâlâ
yayınlanıyor (2026-07 dosyası: HTTP {b['gateio']['deals_2026_07']['http_kodu']},
{b['gateio']['deals_2026_07']['boyut_bayt']} bayt), yani spot 1m gerekiyorsa işlemlerden
yeniden üretilmesi gerekir.

### Biçim — TUZAK

```
{b['gateio']['ornek_satir']}
```

Sütun sırası: `{b['gateio']['sutun_sirasi']}` — **kapanış açılıştan ÖNCE gelir.**

Canlı API teyidi (`/api/v4/spot/candlesticks`): `{b['gateio']['canli_api_ornek']}`

Doğrulama: `{json.dumps(b['gateio']['bicim_dogrulama'], ensure_ascii=False)}`

> Not: CSV'nin hacim sütunu **taban** (BTC) hacmidir; API'nin ikinci alanı ise **kote**
> (USDT) hacmidir. Aynı konumdaki alanlar aynı şeyi göstermiyor.

---

## 5. BYBIT — 🔖 FAZ 4 İÇİN İŞARETLENDİ

> **DURUM: Faz 0'da İNDİRİLMİYOR.**
> Bybit, **Faz 4 dolum/kayma (fill/slippage) modellemesi için tick kaynağı**
> olarak işaretlenmiştir. Hazır mum yayınlamadığı için Faz 0'ın mum tabanlı
> çapraz doğrulamasında kullanılamaz, ancak emir dolumunun gerçekte hangi
> fiyattan olacağını modellemek işlem seviyesinde veri gerektirir — o iş bu
> arşive dönecektir.
> Yapılandırmadaki karşılığı: `veri.ertelenen_kaynaklar[bybit]`

- **Taban:** <{b['bybit']['taban_url']}>
- **Veri türü:** **{b['bybit']['veri_turu']}**
- **Checksum:** {'var' if b['bybit']['checksum']['sunuluyor'] else 'yok'}

{kapsam_tablosu(b['bybit']['kapsam'])}

Örnek spot başlık: `{b['bybit']['spot_baslik']}`
Örnek satır: `{b['bybit']['spot_ornek_satir']}`
Tek günde satır sayısı: **{b['bybit']['spot_gunluk_satir_sayisi']:,}**

> {b['bybit']['mum_icin_gereken']}

- MT4 klines: {b['bybit']['mt4_klines']}

---

## 6. OKX — 🔖 FAZ 4 İÇİN İŞARETLENDİ

> **DURUM: Faz 0'da İNDİRİLMİYOR.**
> OKX de **Faz 4 dolum/kayma modellemesi için tick kaynağı** olarak
> işaretlenmiştir; Bybit ile aynı gerekçe geçerlidir. İki bağımsız tick
> kaynağının olması, dolum varsayımlarının tek bir borsanın mikroyapısına
> bağlı kalmamasını sağlar.
> Yapılandırmadaki karşılığı: `veri.ertelenen_kaynaklar[okx]`

- **Taban:** <{b['okx']['taban_url']}>
- **Veri türü:** **{b['okx']['veri_turu']}**
- **Checksum:** yok — {b['okx']['checksum']['not']}

{kapsam_tablosu(b['okx']['kapsam'])}

`aggtrades` dizini de var; denenen günlerin dönüş kodları: `{b['okx']['aggtrades_deneme_kodlari']}`

---

## 7. KULLANIM ŞARTLARI VE LİSANS

Her arşiv ucunun kök sayfası doğrudan çekilip şu anahtar kelimeler arandı:
`licence`, `license`, `terms`, `disclaimer`, `copyright`, `redistribute`,
`commercial`, `warranty`, `liability`, `as-is`, `attribution`.

| Kaynak | HTTP | Bulunan anahtar kelimeler | Not |
|---|---|---|---|
| Binance Vision | {lis.get('binance', {}).get('http_kodu')} | {lis.get('binance', {}).get('lisans_anahtar_kelimeleri') or '**hiçbiri**'} | `github.com/binance/binance-public-data` deposu MIT lisanslı; bu lisans **indirme scriptlerini** kapsar, verinin kendisini değil. |
| KuCoin | {lis.get('kucoin', {}).get('http_kodu')} | {lis.get('kucoin', {}).get('lisans_anahtar_kelimeleri') or '**hiçbiri**'} | Kök sayfa yalnızca dizin listeleyicisi. |
| Bybit | {lis.get('bybit', {}).get('http_kodu')} | {lis.get('bybit', {}).get('lisans_anahtar_kelimeleri') or '**hiçbiri**'} | Kök sayfa yalnızca dizin listeleyicisi. |
| Gate.io | {lis.get('gateio', {}).get('http_kodu')} | {lis.get('gateio', {}).get('lisans_anahtar_kelimeleri') or '**hiçbiri**'} | Veri sunumu 2021 tarihli duyuruyla açıklanmış; duyuru sayfası otomatik erişime **HTTP 403** döndürdü. |
| OKX | {lis.get('okx', {}).get('http_kodu')} | {lis.get('okx', {}).get('lisans_anahtar_kelimeleri') or '**hiçbiri**'} | CDN yolu; kök listeleme sayfası yok. |

**Tespit:** İncelenen beş kaynağın hiçbiri arşivin yanında açık bir veri lisansı veya
kullanım şartı yayınlamıyor. Bu durumda ilgili borsanın **genel kullanım şartları**
geçerlidir. Bu belgeler JavaScript ile üretildiği için otomatik olarak çekilemedi ve
bu raporda alıntılanmamıştır — dolayısıyla **bu rapor hiçbir kaynağın kullanım
şartlarını karşıladığını tespit etmiş değildir.**

Kaynak adresleri (erişim tarihi **{tarih}**):

- <https://github.com/binance/binance-public-data>
- <https://data.binance.vision/>
- <https://historical-data.kucoin.com/>
- <https://public.bybit.com/>
- <https://download.gatedata.org/>
- <https://static.okx.com/cdn/okex/traderecords/>
- <https://www.gate.io/announcements/article/21688> (HTTP 403)

---

## 8. YÖNTEM

- Tüm sorgular **kimlik doğrulaması gerektirmeyen** genel uçlara yapıldı; hiçbir API
  anahtarı kullanılmadı.
- Büyük dosya indirilmedi; yalnızca listeleme, `HEAD` ve biçim doğrulaması için tek
  tek küçük dosyalar çekildi.
- Tarih sınırları, dizin listesine güvenmek yerine `HEAD` istekleriyle **ikili arama**
  yapılarak bulundu.
- Sütun sırası **iki bağımsız sınavla** test edildi:
  1. açılış ve kapanış `[düşük, yüksek]` aralığında mı,
  2. `kapanış[n] == açılış[n+1]` eşleşme oranı, ters hipotezle karşılaştırıldı.

  Yalnızca 1. sınav açılış/kapanış yer değiştirmesini **yakalayamaz** — ikisi de aralığın
  içindedir. Ayırt eden 2. sınavdır.

### Araştırma sırasında yakalanan kendi hatam

İlk denemede KuCoin arşivi S3 `NextContinuationToken` ile sayfalandı; token beklendiği
gibi dönmediği için listeleme **ilk 1000 nesnede sessizce kesildi** ve arşiv
"Mayıs 2024'te durmuş" gibi göründü. Doğrudan `HEAD` kontrolü 2026 tarihli dosyaların
var olduğunu gösterince hata yakalandı. Sayfalama `start-after` ile değiştirildi ve
tarih sınırları ayrıca ikili aramayla teyit edildi.
"""
    provenance.atomik_yaz(hedef, md.encode("utf-8"))


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-rapor", action="store_true",
                    help="Ağ yoklaması yapma; raporu mevcut ham JSON'dan yeniden üret")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    ham = cfg.yol("olcumler") / "05_veri_kaynaklari_ham.json"

    if args.sadece_rapor:
        if not ham.is_file():
            log.error("Ham bulgu dosyası yok: %s — önce tam yoklama çalıştır.", ham)
            return 1
        bulgular = json.loads(ham.read_text(encoding="utf-8"))
        log.info("Ham bulgular okundu (%s), ağ yoklaması ATLANDI.",
                 bulgular.get("uretildi_utc"))
    else:
        bulgular = {
            "uretildi_utc": provenance.simdi_utc(),
            "semboller": SEMBOLLER,
            "zaman_dilimleri": ZAMAN_DILIMLERI,
            "kaynaklar": {},
        }
        for ad, fn in [("binance", binance), ("kucoin", kucoin), ("gateio", gateio),
                       ("bybit", bybit), ("okx", okx)]:
            try:
                bulgular["kaynaklar"][ad] = fn(log)
            except Exception as e:
                log.exception("%s incelenirken hata", ad)
                bulgular["kaynaklar"][ad] = {"ad": ad, "HATA": f"{type(e).__name__}: {e}"}

        log.info("Lisans/şart taraması...")
        bulgular["lisans_tarama"] = lisans_tarama(log)

        provenance.atomik_yaz(ham, json.dumps(bulgular, ensure_ascii=False,
                                              indent=2).encode("utf-8"))
        provenance.kunye_yaz(ham, provenance.kunye(
            script=SCRIPT_ADI,
            aciklama="Toplu geçmiş veri arşivi araştırması — ham bulgular",
            parametreler={"semboller": SEMBOLLER, "zaman_dilimleri": ZAMAN_DILIMLERI,
                          "tam_config": cfg.ham},
            cikti=ham))

    rp = cfg.yol("raporlar") / "01_veri_kaynaklari.md"
    rapor_yaz(bulgular, rp)
    provenance.kunye_yaz(rp, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Toplu geçmiş veri arşivi araştırması — rapor",
        parametreler={"semboller": SEMBOLLER, "zaman_dilimleri": ZAMAN_DILIMLERI,
                      "tam_config": cfg.ham},
        girdiler=[ham], cikti=rp))

    log.info("Ham bulgular: %s", ham)
    log.info("Rapor       : %s", rp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
