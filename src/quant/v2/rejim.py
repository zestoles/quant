"""V2-F — Çevrimiçi öğrenme & rejim tespiti (deterministik, açıklanabilir).

İlkeler:
  * Overfit'i ÖNLEMEK önceliklidir: öğrenme yalnızca açıklanabilir, sınırlı
    kurallarla yapılır; hiçbir "sihirli" ağırlık yoktur. Ağırlıklar [min_w, ∞)
    aralığında tutulur ve normalize edilir.
  * Rejim tespiti basit, sabit eşikli göstergelerle yapılır (volatilite / trend).
  * Tüm güncellemeler deterministiktir (K6) → bilinen-cevap testi mümk.
  * Bu modül borsaya GİTMEZ; yalnızca veri ve tahminlerle çalışır.

Amaç: varsa edge'i dürüstçe ağırlıklandırmak; NO ROBUST EDGE varsa ağırlıklar
nötre yaklaşır ve sistem "işlem yok" üretir — sahte edge YARATILMAZ.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field


# Rejim etiketleri
VOLATIL = "VOLATIL"
TREND = "TREND"
DURAKSAMA = "DURAKSAMA"
YETERSIZ = "YETERSIZ"


def rejim_tespit(kapanislar: list[float], pencere: int = 20,
                 vol_esik: float = 0.01, trend_esik: float = 0.005) -> str:
    """Son `pencere` bara göre rejimi döndürür.

    VOLATIL: getiri volatilitesi (pop. std) > vol_esik.
    TREND  : pencere içi toplam yön değişimi |trend| > trend_esik.
    DURAKSAMA: ikisi de değil.
    YETERSIZ: veri pencereden az.
    """
    n = len(kapanislar)
    if n < pencere + 1 or pencere < 1:
        return YETERSIZ
    p = [float(x) for x in kapanislar[-(pencere + 1):]]
    rets = [(p[i] - p[i - 1]) / p[i - 1] for i in range(1, len(p))]
    vol = statistics.pstdev(rets) if len(rets) > 1 else 0.0
    trend = (p[-1] - p[0]) / p[0] if p[0] != 0 else 0.0
    if vol > vol_esik:
        return VOLATIL
    if abs(trend) > trend_esik:
        return TREND
    return DURAKSAMA


@dataclass
class CevrimiciAgirlik:
    """Adayların (strateji) ağırlıklarını çevrimiçi günceller.

    Güncelleme: her adımda, tahmini GERÇEK yönle eşleşen aday ödüllendirilir
    (+alfa), uymayan cezalandırılır (-alfa). Ağırlık min_w'nin altına İNMEZ
    (hiçbir aday tamamen elenmez; sistem her zaman açıklanabilir kalır).
    """

    adaylar: list[str]
    alfa: float = 0.1
    min_w: float = 0.05
    w: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.w:
            self.w = {a: 1.0 for a in self.adaylar}

    def guncelle(self, tahminler: dict[str, int], gercek: int) -> dict[str, float]:
        for a, tah in tahminler.items():
            if a not in self.w:
                continue
            dogru = (tah != 0 and tah == gercek)
            self.w[a] = max(self.min_w, self.w[a] + (self.alfa if dogru else -self.alfa))
        return dict(self.w)

    def normalize_edilmis(self) -> dict[str, float]:
        toplam = sum(self.w.values())
        if toplam <= 0:
            return {a: 0.0 for a in self.w}
        return {a: self.w[a] / toplam for a in self.w}

    def sinyal(self, tahminler: dict[str, int]) -> int:
        """Güncel ağırlıklarla ağırlıklı oy (V2-D birleştirici ile aynı mantık)."""
        norm = self.normalize_edilmis()
        toplam = 0.0
        for a, tah in tahminler.items():
            if a not in norm or tah is None or tah == 0:
                continue
            toplam += norm[a] * tah
        if toplam > 0:
            return 1
        if toplam < 0:
            return -1
        return 0
