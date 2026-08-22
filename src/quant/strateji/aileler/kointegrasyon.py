"""Kointegrasyona dayalı göreli değer rotasyonu — Faz 2 aile #2.

---------------------------------------------------------------------------
YAPISAL KISIT — bu neden "klasik" çift ticareti DEĞİL
---------------------------------------------------------------------------
Klasik çift ticareti bir bacağı **açığa satar**. Katalogda yalnızca spot var
ve Faz 2 kararı yalnızca uzun; spotta açığa satış yok. Bu yüzden burada
uygulanan **(A) göreli değer rotasyonu**dur: spread'e göre iki varlıktan
göreli **ucuz** olanı tut, eşik dışında nakde çık.

Sonuç: strateji **piyasa nötr DEĞİLDİR** — çoğu zaman kripto uzunudur.
Bu yüzden kıyas ölçütü "sıfır getiri" değil, **eşit ağırlıklı al-tut**tur
(K8: piyasa nötr olmayan bir stratejiyi sıfırla kıyaslamak, trend takibini
ham Sharpe ile kıyaslamakla aynı hatadır).

Gerçek uzun/kısa versiyon (B) vadeli veri gerektirir ve ayrı bir Faz 1
genişletme kararıdır — bkz. `docs/DURUM.md`.

---------------------------------------------------------------------------
SIZINTI RİSKİ — bu ailede trend takibinden FARKLI
---------------------------------------------------------------------------
Hedge oranı tüm veri setinden tek seferde tahmin edilirse, bu doğrudan
**gelecek bilgisinin geçmişe sızmasıdır**: 2018'de alınan bir pozisyon,
2026'ya kadarki fiyat ilişkisini "biliyor" olur. Sonuç muhteşem görünür ve
hiçbir yerde hata vermez.

Bu yüzden hedge oranı ve z-skoru **kayan pencereyle**, yalnızca o ana
kadarki veriyle tahmin edilir:

  * `pencere` barlık bir geçmişle OLS regresyonu → beta, alfa
  * Aynı pencerenin spread ortalaması/std'si → z-skoru ölçeği
  * Parametreler `yeniden_tahmin` barda bir tazelenir, arada SABİT tutulur
    (gerçek hayatta da sürekli yeniden kalibre edilmez)
  * `t` anında geçerli parametreler, `t`'de veya öncesinde biten bir
    pencereden gelir — sonrasından asla

K6 sızıntı testi (`20_strateji_sozlesme_testi.py`): tüm-veri tahminiyle
kayan-pencere tahmini **farklı** sonuç vermelidir. Aynı çıkarsa kayan
pencere doğru uygulanmamıştır.

---------------------------------------------------------------------------
YÖNTEM SEÇİMİ VE SINIRI — dürüstlük kaydı
---------------------------------------------------------------------------
Engle-Granger'ın **birinci aşaması** (OLS hedge oranı + spread) uygulanır.
**İkinci aşama (kalıntıların ADF durağanlık testi) UYGULANMAZ.** Gerekçe:
ADF'nin kendi kritik değer tabloları ve ince uygulama detayları var; kendi
yazdığımız bir ADF, K6 ile bilinen cevaplı doğrulanmadan güvenilmez ve bu
keşif turunda getirisi sınırlı. Onun yerine ilişkinin niteliği iki
ölçülebilir büyüklükle raporlanır:

  * **yarı ömür** — spread'in AR(1) katsayısından türetilen ortalamaya
    dönüş hızı
  * **geri dönmeyen bölüm oranı** — spread açıldı ama eşiğe geri gelmedi

Bunlar eleme kriteri DEĞİL, raporda görünür kılınan göstergelerdir.
Faz 3'e taşınırsa formal kointegrasyon testi orada eklenmelidir.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from quant.strateji.tanim import (
    CiftSerisi,
    CiftStrateji,
    ParametreEkseni,
    ParametreUzayi,
)


def _ols(y: np.ndarray, x: np.ndarray) -> tuple[float, float]:
    """y = alfa + beta*x. Tek değişkenli OLS, kapalı form."""
    xm, ym = float(x.mean()), float(y.mean())
    varx = float(((x - xm) ** 2).sum())
    if varx <= 0.0:
        return 0.0, ym
    beta = float(((x - xm) * (y - ym)).sum() / varx)
    return beta, ym - beta * xm


def kayan_parametreler(cift: CiftSerisi, pencere: int, yeniden_tahmin: int
                       ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Her bar için o anda GEÇERLİ (beta, alfa, mu, sigma).

    `t` indisindeki değerler, `t`'de veya öncesinde biten bir pencereden
    gelir — sonrasından asla. İlk `pencere-1` barda parametre yoktur (NaN),
    orada pozisyon alınmaz.
    """
    n = len(cift)
    beta = np.full(n, np.nan)
    alfa = np.full(n, np.nan)
    mu = np.full(n, np.nan)
    sigma = np.full(n, np.nan)
    if n < pencere:
        return beta, alfa, mu, sigma

    log_a = np.log(np.asarray(cift.a.kapanis, dtype="float64"))
    log_b = np.log(np.asarray(cift.b.kapanis, dtype="float64"))

    # Tahmin noktaları: pencere dolduktan sonra her `yeniden_tahmin` barda bir.
    for t in range(pencere - 1, n, yeniden_tahmin):
        dilim = slice(t - pencere + 1, t + 1)
        b, a = _ols(log_a[dilim], log_b[dilim])
        spread_pencere = log_a[dilim] - b * log_b[dilim] - a
        s = float(spread_pencere.std(ddof=1))
        # Parametreler t'den itibaren, bir sonraki tahmin noktasına kadar geçerli.
        son = min(t + yeniden_tahmin, n)
        beta[t:son] = b
        alfa[t:son] = a
        mu[t:son] = float(spread_pencere.mean())
        sigma[t:son] = s if s > 0 else np.nan
    return beta, alfa, mu, sigma


