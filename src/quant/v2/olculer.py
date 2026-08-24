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


# ---------------------------------------------------------------------------
#  Kampanya-2 metrikleri (mandat bazlı değerlendirme)
# ---------------------------------------------------------------------------

def beta_korelasyon(r: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Strateji getirilerinin BTC'ye karşı beta ve korelasyonu."""
    r = np.asarray(r, dtype="float64")
    b = np.asarray(b, dtype="float64")
    n = min(r.size, b.size)
    r, b = r[:n], b[:n]
    if n < 10 or float(np.std(b)) == 0 or float(np.std(r)) == 0:
        return 0.0, 0.0
    kov = float(np.cov(r, b, ddof=1)[0, 1])
    beta = kov / float(np.var(b, ddof=1))
    kor = float(np.corrcoef(r, b)[0, 1])
    return beta, kor


def yillik_vol(getiriler: np.ndarray, ppy: float) -> float:
    g = np.asarray(getiriler, dtype="float64")
    if g.size < 2:
        return 0.0
    return float(np.std(g, ddof=1) * np.sqrt(ppy) * 100.0)


def cagr_yuzde(equity: list[float], ppy: float) -> float:
    e = np.asarray(equity, dtype="float64")
    if e.size < 2 or e[0] <= 0 or e[-1] <= 0:
        return 0.0
    yil = (e.size - 1) / ppy
    return float(((e[-1] / e[0]) ** (1.0 / yil) - 1.0) * 100.0)


def yakalama_oranlari(r_strateji: np.ndarray, r_btc: np.ndarray) -> tuple[float, float]:
    """Upside/downside capture (%): BTC pozitif/negatif günlerindeki ortalama oran."""
    b = np.asarray(r_btc, dtype="float64")
    n = min(np.asarray(r_strateji).size, b.size)
    r = np.asarray(r_strateji, dtype="float64")[:n]
    b = b[:n]
    up = b > 0
    dn = b < 0
    uc = (float(np.mean(r[up]) / np.mean(b[up])) * 100.0
          if up.any() and np.mean(b[up]) != 0 else 0.0)
    dc = (float(np.mean(r[dn]) / np.mean(b[dn])) * 100.0
          if dn.any() and np.mean(b[dn]) != 0 else 0.0)
    return uc, dc


def portfoy_istatistik(w_a: float, w_b: float, r_a: np.ndarray,
                       r_b: np.ndarray, ppy: float) -> dict:
    """İki bileşenli sabit ağırlıklı portföyün net istatistikleri."""
    n = min(r_a.size, r_b.size)
    ra, rb = np.asarray(r_a)[:n], np.asarray(r_b)[:n]
    rp = w_a * ra + w_b * rb
    eq = [1.0]
    for x in rp:
        eq.append(eq[-1] * (1.0 + x))
    sh, so = sharpe_sortino(rp, ppy)
    return {
        "net_return_pct": float((eq[-1] / eq[0] - 1.0) * 100.0),
        "cagr_pct": cagr_yuzde(eq, ppy),
        "vol_pct": yillik_vol(rp, ppy),
        "sharpe": sh, "sortino": so,
        "maks_dusuk_pct": _maks_dusuk(eq),
    }
