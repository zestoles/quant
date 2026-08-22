"""Teknik göstergeler — kendi kodumuz, her biri elle hesaplanmış değerle sınanır.

Neden hazır kütüphane değil: Faz 3'ün tüm doğrulama hattı bu göstergelerin
üstünde duracak. Hazır bir kütüphanenin hangi konvansiyonu kullandığı
(Wilder mi standart EMA mı, pencere kapsayıcı mı) belgeden okunup
varsayılmaz — K6 gereği elle hesaplanmış cevapla sınanmalı. Kendi kodumuz
olunca konvansiyon burada yazılı ve testli olur.

---------------------------------------------------------------------------
NEDENSELLİK KONVANSİYONU — en kritik nokta
---------------------------------------------------------------------------
Buradaki her gösterge `t` indisinde **`t` barı dahil, `t`'den sonrası hariç**
veriyi kullanır. Yani `sma(x, 3)[5]`, `x[3..5]`'in ortalamasıdır; `x[6]`'ya
asla bakmaz.

Bu, göstergenin "t barının kapanışında bilinebilir" olduğu anlamına gelir.
Pozisyona çevirirken **bir bar kaydırma** gerekir (bkz.
`aileler/trend_takibi.py`): `t` barının getirisini alan pozisyon, yalnızca
`t-1` kapanışında bilinen bilgiyle kurulabilir.

Bu kaydırma unutulursa ileriye bakış sızıntısı olur; sonuç **makul, hatta
güzel** görünür ve hiçbir yerde hata vermez. `20_strateji_sozlesme_testi.py`
içindeki sızıntı testi tam bunu arar.

Yetersiz veri olan indislerde `NaN` döner — 0 DEĞİL (K1: "veri yok" ile
"değer sıfır" aynı şey değildir; 0 dönseydi seri başında sahte sinyal üretirdi).
"""

from __future__ import annotations

import numpy as np


def _dizi(x) -> np.ndarray:
    return np.asarray(x, dtype="float64")


def sma(degerler, periyot: int) -> np.ndarray:
    """Basit hareketli ortalama. `sma[t]` = ortalama(degerler[t-periyot+1 .. t])."""
    if periyot < 1:
        raise ValueError(f"periyot >= 1 olmalı, verilen: {periyot}")
    x = _dizi(degerler)
    n = x.size
    sonuc = np.full(n, np.nan)
    if n < periyot:
        return sonuc
    # Kümülatif toplamla kayan pencere; kayan hata birikimini önlemek için
    # float64 ve tek geçiş.
    kum = np.cumsum(np.insert(x, 0, 0.0))
    sonuc[periyot - 1:] = (kum[periyot:] - kum[:-periyot]) / periyot
    return sonuc


def ema(degerler, periyot: int) -> np.ndarray:
    """Üstel hareketli ortalama, alpha = 2/(periyot+1).

    Tohum: ilk `periyot` değerin basit ortalaması (indis `periyot-1`).
    Öncesi NaN. Bu konvansiyon açıkça seçilmiştir — bazı kütüphaneler ilk
    değeri tohum alır ve seri başında farklı sonuç üretir.
    """
    if periyot < 1:
        raise ValueError(f"periyot >= 1 olmalı, verilen: {periyot}")
    x = _dizi(degerler)
    n = x.size
    sonuc = np.full(n, np.nan)
    if n < periyot:
        return sonuc
    alpha = 2.0 / (periyot + 1.0)
    sonuc[periyot - 1] = float(np.mean(x[:periyot]))
    for i in range(periyot, n):
        sonuc[i] = alpha * x[i] + (1.0 - alpha) * sonuc[i - 1]
    return sonuc


def _rma(degerler, periyot: int) -> np.ndarray:
    """Wilder yumuşatması, alpha = 1/periyot. ATR'nin klasik tanımı bunu kullanır."""
    x = _dizi(degerler)
    n = x.size
    sonuc = np.full(n, np.nan)
    if n < periyot:
        return sonuc
    sonuc[periyot - 1] = float(np.mean(x[:periyot]))
    for i in range(periyot, n):
        sonuc[i] = (sonuc[i - 1] * (periyot - 1) + x[i]) / periyot
    return sonuc


def gercek_aralik(yuksek, dusuk, kapanis) -> np.ndarray:
    """True Range. İlk barda önceki kapanış olmadığı için yalnızca yüksek-düşük."""
    y, d, k = _dizi(yuksek), _dizi(dusuk), _dizi(kapanis)
    if not (y.size == d.size == k.size):
        raise ValueError("yuksek/dusuk/kapanis aynı uzunlukta olmalı")
    n = y.size
    tr = np.full(n, np.nan)
    if n == 0:
        return tr
    tr[0] = y[0] - d[0]
    if n > 1:
        onceki_kapanis = k[:-1]
        tr[1:] = np.maximum.reduce([
            y[1:] - d[1:],
            np.abs(y[1:] - onceki_kapanis),
            np.abs(d[1:] - onceki_kapanis),
        ])
    return tr


def atr(yuksek, dusuk, kapanis, periyot: int) -> np.ndarray:
    """Average True Range (Wilder yumuşatmalı)."""
    if periyot < 1:
        raise ValueError(f"periyot >= 1 olmalı, verilen: {periyot}")
    return _rma(gercek_aralik(yuksek, dusuk, kapanis), periyot)


def donchian(yuksek, dusuk, periyot: int) -> tuple[np.ndarray, np.ndarray]:
    """Donchian kanalı: (ust, alt).

    `ust[t]` = max(yuksek[t-periyot+1 .. t]), `alt[t]` = min(dusuk[...]).
    DİKKAT: `t` barının kendisi pencereye DAHİLDİR. Kırılım stratejisinde
    "bugünün yükseği bugünün kanalını kırdı" tautolojisine düşmemek için
    kanal, karşılaştırmadan önce kaydırılmalıdır — bunu strateji yapar.
    """
    if periyot < 1:
        raise ValueError(f"periyot >= 1 olmalı, verilen: {periyot}")
    y, d = _dizi(yuksek), _dizi(dusuk)
    if y.size != d.size:
        raise ValueError("yuksek/dusuk aynı uzunlukta olmalı")
    n = y.size
    ust = np.full(n, np.nan)
    alt = np.full(n, np.nan)
    if n < periyot:
        return ust, alt
    # Kayan pencere görünümü: 168 denemelik taramada saf Python döngüsü
    # dakikalar ekliyordu (TK-1: uzun koşu = daha çok ölme fırsatı).
    # Sonuçların döngülü sürümle birebir aynı olduğu K6 ile sabittir.
    pencere_y = np.lib.stride_tricks.sliding_window_view(y, periyot)
    pencere_d = np.lib.stride_tricks.sliding_window_view(d, periyot)
    ust[periyot - 1:] = pencere_y.max(axis=1)
    alt[periyot - 1:] = pencere_d.min(axis=1)
    return ust, alt


def kaydir(degerler, adim: int = 1) -> np.ndarray:
    """Seriyi `adim` bar ileri kaydırır; baştaki boşluk NaN olur.

    Nedensellik köprüsü: `kaydir(gosterge)[t]`, `t-1` kapanışında bilinen
    değerdir. Pozisyon üretiminde bu kullanılır.
    """
    if adim < 0:
        raise ValueError("adim negatif olamaz")
    x = _dizi(degerler)
    if adim == 0:
        return x.copy()
    sonuc = np.full(x.size, np.nan)
    if adim < x.size:
        sonuc[adim:] = x[:-adim]
    return sonuc