def z_skoru(cift: CiftSerisi, pencere: int, yeniden_tahmin: int) -> np.ndarray:
    """Spread'in z-skoru — `t`'de bilinen bilgiyle."""
    beta, alfa, mu, sigma = kayan_parametreler(cift, pencere, yeniden_tahmin)
    log_a = np.log(np.asarray(cift.a.kapanis, dtype="float64"))
    log_b = np.log(np.asarray(cift.b.kapanis, dtype="float64"))
    spread = log_a - beta * log_b - alfa
    with np.errstate(invalid="ignore", divide="ignore"):
        return (spread - mu) / sigma


def _tum_veri_z_skoru(cift: CiftSerisi) -> np.ndarray:
    """SIZINTILI referans — YALNIZCA K6 sızıntı testinde kullanılır.

    Tüm veriden tek seferde tahmin edilmiş parametrelerle z-skoru. Gerçek
    kullanımda bu, geleceğin geçmişe sızmasıdır; burada kayan pencerenin
    ondan FARKLI sonuç ürettiğini kanıtlamak için tutulur.
    """
    log_a = np.log(np.asarray(cift.a.kapanis, dtype="float64"))
    log_b = np.log(np.asarray(cift.b.kapanis, dtype="float64"))
    b, a = _ols(log_a, log_b)
    spread = log_a - b * log_b - a
    return (spread - spread.mean()) / spread.std(ddof=1)


def _rotasyon_durumu(z: np.ndarray, giris: float, cikis: float
                     ) -> tuple[np.ndarray, np.ndarray]:
    """z-skorundan iki bacaklı durum serisi.

    z > +giris  -> spread yüksek -> A göreli PAHALI -> B tutulur
    z < -giris  -> spread düşük  -> A göreli UCUZ   -> A tutulur
    |z| < cikis -> nakde çık
    aradaki bölge -> mevcut pozisyon korunur (histerezis)
    """
    n = z.size
    da = np.zeros(n, dtype="float64")
    db = np.zeros(n, dtype="float64")
    aktif = 0            # 0 nakit · +1 A tutuluyor · -1 B tutuluyor
    for t in range(n):
        zt = z[t]
        if np.isfinite(zt):
            if zt <= -giris:
                aktif = 1
            elif zt >= giris:
                aktif = -1
            elif abs(zt) <= cikis:
                aktif = 0
        else:
            aktif = 0    # parametre yok -> pozisyon yok
        da[t] = 1.0 if aktif == 1 else 0.0
        db[t] = 1.0 if aktif == -1 else 0.0
    return da, db


