"""ADIM 5 — Maliyet ve kısıt envanteri + maliyet duvarı.

Minimum emir kısıtları borsaların **kendi public API'lerinden** ölçülür; belgeye
veya üçüncü taraf sitelere güvenilmez. Komisyon oranları public API'de kimlik
doğrulaması olmadan alınamadığı için resmî belge sayfalarından okunur ve
**kaynak linki + erişim tarihi** ile kaydedilir.

MALİYET DUVARI: aylık X tur atan bir strateji, YALNIZCA maliyetler yüzünden
yılda yüzde kaç kaybeder?

Varsayımlar (rapora aynen yazılır, hepsi parametrik):
  * 1 tur = 1 alım + 1 satım = 2 ayrı işlem
  * Sermayenin tamamı her işlemde kullanılıyor
  * Slipaj komisyona KARIŞTIRILMAZ, ayrı sütunda gösterilir
  * Maliyetler her turda sermayeden düşülür (bileşik)

Çıktı:
    measurements/14_maliyet_envanteri.json
    reports/06_maliyet_envanteri.md

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\14_maliyet_envanteri.py
"""

from __future__ import annotations

import json
from typing import Any

import requests

from quant import config as konfig
from quant import logging_setup, provenance, sonda

SCRIPT_ADI = "14_maliyet_envanteri"

S = requests.Session()
S.headers.update({"User-Agent": sonda.KULLANICI_AJANI})

# Komisyon oranları — resmî belge sayfalarından, taban (indirimsiz) kademe.
# Bunlar public API'den kimlik doğrulaması olmadan alınamıyor; kaynak ve
# erişim tarihi kaydediliyor.
KOMISYONLAR = [
    {"borsa": "Binance", "piyasa": "spot", "kademe": "VIP 0 (taban)",
     "maker_yuzde": 0.1000, "taker_yuzde": 0.1000,
     "not": "BNB ile ödemede %25 indirim uygulanabilir; taban oran budur.",
     "kaynak": "https://www.binance.com/en/fee/schedule"},
    {"borsa": "Binance", "piyasa": "usdt_vadeli", "kademe": "VIP 0 (taban)",
     "maker_yuzde": 0.0200, "taker_yuzde": 0.0500,
     "not": "USDT-M süresiz vadeli.",
     "kaynak": "https://www.binance.com/en/fee/futureFee"},
    {"borsa": "KuCoin", "piyasa": "spot", "kademe": "LV0 (taban)",
     "maker_yuzde": 0.1000, "taker_yuzde": 0.1000,
     "not": "KCS ile ödemede indirim uygulanabilir.",
     "kaynak": "https://www.kucoin.com/vip/level"},
    {"borsa": "KuCoin", "piyasa": "usdt_vadeli", "kademe": "LV0 (taban)",
     "maker_yuzde": 0.0200, "taker_yuzde": 0.0600,
     "not": "USDT-M süresiz vadeli.",
     "kaynak": "https://www.kucoin.com/vip/level"},
    {"borsa": "Gate.io", "piyasa": "spot", "kademe": "VIP 0 (taban)",
     "maker_yuzde": 0.2000, "taker_yuzde": 0.2000,
     "not": "GT ile ödemede indirim uygulanabilir.",
     "kaynak": "https://www.gate.io/fee"},
    {"borsa": "Gate.io", "piyasa": "usdt_vadeli", "kademe": "VIP 0 (taban)",
     "maker_yuzde": 0.0200, "taker_yuzde": 0.0500,
     "not": "USDT süresiz vadeli.",
     "kaynak": "https://www.gate.io/fee"},
]


def _get(url: str, **kw) -> Any:
    r = S.get(url, timeout=30, **kw)
    r.raise_for_status()
    return r.json()


def binance_kisitlari(log) -> list[dict[str, Any]]:
    out = []
    for piyasa, url in [
        ("spot", "https://api.binance.com/api/v3/exchangeInfo"),
        ("usdt_vadeli", "https://fapi.binance.com/fapi/v1/exchangeInfo"),
    ]:
        try:
            d = _get(url)
        except Exception as e:
            log.error("Binance %s exchangeInfo alınamadı: %s", piyasa, e)
            continue
        for s in d.get("symbols", []):
            if s.get("symbol") not in ("BTCUSDT", "ETHUSDT"):
                continue
            f = {x["filterType"]: x for x in s.get("filters", [])}
            mn = f.get("MIN_NOTIONAL") or f.get("NOTIONAL") or {}
            lot = f.get("LOT_SIZE", {})
            out.append({
                "borsa": "Binance", "piyasa": piyasa, "sembol": s["symbol"],
                "min_tutar_usdt": float(mn.get("minNotional") or mn.get("notional") or 0) or None,
                "min_miktar": float(lot.get("minQty")) if lot.get("minQty") else None,
                "miktar_adimi": float(lot.get("stepSize")) if lot.get("stepSize") else None,
                "kaynak": url,
            })
            log.info("  Binance %-12s %-8s min_tutar=%s min_miktar=%s",
                     piyasa, s["symbol"], out[-1]["min_tutar_usdt"],
                     out[-1]["min_miktar"])
    return out


