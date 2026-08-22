"""Faz 0'ın kanonik parquet verisini NautilusTrader ParquetDataCatalog'a yükler.

Kapsam DURUM.md §2 çalışma alanı cümlesiyle SINIRLI: yalnızca Binance spot,
yalnızca BTCUSDT/ETHUSDT, yalnızca 1h/1d. Kombinasyon listesi
`config/config.yaml` -> `nautilus.yuklenecek_kombinasyonlar`'da — kodda sabit
değer yok.

usdt_vadeli BİLEREK yüklenmiyor: CryptoPerpetual enstrüman tanımı bu iş
paketinin kapsamında değil (bkz. config.yaml'daki not).

Dönüşüm `src/quant/nautilus_koprusu.py` — K7: her dosyada biçim tespit
edilir, varsayılmaz; K6 testleri `08_modul_oz_testleri.py::test_nautilus_koprusu`.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\17_nautilus_katalog_yukle.py

Çıkış kodu 0 = tüm kombinasyonlar yüklendi. Çıkış kodu 1 = en az biri atlandı.
"""

from __future__ import annotations

import json
import shutil

from nautilus_trader.persistence.catalog import ParquetDataCatalog

from quant import config as konfig
from quant import logging_setup, provenance
from quant import nautilus_koprusu as nk

SCRIPT_ADI = "17_nautilus_katalog_yukle"


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)

    katalog_yolu = cfg.yol("nautilus_katalog")
    islenmis = cfg.yol("islenmis_veri")
    venue = cfg.al("nautilus.venue", "BINANCE")
    kombinasyonlar = cfg.al("nautilus.yuklenecek_kombinasyonlar", [])

    if not kombinasyonlar:
        log.error("config.yaml -> nautilus.yuklenecek_kombinasyonlar boş — K1: yapılacak iş yok")
        return 1

    katalog = ParquetDataCatalog(str(katalog_yolu))

    # İDEMPOTENT YENİDEN YÜKLEME (2026-08-22): NautilusTrader çakışan zaman
    # aralıklı yazımı reddeder — kanonik parquet güncellendikten sonra eski
    # katalog kalırsa yeni chunk HİÇ yazılmaz ve iki veri yolu sessizce
    # ayrışırdı (20_strateji_sozlesme_testi bunu yakaladı). Katalog TÜRETİLMİŞ
    # veridir: bar klasörü her koşuda sıfırdan yazılır; enstrüman tanımları
    # (currency_pair) sabittir, dokunulmaz.
    bar_klasoru = katalog_yolu / "data" / "bar"
    if bar_klasoru.is_dir():
        shutil.rmtree(bar_klasoru)
        log.info("Eski katalog bar klasörü temizlendi: %s", bar_klasoru)

    log.info("=" * 78)
    log.info("NAUTILUSTRADER KATALOG YÜKLEME — venue=%s, hedef=%s", venue, katalog_yolu)
    log.info("=" * 78)

    ozet: list[dict] = []
    girdiler: list[str] = []
    for k in kombinasyonlar:
        piyasa, sembol, zd = k["piyasa"], k["sembol"], k["zaman_dilimi"]
        yol = islenmis / "binance" / piyasa / sembol / f"{zd}.parquet"

        if not yol.is_file():
            log.error("  %s %s %s: KAYNAK YOK (%s) — atlandı", piyasa, sembol, zd, yol)
            ozet.append({"piyasa": piyasa, "sembol": sembol, "zaman_dilimi": zd,
                         "durum": "kaynak_yok"})
            continue

        try:
            inst = nk.enstruman(sembol)
            barlar = nk.parquet_dosyasindan_barlar(yol, sembol, zd)
        except ValueError as e:
            # K7: biçim sapması sessizce geçilmez, bu kombinasyon atlanır ve
            # nedeni rapora yazılır.
            log.exception("  %s %s %s: BİÇİM SAPMASI, atlandı", piyasa, sembol, zd)
            ozet.append({"piyasa": piyasa, "sembol": sembol, "zaman_dilimi": zd,
                         "durum": "bicim_sapmasi", "hata": str(e)[:300]})
            continue

        katalog.write_data([inst])
        katalog.write_data(barlar)
        girdiler.append(str(yol))

        log.info("  %s %s %s: %d bar (%s -> %s)", piyasa, sembol, zd, len(barlar),
                 barlar[0].ts_event, barlar[-1].ts_event)
        ozet.append({
            "piyasa": piyasa, "sembol": sembol, "zaman_dilimi": zd,
            "durum": "tamam", "bar_sayisi": len(barlar),
            "ilk_ts_event_ns": barlar[0].ts_event,
            "son_ts_event_ns": barlar[-1].ts_event,
        })

    tamam = sum(1 for o in ozet if o["durum"] == "tamam")
    hepsi = tamam == len(kombinasyonlar)

    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "venue": venue,
        "katalog_yolu": str(katalog_yolu),
        "toplam_kombinasyon": len(kombinasyonlar),
        "yuklenen": tamam,
        "hepsi_tamam": hepsi,
        "kombinasyonlar": ozet,
    }
    hedef = cfg.yol("olcumler") / "17_nautilus_katalog_yukle.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="NautilusTrader katalog yükleme özeti",
        parametreler={"tam_config": cfg.ham}, girdiler=girdiler, cikti=hedef))

    log.info("")
    log.info("TOPLAM: %d/%d kombinasyon yüklendi", tamam, len(kombinasyonlar))
    log.info("Ham sonuç: %s", hedef)
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
