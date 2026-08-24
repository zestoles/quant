"""V2 — Kanonik veri erişimi (parquet -> BarSerisi) ve veri parmak izi.

Tüm kampanya BU modülden gelen veriyi kullanır; böylece kullanılan veri
fingerprint'ı rapora yazılır (selection-bias / survivorship kontrolü için).
"""

from __future__ import annotations

import hashlib
import os
from typing import Iterable

import numpy as np
import pandas as pd

from quant.strateji.tanim import BarSerisi, CiftSerisi

_VERI_KOK = os.path.join("data", "processed", "binance", "spot")


def _parquet_yolu(sembol: str, zaman_dilimi: str) -> str:
    return os.path.join(_VERI_KOK, sembol, f"{zaman_dilimi}.parquet")


def bar_serisi_yukle(sembol: str, zaman_dilimi: str) -> BarSerisi:
    yol = _parquet_yolu(sembol, zaman_dilimi)
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Veri yok: {yol}")
    df = pd.read_parquet(yol)
    df = df.drop_duplicates(subset=["acilis_zamani_ms"], keep="first")
    df = df.sort_values("acilis_zamani_ms").reset_index(drop=True)
    return BarSerisi(
        sembol=sembol,
        zaman_dilimi=zaman_dilimi,
        zaman_ms=np.asarray(df["acilis_zamani_ms"].to_numpy(), dtype="int64"),
        acilis=np.asarray(df["acilis"].to_numpy(), dtype="float64"),
        yuksek=np.asarray(df["yuksek"].to_numpy(), dtype="float64"),
        dusuk=np.asarray(df["dusuk"].to_numpy(), dtype="float64"),
        kapanis=np.asarray(df["kapanis"].to_numpy(), dtype="float64"),
        hacim=np.asarray(df["hacim"].to_numpy(), dtype="float64"),
    )


def veri_parmak_izi(seri: BarSerisi) -> str:
    """Verinin değişmez parmak izi (sembol, tf, ilk/son zaman, adet, son kapanış)."""
    ham = "|".join([
        seri.sembol, seri.zaman_dilimi,
        str(int(seri.zaman_ms[0])), str(int(seri.zaman_ms[-1])),
        str(seri.kapanis.size), f"{float(seri.kapanis[-1]):.8f}",
    ]).encode("utf-8")
    return hashlib.sha256(ham).hexdigest()[:16]


def seri_dilim(seri: BarSerisi, n: int) -> BarSerisi:
    """İlk n barı kesip yeni BarSerisi döndürür (no-look-ahead adaptörü için)."""
    if n > len(seri):
        n = len(seri)
    return BarSerisi(
        sembol=seri.sembol, zaman_dilimi=seri.zaman_dilimi,
        zaman_ms=seri.zaman_ms[:n], acilis=seri.acilis[:n],
        yuksek=seri.yuksek[:n], dusuk=seri.dusuk[:n],
        kapanis=seri.kapanis[:n], hacim=seri.hacim[:n],
    )


# ---------------------------------------------------------------------------
#  Kampanya-2 veri erişimi: vadeli (perp), funding, çoklu borsa
# ---------------------------------------------------------------------------

def _parquet_df(yol: str):
    df = pd.read_parquet(yol)
    df = df.drop_duplicates(subset=["acilis_zamani_ms"], keep="first")
    return df.sort_values("acilis_zamani_ms").reset_index(drop=True)


def bar_serisi_dfden(sembol: str, zaman_dilimi: str, df) -> BarSerisi:
    return BarSerisi(
        sembol=sembol, zaman_dilimi=zaman_dilimi,
        zaman_ms=np.asarray(df["acilis_zamani_ms"].to_numpy(), dtype="int64"),
        acilis=np.asarray(df["acilis"].to_numpy(), dtype="float64"),
        yuksek=np.asarray(df["yuksek"].to_numpy(), dtype="float64"),
        dusuk=np.asarray(df["dusuk"].to_numpy(), dtype="float64"),
        kapanis=np.asarray(df["kapanis"].to_numpy(), dtype="float64"),
        hacim=np.asarray(df["hacim"].to_numpy(), dtype="float64"),
    )


def vadeli_yukle(sembol: str, zaman_dilimi: str) -> BarSerisi:
    """Binance USDT-M vadeli (perpetual) bar serisi."""
    yol = os.path.join("data", "processed", "binance", "usdt_vadeli",
                       sembol, f"{zaman_dilimi}.parquet")
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Vadeli veri yok: {yol}")
    return bar_serisi_dfden(sembol + "-PERP", zaman_dilimi, _parquet_df(yol))


def borsa_spot_yukle(borsa: str, sembol_klasor: str, zaman_dilimi: str) -> BarSerisi:
    """Farklı borsadan spot serisi (ör. gateio 'BTC_USDT', kucoin 'BTCUSDT')."""
    yol = os.path.join("data", "processed", borsa, "spot",
                       sembol_klasor, f"{zaman_dilimi}.parquet")
    if not os.path.exists(yol):
        raise FileNotFoundError(f"Borsa verisi yok: {yol}")
    return bar_serisi_dfden(f"{borsa}:{sembol_klasor}", zaman_dilimi,
                            _parquet_df(yol))


