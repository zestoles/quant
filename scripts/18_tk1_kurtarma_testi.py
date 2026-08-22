"""KABUL KRİTERİ — kalıcı durum zinciri ani ölüme dayanıklı mı?

`docs/tasarim_kisitlari.md` **TK-1 madde 6**: ölmeye dayanıklılık iddia değil,
test edilir. `10_indirme_kesinti_testi.py` bunu indirici için yapıyordu; bu
script aynı disiplini Faz 1'de kurulan **durum kalıcılığı zinciri** için yapar:

    NautilusTrader Cache  ->  Memurai (Redis)  ->  disk (AOF)

Üç şey kanıtlanır — hepsi bilinen cevaplı (K6):

  A. **Memurai AOF ani ölümde veri kaybetmiyor.** Bilinen bir anahtar yazılır,
     süreç SERT öldürülür (temiz kapanış DEĞİL), kurtarma sonrası değer birebir
     aynı olmalı.
  B. **Otomatik kurtarma gerçekten devreye giriyor.** Windows servis kurtarma
     eylemi (`sc.exe failure`) elle müdahale olmadan servisi geri getirmeli;
     süre ölçülür ve rapora yazılır.
  C. **NautilusTrader'ın kendi Cache'i bu zincirden sağ çıkıyor.** Gerçek bir
     `Order` nesnesi cache'e yazılır, Memurai öldürülür, kurtarma sonrası
     TAZE bir adapter ile geri okunur ve alanları birebir karşılaştırılır.

KAPSAM SINIRI — dürüstlük kaydı:
    Bu test, durumun **kalıcılığını** kanıtlar. NautilusTrader'ın borsa
    tarafıyla yaptığı **mutabakatı** (reconciliation: yerel durum ile borsadaki
    gerçek emir/pozisyon durumunun karşılaştırılması) KANITLAMAZ — o, canlı bir
    borsa bağlantısı gerektirir ve Faz 5/6 kapsamındadır. Burada kanıtlanan,
    mutabakatın üzerine kurulacağı zeminin (yeniden başlangıçta yerel durumun
    var olması) sağlam olduğudur.

YÜKSELTİLMİŞ ÇALIŞTIRMA GEREKİR: süreci sert öldürmek yönetici hakkı ister.
Yükseltilmemiş oturumda test ÇALIŞMAZ ve çıkış kodu 2 döner — "test edilemedi"
asla "geçti" sayılmaz (K1).

Çalıştırma (yönetici PowerShell):
    .venv\\Scripts\\python.exe scripts\\18_tk1_kurtarma_testi.py

Çıkış 0 = zincir ani ölüme dayanıklı · 1 = DAYANIKLI DEĞİL, kullanma
       · 2 = test edilemedi (yetki yok / önkoşul eksik)
"""

from __future__ import annotations

import ctypes
import json
import subprocess
import time
from pathlib import Path

import msgspec

from nautilus_trader.cache.config import CacheConfig
from nautilus_trader.cache.database import CacheDatabaseAdapter
from nautilus_trader.common.component import TestClock
from nautilus_trader.common.config import DatabaseConfig
from nautilus_trader.common.factories import OrderFactory
from nautilus_trader.core.uuid import UUID4
from nautilus_trader.model.enums import OrderSide
from nautilus_trader.model.identifiers import (
    InstrumentId,
    StrategyId,
    Symbol,
    TraderId,
    Venue,
)
from nautilus_trader.model.objects import Quantity
from nautilus_trader.serialization.serializer import MsgSpecSerializer

from quant import config as konfig
from quant import logging_setup, provenance
from quant.dogrulama import Dogrulayici

SCRIPT_ADI = "18_tk1_kurtarma_testi"

CLI = Path(r"C:\Program Files\Memurai\memurai-cli.exe")
SERVIS = "Memurai"

# Bilinen cevaplar — testin tamamı bu sabitlere karşı doğrulanır.
BILINEN_ANAHTAR = "tk1:kabul:anahtar"
BILINEN_DEGER = "tk1-kabul-degeri-20260820"
KURTARMA_ZAMAN_ASIMI_SN = 90


