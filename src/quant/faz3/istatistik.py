"""Faz 3 doğrulama istatistikleri — kendi kodumuz, hepsi K6 ile sınanır.

Hiçbir framework bu katmanı sunmuyordu (`reports/04_framework_karsilastirma.md`
§2-5 madde 6), bu yüzden burası baştan bizim. Ve tam da bu yüzden en tehlikeli
katman: **bir doğrulama testi sessizce yanlış çalışırsa, işe yaramayan bir
stratejiye "geçti" damgası basar** (`sessiz_hata_kurallari.md` giriş).

Bağımlılık notu: `scipy` kullanılmıyor. Normal dağılımın ters birikimli
fonksiyonu (`norm_ppf`) elle uygulanıp bilinen değerlerle sınanıyor — yeni
bir bağımlılık eklemek yerine, doğruluğu K6 ile kanıtlanabilir küçük bir
uygulama tercih edildi.
"""

from __future__ import annotations

import itertools
import math
from typing import Any, Iterator, Sequence

import numpy as np


# ---------------------------------------------------------------------------
#  Normal dağılım yardımcıları
# ---------------------------------------------------------------------------

def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(float(x) / math.sqrt(2.0)))


# Acklam'ın rasyonel yaklaşımı — |hata| < 1.15e-9
_A = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
      1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
_B = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
      6.680131188771972e+01, -1.328068155288572e+01)
_C = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
      -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
_D = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
      3.754408661907416e+00)


def norm_ppf(p: float) -> float:
    """Normal dağılımın ters birikimli fonksiyonu."""
    p = float(p)
    if not (0.0 < p < 1.0):
        raise ValueError(f"norm_ppf: p (0,1) aralığında olmalı, verilen: {p}")
    pl, ph = 0.02425, 1.0 - 0.02425
    if p < pl:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((_C[0]*q+_C[1])*q+_C[2])*q+_C[3])*q+_C[4])*q+_C[5]) / \
               ((((_D[0]*q+_D[1])*q+_D[2])*q+_D[3])*q+1.0)
    if p > ph:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((_C[0]*q+_C[1])*q+_C[2])*q+_C[3])*q+_C[4])*q+_C[5]) / \
                ((((_D[0]*q+_D[1])*q+_D[2])*q+_D[3])*q+1.0)
    q = p - 0.5
    r = q * q
    return (((((_A[0]*r+_A[1])*r+_A[2])*r+_A[3])*r+_A[4])*r+_A[5]) * q / \
           (((((_B[0]*r+_B[1])*r+_B[2])*r+_B[3])*r+_B[4])*r+1.0)


# ---------------------------------------------------------------------------
#  Bölüm (episode) getirileri — bu ailede "işlem"in doğru birimi
# ---------------------------------------------------------------------------

def bacak_durumu(poz_a: np.ndarray, poz_b: np.ndarray) -> np.ndarray:
    """+1 = A bacağı · -1 = B bacağı · 0 = nakit."""
    pa = np.asarray(poz_a, dtype="float64")
    pb = np.asarray(poz_b, dtype="float64")
    return np.where(pa > 0, 1, np.where(pb > 0, -1, 0)).astype("int64")


def bolum_getirileri(poz_a: np.ndarray, poz_b: np.ndarray,
                     net_getiri: np.ndarray) -> list[float]:
    """Her BACAK TUTMA BÖLÜMÜNÜN bileşik getirisi.

    Neden "tur" değil: rotasyon stratejisi nakde hiç dönmüyor, dolayısıyla
    klasik anlamda tur sayısı **1**'dir. Bu tanımla ≥100 işlem eşiği her
    zaman-yatırımda strateji için anlamsızlaşır ve "tek işlem kâr payı"
    otomatik %100 çıkar.

    Eşiklerin AMACI (yeterli örneklem · tek şanslı olayın sonucu
    sürüklememesi) korunacaksa, bağımsız karar birimi **bacak tutma
    bölümü**dür: bir bacağa geçilip o bacakta kalınan kesintisiz süre.
    Her geçiş bir karardır.

    Bu tanımsal seçim rapora AÇIKÇA yazılır ve üç sayı birlikte verilir
    (bölüm · tur · işlem) — okuyucu hangi tanımın kullanıldığını görmeden
    eşiği yorumlayamaz.
    """
    durum = bacak_durumu(poz_a, poz_b)
    g = np.nan_to_num(np.asarray(net_getiri, dtype="float64"), nan=0.0)
    if durum.size == 0:
        return []
    sonuc: list[float] = []
    birikim = 1.0
    aktif = durum[0]
    for t in range(durum.size):
        if durum[t] != aktif:
            if aktif != 0:
                sonuc.append(birikim - 1.0)
            birikim, aktif = 1.0, durum[t]
        if durum[t] != 0:
            birikim *= 1.0 + g[t]
    if aktif != 0:
        sonuc.append(birikim - 1.0)
    return sonuc


