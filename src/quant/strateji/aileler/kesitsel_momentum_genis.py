"""Kesitsel momentum — GENİŞ EVREN (aile #3'ün literatürdeki asıl hali).

`docs/PROJE_KURALLARI.md` §3.7 (2026-08-20, kısıtlı kapı açılması): mevcut
`kesitsel_momentum.py` (aile #3, KAPALI/reddedilmiş kayıt, DEĞİŞTİRİLMEDİ) iki
sembole sıkıştırılmıştı ve "kesit" bir ikili seçime indirgenmişti — literatürdeki
tasarımına (geniş evren, göreli SIRALAMA, üst N'i eşit ağırlıkla tutma) aykırıydı.
Bu modül, aynı temel fikri ASIL haliyle uygular: her yeniden dengeleme döneminde
evrendeki TÜM uygun sembolleri geçmiş getiriye göre sırala, üst N'i eşit ağırlıkla
tut.

---------------------------------------------------------------------------
TASARIM — neden bar-matrisi değil DÖNEM listesi?
---------------------------------------------------------------------------
Evrendeki semboller FARKLI tarihlerde listelendi (bkz. `config.yaml`
`fiili_baslangic_sembol`) — bazıları 2017'den, bazıları 2023'ten. Yoğun
(T, N) matrisi kurup eksik dönemleri NaN ile doldurmak yerine, doğrudan
DÖNEM bazında çalışılır: her yeniden dengeleme tarihinde, o tarihte
pencere kadar geçmişi olan semboller "uygun" sayılır, olmayanlar o dönem
sıralamaya HİÇ girmez (point-in-time — gelecekte listelenecek bir sembol
geçmişte asla göründürülmez, K1).

**Delisting:** bir sembolün verisi dönem içinde biterse (delist), o dönem
için SON mevcut fiyatı "çıkış fiyatı" sayılır — gerçek delisting mekaniğini
(zorunlu tasfiye zamanlaması, mümkün fiyat kayması) tam modellemez ama
gerçekleşen fiyat hareketini (ör. LUNA/UST/FTT çöküşleri) sessizce
gizlemez; bu bir basitleştirmedir, raporda açıkça yazılır.

---------------------------------------------------------------------------
S19 DERSİ — bu modülün en kritik noktası
---------------------------------------------------------------------------
Sepet getirisi HER ZAMAN açık bir ağırlık×getiri TOPLAMI olarak hesaplanır
(`agirlik * getiri`, `_donem_hesapla` içinde) — asla "ortalama al" gibi
örtük bir kestirmeyle DEĞİL. S19'un dersi: `p * g` çarpımının kendisi
sınanmadan bir maliyet/toplama fonksiyonuna güvenilmez. K6 testi
(`20_strateji_sozlesme_testi.py` `test_kesitsel_momentum_genis`) SIFIR
OLMAYAN, asimetrik (karışık işaretli) getirilerle bu çarpımı doğrudan
sınar.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from quant.strateji.tanim import BarSerisi

_GUN_MS = 86_400_000


# ---------------------------------------------------------------------------
#  Simülasyon — dönem bazlı, bar-matrisi DEĞİL
# ---------------------------------------------------------------------------

def _fiyat_sozlugu(seri: BarSerisi) -> dict[int, float]:
    return dict(zip((int(x) for x in seri.zaman_ms), (float(x) for x in seri.kapanis)))


def _donem_hesapla(fiyatlar: dict[str, dict[int, float]], t0: int, t1: int,
                   secilen: tuple[str, ...]) -> float:
    """Sepetin dönem getirisi — EŞİT AĞIRLIK, açık ağırlık×getiri toplamı.

    S19 dersi: `agirlik * getiri_i` çarpımı burada AÇIKÇA yapılır. Bu
    fonksiyon `agirlik` sabit (1/len(secilen)) olsa bile bir "ortalama"
    kestirmesi DEĞİL, bir ağırlıklı toplamdır — ileride ağırlık eşit
    olmaktan çıkarsa (ör. piyasa değeri ağırlıklı bir varyant) tek satır
    değişir, toplama mantığı değişmez.
    """
    if not secilen:
        return 0.0
    agirlik = 1.0 / len(secilen)
    toplam = 0.0
    for sem in secilen:
        fd = fiyatlar[sem]
        p0 = fd[t0]
        p1 = fd.get(t1)
        if p1 is None:
            # Dönem içinde veri bitmiş (delisting) — son mevcut fiyat çıkış sayılır.
            aradaki = sorted(z for z in fd if t0 < z <= t1)
            p1 = fd[aradaki[-1]] if aradaki else p0
        getiri_i = p1 / p0 - 1.0
        toplam += agirlik * getiri_i          # <-- S19'un çarpımı, AÇIKÇA
    return float(toplam)


def simule_et(seriler: dict[str, BarSerisi], par: dict[str, Any]
             ) -> list[dict[str, Any]]:
    """Tüm dönemler için brüt (maliyetsiz) sonuç listesi döndürür.

    `par`: {"n_tut": int, "denge_gun": int, "pencere_gun": int}
    """
    n_tut = int(par["n_tut"])
    denge_gun = int(par["denge_gun"])
    pencere_gun = int(par["pencere_gun"])
    if n_tut < 1:
        raise ValueError("n_tut >= 1 olmalı")
    if denge_gun < 1 or pencere_gun < 1:
        raise ValueError("denge_gun ve pencere_gun >= 1 olmalı")

    fiyatlar = {sem: _fiyat_sozlugu(s) for sem, s in seriler.items()}
    tum_zamanlar = sorted(set().union(*(s.zaman_ms.tolist() for s in seriler.values())))
    if not tum_zamanlar:
        raise ValueError("hiçbir seride veri yok")
    bas, son = tum_zamanlar[0], tum_zamanlar[-1]

    lookback_ms = pencere_gun * _GUN_MS
    denge_ms = denge_gun * _GUN_MS
    tarihler = list(range(bas, son, denge_ms))
    if not tarihler or tarihler[-1] != son:
        tarihler.append(son)

    donemler: list[dict[str, Any]] = []
    onceki = frozenset()
    for i in range(len(tarihler) - 1):
        t0, t1 = tarihler[i], tarihler[i + 1]
        adaylar = []
        for sem, fd in fiyatlar.items():
            p0 = fd.get(t0)
            p_lb = fd.get(t0 - lookback_ms)
            if p0 is None or p_lb is None or p_lb <= 0:
                continue          # o tarihte listelenmemiş / veri yok — K1: sessizce dahil edilmez
            adaylar.append((p0 / p_lb - 1.0, sem))
        adaylar.sort(key=lambda x: x[0], reverse=True)
        secilen = tuple(sem for _, sem in adaylar[: n_tut])

        yeni = frozenset(secilen)
        degisen_sayisi = len(onceki.symmetric_difference(yeni))
        onceki = yeni

        getiri_brut = _donem_hesapla(fiyatlar, t0, t1, secilen)
        donemler.append({
            "t0_ms": int(t0), "t1_ms": int(t1), "secilen": secilen,
            "uygun_sayisi": len(adaylar), "getiri_brut": getiri_brut,
            "degisen_sayisi": degisen_sayisi, "n_tut": n_tut,
        })
    return donemler


# ---------------------------------------------------------------------------
#  Maliyet + ölçütler
# ---------------------------------------------------------------------------

def maliyet_uygula(donemler: list[dict[str, Any]], komisyon_oran: float,
                   kayma_bps: float) -> np.ndarray:
    """Dönem başına NET getiri.

    Maliyet modeli: her ÜYELİK DEĞİŞİKLİĞİ (bir sembolün top-N'e girmesi
    VEYA çıkması) tek bir işlemdir, `1/n_tut` büyüklüğünde bir pozisyonu
    kapsar. `degisen_sayisi` sembol girişi VE çıkışını AYRI AYRI sayar
    (`frozenset.symmetric_difference`) — bu, projenin genel 'tur = giriş +
    çıkış = 2 işlem' konvansiyonuyla birebir tutarlıdır: n_tut=1'de nakitten
    tek bir sembole girip tekrar nakde dönmek `degisen_sayisi` toplamda 2
    verir (bkz. K6 testi), tıpkı tek varlıklı `olcut.maliyet_uygula`'daki
    gibi.
    """
    birim_maliyet = komisyon_oran + kayma_bps / 10_000.0
    return np.array([
        d["getiri_brut"] - d["degisen_sayisi"] * birim_maliyet / max(1, d["n_tut"])
        for d in donemler], dtype="float64")


def yillik_periyot(denge_gun: int) -> float:
    """Yıllıklandırma katsayısı — dönem sıklığından, TAHMİN EDİLMEZ (K2)."""
    if denge_gun < 1:
        raise ValueError("denge_gun >= 1 olmalı")
    return 365.0 / denge_gun


def sharpe(net_getiriler: np.ndarray, denge_gun: int) -> float | None:
    g = np.asarray(net_getiriler, dtype="float64")
    g = g[np.isfinite(g)]
    if g.size < 2:
        return None
    ss = float(g.std(ddof=1))
    if ss == 0.0:
        return None
    return float(g.mean() / ss * math.sqrt(yillik_periyot(denge_gun)))


def maks_dusus(net_getiriler: np.ndarray) -> float:
    g = np.nan_to_num(np.asarray(net_getiriler, dtype="float64"), nan=0.0)
    if g.size == 0:
        return 0.0
    sermaye = np.cumprod(1.0 + g)
    tepe = np.maximum.accumulate(sermaye)
    return float(np.max(1.0 - sermaye / tepe))


def toplam_getiri(net_getiriler: np.ndarray) -> float:
    g = np.nan_to_num(np.asarray(net_getiriler, dtype="float64"), nan=0.0)
    return float(np.prod(1.0 + g) - 1.0) if g.size else 0.0


def aylik_islem(donemler: list[dict[str, Any]], denge_gun: int) -> float:
    """Ortalama aylık işlem sayısı — §4.1 ekonomik geçerlilik kısıtı için."""
    if not donemler:
        return 0.0
    ort_degisen = float(np.mean([d["degisen_sayisi"] for d in donemler]))
    return ort_degisen * (30.0 / denge_gun)


# ---------------------------------------------------------------------------
#  Kıyas — evrenin eşit ağırlıklı al-tut'u (dengelenmeden)
# ---------------------------------------------------------------------------

def evren_esit_agirlik_al_tut(seriler: dict[str, BarSerisi]
                              ) -> tuple[np.ndarray, np.ndarray]:
    """Çalışma döneminin İLK gününde mevcut olan sembollere eşit dolar,
    sonra HİÇ dengelenmeden. Sonradan listelenen semboller bu kıyasa
    giremez — 'baştan alıp tutmak' zaten yalnızca o an var olanlarla
    mümkündür (K1: geleceği bilerek portföy kurulmaz).

    Döner: (zaman_ms dizisi, dönem getiri dizisi) — `simule_et`'in ürettiği
    aynı tarihlerle karşılaştırılabilir olması için günlük değil, TÜM
    ortak günler üzerinden hesaplanır; çağıran bunu istenen dönem
    noktalarında örnekler.
    """
    if not seriler:
        raise ValueError("kıyas için en az bir sembol gerekir")
    tum_zamanlar = sorted(set().union(*(s.zaman_ms.tolist() for s in seriler.values())))
    bas = tum_zamanlar[0]
    baslangicta_mevcut = [sem for sem, s in seriler.items() if int(s.zaman_ms[0]) <= bas]
    if not baslangicta_mevcut:
        raise ValueError("başlangıçta hiçbir sembol mevcut değil")

    fiyatlar = {sem: _fiyat_sozlugu(seriler[sem]) for sem in baslangicta_mevcut}
    deger = {sem: 1.0 / len(baslangicta_mevcut) for sem in baslangicta_mevcut}
    zamanlar = np.array(tum_zamanlar, dtype="int64")
    portfoy_deger = np.empty(zamanlar.size, dtype="float64")
    for i, t in enumerate(zamanlar):
        if i == 0:
            portfoy_deger[i] = sum(deger.values())
            continue
        for sem in baslangicta_mevcut:
            fd = fiyatlar[sem]
            if t in fd and zamanlar[i - 1] in fd:
                deger[sem] *= fd[t] / fd[zamanlar[i - 1]]
            # sembolün o gün verisi yoksa (nadir boşluk) değeri sabit kalır
        portfoy_deger[i] = sum(deger.values())
    getiriler = np.zeros(zamanlar.size, dtype="float64")
    getiriler[1:] = portfoy_deger[1:] / portfoy_deger[:-1] - 1.0
    return zamanlar, getiriler


def kiyas_donem_getirisi(zaman_ms: np.ndarray, gunluk_getiri: np.ndarray,
                         t0: int, t1: int) -> float:
    """Günlük kıyas getiri dizisinden [t0, t1] aralığının bileşik getirisi."""
    idx = np.flatnonzero((zaman_ms > t0) & (zaman_ms <= t1))
    if idx.size == 0:
        return 0.0
    return float(np.prod(1.0 + gunluk_getiri[idx]) - 1.0)