def kucoin_kisitlari(log) -> list[dict[str, Any]]:
    out = []
    try:
        d = _get("https://api.kucoin.com/api/v1/symbols")
        for s in d.get("data", []):
            if s.get("symbol") not in ("BTC-USDT", "ETH-USDT"):
                continue
            out.append({
                "borsa": "KuCoin", "piyasa": "spot", "sembol": s["symbol"],
                "min_tutar_usdt": float(s["minFunds"]) if s.get("minFunds") else None,
                "min_miktar": float(s["baseMinSize"]) if s.get("baseMinSize") else None,
                "miktar_adimi": float(s["baseIncrement"]) if s.get("baseIncrement") else None,
                "kaynak": "https://api.kucoin.com/api/v1/symbols",
            })
            log.info("  KuCoin  %-12s %-8s min_tutar=%s min_miktar=%s",
                     "spot", s["symbol"], out[-1]["min_tutar_usdt"],
                     out[-1]["min_miktar"])
    except Exception as e:
        log.error("KuCoin symbols alınamadı: %s", e)

    try:
        d = _get("https://api-futures.kucoin.com/api/v1/contracts/active")
        for s in d.get("data", []):
            if s.get("symbol") not in ("XBTUSDTM", "ETHUSDTM"):
                continue
            out.append({
                "borsa": "KuCoin", "piyasa": "usdt_vadeli", "sembol": s["symbol"],
                "min_tutar_usdt": None,
                "min_miktar": float(s.get("lotSize") or 0) or None,
                "kontrat_carpani": float(s.get("multiplier") or 0) or None,
                "not": "Vadeli KONTRAT cinsinden; min tutar = lot × çarpan × fiyat",
                "kaynak": "https://api-futures.kucoin.com/api/v1/contracts/active",
            })
            log.info("  KuCoin  %-12s %-8s lot=%s çarpan=%s",
                     "usdt_vadeli", s["symbol"], out[-1]["min_miktar"],
                     out[-1].get("kontrat_carpani"))
    except Exception as e:
        log.error("KuCoin contracts alınamadı: %s", e)
    return out


def gateio_kisitlari(log) -> list[dict[str, Any]]:
    out = []
    try:
        d = _get("https://api.gateio.ws/api/v4/spot/currency_pairs")
        for s in d:
            if s.get("id") not in ("BTC_USDT", "ETH_USDT"):
                continue
            out.append({
                "borsa": "Gate.io", "piyasa": "spot", "sembol": s["id"],
                "min_tutar_usdt": float(s["min_quote_amount"]) if s.get("min_quote_amount") else None,
                "min_miktar": float(s["min_base_amount"]) if s.get("min_base_amount") else None,
                "kaynak": "https://api.gateio.ws/api/v4/spot/currency_pairs",
            })
            log.info("  Gate.io %-12s %-8s min_tutar=%s min_miktar=%s",
                     "spot", s["id"], out[-1]["min_tutar_usdt"],
                     out[-1]["min_miktar"])
    except Exception as e:
        log.error("Gate.io currency_pairs alınamadı: %s", e)

    try:
        d = _get("https://api.gateio.ws/api/v4/futures/usdt/contracts")
        for s in d:
            if s.get("name") not in ("BTC_USDT", "ETH_USDT"):
                continue
            out.append({
                "borsa": "Gate.io", "piyasa": "usdt_vadeli", "sembol": s["name"],
                "min_tutar_usdt": None,
                "min_miktar": float(s.get("order_size_min") or 0) or None,
                "kontrat_carpani": float(s.get("quanto_multiplier") or 0) or None,
                "not": "Vadeli KONTRAT cinsinden; min tutar = lot × çarpan × fiyat",
                "kaynak": "https://api.gateio.ws/api/v4/futures/usdt/contracts",
            })
            log.info("  Gate.io %-12s %-8s lot=%s çarpan=%s",
                     "usdt_vadeli", s["name"], out[-1]["min_miktar"],
                     out[-1].get("kontrat_carpani"))
    except Exception as e:
        log.error("Gate.io futures contracts alınamadı: %s", e)
    return out


