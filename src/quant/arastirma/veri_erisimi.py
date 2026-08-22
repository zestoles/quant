"""Çalışma alanı cümlesini KODA GÖMEN katman.

`docs/DURUM.md` §2, Faz 0'ın cevabını bir cümleyle tanımlar. O cümle bir
belge tavsiyesi değil, **bağlayıcı bir kısıttır**: dışına çıkan hiçbir veri
araştırmaya giremez. Ama belgeye yazılı bir kısıt, keşif sırasında kazara
aşılabilir ve bu **Faz 3'e kadar fark edilmeyebilir** — güven etiketi
"düşük" olan bir kombinasyonun üstünde geliştirilmiş bir strateji, tüm
doğrulama hattından geçse bile temelsizdir.

Bu yüzden kısıt burada koda gömülüdür: kapsam dışı istek `KapsamHatasi`
fırlatır, sessizce boş seri veya "en yakın" veri dönmez (K1).

---------------------------------------------------------------------------
KAPSAM — neden bu kadar dar?
---------------------------------------------------------------------------
  * **Yalnızca Binance**: tek "birincil" kaynak odur. KuCoin ve Gate.io
    *denetçi* rolündedir — çapraz doğrulama içindir, araştırma tabanı değil.
  * **Yalnızca spot**: Faz 2 kararı (yalnızca uzun) — `docs/DURUM.md` §7.
  * **Yalnızca BTCUSDT / ETHUSDT, 1h / 1d**: Faz 0'ın doğruladığı ve Faz 1'de
    kataloglanan küme.

Ayrıca iki kombinasyon, kaynak Binance olmasa bile ADIYLA yasaklıdır ki
ileride başka bir kaynak açılırsa gerekçe kaybolmasın:
  * **KuCoin 1d** — kapanış bozuk (1.326 günün yalnızca 1'inde tutuyor).
  * **Gate.io 2017-10-12 öncesi** — geri doldurulmuş, farklı üretim hattı.

---------------------------------------------------------------------------
VERİ YOLU
---------------------------------------------------------------------------
Kanonik parquet (`data/processed/...`) doğrudan okunur; biçim her dosyada
`nautilus_koprusu.sema_dogrula` ile tespit edilir (K7 — tekrar yazılmaz,
aynı doğrulayıcı kullanılır).

NautilusTrader kataloğu ile bu yolun **aynı sayıları** verdiği ayrıca
sınanır (`20_strateji_sozlesme_testi.py`): iki veri yolunun sessizce
ayrışması, bu projenin S sınıfı hatalarının tam kalıbıdır.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from quant import config as konfig
from quant import nautilus_koprusu as nk
from quant.strateji.tanim import BarSerisi


class KapsamHatasi(ValueError):
    """Çalışma alanı cümlesinin dışına çıkan istek."""


# ---------------------------------------------------------------------------
#  Çalışma alanı — docs/DURUM.md §2 ve §7.3
# ---------------------------------------------------------------------------

CALISMA_ALANI: dict[str, Any] = {
    "kaynak": "binance",
    "piyasa": "spot",
    "semboller": ("BTCUSDT", "ETHUSDT"),
    "zaman_dilimleri": ("1h", "1d"),
    "baslangic_ms": 1_502_928_000_000,   # 2017-08-17T00:00:00Z
    "bitis_ms": 1_787_097_600_000,       # 2026-08-18T00:00:00Z (bitiş dahil değil)
    "kaynak_belge": "docs/DURUM.md §2 (çalışma alanı cümlesi) ve §7.3",
}


# ---------------------------------------------------------------------------
#  KISITLI GENİŞLETME — aile #1 kısa taraf iş paketi (`PROJE_KURALLARI.md`
#  §3.6, 2026-08-20)
# ---------------------------------------------------------------------------
#
# GENEL `CALISMA_ALANI` (yukarıda) BİLİNÇLİ OLARAK GENİŞLETİLMEDİ. Bu ayrı,
# dar bir izin listesidir: yalnızca aile #1'in kısa tarafını, zaten
# indirilmiş/checksum doğrulanmış BTCUSDT/ETHUSDT usdt_vadeli 1h/1d
# verisinde ölçmek için var. Yeni bir keşif dalgası veya yeni bir aile bu
# izin listesini kullanamaz — kapsam kontrolü kaynak/piyasa/sembol/
# zaman_dilimi/tarih üzerinden aynı sıkılıkla (K1) uygulanır.
VADELI_CALISMA_ALANI: dict[str, Any] = {
    "kaynak": "binance",
    "piyasa": "usdt_vadeli",
    "semboller": ("BTCUSDT", "ETHUSDT"),
    "zaman_dilimleri": ("1h", "1d"),
    "baslangic_ms": 1_577_836_800_000,   # 2020-01-01T00:00:00Z
    "bitis_ms": 1_787_097_600_000,       # 2026-08-18T00:00:00Z (spotla aynı üst sınır)
    "kaynak_belge": "docs/PROJE_KURALLARI.md §3.6 (kısıtlı kapsam genişletmesi)",
}


def vadeli_kombinasyonlari() -> list[tuple[str, str]]:
    """Kısıtlı vadeli genişletmede kullanılacak (sembol, zaman_dilimi) çiftleri."""
    return [(s, z) for s in VADELI_CALISMA_ALANI["semboller"]
            for z in VADELI_CALISMA_ALANI["zaman_dilimleri"]]


# ---------------------------------------------------------------------------
#  KISITLI GENİŞLETME — geniş sembol evreni (`PROJE_KURALLARI.md` §3.7,
#  2026-08-20)
# ---------------------------------------------------------------------------
#
# GENEL `CALISMA_ALANI` (yukarıda, 2 sembol) BİLİNÇLİ OLARAK
# GENİŞLETİLMEDİ — dört ailenin (uzun+kısa) kapanış kaydı (§6.1) hâlâ o dar
# evrene dayanıyor. Bu, AYRI ve dar bir izin listesi: yalnızca kesitsel
# momentumun geniş-evren varyantı için, yalnızca 1d (düşük frekans zorunlu),
# yalnızca zaten indirilmiş/dönüştürülmüş 43 sembol.
GENIS_EVREN_CALISMA_ALANI: dict[str, Any] = {
    "kaynak": "binance",
    "piyasa": "spot",
    "semboller": (
        "BTCUSDT", "ETHUSDT",
        "XRPUSDT", "SOLUSDT", "BNBUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT",
        "TRXUSDT", "AVAXUSDT", "BCHUSDT", "XLMUSDT", "NEARUSDT", "UNIUSDT",
        "LTCUSDT", "AAVEUSDT", "FILUSDT", "ARBUSDT", "ETCUSDT", "ATOMUSDT",
        "ALGOUSDT", "VETUSDT", "SANDUSDT", "MANAUSDT", "AXSUSDT", "THETAUSDT",
        "XTZUSDT", "CHZUSDT", "ENJUSDT", "ZECUSDT", "DASHUSDT", "IOTAUSDT",
        "NEOUSDT", "QTUMUSDT", "ONTUSDT",
        "FTMUSDT", "EOSUSDT", "XMRUSDT", "BUSDUSDT", "FTTUSDT", "LUNAUSDT",
        "SRMUSDT", "USTUSDT",
    ),
    "zaman_dilimleri": ("1d",),          # yalnızca düşük frekans — §4.1
    "baslangic_ms": 1_502_928_000_000,   # 2017-08-17T00:00:00Z (genel alt sınırla aynı)
    "bitis_ms": 1_787_097_600_000,
    "kaynak_belge": "docs/PROJE_KURALLARI.md §3.7 (kısıtlı kapsam genişletmesi)",
}


def genis_evren_kombinasyonlari() -> list[tuple[str, str]]:
    """Geniş evren genişletmesinde kullanılacak (sembol, zaman_dilimi) çiftleri."""
    return [(s, z) for s in GENIS_EVREN_CALISMA_ALANI["semboller"]
            for z in GENIS_EVREN_CALISMA_ALANI["zaman_dilimleri"]]


@dataclass(frozen=True)
class YasakKurali:
    kaynak: str
    zaman_dilimi: str | None
    once_ms: int | None
    sebep: str


# Kaynak Binance'e sabitlenmiş olsa da bu kurallar AYRICA duruyor: gerekçe
# kaybolmasın ve ileride başka kaynak açılırsa kendiliğinden uygulansın.
YASAKLAR: tuple[YasakKurali, ...] = (
    YasakKurali(
        kaynak="kucoin", zaman_dilimi="1d", once_ms=None,
        sebep="KuCoin spot 1d kapanışı bozuk — kendi 1h verisinden türetilenle "
              "1.326 günün yalnızca 1'inde tutuyor (medyan sapma 56-72 bps).",
    ),
    YasakKurali(
        kaynak="gateio", zaman_dilimi=None, once_ms=1_507_766_400_000,  # 2017-10-12
        sebep="Gate.io spot verisi 2017-10-12 öncesinde geri doldurulmuş — "
              "farklı üretim hattı, aynı seri sayılmaz.",
    ),
)


def kapsam_dogrula(kaynak: str, piyasa: str, sembol: str, zaman_dilimi: str,
                   baslangic_ms: int | None = None) -> None:
    """Kapsam dışı isteği REDDEDER. Sessizce daraltmaz, en yakınına düşmez."""
    for kural in YASAKLAR:
        if kural.kaynak != kaynak:
            continue
        if kural.zaman_dilimi is not None and kural.zaman_dilimi != zaman_dilimi:
            continue
        if kural.once_ms is not None:
            if baslangic_ms is not None and baslangic_ms >= kural.once_ms:
                continue
        raise KapsamHatasi(
            f"YASAKLI kombinasyon ({kaynak}|{sembol}|{zaman_dilimi}): {kural.sebep}"
        )

    if (piyasa == "spot" and kaynak == GENIS_EVREN_CALISMA_ALANI["kaynak"]
            and sembol in GENIS_EVREN_CALISMA_ALANI["semboller"]
            and zaman_dilimi in GENIS_EVREN_CALISMA_ALANI["zaman_dilimleri"]):
        alan = GENIS_EVREN_CALISMA_ALANI
        if baslangic_ms is not None and baslangic_ms < alan["baslangic_ms"]:
            raise KapsamHatasi(
                f"Kapsam dışı başlangıç: {baslangic_ms} < {alan['baslangic_ms']} "
                "(2017-08-17)."
            )
        return

    if piyasa == VADELI_CALISMA_ALANI["piyasa"]:
        alan = VADELI_CALISMA_ALANI
        if kaynak != alan["kaynak"]:
            raise KapsamHatasi(
                f"Kısıtlı vadeli genişletme yalnızca {alan['kaynak']!r} kaynağını "
                f"kapsar: {kaynak!r} değil. ({alan['kaynak_belge']})"
            )
        if sembol not in alan["semboller"]:
            raise KapsamHatasi(
                f"Kısıtlı vadeli genişletme yalnızca {list(alan['semboller'])} "
                f"kapsar: {sembol!r} değil. ({alan['kaynak_belge']})"
            )
        if zaman_dilimi not in alan["zaman_dilimleri"]:
            raise KapsamHatasi(
                f"Kısıtlı vadeli genişletme yalnızca {list(alan['zaman_dilimleri'])} "
                f"kapsar: {zaman_dilimi!r} değil. ({alan['kaynak_belge']})"
            )
        if baslangic_ms is not None and baslangic_ms < alan["baslangic_ms"]:
            raise KapsamHatasi(
                f"Kapsam dışı başlangıç: {baslangic_ms} < {alan['baslangic_ms']} "
                f"(2020-01-01). Öncesinde doğrulanmış vadeli veri yok."
            )
        return

    if kaynak != CALISMA_ALANI["kaynak"]:
        raise KapsamHatasi(
            f"Kapsam dışı kaynak: {kaynak!r}. Araştırma yalnızca "
            f"{CALISMA_ALANI['kaynak']!r} üzerinde yürür; diğerleri denetçi "
            f"rolündedir. ({CALISMA_ALANI['kaynak_belge']})"
        )
    if piyasa != CALISMA_ALANI["piyasa"]:
        raise KapsamHatasi(
            f"Kapsam dışı piyasa: {piyasa!r}. Faz 2 kararı yalnızca "
            f"{CALISMA_ALANI['piyasa']!r} (yalnızca uzun, kaldıraçsız)."
        )
    if sembol not in CALISMA_ALANI["semboller"]:
        raise KapsamHatasi(
            f"Kapsam dışı sembol: {sembol!r}. Tanımlı: "
            f"{list(CALISMA_ALANI['semboller'])}"
        )
    if zaman_dilimi not in CALISMA_ALANI["zaman_dilimleri"]:
        raise KapsamHatasi(
            f"Kapsam dışı zaman dilimi: {zaman_dilimi!r}. Tanımlı: "
            f"{list(CALISMA_ALANI['zaman_dilimleri'])}. 1m/5m indirilmedi "
            "(Faz 4 arşivi)."
        )
    if baslangic_ms is not None and baslangic_ms < CALISMA_ALANI["baslangic_ms"]:
        raise KapsamHatasi(
            f"Kapsam dışı başlangıç: {baslangic_ms} < "
            f"{CALISMA_ALANI['baslangic_ms']} (2017-08-17). Öncesinde "
            "doğrulanmış veri yok."
        )


def _tekrarlari_ayikla(zaman: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Tekrarlanan zaman damgalarını İLK görülen satırı tutarak ayıklar.

    Tekrarlanan zaman damgaları SİLİNMEZ (`13_kalite_denetimi.py` bunu
    `sira_dogrulamasi.tekrar_eden_satir` olarak SAYAR, güven haritasını
    düşürür — K1: veri sessizce atılmaz, yalnızca burada, yükleme anında,
    kullanılabilir hâle getirilir). `BarSerisi` kesin artan zaman şartı
    koşar (S18 dersi).

    Yalnızca AYNI DEĞERİN tekrarını temizler — orijinal satır SIRASINI
    korur (yeniden sıralamaz). Girdi tekrarsız ama gerçekten KARIŞIK
    sıradaysa (farklı bir bozukluk sınıfı) bu fonksiyon SESSİZCE
    "düzeltmez"; çağıran taraf sonrasında yine artan olmadığını görüp
    (`BarSerisi.__post_init__`) hata alır — bu fonksiyon yalnızca bilinen,
    dar bir sorun sınıfı için var.

    2026-08-21: AXSUSDT|1d'de 2 tekrar satırı bulundu, başka hiçbir
    kombinasyonda yok — BTC/ETH dahil mevcut kilitli sonuçlar ETKİLENMEZ
    (bkz. `reports/13_genis_evren_veri.md`).
    """
    _, ilk_indeksler = np.unique(zaman, return_index=True)
    ilk_indeksler = np.sort(ilk_indeksler)
    return zaman[ilk_indeksler], ilk_indeksler


