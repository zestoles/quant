"""V2-G — Araştırma→Doğrulama→Canlı hattı orkestrasyonu (deterministik).

Bu modül V2-D (adaylar/ensembli), V2-E (backtest/kenar), V2-F (çevrimiçi
ağırlık/rejim) ve V2-C (risk) katmanlarını TEK bir açıklanabilir boru hattında
birleştirir. Tüm akış deterministiktir (K6) ve borsaya GİTMEZ.

Akış:
  1. Adayların geçmiş üzerinde walk-forward backtest'i (V2-E).
  2. Kenar raporu (V2-E): ROBUST EDGE var mı? (Yoksa → YOK işlem, sahte
     edge yaratılmaz.)
  3. Rejim tespiti (V2-F).
  4. Çevrimiçi ağırlıklarla güncel sinyal (V2-D+F).
  5. Risk (V2-C) yalnızca EMİR anında geçerlidir; sinyal seviyesinde sistem
     "edge yoksa işlem yok" der.

Çıktı: Karar (sinyal, neden, robust_kenar, rejim).
"""

from __future__ import annotations

from dataclasses import dataclass

from quant.v2 import arkatest as bt
from quant.v2 import rejim as rj
from quant.v2 import sinyal as sy


@dataclass
class Karar:
    sinyal: int
    nedeni: str
    robust_kenar: bool
    rejim: str


def _ens_sinyal_fn(aday_fns: dict[str, callable], og) -> callable:
    """Backtest için: her adayın geçmişe dayalı tahminini ağırlıklı oya sokar."""

    def fn(past_k, past_z):
        tahminler = {n: f(past_k, past_z) for n, f in aday_fns.items()}
        return og.sinyal(tahminler)
    return fn


def canli_karar(*, aday_sinyalleri: dict[str, int], og,
                robust_kenar: bool, rejim: str) -> Karar:
    """Son kapı: edge yoksa YOK; varsa güncel ağırlıklı oy."""
    if not robust_kenar:
        return Karar(sinyal=sy.YOK, nedeni="NO ROBUST EDGE FOUND",
                     robust_kenar=False, rejim=rejim)
    sinyal = og.sinyal(aday_sinyalleri)
    return Karar(sinyal=sinyal, nedeni="edge doğrulandı; ağırlıklı oy",
                 robust_kenar=True, rejim=rejim)


def pipeline_degerlendir(
    *,
    kapanislar: list[float],
    zamanlar_ms: list[int],
    aday_fns: dict[str, callable],
    og,
    egitim_boyu: int = 20,
    test_boyu: int = 20,
    min_oos_getiri_yuzde: float = 0.0,
    rejim_kapanislar: list[float] | None = None,
) -> Karar:
    """Tam boru hattı: backtest → kenar → rejim → canlı karar."""
    sinyal_fn = _ens_sinyal_fn(aday_fns, og)
    pencereler = bt.yuruyen_pencere(
        kapanislar=kapanislar, zamanlar_ms=zamanlar_ms,
        sinyal_fn=sinyal_fn, egitim_boyu=egitim_boyu, test_boyu=test_boyu)
    rap = bt.kenar_raporu(pencereler,
                          min_oos_getiri_yuzde=min_oos_getiri_yuzde)
    rejim_str = rj.rejim_tespit(rejim_kapanislar or kapanislar)
    if not rap["robust_kenar"]:
        return Karar(sinyal=sy.YOK, nedeni="NO ROBUST EDGE FOUND",
                     robust_kenar=False, rejim=rejim_str)
    # Güncel aday tahminleri (canlı nokta): son bar sonrası durum.
    son_tahminler = {n: f(kapanislar, zamanlar_ms) for n, f in aday_fns.items()}
    return canli_karar(aday_sinyalleri=son_tahminler, og=og,
                       robust_kenar=True, rejim=rejim_str)
