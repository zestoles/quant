"""FAZ 0 — FUNDING VERİ EDİNİMİ (denetimin ACQUISITION + RAW IMMUTABLE ayağı).

Bu script HİÇBİR strateji, backtest, eşik veya parametre araştırması yapmaz.
Tek işi: funding verisini kaynağından ALIP, DEĞİŞTİRMEDEN diske yazmak ve her
alışın künyesini (kaynak, istek parametreleri, edinim anı, yanıt metadatası,
checksum, satır sayısı, min/max zaman damgası) journal'a geçirmek.

Zincir:  SOURCE -> ACQUISITION -> RAW IMMUTABLE   (PARSE/VALIDATE sonraki script)

Uygulanan kurallar (docs/sessiz_hata_kurallari.md):
  K1 — boş yanıt "veri yok" sayılmaz; kesin sonuç döndüren bir sondayla sınanır.
  K2 — zaman damgası birimi/dilimi VARSAYILMAZ; ham hâliyle saklanır, denetim
       bir sonraki scriptte fiilen ölçer.
  K4 — sayfalama ilerlemiyorsa RuntimeError. Sessiz eksik veri yasak.
  K5 — her ağ yanıtı BAYT olarak saklanır; çözme yalnızca denetimde ve açık
       kodlamayla yapılır.
  K7 — biçim dosya başına tespit edilir; arşivden dönem dönem (en eski / orta /
       en yeni) örnek alınır, tek dosya arşivin tamamı için delil sayılmaz.

Ek olarak bu turda bulunan ve koda dönüştürülen iki tuzak:
  * `startTime=0` SESSİZCE "parametre verilmedi" gibi işleniyor -> en ESKİ değil
    en YENİ kayıtlar dönüyor. Bu script `startTime`ı asla 0 ile başlatmaz ve
    tuzağı kanıt olarak ayrıca sondalar.
  * Hatalı parametre HTTP 200 + hata ZARFI döndürüyor (liste değil sözlük).
    `raise_for_status()` bunu geçirir. Bu yüzden her yanıtın TÜRÜ sınanır.

Kodun hiçbir yerinde "funding 8 saatte bir" gibi bir sabit YOKTUR.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quant import config as konf                      # noqa: E402
from quant.kayit import JsonlKaydedici                # noqa: E402
from quant.logging_setup import kur as log_kur        # noqa: E402
from quant.provenance import (                        # noqa: E402
    atomik_yaz, kunye, kunye_yaz, sha256_dosya, simdi_utc,
)

SCRIPT = Path(__file__).name

SEMBOLLER = ["BTCUSDT", "ETHUSDT"]
FAPI = "https://fapi.binance.com"
VISION = "https://data.binance.vision"
VISION_S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
SAYFA_LIMITI = 1000          # Binance belgelenmiş üst sınır
EN_FAZLA_SAYFA = 200         # K4 emniyet supabı: sonsuz döngü yerine hata


def _oturum() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": "quant-funding-audit/0.1 (arastirma)"})
    return s


def _get(s: requests.Session, url: str, params: dict | None, log,
         deneme: int = 5, bekleme: float = 3.0) -> requests.Response:
    son = None
    for d in range(1, deneme + 1):
        try:
            r = s.get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
            son = "HTTP %d: %s" % (r.status_code, r.text[:200])
        except Exception as e:
            son = "%s: %s" % (type(e).__name__, str(e)[:200])
        if d < deneme:
            log.warning("  istek basarisiz (%s), %.0f sn sonra tekrar", son, bekleme * d)
            time.sleep(bekleme * d)
    raise RuntimeError("%s — %d denemede alinamadi: %s" % (url, deneme, son))


def _liste_mi(govde: bytes, url: str, params: dict | None) -> list:
    """HTTP 200 + hata ZARFI tuzagi. Yanit liste degilse sessizce gecilmez."""
    try:
        d = json.loads(govde.decode("utf-8"))
    except Exception as e:
        raise RuntimeError("JSON cozulemedi (%s %s): %s" % (url, params, e)) from e
    if not isinstance(d, list):
        raise RuntimeError(
            "Yanit liste DEGIL — hata zarfi olabilir. url=%s params=%s govde=%s"
            % (url, params, str(d)[:300]))
    return d


# ---------------------------------------------------------------------------
#  1. KAYNAK SONDASI — belge degil, fiili davranis
# ---------------------------------------------------------------------------

def kaynak_sondasi(s: requests.Session, ham: Path, kayit: JsonlKaydedici,
                   log) -> dict[str, Any]:
    sonuc: dict[str, Any] = {"sondalar": []}
    (ham / "binance").mkdir(parents=True, exist_ok=True)

    def sonda(ad: str, url: str, params: dict | None, aciklama: str) -> Any:
        r = _get(s, url, params, log)
        try:
            veri = json.loads(r.content.decode("utf-8"))
            tur = type(veri).__name__
            n = len(veri) if isinstance(veri, (list, dict)) else None
        except Exception:
            veri, tur, n = None, "cozulemedi", None
        k = {
            "sonda": ad, "aciklama": aciklama, "url": r.url,
            "istek_parametreleri": params, "http": r.status_code,
            "yanit_turu": tur, "eleman_sayisi": n,
            "govde_sha256": hashlib.sha256(r.content).hexdigest(),
            "govde_bayt": len(r.content),
            "sunucu_tarihi_basligi": r.headers.get("Date"),
            "edinim_utc": simdi_utc(),
        }
        sonuc["sondalar"].append(k)
        kayit.yaz({"asama": "kaynak_sondasi", **k})
        return veri

    # -- 1a. sunucu saati (K2: bizim saatimize guvenilmiyor)
    sonuc["sunucu_zamani_ham"] = sonda(
        "fapi_time", FAPI + "/fapi/v1/time", None,
        "sunucu saati — zaman damgasi birimi icin bagimsiz capa")

    # -- 1b. funding meta bilgisi (interval SABIT VARSAYILMIYOR)
    fi = sonda("fundingInfo", FAPI + "/fapi/v1/fundingInfo", None,
               "sembol basina funding araligi ve cap/floor — GUNCEL yapilandirma")
    atomik_yaz(ham / "binance" / "fundingInfo_ham.json",
               json.dumps(fi, ensure_ascii=False, indent=1).encode("utf-8"))
    sonuc["fundingInfo_ozet"] = {
        x["symbol"]: {k: x.get(k) for k in
                      ("fundingIntervalHours", "adjustedFundingRateCap",
                       "adjustedFundingRateFloor", "disclaimer", "updateTime")}
        for x in fi if x["symbol"] in SEMBOLLER
    }
    sonuc["fundingInfo_interval_dagilimi"] = dict(
        Counter(x.get("fundingIntervalHours") for x in fi))
    sonuc["fundingInfo_sembol_sayisi"] = len(fi)

    # -- 1c. startTime=0 TUZAGI — kanit olarak olculur, varsayilmaz
    sifir = sonda("startTime_0", FAPI + "/fapi/v1/fundingRate",
                  {"symbol": "BTCUSDT", "startTime": 0, "limit": 3},
                  "startTime=0 gercekten en eskiden mi basliyor?")
    bir = sonda("startTime_1", FAPI + "/fapi/v1/fundingRate",
                {"symbol": "BTCUSDT", "startTime": 1, "limit": 3},
                "startTime=1 ile karsilastirma")
    bos = sonda("parametresiz", FAPI + "/fapi/v1/fundingRate",
                {"symbol": "BTCUSDT", "limit": 3},
                "hic startTime verilmezse ne donuyor?")
    sonuc["startTime_tuzagi"] = {
        "startTime_0_ilk": sifir[0]["fundingTime"] if sifir else None,
        "startTime_1_ilk": bir[0]["fundingTime"] if bir else None,
        "parametresiz_ilk": bos[0]["fundingTime"] if bos else None,
        "sifir_ile_parametresiz_ayni_mi": (sifir == bos),
        "yorum": ("startTime=0 parametresiz cagriyla AYNI sonucu veriyorsa, 0 "
                  "sessizce 'verilmedi' sayiliyor demektir ve en YENI kayitlar "
                  "donuyor — 0'dan ileri sayfalayan bir indirici sessizce "
                  "yalnizca son sayfayi indirir."),
    }

    # -- 1d. hata ZARFI tuzagi — HTTP 200 ama liste degil
    r = _get(s, FAPI + "/fapi/v1/fundingRate",
             {"symbol": "BTCUSDT", "startTime": 1, "limit": SAYFA_LIMITI + 1}, log)
    try:
        gv = json.loads(r.content.decode("utf-8"))
    except Exception:
        gv = None
    sonuc["hata_zarfi_tuzagi"] = {
        "istek": "limit=%d" % (SAYFA_LIMITI + 1), "http": r.status_code,
        "yanit_turu": type(gv).__name__,
        "govde": str(gv)[:300],
        "len_yaniltici_mi": isinstance(gv, dict),
        "len_degeri": len(gv) if isinstance(gv, dict) else None,
        "yorum": ("HTTP 200 donduğu icin raise_for_status() bunu GECIRIR; "
                  "sozluk uzerinde len() 'satir sayisi' gibi gorunur."),
    }
    kayit.yaz({"asama": "kaynak_sondasi", "sonda": "hata_zarfi",
               **sonuc["hata_zarfi_tuzagi"]})

    # -- 1e. arsivin fiili kapsami — S3 listelemesiyle (belgeye guvenilmiyor)
    arsiv: dict[str, Any] = {}
    for sem in SEMBOLLER:
        pref = "data/futures/um/monthly/fundingRate/%s/" % sem
        r = _get(s, VISION_S3, {"delimiter": "/", "prefix": pref}, log)
        atomik_yaz(ham / "binance" / ("s3_listeleme_%s.xml" % sem), r.content)
        kesik = re.findall(r"<IsTruncated>([^<]+)</IsTruncated>", r.text)
        anahtarlar = re.findall(r"<Key>([^<]+)</Key>", r.text)
        if kesik and kesik[0].lower() == "true":
            raise RuntimeError("S3 listelemesi KESIK (%s) — sayfalama gerekli, "
                               "eksik kapsamla devam edilmez (K4)." % sem)
        zipler = sorted(a for a in anahtarlar if a.endswith(".zip"))
        aylar = []
        for a in zipler:
            m = re.search(r"-fundingRate-(\d{4}-\d{2})\.zip$", a)
            if not m:
                raise RuntimeError("Beklenmeyen arsiv dosya adi: %s" % a)
            aylar.append(m.group(1))
        arsiv[sem] = {
            "s3_kesik_mi": kesik[0] if kesik else None,
            "zip_sayisi": len(zipler),
            "checksum_sayisi": sum(1 for a in anahtarlar if a.endswith(".CHECKSUM")),
            "ilk_ay": aylar[0] if aylar else None,
            "son_ay": aylar[-1] if aylar else None,
            "aylar": aylar,
        }
        kayit.yaz({"asama": "kaynak_sondasi", "sonda": "s3_listeleme",
                   "sembol": sem,
                   **{k: v for k, v in arsiv[sem].items() if k != "aylar"}})
    sonuc["arsiv_kapsami"] = arsiv

    # -- 1f. gunluk funding arsivi var mi? (varsayim yok, sorulur)
    r = _get(s, VISION_S3, {"delimiter": "/", "prefix": "data/futures/um/daily/"}, log)
    onekler = re.findall(r"<Prefix>([^<]+)</Prefix>", r.text)
    sonuc["gunluk_um_onekler"] = [p for p in onekler]
    sonuc["gunluk_funding_arsivi_var_mi"] = any("fundingRate" in p for p in onekler)

    # -- 1g. arsivde OLMAYAN ama API'de OLAN aylar sondasi (varsayim degil, HEAD)
    eksik_sonda = {}
    for ay in ["2019-09", "2019-10", "2019-11", "2019-12", "2020-01"]:
        u = ("%s/data/futures/um/monthly/fundingRate/BTCUSDT/"
             "BTCUSDT-fundingRate-%s.zip" % (VISION, ay))
        try:
            h = s.head(u, timeout=30)
            eksik_sonda[ay] = {"http": h.status_code,
                               "boyut": h.headers.get("Content-Length")}
        except Exception as e:
            eksik_sonda[ay] = {"hata": str(e)[:150]}
    sonuc["arsiv_2019_sondasi"] = eksik_sonda
    kayit.yaz({"asama": "kaynak_sondasi", "sonda": "arsiv_2019", **eksik_sonda})

    return sonuc


# ---------------------------------------------------------------------------
#  2. API EDINIMI — sayfalama K4 disipliniyle, ham bayt saklanarak
# ---------------------------------------------------------------------------

def api_edin(s: requests.Session, sem: str, ham: Path, kayit: JsonlKaydedici,
             log) -> dict[str, Any]:
    kok = ham / "binance" / "funding_api" / sem
    kok.mkdir(parents=True, exist_ok=True)

    # K1: once sorgunun CALISTIGI, sonuc dondurmesi kesin bir girdiyle gosterilir.
    r0 = _get(s, FAPI + "/fapi/v1/fundingRate", {"symbol": sem, "limit": 1}, log)
    kanit = _liste_mi(r0.content, r0.url, {"symbol": sem, "limit": 1})
    if not kanit:
        raise RuntimeError("K1: %s icin 'kesin sonuc donmeli' sondasi BOS dondu — "
                           "sorgu bozuk kabul edilir, veri yok denmez." % sem)

    sayfalar: list[dict[str, Any]] = []
    baslangic = 1                     # ASLA 0 (bkz. startTime tuzagi)
    onceki_son = None
    sayfa_no = 0
    toplam_satir = 0

    while True:
        sayfa_no += 1
        if sayfa_no > EN_FAZLA_SAYFA:
            raise RuntimeError("K4: %s — %d sayfa asildi, ilerleme mantigi supheli."
                               % (sem, EN_FAZLA_SAYFA))
        params = {"symbol": sem, "startTime": baslangic, "limit": SAYFA_LIMITI}
        r = _get(s, FAPI + "/fapi/v1/fundingRate", params, log)
        satirlar = _liste_mi(r.content, r.url, params)

        # HAM BAYT — normalize edilmis hicbir sey bunun yerine gecmez
        dosya = kok / ("sayfa_%04d.json" % sayfa_no)
        atomik_yaz(dosya, r.content)

        zamanlar = [x["fundingTime"] for x in satirlar]
        k = {
            "asama": "api_edinim", "sembol": sem, "sayfa": sayfa_no,
            "url": r.url, "istek_parametreleri": params, "http": r.status_code,
            "yanit_basliklari": {h: r.headers.get(h) for h in
                                 ("Date", "Content-Type", "x-mbx-used-weight-1m")},
            "dosya": str(dosya.relative_to(konf.KOK)),
            "sha256": sha256_dosya(dosya),
            "bayt": len(r.content),
            "satir_sayisi": len(satirlar),
            "min_zaman_damgasi": min(zamanlar) if zamanlar else None,
            "max_zaman_damgasi": max(zamanlar) if zamanlar else None,
            "edinim_utc": simdi_utc(),
        }
        kayit.yaz(k)
        sayfalar.append(k)
        toplam_satir += len(satirlar)

        if not satirlar:
            # K1: bos sayfa "bitti" demek DEGILDIR; sorgunun hala calistigi
            # sonuc dondurmesi kesin bir istekle gosterilir.
            kontrol = _liste_mi(
                _get(s, FAPI + "/fapi/v1/fundingRate",
                     {"symbol": sem, "limit": 1}, log).content, "kontrol", None)
            if not kontrol:
                raise RuntimeError("K1: %s — bos sayfa geldi VE kontrol sondasi da "
                                   "bos; sorgu bozuk." % sem)
            log.info("  %s: sayfa %d bos, kontrol sondasi calisiyor -> veri bitti",
                     sem, sayfa_no)
            break

        # K4: ilerleme fiilen dogrulanir
        if onceki_son is not None and min(zamanlar) <= onceki_son:
            raise RuntimeError(
                "K4: %s sayfa %d ilerlemedi — onceki son=%s, yeni min=%s."
                % (sem, sayfa_no, onceki_son, min(zamanlar)))
        onceki_son = max(zamanlar)
        baslangic = onceki_son + 1
        time.sleep(0.2)

    return {"sembol": sem, "sayfa_sayisi": len(sayfalar),
            "toplam_satir": toplam_satir, "sayfalar": sayfalar,
            "klasor": str(kok.relative_to(konf.KOK))}


# ---------------------------------------------------------------------------
#  3. ARSIV EDINIMI — checksum dogrulamali, ham zip saklanarak
# ---------------------------------------------------------------------------

def arsiv_edin(s: requests.Session, sem: str, aylar: list[str], ham: Path,
               kayit: JsonlKaydedici, log) -> dict[str, Any]:
    kok = ham / "binance" / "funding_arsiv" / sem
    kok.mkdir(parents=True, exist_ok=True)
    dosyalar: list[dict[str, Any]] = []

    for ay in aylar:
        ad = "%s-fundingRate-%s.zip" % (sem, ay)
        hedef = kok / ad
        url = "%s/data/futures/um/monthly/fundingRate/%s/%s" % (VISION, sem, ad)
        if hedef.is_file():
            dosyalar.append({"ay": ay, "dosya": ad, "durum": "zaten_vardi",
                             "sha256": sha256_dosya(hedef),
                             "bayt": hedef.stat().st_size})
            continue

        r = _get(s, url, None, log)
        rc = _get(s, url + ".CHECKSUM", None, log)
        metin = rc.content.decode("utf-8", errors="replace").strip()
        beklenen = metin.split()[0].lower() if metin else None
        hesaplanan = hashlib.sha256(r.content).hexdigest()
        if not beklenen:
            raise RuntimeError("CHECKSUM dosyasi bos: %s" % ad)
        if hesaplanan != beklenen:
            raise RuntimeError("Checksum uyusmuyor: %s beklenen=%s hesaplanan=%s"
                               % (ad, beklenen, hesaplanan))
        atomik_yaz(hedef, r.content)
        k = {"asama": "arsiv_edinim", "sembol": sem, "ay": ay, "url": url,
             "http": r.status_code, "dosya": str(hedef.relative_to(konf.KOK)),
             "bayt": len(r.content), "sha256": hesaplanan,
             "checksum_kaynaktan_dogrulandi": True,
             "checksum_algoritmasi": "sha256",
             "son_degistirilme_basligi": r.headers.get("Last-Modified"),
             "edinim_utc": simdi_utc()}
        kayit.yaz(k)
        dosyalar.append({"ay": ay, "dosya": ad, "durum": "indirildi",
                         "sha256": hesaplanan, "bayt": len(r.content),
                         "son_degistirilme": r.headers.get("Last-Modified")})
        time.sleep(0.05)

    return {"sembol": sem, "ay_sayisi": len(dosyalar), "dosyalar": dosyalar,
            "klasor": str(kok.relative_to(konf.KOK))}


# ---------------------------------------------------------------------------
#  4. IKINCIL BORSALAR + UCUNCU TARAF — yalnizca sanity check ornekleri
# ---------------------------------------------------------------------------

def ikincil_edin(s: requests.Session, ham: Path, kayit: JsonlKaydedici,
                 log) -> dict[str, Any]:
    """Birincil sinyal DEGIL. Yalnizca isaret/buyukluk karsilastirmasi icin."""
    sonuc: dict[str, Any] = {}
    simdi_ms = int(time.time() * 1000)
    bas_ms = simdi_ms - 45 * 24 * 3600 * 1000

    istekler = [
        ("kucoin", "XBTUSDTM",
         "https://api-futures.kucoin.com/api/v1/contract/funding-rates",
         {"symbol": "XBTUSDTM", "from": bas_ms, "to": simdi_ms}),
        ("kucoin", "ETHUSDTM",
         "https://api-futures.kucoin.com/api/v1/contract/funding-rates",
         {"symbol": "ETHUSDTM", "from": bas_ms, "to": simdi_ms}),
        ("gateio", "BTC_USDT",
         "https://api.gateio.ws/api/v4/futures/usdt/funding_rate",
         {"contract": "BTC_USDT", "limit": 1000}),
        ("gateio", "ETH_USDT",
         "https://api.gateio.ws/api/v4/futures/usdt/funding_rate",
         {"contract": "ETH_USDT", "limit": 1000}),
        ("bybit", "BTCUSDT",
         "https://api.bybit.com/v5/market/funding/history",
         {"category": "linear", "symbol": "BTCUSDT", "limit": 200}),
        ("bybit", "ETHUSDT",
         "https://api.bybit.com/v5/market/funding/history",
         {"category": "linear", "symbol": "ETHUSDT", "limit": 200}),
        ("okx", "BTC-USDT-SWAP",
         "https://www.okx.com/api/v5/public/funding-rate-history",
         {"instId": "BTC-USDT-SWAP", "limit": 100}),
        ("okx", "ETH-USDT-SWAP",
         "https://www.okx.com/api/v5/public/funding-rate-history",
         {"instId": "ETH-USDT-SWAP", "limit": 100}),
    ]
    for borsa, sem, url, params in istekler:
        kok = ham / borsa / "funding"
        kok.mkdir(parents=True, exist_ok=True)
        try:
            r = _get(s, url, params, log, deneme=3)
            dosya = kok / ("%s.json" % sem)
            atomik_yaz(dosya, r.content)
            k = {"asama": "ikincil_edinim", "borsa": borsa, "sembol": sem,
                 "url": r.url, "istek_parametreleri": params, "http": r.status_code,
                 "dosya": str(dosya.relative_to(konf.KOK)),
                 "bayt": len(r.content), "sha256": sha256_dosya(dosya),
                 "edinim_utc": simdi_utc()}
        except Exception as e:
            k = {"asama": "ikincil_edinim", "borsa": borsa, "sembol": sem,
                 "url": url, "istek_parametreleri": params,
                 "hata": "%s: %s" % (type(e).__name__, str(e)[:250]),
                 "edinim_utc": simdi_utc()}
        kayit.yaz(k)
        sonuc.setdefault(borsa, []).append(k)
        time.sleep(0.2)

    # Ucuncu taraf (CoinGlass) — KANIT DEGIL, yalnizca mertebe alarmi.
    try:
        r = s.get("https://open-api-v4.coinglass.com/api/futures/funding-rate/history",
                  params={"exchange": "Binance", "symbol": "BTCUSDT", "interval": "8h"},
                  timeout=30)
        govde = r.content.decode("utf-8", errors="replace")[:400]
        sonuc["coinglass"] = {"asama": "ucuncu_taraf", "http": r.status_code,
                              "govde": govde,
                              "kullanilabilir": r.status_code == 200 and '"code":"0"' in govde}
    except Exception as e:
        sonuc["coinglass"] = {"asama": "ucuncu_taraf",
                              "hata": "%s: %s" % (type(e).__name__, str(e)[:200]),
                              "kullanilabilir": False}
    kayit.yaz(sonuc["coinglass"])
    return sonuc


# ---------------------------------------------------------------------------

def main() -> int:
    cfg = konf.yukle()
    log = log_kur("32_funding_edinim", cfg)
    ham = cfg.yol("ham_veri")
    olcum = cfg.yol("olcumler")
    journal = olcum / "32_funding_edinim_journal.jsonl"

    log.info("=" * 70)
    log.info("FUNDING VERI EDINIMI — strateji/backtest YOK, yalnizca veri")
    log.info("=" * 70)

    s = _oturum()
    t0 = time.time()
    with JsonlKaydedici(journal) as kayit:
        log.info("[1/4] Kaynak sondasi (belge degil, fiili davranis)")
        kaynak = kaynak_sondasi(s, ham, kayit, log)
        log.info("  arsiv kapsami: %s",
                 {k: (v["ilk_ay"], v["son_ay"], v["zip_sayisi"])
                  for k, v in kaynak["arsiv_kapsami"].items()})
        log.info("  startTime=0 tuzagi: 0 ile parametresiz ayni mi? %s",
                 kaynak["startTime_tuzagi"]["sifir_ile_parametresiz_ayni_mi"])

        log.info("[2/4] API edinimi (sayfalama, K4)")
        api = {}
        for sem in SEMBOLLER:
            api[sem] = api_edin(s, sem, ham, kayit, log)
            log.info("  %s: %d sayfa, %d satir", sem,
                     api[sem]["sayfa_sayisi"], api[sem]["toplam_satir"])

        log.info("[3/4] Arsiv edinimi (checksum dogrulamali)")
        arsiv = {}
        for sem in SEMBOLLER:
            arsiv[sem] = arsiv_edin(s, sem, kaynak["arsiv_kapsami"][sem]["aylar"],
                                    ham, kayit, log)
            log.info("  %s: %d ay dosyasi", sem, arsiv[sem]["ay_sayisi"])

        log.info("[4/4] Ikincil borsalar + ucuncu taraf ornekleri")
        ikincil = ikincil_edin(s, ham, kayit, log)

    sonuc = {
        "script": SCRIPT,
        "amac": "funding verisi edinimi — ham, degistirilmemis",
        "calisma_suresi_saniye": round(time.time() - t0, 1),
        "semboller": SEMBOLLER,
        "kaynak_sondasi": kaynak,
        "api_edinim": api,
        "arsiv_edinim": arsiv,
        "ikincil": ikincil,
        "journal": str(journal.relative_to(konf.KOK)),
    }
    hedef = olcum / "32_funding_edinim.json"
    atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False, indent=1).encode("utf-8"))
    kunye_yaz(hedef, kunye(
        script=SCRIPT,
        aciklama=("Funding verisi edinimi: Binance API + Vision arsivi + ikincil "
                  "borsalar. Ham yanitlar data/raw altinda degistirilmeden saklandi."),
        parametreler={"semboller": SEMBOLLER, "fapi": FAPI, "vision": VISION,
                      "sayfa_limiti": SAYFA_LIMITI, "en_fazla_sayfa": EN_FAZLA_SAYFA,
                      "startTime_baslangici": 1,
                      "not": "startTime ASLA 0 degil — 0 sessizce 'verilmedi' sayiliyor"},
        cikti=hedef,
    ))
    log.info("Bitti — %s (%.1f sn)", hedef.name, sonuc["calisma_suresi_saniye"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