def _durum_sinyal(cift: CiftSerisi, p: dict[str, Any]):
    z = z_skoru(cift, p["pencere"], p["yeniden_tahmin"])
    return _rotasyon_durumu(z, float(p["giris_esigi"]), float(p["cikis_esigi"]))


ROTASYON = CiftStrateji(
    ad="koint_rotasyon",
    aciklama=("Kayan pencere OLS hedge oranıyla spread z-skoru; göreli ucuz "
              "bacağı tut, eşik içinde nakde çık. Yalnızca uzun, spot."),
    uzay=ParametreUzayi(
        [
            ParametreEkseni("pencere", (250, 500, 1000),
                            "hedge oranı tahmin penceresi (bar)"),
            ParametreEkseni("yeniden_tahmin", (50, 250),
                            "parametrelerin tazelenme sıklığı (bar)"),
            ParametreEkseni("giris_esigi", (1.5, 2.0, 2.5),
                            "|z| bu değeri aşınca pozisyon açılır"),
            ParametreEkseni("cikis_esigi", (0.0, 0.5),
                            "|z| bu değerin altına inince nakde çıkılır"),
        ],
        kisit=lambda p: (
            "cikis_esigi < giris_esigi olmalı"
            if p["cikis_esigi"] >= p["giris_esigi"]
            else ("yeniden_tahmin <= pencere olmalı"
                  if p["yeniden_tahmin"] > p["pencere"] else None)),
        kisit_aciklama="cikis_esigi < giris_esigi ve yeniden_tahmin <= pencere",
    ),
    durum_sinyal=_durum_sinyal,
)

VARYANTLAR: tuple[CiftStrateji, ...] = (ROTASYON,)


def varyant(ad: str) -> CiftStrateji:
    for v in VARYANTLAR:
        if v.ad == ad:
            return v
    raise ValueError(f"Tanımsız varyant: {ad!r}")


# ---------------------------------------------------------------------------
#  İlişki niteliği ölçütleri — eleme değil, görünürlük
# ---------------------------------------------------------------------------

def yari_omur(z: np.ndarray) -> float | None:
    """Spread'in ortalamaya dönüş yarı ömrü (bar).

    AR(1): dz_t = lambda * z_{t-1} + e. lambda < 0 ise ortalamaya dönüş var
    ve yarı ömür = -ln(2)/ln(1+lambda). Dönüş yoksa None (K1: 0 değil).
    """
    g = np.asarray(z, dtype="float64")
    g = g[np.isfinite(g)]
    if g.size < 10:
        return None
    onceki, fark = g[:-1], np.diff(g)
    lam, _ = _ols(fark, onceki)
    if lam >= 0 or (1.0 + lam) <= 0:
        return None
    return float(-np.log(2.0) / np.log(1.0 + lam))


def geri_donmeyen_bolum(z: np.ndarray, giris: float, cikis: float
                        ) -> dict[str, Any]:
    """Spread açıldı ama eşiğe geri gelmedi — yapısal kırılma göstergesi.

    Faz 0 dokümanındaki not: kointegrasyon ilişkisi zamanla bozulabilir.
    Bu ölçüt bir ELEME KRİTERİ DEĞİLDİR; raporda görünür kılınır.
    """
    g = np.asarray(z, dtype="float64")
    bolumler: list[int] = []
    geri_donen = 0
    acik_uzunluk = 0
    icinde = False
    for t in range(g.size):
        zt = g[t]
        if not np.isfinite(zt):
            continue
        if not icinde and abs(zt) >= giris:
            icinde, acik_uzunluk = True, 1
        elif icinde:
            acik_uzunluk += 1
            if abs(zt) <= cikis:
                bolumler.append(acik_uzunluk)
                geri_donen += 1
                icinde = False
    if icinde:
        bolumler.append(acik_uzunluk)      # seri sonunda hâlâ açık
    toplam = len(bolumler)
    return {
        "bolum_sayisi": toplam,
        "geri_donen": geri_donen,
        "geri_donmeyen_orani": (
            float((toplam - geri_donen) / toplam) if toplam else None),
        "en_uzun_acik_bar": int(max(bolumler)) if bolumler else 0,
        "medyan_acik_bar": float(np.median(bolumler)) if bolumler else None,
    }