def _yonetici_mi() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _cli(*args: str, zaman_asimi: int = 20) -> str:
    r = subprocess.run([str(CLI), *args], capture_output=True, timeout=zaman_asimi)
    return r.stdout.decode("utf-8", errors="replace").strip()


def _servis_durumu() -> str:
    r = subprocess.run(["sc.exe", "query", SERVIS], capture_output=True, timeout=20)
    cikti = r.stdout.decode("utf-8", errors="replace")
    return "RUNNING" if "RUNNING" in cikti else ("STOPPED" if "STOPPED" in cikti else "?")


def _canli_mi() -> bool:
    try:
        return _cli("PING", zaman_asimi=5) == "PONG"
    except Exception:
        return False


def _adapter(trader_id: TraderId) -> CacheDatabaseAdapter:
    cfg = CacheConfig(
        database=DatabaseConfig(type="redis", host="127.0.0.1", port=6379),
        timestamps_as_iso8601=True,
    )
    ser = MsgSpecSerializer(
        encoding=msgspec.msgpack, timestamps_as_str=True, timestamps_as_iso8601=True,
    )
    return CacheDatabaseAdapter(
        trader_id=trader_id, instance_id=UUID4(), serializer=ser, config=cfg,
    )


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)

    log.info("=" * 78)
    log.info("TK-1 KABUL TESTİ — kalıcı durum zinciri ani ölüme dayanıklı mı?")
    log.info("Zincir: NautilusTrader Cache -> Memurai (Redis) -> disk (AOF)")
    log.info("=" * 78)

    # -- önkoşullar. K1: "test edilemedi" asla "geçti" sayılmaz. ------------
    if not _yonetici_mi():
        log.error("YÖNETİCİ HAKKI YOK — süreç sert öldürülemez, test ÇALIŞTIRILAMADI.")
        log.error("Yönetici PowerShell'de yeniden çalıştır. Çıkış kodu 2.")
        return 2
    if not CLI.is_file():
        log.error("memurai-cli.exe bulunamadı: %s — test ÇALIŞTIRILAMADI.", CLI)
        return 2
    if not _canli_mi():
        log.error("Memurai yanıt vermiyor (PING != PONG) — test ÇALIŞTIRILAMADI.")
        return 2

    d = Dogrulayici("tk1_kurtarma_zinciri", log)

    # -- yapılandırma değişmezleri (öldürmeden önce) -----------------------
    aof = _cli("CONFIG", "GET", "appendonly").splitlines()
    d.esit("AOF açık", aof[-1] if aof else None, "yes",
           "AOF kapalıysa ani ölümde son yazmalar diske hiç ulaşmaz")

    kurtarma = subprocess.run(["sc.exe", "qfailure", SERVIS],
                              capture_output=True, timeout=20
                              ).stdout.decode("utf-8", errors="replace")
    d.dogru("servis kurtarma eylemi tanımlı", "RESTART" in kurtarma.upper(),
            "tanımlı değilse süreç öldüğünde servis ölü kalır (makine yeniden "
            "başlamadıkça Automatic başlatma devreye girmez)")

    # -- A + C: bilinen durumu yaz -----------------------------------------
    _cli("SET", BILINEN_ANAHTAR, BILINEN_DEGER)

    trader_id = TraderId("TESTER-001")
    adapter = _adapter(trader_id)
    clock = TestClock()
    fabrika = OrderFactory(trader_id=trader_id, strategy_id=StrategyId("S-001"), clock=clock)
    emir = fabrika.market(
        instrument_id=InstrumentId(symbol=Symbol("BTCUSDT"), venue=Venue("BINANCE")),
        order_side=OrderSide.BUY,
        quantity=Quantity(0.001, precision=8),
    )
    adapter.add_order(emir)
    beklenen_emir_id = str(emir.client_order_id)
    beklenen_miktar = str(emir.quantity)
    beklenen_yon = int(emir.side)
    log.info("Yazıldı: anahtar=%s · emir=%s %s", BILINEN_ANAHTAR,
             beklenen_emir_id, beklenen_miktar)

    # AOF `everysec` politikasında son yazmanın diske inmesi için pay bırak.
    time.sleep(2)

    # -- ANİ ÖLÜM ----------------------------------------------------------
    log.info("")
    log.info("--- SÜREÇ SERT ÖLDÜRÜLÜYOR (temiz kapanış DEĞİL) ---")
    t0 = time.monotonic()
    subprocess.run(["taskkill", "/F", "/IM", "memurai.exe"],
                   capture_output=True, timeout=30)

    # -- B: otomatik kurtarma ölçümü ---------------------------------------
    kurtarildi = False
    kurtarma_sn = None
    while time.monotonic() - t0 < KURTARMA_ZAMAN_ASIMI_SN:
        if _servis_durumu() == "RUNNING" and _canli_mi():
            kurtarildi = True
            kurtarma_sn = round(time.monotonic() - t0, 1)
            break
        time.sleep(0.5)

    d.dogru("otomatik kurtarma devreye girdi", kurtarildi,
            f"servis {KURTARMA_ZAMAN_ASIMI_SN} sn içinde elle müdahale olmadan "
            "Running'e dönmeli")
    if not kurtarildi:
        log.error("Servis kurtarılamadı — kalan testler anlamsız, duruluyor.")
        return _bitir(cfg, log, d, kurtarma_sn, None)

    log.info("Kurtarma süresi: %s sn", kurtarma_sn)
    d.dogru("kurtarma süresi ölçüldü", kurtarma_sn is not None,
            "süre rapora yazılmalı; 'çalıştı' yeterli değil")

    # -- A: veri ani ölümden sağ çıktı mı ----------------------------------
    d.esit("AOF: bilinen anahtar ani ölümden sağ çıktı",
           _cli("GET", BILINEN_ANAHTAR), BILINEN_DEGER,
           "sert öldürmeden saniyeler önce yazılan değer birebir dönmeli")

    # -- C: NautilusTrader Cache zinciri -----------------------------------
    # TAZE adapter: eski bağlantı öldü, yeniden başlangıç senaryosu bu.
    taze = _adapter(trader_id)
    geri = taze.load_order(emir.client_order_id)

    d.dogru("Cache: emir ani ölümden sonra geri yüklendi", geri is not None,
            "yeniden başlangıçta yerel emir durumu var olmalı — mutabakat "
            "bunun üzerine kurulur")
    if geri is not None:
        d.esit("Cache: client_order_id birebir", str(geri.client_order_id),
               beklenen_emir_id, "kimlik değişmemeli")
        d.esit("Cache: miktar birebir", str(geri.quantity), beklenen_miktar,
               "miktar hassasiyet kaybı olmadan dönmeli")
        d.esit("Cache: yön birebir", int(geri.side), beklenen_yon,
               "alış/satış yönü korunmalı")

    return _bitir(cfg, log, d, kurtarma_sn, geri is not None)


