"""Düşük frekanslı ortalamaya dönüş — Faz 2 aile #4.

Önceki üç aileden **kategorik olarak farklı**: onlar "hangi varlığı tutayım"
sorusunu soruyordu (rotasyon/seçim), bu "**ne zaman piyasada olayım**"
sorusunu soruyor (zamanlama). Tek varlık, uzun/nakit.

---------------------------------------------------------------------------
NEDEN YALNIZCA GÜNLÜK
---------------------------------------------------------------------------
Literatürdeki tersine dönüş etkisi tipik olarak **çok kısa vadelidir** ve bu
sık işlem demektir — Faz 0'ın maliyet duvarı (aylık 40 işlem ≈ %38/yıl) bu
varyantları zaten dışarıda bırakır. Faz 2 kararı gereği gün içi/saatlik
varyantlar **elenmiş kabul edilir**; burada yalnızca 1d verisi ve günlük
yeniden değerlendirme test edilir.

Sonuç olarak veri kombinasyonu **2**'dir (BTCUSDT|1d, ETHUSDT|1d), aile
#1'deki 4 değil. "En kötü kombinasyon" ölçütü bu yüzden daha zayıf bir
dayanıklılık kanıtıdır ve rapora sınır olarak yazılır.

---------------------------------------------------------------------------
MANTIK
---------------------------------------------------------------------------
Referans = `pencere_gun` günlük basit hareketli ortalama.
Sapma = `kapanis / referans - 1`.

  * **Giriş:** sapma <= -`sapma_esigi` (fiyat referansın altına yeterince
    düştü) -> uzun pozisyon.
  * **Çıkış:** `cikis="tam"` ise sapma >= 0 (referansa döndü);
    `cikis="kismi"` ise sapma >= -`sapma_esigi`/2 (yarı yolda kapat).
  * Arada pozisyon **korunur** (histerezis) — her barda yeniden karar
    verilmez, aksi halde eşik civarında gereksiz işlem üretir.

Yalnızca uzun, spot (Faz 2 kararı). Pozisyon 0/1.

Nedensellik: gösterge `t` barının kapanışında bilinir; pozisyona çevirim
tek geçiş noktasından (`_pozisyona_cevir`) yapılır ve bir bar kaydırır.
Bu, aile #1'de kurulan desenin aynısıdır — orada köprünün bozulmasının
sonucu değiştirdiği fiilen kanıtlanmıştı.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from quant.strateji import gostergeler as g
from quant.strateji.tanim import (
    BarSerisi,
    ParametreEkseni,
    ParametreUzayi,
    Strateji,
)

# Bu aile yalnızca günlük veride tanımlıdır (bkz. modül dokümanı).
GUNLUK_BAR = {"1d": 1}


def _bar_cinsinden(pencere_gun: int, zaman_dilimi: str) -> int:
    if zaman_dilimi not in GUNLUK_BAR:
        raise ValueError(
            f"Bu aile yalnızca günlük veride tanımlı; verilen: {zaman_dilimi!r}. "
            "Gün içi/saatlik varyantlar Faz 2 kararı gereği elenmiştir.")
    return int(pencere_gun) * GUNLUK_BAR[zaman_dilimi]


def sapma(seri: BarSerisi, pencere_gun: int) -> np.ndarray:
    """`kapanis / referans_sma - 1`. Referans yokken NaN (K1: 0 değil)."""
    p = _bar_cinsinden(pencere_gun, seri.zaman_dilimi)
    k = np.asarray(seri.kapanis, dtype="float64")
    ref = g.sma(k, p)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(ref) & (ref > 0), k / ref - 1.0, np.nan)


def _pozisyona_cevir(durum: np.ndarray) -> np.ndarray:
    """Nedensellik köprüsü — TEK geçiş noktası (aile #1 deseni)."""
    return np.nan_to_num(g.kaydir(np.asarray(durum, dtype="float64"), 1), nan=0.0)


def _durum(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    s = sapma(seri, p["pencere_gun"])
    esik = float(p["sapma_esigi"])
    cikis_esigi = 0.0 if p["cikis"] == "tam" else -esik / 2.0

    n = s.size
    durum = np.zeros(n, dtype="float64")
    aktif = 0.0
    for t in range(n):
        st = s[t]
        if np.isfinite(st):
            if aktif == 0.0:
                if st <= -esik:
                    aktif = 1.0
            elif st >= cikis_esigi:
                aktif = 0.0
        else:
            aktif = 0.0        # referans yok -> pozisyon yok
        durum[t] = aktif
    return durum


def _sinyal(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    return _pozisyona_cevir(_durum(seri, p))


ORTALAMA_DONUS = Strateji(
    ad="ortalama_donus",
    aciklama=("Fiyat uzun referans ortalamasının altına sapma eşiği kadar "
              "düştüğünde uzun pozisyon; referansa (veya yarı yola) dönüşte "
              "kapat. Yalnızca günlük."),
    uzay=ParametreUzayi(
        [
            ParametreEkseni("pencere_gun", (50, 100, 150, 200),
                            "referans SMA penceresi (gün)"),
            ParametreEkseni("sapma_esigi", (0.05, 0.10, 0.15, 0.20),
                            "girişi tetikleyen aşağı sapma"),
            ParametreEkseni("cikis", ("tam", "kismi"),
                            "tam: referansa dönüş · kismi: yarı yol"),
        ],
    ),
    sinyal=_sinyal,
    durum_sinyal=_durum,
)

VARYANTLAR: tuple[Strateji, ...] = (ORTALAMA_DONUS,)


def varyant(ad: str) -> Strateji:
    for v in VARYANTLAR:
        if v.ad == ad:
            return v
    raise ValueError(f"Tanımsız varyant: {ad!r}")