def yukle(sembol: str, zaman_dilimi: str, *, kaynak: str = "binance",
          piyasa: str = "spot", baslangic_ms: int | None = None,
          bitis_ms: int | None = None) -> BarSerisi:
    """Kanonik parquet'ten kapsam denetimli `BarSerisi`."""
    kapsam_dogrula(kaynak, piyasa, sembol, zaman_dilimi, baslangic_ms)

    cfg = konfig.yukle()
    yol = cfg.yol("islenmis_veri") / kaynak / piyasa / sembol / f"{zaman_dilimi}.parquet"
    if not yol.is_file():
        raise FileNotFoundError(f"Kanonik parquet yok: {yol}")

    tablo = nk.sema_dogrula(yol)          # K7: biçim her dosyada tespit edilir
    df = tablo.select([
        "acilis_zamani_ms", "acilis", "yuksek", "dusuk", "kapanis", "hacim",
    ]).to_pandas()

    zaman = df["acilis_zamani_ms"].to_numpy(dtype="int64")
    if zaman.size and not np.all(np.diff(zaman) > 0):
        zaman, tutulan = _tekrarlari_ayikla(zaman)
        df = df.iloc[tutulan].reset_index(drop=True)

    maske = np.ones(zaman.size, dtype=bool)
    if baslangic_ms is not None:
        maske &= zaman >= baslangic_ms
    if bitis_ms is not None:
        maske &= zaman < bitis_ms
    if not maske.any():
        # K1: boş sonuç "veri yok" diye sessizce dönmez.
        raise KapsamHatasi(
            f"İstenen aralıkta hiç mum yok: {sembol}|{zaman_dilimi} "
            f"[{baslangic_ms}, {bitis_ms})"
        )

    return BarSerisi(
        sembol=sembol,
        zaman_dilimi=zaman_dilimi,
        zaman_ms=zaman[maske],
        acilis=df["acilis"].to_numpy(dtype="float64")[maske],
        yuksek=df["yuksek"].to_numpy(dtype="float64")[maske],
        dusuk=df["dusuk"].to_numpy(dtype="float64")[maske],
        kapanis=df["kapanis"].to_numpy(dtype="float64")[maske],
        hacim=df["hacim"].to_numpy(dtype="float64")[maske],
    )


def calisma_alani_kombinasyonlari() -> list[tuple[str, str]]:
    """Keşifte kullanılacak (sembol, zaman_dilimi) çiftleri."""
    return [(s, z) for s in CALISMA_ALANI["semboller"]
            for z in CALISMA_ALANI["zaman_dilimleri"]]