def funding_gunluk_yukle(sembol: str) -> tuple[np.ndarray, np.ndarray]:
    """Binance funding arşivini GÜNLÜK toplam orana indirger.

    Dönüş: (gun_zaman_ms, gun_toplam_oran). Pozitif toplam => short perp
    pozisyonu o gün FONING ALIR (long'lar öder). Zip arşivindeki 8h kayıtlar
    gün başına toplanır; eksik günler yok sayılır (kapsama raporlanır).
    """
    import zipfile
    import io
    klasor = os.path.join("data", "raw", "binance", "funding_arsiv", sembol)
    if not os.path.isdir(klasor):
        raise FileNotFoundError(f"Funding arşivi yok: {klasor}")
    gunler: dict[int, float] = {}
    sayi = 0
    for ad in sorted(os.listdir(klasor)):
        if not ad.endswith(".zip"):
            continue
        with zipfile.ZipFile(os.path.join(klasor, ad)) as z:
            for e in z.namelist():
                if not e.endswith(".csv"):
                    continue
                with z.open(e) as f:
                    import csv
                    rd = csv.reader(io.TextIOWrapper(f, "utf-8"))
                    baslik = next(rd)
                    ix = {h: i for i, h in enumerate(baslik)}
                    for satir in rd:
                        if len(satir) < 3:
                            continue
                        try:
                            t = int(satir[ix["calc_time"]])
                            r = float(satir[ix["last_funding_rate"]])
                        except Exception:
                            continue
                        gun = (t // 86_400_000) * 86_400_000
                        gunler[gun] = gunler.get(gun, 0.0) + r
                        sayi += 1
    if not gunler:
        raise ValueError(f"Funding kaydı bulunamadı: {sembol}")
    z = np.array(sorted(gunler.keys()), dtype="int64")
    v = np.array([gunler[k] for k in z], dtype="float64")
    return z, v


def ortak_zaman_hizala(zamanlar: list[np.ndarray]) -> np.ndarray:
    """Tüm zaman dizilerinin kesişimini sıralı döndürür."""
    ortak = zamanlar[0]
    for z in zamanlar[1:]:
        ortak = np.intersect1d(ortak, z)
    return ortak


def zaman_indeksle(z: np.ndarray, ortak: np.ndarray) -> dict[int, int]:
    return {int(t): i for i, t in enumerate(z)}


def evren_yukle(semboller: Iterable[str], zaman_dilimi: str) -> dict[str, BarSerisi]:
    return {s: bar_serisi_yukle(s, zaman_dilimi) for s in semboller}


def en_erken_ortak_pencere(seriler: list[BarSerisi]) -> tuple[int, int]:
    """Tüm serilerin kesişen zaman aralığı [bas, son) indekslerini döndürür.

    Survivorship / timestamp tutarsızlığını engellemek için evreni ORTAK
    pencereye kırparız; her varlık için aynı bar sayısı garanti edilir.
    """
    baslangiclar = [int(s.zaman_ms[0]) for s in seriler]
    bitisler = [int(s.zaman_ms[-1]) for s in seriler]
    bas_z = max(baslangiclar)
    son_z = min(bitisler)
    indeksler = []
    for s in seriler:
        mask = (s.zaman_ms >= bas_z) & (s.zaman_ms <= son_z)
        indeksler.append(int(np.sum(mask)))
    n = min(indeksler)
    return bas_z, son_z


def evren_matris(semboller: list[str], zaman_dilimi: str,
                 bas_z: int | None = None, son_z: int | None = None
                 ) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Ortak pencereye hizalı kapanış matrisi (satır=bar, sütun=varlık).

    Hizalama: her seri kendi zaman damgasıyla kesilir, ardından ortak bar
    sayısına (en kısa seri kadar) baştan kırpılır. Bu, eksik/erken-listing
    varlıkların evrene bias katmasını engeller (survivorship kontrolü).
    """
    seriler = [bar_serisi_yukle(s, zaman_dilimi) for s in semboller]
    if bas_z is None or son_z is None:
        bas_z, son_z = en_erken_ortak_pencere(seriler)
    matrisler = []
    for s in seriler:
        mask = (s.zaman_ms >= bas_z) & (s.zaman_ms <= son_z)
        k = s.kapanis[mask]
        matrisler.append(k)
    min_n = min(len(m) for m in matrisler)
    M = np.column_stack([m[:min_n] for m in matrisler]).astype("float64")
    zaman = seriler[0].zaman_ms[(seriler[0].zaman_ms >= bas_z) &
                                (seriler[0].zaman_ms <= son_z)][:min_n]
    return M, np.asarray(zaman, dtype="int64"), semboller