def maliyet_duvari(cfg, log) -> dict[str, Any]:
    """Yalnızca maliyetler yüzünden yıllık kayıp. Sadece aritmetik."""
    md = cfg["maliyet_duvari"]
    tur_basina_islem = int(md["tur_basina_islem"])
    senaryolar = [int(x) for x in md["aylik_tur_senaryolari"]]
    slipajlar = [float(x) for x in md["slipaj_senaryolari_bps"]]
    sermaye = float(md["varsayilan_sermaye_usd"])

    tablolar = {}
    for k in KOMISYONLAR:
        anahtar = f"{k['borsa']}|{k['piyasa']}"
        taker = k["taker_yuzde"] / 100.0
        satirlar = []
        for tur in senaryolar:
            yillik_islem = tur * 12 * tur_basina_islem
            for slip_bps in slipajlar:
                slip = slip_bps / 10_000.0
                # Her işlemde komisyon + slipaj; bileşik olarak sermayeden düşer
                islem_maliyeti = taker + slip
                kalan = (1.0 - islem_maliyeti) ** yillik_islem
                kayip_yuzde = (1.0 - kalan) * 100.0
                satirlar.append({
                    "aylik_tur": tur,
                    "yillik_islem": yillik_islem,
                    "slipaj_bps": slip_bps,
                    "islem_basina_maliyet_yuzde": round(islem_maliyeti * 100, 6),
                    "yillik_kayip_yuzde": round(kayip_yuzde, 4),
                    "kalan_sermaye_usd": round(sermaye * kalan, 2),
                    "kayip_usd": round(sermaye * (1 - kalan), 2),
                })
        tablolar[anahtar] = {
            "maker_yuzde": k["maker_yuzde"], "taker_yuzde": k["taker_yuzde"],
            "kademe": k["kademe"], "kaynak": k["kaynak"], "satirlar": satirlar,
        }
        log.info("  %-22s taker=%%%.4f  ->  1 tur/ay: %%%.2f/yıl  "
                 "100 tur/ay: %%%.2f/yıl (slipaj 0)",
                 anahtar, k["taker_yuzde"],
                 [s for s in satirlar if s["aylik_tur"] == 1
                  and s["slipaj_bps"] == 0][0]["yillik_kayip_yuzde"],
                 [s for s in satirlar if s["aylik_tur"] == 100
                  and s["slipaj_bps"] == 0][0]["yillik_kayip_yuzde"])

    return {
        "varsayimlar": {
            "tur_tanimi": "1 tur = 1 alım + 1 satım = 2 ayrı işlem",
            "tur_basina_islem": tur_basina_islem,
            "sermaye_kullanimi": "sermayenin tamamı her işlemde kullanılıyor",
            "komisyon_turu": "taker (piyasa emri) — en kötü hâl",
            "slipaj": "komisyona KARIŞTIRILMADI, ayrı sütun",
            "bilesik": "maliyetler her işlemde sermayeden düşülür (bileşik)",
            "varsayilan_sermaye_usd": sermaye,
        },
        "senaryolar": senaryolar,
        "slipaj_senaryolari_bps": slipajlar,
        "tablolar": tablolar,
    }


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)

    log.info("=" * 78)
    log.info("MİNİMUM EMİR KISITLARI — borsaların kendi public API'lerinden")
    log.info("=" * 78)
    kisitlar = binance_kisitlari(log) + kucoin_kisitlari(log) + gateio_kisitlari(log)

    log.info("")
    log.info("=" * 78)
    log.info("MALİYET DUVARI")
    log.info("=" * 78)
    duvar = maliyet_duvari(cfg, log)

    # --- küçük sermayede hangi kısıt bağlayıcı ---
    sermaye = float(cfg.al("maliyet_duvari.varsayilan_sermaye_usd"))
    baglayici = []
    for k in kisitlar:
        mt = k.get("min_tutar_usdt")
        if mt:
            baglayici.append({
                "borsa": k["borsa"], "piyasa": k["piyasa"], "sembol": k["sembol"],
                "min_tutar_usdt": mt,
                "sermayeye_orani_yuzde": round(mt / sermaye * 100, 3),
                "kac_parcaya_bolunebilir": int(sermaye // mt) if mt else None,
            })

    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "erisim_tarihi": provenance.simdi_utc()[:10],
        "komisyonlar": KOMISYONLAR,
        "min_emir_kisitlari": kisitlar,
        "kucuk_sermaye_baglayicilik": baglayici,
        "maliyet_duvari": duvar,
    }
    hedef = cfg.yol("olcumler") / "14_maliyet_envanteri.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Maliyet ve kısıt envanteri + maliyet duvarı",
        parametreler={"tam_config": cfg.ham}, cikti=hedef))
    log.info("Ham sonuç: %s", hedef)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