# ---------------------------------------------------------------------------
#  Purged K-Fold ve CPCV
# ---------------------------------------------------------------------------

def purged_bolmeler(n: int, k: int, embargo: int = 0
                    ) -> list[tuple[np.ndarray, np.ndarray]]:
    """Zaman sırasına saygılı, örtüşen bilgiyi temizlenmiş k-kat.

    Test bloğunun **her iki yanından** `embargo` kadar bar eğitimden
    çıkarılır. Bu yapılmazsa test bloğunun hemen komşusundaki eğitim
    barları, göstergelerin bakış penceresi yüzünden test bilgisini taşır ve
    sonuç iyimser çıkar — hiçbir yerde hata vermeden.
    """
    if k < 2:
        raise ValueError("k >= 2 olmalı")
    if n < k:
        raise ValueError("n >= k olmalı")
    sinirlar = np.linspace(0, n, k + 1).astype(int)
    out = []
    for i in range(k):
        bas, son = sinirlar[i], sinirlar[i + 1]
        test = np.arange(bas, son)
        maske = np.ones(n, dtype=bool)
        maske[max(0, bas - embargo): min(n, son + embargo)] = False
        out.append((np.flatnonzero(maske), test))
    return out


def cpcv_bolmeleri(n: int, gruplar: int, test_grubu: int, embargo: int = 0
                   ) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Combinatorial Purged CV: `gruplar` bloktan `test_grubu` kadarı test.

    Tek bir kronolojik bölmenin şansına bağlı kalmamak için tüm blok
    kombinasyonları denenir.
    """
    if test_grubu < 1 or test_grubu >= gruplar:
        raise ValueError("1 <= test_grubu < gruplar olmalı")
    sinirlar = np.linspace(0, n, gruplar + 1).astype(int)
    bloklar = [np.arange(sinirlar[i], sinirlar[i + 1]) for i in range(gruplar)]
    for secim in itertools.combinations(range(gruplar), test_grubu):
        test = np.concatenate([bloklar[i] for i in secim])
        maske = np.ones(n, dtype=bool)
        for i in secim:
            bas, son = sinirlar[i], sinirlar[i + 1]
            maske[max(0, bas - embargo): min(n, son + embargo)] = False
        yield np.flatnonzero(maske), np.sort(test)


# ---------------------------------------------------------------------------
#  PBO — Probability of Backtest Overfitting (CSCV)
# ---------------------------------------------------------------------------

def pbo_cscv(getiri_matrisi: np.ndarray, s: int = 8) -> dict[str, Any]:
    """Bailey/López de Prado CSCV yöntemiyle PBO.

    `getiri_matrisi`: (zaman, konfigürasyon). Zaman `s` eşit dilime bölünür;
    dilimlerin yarısı IS, kalanı OOS olacak şekilde TÜM kombinasyonlar
    denenir. Her kombinasyonda IS'te en iyi konfigürasyon seçilir, onun OOS
    sıralaması bakılır. PBO = seçilen konfigürasyonun OOS'ta medyanın
    ALTINDA kaldığı kombinasyonların oranı.

    Yorum: PBO yüksekse "geçmişte en iyi görünen", gelecekte ortalamanın
    altına düşüyor demektir — yani seçim süreci aşırı uyum üretiyor.
    """
    m = np.asarray(getiri_matrisi, dtype="float64")
    if m.ndim != 2:
        raise ValueError("getiri_matrisi (zaman, konfigürasyon) olmalı")
    t, n_konf = m.shape
    if n_konf < 2:
        raise ValueError("PBO için en az 2 konfigürasyon gerekir")
    if s % 2 != 0 or s < 2:
        raise ValueError("s çift ve >= 2 olmalı")
    if t < s:
        raise ValueError("zaman uzunluğu s'ten küçük olamaz")

    sinirlar = np.linspace(0, t, s + 1).astype(int)
    dilimler = [np.arange(sinirlar[i], sinirlar[i + 1]) for i in range(s)]

    logitler: list[float] = []
    altta_kalan = 0
    toplam = 0
    for is_secim in itertools.combinations(range(s), s // 2):
        oos_secim = [i for i in range(s) if i not in is_secim]
        is_idx = np.concatenate([dilimler[i] for i in is_secim])
        oos_idx = np.concatenate([dilimler[i] for i in oos_secim])

        def _sharpe_sutunlari(idx):
            alt = m[idx]
            ort = alt.mean(axis=0)
            std = alt.std(axis=0, ddof=1)
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(std > 0, ort / std, np.nan)

        is_sr = _sharpe_sutunlari(is_idx)
        oos_sr = _sharpe_sutunlari(oos_idx)
        if np.all(np.isnan(is_sr)) or np.all(np.isnan(oos_sr)):
            continue
        en_iyi = int(np.nanargmax(is_sr))
        gecerli = ~np.isnan(oos_sr)
        if gecerli.sum() < 2 or np.isnan(oos_sr[en_iyi]):
            continue
        # Göreli sıra: 0 = en kötü, 1 = en iyi
        sira = float((oos_sr[gecerli] < oos_sr[en_iyi]).sum()) / (gecerli.sum() - 1)
        sira = min(max(sira, 1e-6), 1 - 1e-6)
        logitler.append(math.log(sira / (1.0 - sira)))
        altta_kalan += int(sira < 0.5)
        toplam += 1

    if toplam == 0:
        raise ValueError("PBO: hiçbir kombinasyon değerlendirilemedi")
    return {
        "pbo": float(altta_kalan / toplam),
        "kombinasyon": toplam,
        "logit_medyan": float(np.median(logitler)),
        "s": s,
        "konfigurasyon": int(n_konf),
    }


# ---------------------------------------------------------------------------
#  Deflated Sharpe Ratio
# ---------------------------------------------------------------------------

_GAMMA = 0.5772156649015329       # Euler-Mascheroni


def beklenen_maks_sharpe(deneme_sayisi: int, sharpe_std: float) -> float:
    """N bağımsız denemeden BEKLENEN en yüksek Sharpe (şans eseri).

    Bu, DSR'nin kalbi: hiçbir beceri olmasa bile N deneme yapıldığında en
    iyisi belirli bir Sharpe'ı **şans eseri** aşar. Düzeltme bu beklentiyi
    çıkarır.
    """
    n = int(deneme_sayisi)
    if n < 1:
        raise ValueError("deneme_sayisi >= 1 olmalı")
    if n == 1:
        return 0.0
    return float(sharpe_std * (
        (1.0 - _GAMMA) * norm_ppf(1.0 - 1.0 / n)
        + _GAMMA * norm_ppf(1.0 - 1.0 / (n * math.e))))


def deflated_sharpe(getiriler: np.ndarray, deneme_sayisi: int,
                    sharpe_std: float | None = None,
                    kiyas_sharpe: float = 0.0) -> dict[str, Any]:
    """DSR ve karşılık gelen t-istatistiği.

    `sharpe_std`: denenen konfigürasyonların Sharpe'larının std'si. Verilmezse
    0 kabul edilir ve düzeltme yalnızca `kiyas_sharpe` üzerinden yapılır —
    bu **iyimser** bir varsayımdır, o yüzden çağıran tarafın gerçek değeri
    vermesi beklenir.

    Getiriler bar frekansındadır; Sharpe da bar frekansındadır
    (yıllıklandırılmamış) — DSR formülü böyle tanımlıdır.
    """
    g = np.asarray(getiriler, dtype="float64")
    g = g[np.isfinite(g)]
    t = g.size
    if t < 3:
        raise ValueError("DSR için en az 3 gözlem gerekir")
    std = float(g.std(ddof=1))
    if std == 0.0:
        raise ValueError("DSR: oynaklık sıfır, Sharpe tanımsız")
    sr = float(g.mean() / std)

    ort = g.mean()
    carpiklik = float(((g - ort) ** 3).mean() / std ** 3)
    basiklik = float(((g - ort) ** 4).mean() / std ** 4)

    sr0 = kiyas_sharpe
    if sharpe_std is not None and deneme_sayisi > 1:
        sr0 = kiyas_sharpe + beklenen_maks_sharpe(deneme_sayisi, sharpe_std)

    payda = math.sqrt(max(1e-12,
                          1.0 - carpiklik * sr + (basiklik - 1.0) / 4.0 * sr ** 2))
    t_ist = (sr - sr0) * math.sqrt(t - 1) / payda
    return {
        "sharpe_bar": sr,
        "beklenen_maks_sharpe": float(sr0),
        "carpiklik": carpiklik,
        "basiklik": basiklik,
        "t_istatistik": float(t_ist),
        "dsr": float(norm_cdf(t_ist)),
        "gozlem": int(t),
        "deneme_sayisi": int(deneme_sayisi),
    }


# ---------------------------------------------------------------------------
#  Monte Carlo — işlem sırası karıştırma
# ---------------------------------------------------------------------------

def monte_carlo_bolum(bolum_getirileri_listesi: Sequence[float],
                      tekrar: int = 5000, tohum: int = 20260820
                      ) -> dict[str, Any]:
    """Bölüm sırasını karıştırarak sonucun şansa bağlılığını ölçer.

    Sıra karıştırılır ama bölümlerin kendisi korunur: soru "aynı işlemler
    farklı sırada gelseydi ne olurdu" — yani sonucun belirli bir sıralamaya
    ne kadar bağlı olduğu.
    """
    x = np.asarray(list(bolum_getirileri_listesi), dtype="float64")
    if x.size < 2:
        raise ValueError("Monte Carlo için en az 2 bölüm gerekir")
    rng = np.random.default_rng(tohum)
    gercek = float(np.prod(1.0 + x) - 1.0)
    dagilim = np.empty(tekrar, dtype="float64")
    dusus = np.empty(tekrar, dtype="float64")
    for i in range(tekrar):
        s = rng.permutation(x)
        sermaye = np.cumprod(1.0 + s)
        dagilim[i] = sermaye[-1] - 1.0
        tepe = np.maximum.accumulate(sermaye)
        dusus[i] = float(np.max(1.0 - sermaye / tepe))
    return {
        "gercek_getiri": gercek,
        "medyan_getiri": float(np.median(dagilim)),
        "p5_getiri": float(np.percentile(dagilim, 5)),
        "p95_getiri": float(np.percentile(dagilim, 95)),
        "pozitif_oran": float(np.mean(dagilim > 0)),
        "medyan_maks_dusus": float(np.median(dusus)),
        "p95_maks_dusus": float(np.percentile(dusus, 95)),
        "tekrar": int(tekrar),
    }


# ---------------------------------------------------------------------------
#  Rejim ayrıştırması
# ---------------------------------------------------------------------------

def rejim_etiketle(kapanis: np.ndarray, pencere: int,
                   boga_esigi: float = 0.20, ayi_esigi: float = -0.20,
                   yuksek_vol_yuzdelik: float = 75.0) -> np.ndarray:
    """Her barı 'boga' / 'ayi' / 'yatay' / 'yuksek_vol' olarak etiketler.

    Etiket `t` barında **geçmişe bakarak** belirlenir (pencere içi getiri ve
    oynaklık) — geleceğe bakmaz; rejim ayrıştırması bir analiz aracıdır ama
    ileriye bakan bir etiket, sonucu sessizce iyileştirirdi.
    """
    k = np.asarray(kapanis, dtype="float64")
    n = k.size
    etiket = np.full(n, "isinma", dtype=object)
    if n <= pencere:
        return etiket
    getiri = np.zeros(n)
    getiri[1:] = k[1:] / k[:-1] - 1.0
    pencere_getirisi = np.full(n, np.nan)
    pencere_getirisi[pencere:] = k[pencere:] / k[:-pencere] - 1.0
    vol = np.full(n, np.nan)
    for t in range(pencere, n):
        vol[t] = float(np.std(getiri[t - pencere + 1:t + 1], ddof=1))
    gecerli_vol = vol[np.isfinite(vol)]
    if gecerli_vol.size == 0:
        return etiket
    vol_esigi = float(np.percentile(gecerli_vol, yuksek_vol_yuzdelik))
    for t in range(pencere, n):
        if vol[t] >= vol_esigi:
            etiket[t] = "yuksek_vol"
        elif pencere_getirisi[t] >= boga_esigi:
            etiket[t] = "boga"
        elif pencere_getirisi[t] <= ayi_esigi:
            etiket[t] = "ayi"
        else:
            etiket[t] = "yatay"
    return etiket


# ---------------------------------------------------------------------------
#  Walk-forward
# ---------------------------------------------------------------------------

def walk_forward_pencereleri(n: int, donem: int, egitim: int
                             ) -> list[tuple[np.ndarray, np.ndarray]]:
    """Kayan (egitim, test) pencereleri — test daima eğitimin SONRASINDA."""
    if donem < 1 or egitim < 1:
        raise ValueError("donem ve egitim >= 1 olmalı")
    out = []
    bas = egitim
    while bas + donem <= n:
        out.append((np.arange(bas - egitim, bas), np.arange(bas, bas + donem)))
        bas += donem
    return out
