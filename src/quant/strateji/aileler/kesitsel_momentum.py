"""Kesitsel momentum — Faz 2 aile #3.

Göreli getirisi yüksek olan varlığı tut. İki varlıklı evrende "kesit" bir
ikili seçime indirgenir; bu, ailenin literatürdeki hâlini tam temsil etmez
ve rapora sınır olarak yazılır.

---------------------------------------------------------------------------
PENCERE NEDEN GÜN CİNSİNDEN?
---------------------------------------------------------------------------
Parametre uzayı tüm zaman dilimlerinde ortaktır. Pencere **bar** cinsinden
verilseydi `168` değeri 1h'te bir hafta, 1d'te 168 gün anlamına gelirdi —
"kısa bölge" ve "uzun bölge" ayrımı zaman dilimine göre kayardı ve iki
tablo karşılaştırılamaz olurdu.

Bu yüzden pencere **gün** cinsindendir ve seriye göre bara çevrilir
(`_bar_cinsinden`). Böylece `pencere_gun=90`, hem 1h hem 1d serisinde
aynı ekonomik hipotezi (üç aylık göreli performans) test eder.

---------------------------------------------------------------------------
İKİ BÖLGE — aynı ailede iki farklı hipotez
---------------------------------------------------------------------------
Ön koşul ölçümü (`reports/07_aile3_on_kosul.md`) gösterdi ki:

  * **kısa pencere** (~1-4 hafta): aile #2'nin kointegrasyon sinyaliyle
    mutabakat %26-32 — yani kabaca onun **tersi**. Ayrı bir hipotez değil,
    aynı sinyalin negatifi olabilir.
  * **uzun pencere** (~3 ay): mutabakat %41-43 — bağımsızlığa (%50) çok
    daha yakın; gerçekten farklı bir hipotez.

Bu yüzden iki bölge **ayrı raporlanır ve tek sıralamada birleştirilmez**.
Ayrıca her parametre noktası için aile #2'nin en iyi noktasının **ters
çevrilmiş** pozisyon serisiyle uyum oranı otomatik hesaplanır
(`ters_uyum_orani`) — okuyucu bunu elle karşılaştırmak zorunda kalmasın.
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

# Bir günde kaç bar
_GUNLUK_BAR = {"1h": 24, "1d": 1}

KISA_BOLGE_GUN = (7, 14, 30)
UZUN_BOLGE_GUN = (90, 180, 270)


def bolge(pencere_gun: int) -> str:
    """Parametre noktasının hangi hipotez bölgesine ait olduğu."""
    if pencere_gun in KISA_BOLGE_GUN:
        return "kisa"
    if pencere_gun in UZUN_BOLGE_GUN:
        return "uzun"
    return "ara"


def _bar_cinsinden(pencere_gun: int, zaman_dilimi: str) -> int:
    if zaman_dilimi not in _GUNLUK_BAR:
        raise ValueError(f"Günlük bar sayısı tanımsız: {zaman_dilimi!r}")
    return int(pencere_gun) * _GUNLUK_BAR[zaman_dilimi]


def goreli_momentum(cift: CiftSerisi, pencere_gun: int) -> np.ndarray:
    """A'nın pencere içi log getirisi eksi B'ninki.

    Pozitif -> A göreli kazanan. `t` barının kapanışında bilinir; pozisyona
    çevirirken `CiftStrateji.pozisyon()` bir bar kaydırır.
    """
    p = _bar_cinsinden(pencere_gun, cift.zaman_dilimi)
    la = np.log(np.asarray(cift.a.kapanis, dtype="float64"))
    lb = np.log(np.asarray(cift.b.kapanis, dtype="float64"))
    m = np.full(la.size, np.nan)
    if la.size > p:
        m[p:] = (la[p:] - la[:-p]) - (lb[p:] - lb[:-p])
    return m


def _durum_sinyal(cift: CiftSerisi, par: dict[str, Any]):
    """Göreli kazananı tut; `esik` bir histerezis bandıdır.

    `esik=0` klasik kesitsel momentumdur (her bar kazananı tut). Pozitif
    `esik`, sinyal zayıfken pozisyonu **korur** — nakde çıkmaz. Amaç,
    sıfıra yakın salınımlarda oluşan gereksiz bacak değişimlerini (ve
    maliyetlerini) azaltmak.
    """
    m = goreli_momentum(cift, par["pencere_gun"])
    esik = float(par["esik"])
    n = m.size
    da = np.zeros(n, dtype="float64")
    db = np.zeros(n, dtype="float64")
    aktif = 0        # 0 nakit (ısınma) · +1 A · -1 B
    for t in range(n):
        mt = m[t]
        if np.isfinite(mt):
            if mt > esik:
                aktif = 1
            elif mt < -esik:
                aktif = -1
            # |mt| <= esik  ->  mevcut pozisyon korunur (histerezis)
            elif aktif == 0:
                aktif = 1 if mt > 0 else -1   # ısınma sonrası ilk giriş
        da[t] = 1.0 if aktif == 1 else 0.0
        db[t] = 1.0 if aktif == -1 else 0.0
    return da, db


MOMENTUM = CiftStrateji(
    ad="kesitsel_momentum",
    aciklama=("Pencere içi göreli getirisi yüksek olan varlığı tut; `esik` "
              "histerezis bandı gereksiz bacak değişimlerini azaltır."),
    uzay=ParametreUzayi(
        [
            ParametreEkseni("pencere_gun", KISA_BOLGE_GUN + UZUN_BOLGE_GUN,
                            "geriye bakış penceresi (GÜN — zaman diliminden "
                            "bağımsız aynı ekonomik hipotez)"),
            ParametreEkseni("esik", (0.0, 0.05, 0.10),
                            "histerezis bandı (log getiri farkı)"),
        ],
    ),
    durum_sinyal=_durum_sinyal,
)

VARYANTLAR: tuple[CiftStrateji, ...] = (MOMENTUM,)


def varyant(ad: str) -> CiftStrateji:
    for v in VARYANTLAR:
        if v.ad == ad:
            return v
    raise ValueError(f"Tanımsız varyant: {ad!r}")


# ---------------------------------------------------------------------------
#  Aile #2 ile örtüşme — OTOMATİK, elle karşılaştırma gerektirmez
# ---------------------------------------------------------------------------

def ters_cevir(poz_a: np.ndarray, poz_b: np.ndarray):
    """Bacakları takas eder; nakit nakit kalır.

    Aile #2'nin "ucuzu tut" kararının tersi, "pahalıyı tut"tur — yani aynı
    barda diğer bacak. Nakit konumu bir seçim değil, sinyal yokluğudur;
    ters çevrilmez.
    """
    return np.asarray(poz_b, dtype="float64"), np.asarray(poz_a, dtype="float64")


def uyum_orani(a1: np.ndarray, b1: np.ndarray,
               a2: np.ndarray, b2: np.ndarray) -> float:
    """İki pozisyon serisinin BİREBİR aynı olduğu barların oranı."""
    a1, b1 = np.asarray(a1, dtype="float64"), np.asarray(b1, dtype="float64")
    a2, b2 = np.asarray(a2, dtype="float64"), np.asarray(b2, dtype="float64")
    if not (a1.size == b1.size == a2.size == b2.size):
        raise ValueError("uyum oranı için diziler aynı uzunlukta olmalı")
    if a1.size == 0:
        raise ValueError("boş dizide uyum oranı hesaplanamaz")
    return float(np.mean((a1 == a2) & (b1 == b2)))
