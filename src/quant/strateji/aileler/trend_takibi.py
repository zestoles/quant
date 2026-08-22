"""Zaman serisi momentum / trend takibi — Faz 2'nin birincil ailesi.

Üç klasik varyant. Hepsi **yalnızca uzun** (0/1), spot üzerinde — Faz 2
kararı (`docs/DURUM.md` §7): kaldıraç riski erken masaya gelmesin, ve
ailenin Faz 3'e değip değmediği uzun tarafla zaten cevaplanabilir.

---------------------------------------------------------------------------
NEDENSELLİK — bu modülün tek kritik noktası
---------------------------------------------------------------------------
Göstergeler "t barının kapanışında bilinen" değeri verir
(`gostergeler` modül dokümanı). Pozisyon ise `t` barının **getirisi
boyunca** tutulur, yani en geç `t-1` kapanışında kurulmuş olmalıdır.

Aradaki köprü tek bir yerde: **`_pozisyona_cevir()`**. Üç varyant da
kararını bir "durum" serisi olarak üretir (t barında bilinen) ve pozisyona
çevirmek için ISTISNASIZ bu fonksiyondan geçer. Kaydırma her varyantta
ayrı ayrı elle yapılsaydı, unutulan tek bir nokta tüm taramayı sessizce
kirletirdi — ve sonuç makul, hatta güzel görünürdü.

Bu tek geçiş noktası, S13'ün dersinin (düzeltme script başına değil, tek
merkezi noktaya) bu modüldeki karşılığıdır. Sızıntı testi
(`20_strateji_sozlesme_testi.py`) üç varyantı da ayrı ayrı sınar:
herhangi bir barın verisini değiştirmek, o bara kadar olan pozisyonların
HİÇBİRİNİ değiştirmemelidir.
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


def _pozisyona_cevir(durum: np.ndarray) -> np.ndarray:
    """Nedensellik köprüsü — TEK geçiş noktası.

    `durum[t]`: t barının kapanışında bilinen karar (0/1).
    Dönen `pozisyon[t]`: t barının getirisi boyunca tutulan pozisyon,
    yani `durum[t-1]`.

    NaN (gösterge henüz tanımsız) 0'a çevrilir: veri yetersizken pozisyon
    alınmaz.
    """
    kaydirilmis = g.kaydir(np.asarray(durum, dtype="float64"), 1)
    return np.nan_to_num(kaydirilmis, nan=0.0)


def _durum_makinesi(giris: np.ndarray, cikis: np.ndarray) -> np.ndarray:
    """Giriş/çıkış sinyallerinden pozisyon durumu üretir.

    Giriş önceliklidir: aynı barda ikisi de tetiklenirse pozisyona girilir.
    Bu keyfi bir seçim değil, açık bir konvansiyon — belirsiz bırakılsaydı
    varyantlar arasında tutarsız davranırdı.
    """
    n = giris.size
    durum = np.zeros(n, dtype="float64")
    aktif = 0.0
    for t in range(n):
        if giris[t]:
            aktif = 1.0
        elif cikis[t]:
            aktif = 0.0
        durum[t] = aktif
    return durum


# ---------------------------------------------------------------------------
#  1. Hareketli ortalama kesişimi
# ---------------------------------------------------------------------------

def _ma_kesisim_durum(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    kisa = g.sma(seri.kapanis, p["kisa"])
    uzun = g.sma(seri.kapanis, p["uzun"])
    # NaN karşılaştırması False verir -> gösterge tanımsızken pozisyon yok.
    return (kisa > uzun).astype("float64")


def _ma_kesisim_sinyal(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    return _pozisyona_cevir(_ma_kesisim_durum(seri, p))


MA_KESISIM = Strateji(
    ad="ma_kesisim",
    aciklama="Kısa SMA uzun SMA'nın üstündeyken uzun pozisyon.",
    durum_sinyal=_ma_kesisim_durum,
    uzay=ParametreUzayi(
        [
            ParametreEkseni("kisa", (5, 10, 20, 50), "kısa SMA periyodu"),
            ParametreEkseni("uzun", (50, 100, 150, 200), "uzun SMA periyodu"),
        ],
        kisit=lambda p: None if p["kisa"] < p["uzun"] else "kisa < uzun olmalı",
        kisit_aciklama="kisa < uzun",
    ),
    sinyal=_ma_kesisim_sinyal,
)


# ---------------------------------------------------------------------------
#  1b. Hareketli ortalama kesişimi — KISA taraf (vadeli, kısıtlı genişletme)
# ---------------------------------------------------------------------------
#
# `docs/PROJE_KURALLARI.md` §3.6 (2026-08-20): aile #1'in kısa tarafını
# ölçmek için `ma_kesisim`'in TERS ÇEVRİLMİŞ hâli. Aynı `_pozisyona_cevir`
# köprüsü (nedensellik testi bu yüzden aynen geçerli — köprüden geçmeyen bir
# varyant burada da kaydırmayı unutmuş olurdu, `test_sizinti` bunu yakalar).
#
# Çıktı yine 0/1'dir (`Strateji` sözleşmesi — `tanim.py`): `pozisyon[t]=1`
# burada "KISA pozisyon açık" anlamına gelir, "uzun" DEĞİL. Yön çevrimi
# (getiriye -1 ile çarpma) kasıtlı olarak BURADA yapılmaz — strateji
# katmanı yalnızca "aktif mi değil mi" kararını verir, P&L yönü ölçüm
# katmanının işidir (`olcut.maliyet_uygula(poz, -getiriler, ...)`,
# `scripts/29_aile1_kisa_taraf.py`). Bu ayrım S19'un dersini tekrarlar:
# yön çevrimini burada sessizce yapmak, ölçüm katmanında ikinci kez
# (yanlışlıkla) yapılırsa işaretin İKİ KEZ ters dönmesi riskini taşır ve
# hiçbir yerde hata vermez.
def _ma_kesisim_kisa_durum(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    kisa = g.sma(seri.kapanis, p["kisa"])
    uzun = g.sma(seri.kapanis, p["uzun"])
    # ma_kesisim'in TERSİ: kısa SMA uzun SMA'nın ALTINDAYKEN aktif.
    return (kisa < uzun).astype("float64")


def _ma_kesisim_kisa_sinyal(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    return _pozisyona_cevir(_ma_kesisim_kisa_durum(seri, p))


# UZUN tarafın "mevcut ızgarası": kanonik kaba tur (5/10/20/50 × 50/100/150/200)
# BİRLEŞİK S19-sonrası yoğun sıklaştırma (`scripts/27_aile1_yogun_siklastirma.py`
# — 8/10/12/15/18/20/25/30 × 55/60/65/70/75/80/90/100). Aday nokta
# (kisa=12, uzun=70) yalnızca bu birleşik ızgarada var. Kısa taraf için
# YENİ bir ızgara AÇILMADI — kullanıcı kararı (§3.6): "uzun taraftaki
# mevcut ızgaranın aynısı kısa tarafa uygulanacak".
_MA_KESISIM_KISA_KISA_DEGERLERI = tuple(sorted(
    set(MA_KESISIM.uzay.eksenler[0].degerler) | {8, 10, 12, 15, 18, 20, 25, 30}))
_MA_KESISIM_KISA_UZUN_DEGERLERI = tuple(sorted(
    set(MA_KESISIM.uzay.eksenler[1].degerler) | {55, 60, 65, 70, 75, 80, 90, 100}))

MA_KESISIM_KISA = Strateji(
    ad="ma_kesisim_kisa",
    aciklama="Kısa SMA uzun SMA'nın ALTINDAYKEN kısa pozisyon — ma_kesisim'in "
             "ters yönü (vadeli, kısıtlı genişletme §3.6).",
    durum_sinyal=_ma_kesisim_kisa_durum,
    uzay=ParametreUzayi(
        [ParametreEkseni("kisa", _MA_KESISIM_KISA_KISA_DEGERLERI,
                         "uzun tarafın birleşik ızgarası (kaba + yoğun) — yeni arama yok"),
         ParametreEkseni("uzun", _MA_KESISIM_KISA_UZUN_DEGERLERI,
                         "uzun tarafın birleşik ızgarası (kaba + yoğun) — yeni arama yok")],
        kisit=lambda p: None if p["kisa"] < p["uzun"] else "kisa < uzun olmalı",
        kisit_aciklama="kisa < uzun"),
    sinyal=_ma_kesisim_kisa_sinyal,
)


# ---------------------------------------------------------------------------
#  2. Donchian kırılımı
# ---------------------------------------------------------------------------

def _donchian_durum(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    ust, _ = g.donchian(seri.yuksek, seri.dusuk, p["giris"])
    _, alt = g.donchian(seri.yuksek, seri.dusuk, p["cikis"])

    # Kanal bir bar kaydırılır: "bugünün yükseği bugünün kanalını kırdı"
    # tautolojisine düşmemek için karşılaştırma t-1 kanalına yapılır.
    ust_onceki = g.kaydir(ust, 1)
    alt_onceki = g.kaydir(alt, 1)

    kapanis = np.asarray(seri.kapanis, dtype="float64")
    giris = kapanis > ust_onceki
    cikis = kapanis < alt_onceki

    return _durum_makinesi(giris, cikis)


def _donchian_sinyal(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    return _pozisyona_cevir(_donchian_durum(seri, p))


DONCHIAN_KIRILIM = Strateji(
    ad="donchian_kirilim",
    aciklama="Önceki N barın en yükseği kırılınca gir, M barın en düşüğü kırılınca çık.",
    durum_sinyal=_donchian_durum,
    uzay=ParametreUzayi(
        [
            ParametreEkseni("giris", (20, 40, 60, 80, 100), "giriş kanalı periyodu"),
            ParametreEkseni("cikis", (10, 20, 40), "çıkış kanalı periyodu"),
        ],
    ),
    sinyal=_donchian_sinyal,
)


# ---------------------------------------------------------------------------
#  3. MA girişi + ATR takip eden stop
# ---------------------------------------------------------------------------

def _ma_atr_stop_durum(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    kapanis = np.asarray(seri.kapanis, dtype="float64")
    kisa = g.sma(kapanis, p["kisa"])
    uzun = g.sma(kapanis, p["uzun"])
    aralik = g.atr(seri.yuksek, seri.dusuk, kapanis, p["atr_periyot"])
    carpan = float(p["atr_carpani"])

    n = kapanis.size
    durum = np.zeros(n, dtype="float64")
    aktif = 0.0
    zirve = np.nan

    for t in range(n):
        if aktif == 0.0:
            if kisa[t] > uzun[t]:            # NaN ise False
                aktif, zirve = 1.0, kapanis[t]
        else:
            zirve = kapanis[t] if not np.isfinite(zirve) else max(zirve, kapanis[t])
            if np.isfinite(aralik[t]) and kapanis[t] < zirve - carpan * aralik[t]:
                aktif, zirve = 0.0, np.nan
        durum[t] = aktif

    return durum


def _ma_atr_stop_sinyal(seri: BarSerisi, p: dict[str, Any]) -> np.ndarray:
    return _pozisyona_cevir(_ma_atr_stop_durum(seri, p))


MA_ATR_STOP = Strateji(
    ad="ma_atr_stop",
    aciklama="MA kesişimiyle gir, zirveden ATR katı kadar geri çekilince çık.",
    durum_sinyal=_ma_atr_stop_durum,
    uzay=ParametreUzayi(
        [
            ParametreEkseni("kisa", (10, 20), "kısa SMA periyodu"),
            ParametreEkseni("uzun", (50, 100), "uzun SMA periyodu"),
            ParametreEkseni("atr_periyot", (14,), "ATR periyodu (Wilder)"),
            ParametreEkseni("atr_carpani", (2, 3, 4), "stop mesafesi = ATR x çarpan"),
        ],
        kisit=lambda p: None if p["kisa"] < p["uzun"] else "kisa < uzun olmalı",
        kisit_aciklama="kisa < uzun",
    ),
    sinyal=_ma_atr_stop_sinyal,
)


VARYANTLAR: tuple[Strateji, ...] = (MA_KESISIM, DONCHIAN_KIRILIM, MA_ATR_STOP)


def varyant(ad: str) -> Strateji:
    for v in VARYANTLAR:
        if v.ad == ad:
            return v
    raise ValueError(f"Tanımsız varyant: {ad!r}. Tanımlı: {[v.ad for v in VARYANTLAR]}")
