"""V2 — Kampanya performans metrikleri.

Net (maliyetli) ve gross (maliyetsiz) equity eğrilerinden tüm gereken
ölçütleri üretir: gross/net getiri, komisyon, kayma, turnover, işlem sayısı,
expectancy, maksimum düşüş, Sharpe/Sortino, benchmark fazlalığı.
"""

from __future__ import annotations

import numpy as np


def _bar_getirileri(equity: list[float]) -> np.ndarray:
    e = np.asarray(equity, dtype="float64")
    if e.size < 2:
        return np.array([])
    return e[1:] / e[:-1] - 1.0


def sharpe_sortino(getiriler: np.ndarray, periods_per_year: float) -> tuple[float, float]:
    if getiriler.size < 2:
        return 0.0, 0.0
    ort = float(np.mean(getiriler))
    std = float(np.std(getiriler, ddof=1))
    if std == 0:
        return 0.0, 0.0
    sharpe = ort / std * np.sqrt(periods_per_year)
    dus = getiriler[getiriler < 0]
    dus_std = float(np.std(dus, ddof=0)) if dus.size > 0 else 0.0
    sortino = (ort / dus_std * np.sqrt(periods_per_year)) if dus_std > 0 else 0.0
    return float(sharpe), float(sortino)


def kampanya_metrikleri(
    *,
    equity_net: list[float],
    equity_gross: list[float],
    baslangic: float,
    ucret_toplam: float,
    trade_count: int,
    periods_per_year: float,
    benchmark_return: float,
    kayma_yuzde: float = 0.0,
    ekstra: dict | None = None,
) -> dict:
    net_son = equity_net[-1] if equity_net else baslangic
    gross_son = equity_gross[-1] if equity_gross else baslangic
    net_ret = (net_son / baslangic - 1.0) if baslangic else 0.0
    gross_ret = (gross_son / baslangic - 1.0) if baslangic else 0.0
    toplam_maliyet = gross_son - net_son
    kayma_tahmin = (kayma_yuzde / 100.0) * (trade_count * baslangic)
    gn = _bar_getirileri(equity_net)
    sharpe, sortino = sharpe_sortino(gn, periods_per_year)
    expectancy = float(np.mean(gn)) * periods_per_year if gn.size else 0.0
    maks_dd = _maks_dusuk(equity_net)
    ort_fiyat = (net_son + baslangic) / 2.0
    turnover = (trade_count * 0.001 * ort_fiyat) / baslangic if baslangic else 0.0
    return {
        "baslangic_usdt": baslangic,
        "son_usdt_net": float(net_son),
        "son_usdt_gross": float(gross_son),
        "gross_return_pct": float(gross_ret * 100.0),
        "net_return_pct": float(net_ret * 100.0),
        "toplam_maliyet_pct": float(toplam_maliyet / baslangic * 100.0) if baslangic else 0.0,
        "komisyon_usdt": float(ucret_toplam),
        "kayma_tahmin_usdt": float(kayma_tahmin),
        "turnover_oran": float(turnover),
        "trade_count": int(trade_count),
        "expectancy_yillik": float(expectancy),
        "maks_dusuk_pct": float(maks_dd),
        "sharpe": float(sharpe),
        "sortino": float(sortino),
        "benchmark_return_pct": float(benchmark_return * 100.0),
        "benchmark_excess_pct": float((net_ret - benchmark_return) * 100.0),
        **(ekstra or {}),
    }


def _maks_dusuk(equity: list[float]) -> float:
    if not equity:
        return 0.0
    tepe = equity[0]
    en_kotu = 0.0
    for v in equity:
        if v > tepe:
            tepe = v
        dus = (tepe - v) / tepe if tepe > 0 else 0.0
        if dus > en_kotu:
            en_kotu = dus
    return en_kotu * 100.0
