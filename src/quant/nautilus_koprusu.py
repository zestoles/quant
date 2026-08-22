"""Kanonik parquet -> NautilusTrader `Bar` köprüsü.

Faz 1 karar notu (`reports/04_framework_karsilastirma.md` §8): bu dönüşüm
S10/S11 sınıfı sessiz format hatası riski taşıdığı için K7 uygulanır —
biçim her dosyada tespit edilir, varsayılmaz (`sema_dogrula`). Sonucu Faz
0'ın checksum doğrulanmış kanonik verisiyle satır satır karşılaştıran K6
testleri `scripts/08_modul_oz_testleri.py`'de `test_nautilus_koprusu`
altındadır.

Bu modülü yazarken (2026-08-20, nautilus_trader==1.231.0, pandas==3.0.5)
iki bağımsız kütüphane uyumsuzluğu AMPİRİK olarak bulundu — ikisi de
`docs/sessiz_hata_kurallari.md`'ye işlendi (S14, S15):

1. **S14 — pandas 3.x Copy-on-Write, NautilusTrader'ın yazılabilir buffer
   varsayımını kırıyor.** `BarDataWrangler.process()`, dahili olarak
   `data.values`'i Cython'a `double[:]` (yazılabilir memoryview) olarak
   veriyor. pandas 3.x'te CoW zorunlu olduğu için (kapatılamıyor —
   `pd.set_option("mode.copy_on_write", False)` artık etkisiz) bu her
   zaman `ValueError: buffer source array is read-only` ile çöküyor.
   **Çözüm:** yüksek seviyeli `process()` KULLANILMAZ; `_build_bar()`
   (cpdef, Python'dan doğrudan çağrılabilir) kendi ürettiğimiz, sahibi
   bizde olan (`np.column_stack` ile taze üretilmiş, doğal olarak
   yazılabilir) bir numpy dizisiyle çağrılır.
2. **S15 — pandas 3.x'te `DatetimeIndex` varsayılan çözünürlüğü artık ns
   değil.** Bu projenin S3 dersiyle (bkz. `test_saglik`) aynı sınıf:
   `pd.DatetimeIndex(...)` artık `datetime64[us]` (mikrosaniye) üretiyor.
   Nautilus'un `prepare_event_and_init_timestamps()` yardımcı fonksiyonu
   girdinin ns olduğunu varsayıyor; us verilirse sonuç **1000 kat küçük**
   çıkıyor — `ts_event` 2024 yerine 1970'e düşer, sessizce (fırlatılan bir
   hata yok, sadece yanlış tarih). **Çözüm:** index her zaman
   `.as_unit("ns")` ile açıkça ns'ye zorlanır, hiçbir yerde varsayılmaz.

Bu iki bulgu olmadan, wrangler'ı "resmi" `process()` yoluyla kullanmak ya
hiç çalışmayacaktı (S14) ya da sessizce 1970'e tarihlenmiş barlar
üretecekti (S15) — tam da bu projenin K1/K7 disiplininin yakalamak için
var olduğu sınıf hata.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from nautilus_trader.model.currencies import BTC, ETH, USDT
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
from nautilus_trader.model.instruments import CryptoPerpetual, CurrencyPair
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.persistence.wranglers import (
    BarDataWrangler,
    prepare_event_and_init_timestamps,
)

# ---------------------------------------------------------------------------
# Kanonik şema — 11_parquet_donustur.py'nin ürettiği, sabit biçim.
# ---------------------------------------------------------------------------

KANONIK_SUTUNLAR: dict[str, str] = {
    "acilis_zamani_ms": "int64",
    "acilis_zamani_utc": "timestamp[ms, tz=UTC]",
    "acilis": "double",
    "yuksek": "double",
    "dusuk": "double",
    "kapanis": "double",
    "hacim": "double",
    "kaynak": "large_string",
    "piyasa": "large_string",
    "sembol": "large_string",
    "zaman_dilimi": "large_string",
    "kaynak_checksum_dogrulandi": "bool",
    "geri_doldurulmus": "bool",
}


def sema_dogrula(yol: Path) -> pa.Table:
    """K7: biçim her dosyada tespit edilir, varsayılmaz.

    Beklenen kanonik şemadan herhangi bir sapma (eksik sütun, farklı tür)
    `ValueError` fırlatır — S10/S11'in dersi: sessizce geçilmez.
    """
    tablo = pq.read_table(yol)
    gorulen = {f.name: str(f.type) for f in tablo.schema}
    eksik = set(KANONIK_SUTUNLAR) - set(gorulen)
    if eksik:
        raise ValueError(f"{yol}: kanonik sütun(lar) eksik: {sorted(eksik)}")
    uyumsuz = {
        ad: {"beklenen": beklenen, "gorulen": gorulen[ad]}
        for ad, beklenen in KANONIK_SUTUNLAR.items()
        if gorulen[ad] != beklenen
    }
    if uyumsuz:
        raise ValueError(f"{yol}: sütun türü kanonikle uyuşmuyor: {uyumsuz}")
    return tablo


# ---------------------------------------------------------------------------
# Enstrüman tanımları
# ---------------------------------------------------------------------------
#
# Kaynak: Binance exchangeInfo (14_maliyet_envanteri.py'nin kullandığı aynı
# uç, canlıda 2026-08-20'de doğrudan doğrulandı) + gerçek kanonik veride
# gözlenen ondalık hassasiyet.
#
# price_precision=2: tickSize=0.01, gerçek veride gözlenen maksimum 2
#   ondalık hane ile birebir örtüşüyor — kayıpsız.
# size_precision=8: canlı LOT_SIZE stepSize (BTCUSDT 1e-5, ETHUSDT 1e-4)
#   BİLEREK kullanılmadı — gerçek geçmiş hacim verisinde 5-6 ondalık hane
#   gözlendi (agregasyon gürültüsü), stepSize'a yuvarlamak veri kaybı
#   olurdu. Bunun yerine Binance'in baseAssetPrecision=8'i (kayıpsız üst
#   sınır) kullanılıyor. NOT: bu tanım yalnızca ARAŞTIRMA/VERİ BÜTÜNLÜĞÜ
#   içindir — gerçek emir yürütme (Faz 4/5/6) için lot_size/min_miktar
#   `measurements/14_maliyet_envanteri.json`'daki canlı stepSize'larla
#   AYRICA tanımlanmalı, bu tanım o amaçla kullanılmamalı.
_ENSTRUMAN_TANIMLARI: dict[str, dict[str, Any]] = {
    "BTCUSDT": dict(base=BTC, min_notional=5.0, min_quantity=1e-5),
    "ETHUSDT": dict(base=ETH, min_notional=5.0, min_quantity=1e-4),
}

_FIYAT_HASSASIYET = 2
_MIKTAR_HASSASIYET = 8


def enstruman(sembol: str) -> CurrencyPair:
    if sembol not in _ENSTRUMAN_TANIMLARI:
        raise ValueError(f"Tanımsız enstrüman: {sembol!r}")
    t = _ENSTRUMAN_TANIMLARI[sembol]
    return CurrencyPair(
        instrument_id=InstrumentId(symbol=Symbol(sembol), venue=Venue("BINANCE")),
        raw_symbol=Symbol(sembol),
        base_currency=t["base"],
        quote_currency=USDT,
        price_precision=_FIYAT_HASSASIYET,
        size_precision=_MIKTAR_HASSASIYET,
        price_increment=Price(10 ** -_FIYAT_HASSASIYET, precision=_FIYAT_HASSASIYET),
        size_increment=Quantity(10 ** -_MIKTAR_HASSASIYET, precision=_MIKTAR_HASSASIYET),
        lot_size=None,
        max_quantity=Quantity(9_000_000, precision=_MIKTAR_HASSASIYET),
        min_quantity=Quantity(t["min_quantity"], precision=_MIKTAR_HASSASIYET),
        max_notional=None,
        min_notional=Money(t["min_notional"], USDT),
        max_price=Price(10_000_000, precision=_FIYAT_HASSASIYET),
        min_price=Price(10 ** -_FIYAT_HASSASIYET, precision=_FIYAT_HASSASIYET),
        margin_init=Decimal(0),
        margin_maint=Decimal(0),
        maker_fee=Decimal("0.001"),
        taker_fee=Decimal("0.001"),
        ts_event=0,
        ts_init=0,
    )


# ---------------------------------------------------------------------------
# Enstrüman tanımı — USDT-M süresiz vadeli (CryptoPerpetual)
# ---------------------------------------------------------------------------
#
# Kısıtlı kapsam genişletmesi (`docs/PROJE_KURALLARI.md` §3.6, 2026-08-20):
# aile #1'in kısa tarafını yalnızca zaten indirilmiş/checksum doğrulanmış
# BTCUSDT/ETHUSDT usdt_vadeli 1h/1d verisinde ölçmek için.
#
# Miktar hassasiyeti ve komisyon CANLI doğrulandı (2026-08-20,
# `https://fapi.binance.com/fapi/v1/exchangeInfo`): ikisinde de stepSize=0,001
# → size_precision=3. Komisyon `measurements/14_maliyet_envanteri.json`
# içinde zaten ölçülü: Binance USDT-M VIP 0 maker %0,02 · taker %0,05.
#
# **price_precision — CANLI DEĞİL, GÖZLENEN VERİDEN:** BTCUSDT'nin ŞU ANKİ
# tickSize'ı (0,10) kullanılmadı — bu proje kanonik parquet'te 2020'den bu
# yana ARŞİVLENMİŞ veriyi taşıyor ve tick size zaman içinde değişmiş olabilir
# (BTC fiyatı büyüdükçe borsalar tick'i genişletir). Canlı 0,10'u kullanmak
# eski barlarda kayıplı yuvarlamaya yol açtı (K6 bunu doğrudan yakaladı: cent
# hizalı veri 0,05 farkla round-trip'ten döndü). Doğrusu spot'takiyle AYNI
# disiplin: `docs/DURUM.md` §7.1/nautilus kararının izinde, GÖZLENEN veriye
# bakıldı — dört kombinasyonun TAMAMI (BTCUSDT/ETHUSDT × 1h/1d, 58104+2421
# satır) cent (2 ondalık) hizasında, tek istisnasız. price_precision=2,
# spot'la birebir aynı gerekçeyle (`enstruman()` dokümanı).
#
# **FUNDING:** bu NautilusTrader sürümünde (1.231.0) `CryptoPerpetual`
# kurucusunda funding oranı alanı YOK — funding, enstrüman tanımının değil
# ayrı bir veri akışının (funding rate stream) parçası. Bu iş paketinde
# funding verisi indirilmedi/doğrulanmadı; kısa tarafın ölçümü **funding
# maliyetini içermez**. Bu bilinerek bırakıldı ve rapora açıkça yazılır
# (`reports/12_aile1_kisa_taraf.md`) — sonucu İYİMSER yönde etkiler
# (funding dahil edilseydi net getiri muhtemelen daha düşük çıkardı, çünkü
# kısa pozisyonda negatif funding rejiminde ödeme yapılır).
#
# `margin_init`/`margin_maint`: spot enstrüman tanımıyla AYNI gerekçeyle
# (yukarıdaki `enstruman()` dokümanı) ölçülmedi, Decimal(0) yer tutucu —
# bu proje P&L'i `olcut.py`'de vektörel/kaldıraçsız (0/1 pozisyon) hesaplıyor,
# NautilusTrader'ın canlı margin motorunu KULLANMIYOR. Gerçek emir yürütme
# (Faz 4/5/6) için ayrıca ölçülüp tanımlanmalı.
_ENSTRUMAN_TANIMLARI_VADELI: dict[str, dict[str, Any]] = {
    "BTCUSDT": dict(base=BTC, min_notional=50.0, price_precision=2),
    "ETHUSDT": dict(base=ETH, min_notional=20.0, price_precision=2),
}
_MIKTAR_HASSASIYET_VADELI = 3
_MAKER_UCRETI_VADELI = Decimal("0.0002")   # ölçüldü: measurements/14_maliyet_envanteri.json
_TAKER_UCRETI_VADELI = Decimal("0.0005")


def enstruman_vadeli(sembol: str) -> CryptoPerpetual:
    if sembol not in _ENSTRUMAN_TANIMLARI_VADELI:
        raise ValueError(f"Tanımsız vadeli enstrüman: {sembol!r}")
    t = _ENSTRUMAN_TANIMLARI_VADELI[sembol]
    fp = t["price_precision"]
    return CryptoPerpetual(
        instrument_id=InstrumentId(symbol=Symbol(sembol), venue=Venue("BINANCE")),
        raw_symbol=Symbol(sembol),
        base_currency=t["base"],
        quote_currency=USDT,
        settlement_currency=USDT,     # linear (USDT-M) — inverse DEĞİL
        is_inverse=False,
        price_precision=fp,
        size_precision=_MIKTAR_HASSASIYET_VADELI,
        price_increment=Price(10 ** -fp, precision=fp),
        size_increment=Quantity(10 ** -_MIKTAR_HASSASIYET_VADELI,
                                precision=_MIKTAR_HASSASIYET_VADELI),
        max_quantity=Quantity(1_000, precision=_MIKTAR_HASSASIYET_VADELI),
        min_quantity=Quantity(0.001, precision=_MIKTAR_HASSASIYET_VADELI),
        max_notional=None,
        min_notional=Money(t["min_notional"], USDT),
        max_price=Price(10_000_000, precision=fp),
        min_price=Price(10 ** -fp, precision=fp),
        margin_init=Decimal(0),       # ölçülmedi — bkz. modül notu üstte
        margin_maint=Decimal(0),
        maker_fee=_MAKER_UCRETI_VADELI,
        taker_fee=_TAKER_UCRETI_VADELI,
        ts_event=0,
        ts_init=0,
    )


_ZAMAN_DILIMI_BIRIMI = {"1h": (1, "HOUR"), "1d": (1, "DAY")}


def bar_tipi(sembol: str, zaman_dilimi: str) -> BarType:
    if zaman_dilimi not in _ZAMAN_DILIMI_BIRIMI:
        raise ValueError(f"Tanımsız zaman dilimi: {zaman_dilimi!r}")
    adet, birim = _ZAMAN_DILIMI_BIRIMI[zaman_dilimi]
    return BarType.from_str(f"{sembol}.BINANCE-{adet}-{birim}-LAST-EXTERNAL")


# ---------------------------------------------------------------------------
# Dönüşüm
# ---------------------------------------------------------------------------

def parquet_dosyasindan_barlar(yol: Path, sembol: str, zaman_dilimi: str,
                               piyasa: str = "spot") -> list[Bar]:
    """Kanonik parquet'i NautilusTrader `Bar` listesine çevirir.

    `BarDataWrangler.process()` KULLANILMAZ — bkz. modül dokümanı S14/S15.

    `piyasa="usdt_vadeli"`: `CryptoPerpetual` enstrümanı kullanılır (bkz.
    `enstruman_vadeli` — kısıtlı kapsam genişletmesi, §3.6). Varsayılan
    `"spot"` geriye dönük uyumluluk için korunur; mevcut çağıranların
    hiçbiri bu parametreyi vermez.
    """
    tablo = sema_dogrula(yol)
    df = tablo.select([
        "acilis_zamani_utc", "acilis", "yuksek", "dusuk", "kapanis", "hacim",
    ]).to_pandas()

    zaman = pd.DatetimeIndex(df["acilis_zamani_utc"]).as_unit("ns")  # S15
    if not zaman.is_monotonic_increasing:
        raise ValueError(f"{yol}: zaman sırası artan değil — dönüşüm durduruldu")

    satirlar = np.column_stack([
        df["acilis"].to_numpy(dtype="float64"),
        df["yuksek"].to_numpy(dtype="float64"),
        df["dusuk"].to_numpy(dtype="float64"),
        df["kapanis"].to_numpy(dtype="float64"),
        df["hacim"].to_numpy(dtype="float64"),
    ])  # np.column_stack taze/sahipli/yazılabilir dizi üretir — S14

    if piyasa == "spot":
        inst = enstruman(sembol)
    elif piyasa == "usdt_vadeli":
        inst = enstruman_vadeli(sembol)
    else:
        raise ValueError(f"Tanımsız piyasa: {piyasa!r}. Tanımlı: 'spot', 'usdt_vadeli'")
    bt = bar_tipi(sembol, zaman_dilimi)
    w = BarDataWrangler(bt, inst)

    ts_events, ts_inits = prepare_event_and_init_timestamps(zaman, 0)

    return [
        w._build_bar(satirlar[i], int(ts_events[i]), int(ts_inits[i]))
        for i in range(len(satirlar))
    ]


def barlari_tabloya_cevir(barlar: list[Bar]) -> pd.DataFrame:
    """Round-trip kontrolü için `Bar` listesini kanonik sütun adlarıyla geri çevirir."""
    return pd.DataFrame({
        "acilis_zamani_ms": [b.ts_event // 1_000_000 for b in barlar],
        "acilis": [float(b.open) for b in barlar],
        "yuksek": [float(b.high) for b in barlar],
        "dusuk": [float(b.low) for b in barlar],
        "kapanis": [float(b.close) for b in barlar],
        "hacim": [float(b.volume) for b in barlar],
    })
