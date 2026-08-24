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