def _bitir(cfg, log, d: Dogrulayici, kurtarma_sn, cache_ok) -> int:
    ozet = d.ozet()
    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kural": "TK-1 madde 6 — ölmeye dayanıklılık test edilir",
        "kapsam_siniri": (
            "Durum KALICILIĞI kanıtlanır. Borsa tarafıyla MUTABAKAT "
            "(reconciliation) kanıtlanmaz — canlı borsa bağlantısı gerektirir, "
            "Faz 5/6 kapsamındadır."
        ),
        "kurtarma_suresi_sn": kurtarma_sn,
        "cache_geri_yuklendi": cache_ok,
        "toplam_test": ozet["toplam"],
        "gecen": ozet["gecen"],
        "hepsi_gecti": ozet["hepsi_gecti"],
        "testler": ozet["testler"],
    }
    hedef = cfg.yol("olcumler") / "18_tk1_kurtarma_testi.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="TK-1 kalıcı durum zinciri kabul testi",
        parametreler={"tam_config": cfg.ham}, cikti=hedef))

    log.info("")
    log.info("=" * 78)
    log.info("TOPLAM: %d/%d", ozet["gecen"], ozet["toplam"])
    log.info("Kurtarma süresi: %s sn", kurtarma_sn)
    log.info("Ham sonuç: %s", hedef)
    if ozet["hepsi_gecti"]:
        log.info("ZİNCİR ANİ ÖLÜME DAYANIKLI.")
        return 0
    log.error("ZİNCİR DAYANIKLI DEĞİL — kullanma.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
