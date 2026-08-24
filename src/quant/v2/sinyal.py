"""V2-D — Strateji araştırma hattı: sinyal birleştirme (ensembli + çok-zaman).

Deterministik ağırlıklı oy (K6 — rastgelelik yok, bilinen-cevap testleriyle
doğrulanır). Bu modül YALNIZCA sinyalleri birleştirir; hiçbir emir göndermez
ve borsaya gitmez. Gerçek zaman çerçevesi sinyalleri V2-G orkestrasyonunda
üretilir; burada birleştirme çekirdeği ve aday (candidate) kaydı tanımlanır.

Sinyal uzayı: AL=+1, SAT=-1, YOK=0 (nötr → işlem yok, güvenli taraf).
"""

from __future__ import annotations

from typing import Callable

AL: int = 1
SAT: int = -1
YOK: int = 0

_SINYAL_AD: dict[int, str] = {AL: "AL", SAT: "SAT", YOK: "YOK"}

# Strateji adayı kaydı: isim -> fn(seri, params) -> int sinyal.
_ADAYLAR: dict[str, Callable] = {}


def sinyal_metni(s: int) -> str:
    return _SINYAL_AD.get(int(s), "YOK")


def birlestir(sinyaller: dict[str, int],
              agirliklar: dict[str, float] | None = None) -> int:
    """Ağırlıklı oy (deterministik).

    Toplam > 0 → AL, < 0 → SAT, = 0 → YOK (beraberlik → işlem yok, güvenli).
    Nötr (0/YOK) sinyaller oy vermez. Ağırlık verilmezse hepsi 1 kabul edilir.
    """
    if not sinyaller:
        return YOK
    toplam = 0.0
    for isim, s in sinyaller.items():
        s = int(s)
        if s == 0:
            continue
        ag = float(agirliklar.get(isim, 1.0)) if agirliklar else 1.0
        toplam += ag * s
    if toplam > 0:
        return AL
    if toplam < 0:
        return SAT
    return YOK


def cok_zaman(sinyaller_zaman: dict[str, int],
              agirliklar: dict[str, float] | None = None) -> int:
    """Çoklu zaman çerçevesi sinyallerini tek karara indirger (ağırlıklı oy)."""
    return birlestir(sinyaller_zaman, agirliklar)


def ensembli(advalar: dict[str, int],
             agirliklar: dict[str, float] | None = None) -> int:
    """Birden çok strateji adayının sinyalini birleştirir (ağırlıklı oy)."""
    return birlestir(advalar, agirliklar)


def aday_kaydet(isim: str, fn: Callable) -> None:
    """Araştırma hattına yeni strateji adayı ekler."""
    if not callable(fn):
        raise TypeError("aday bir çağrılabilir olmalı")
    _ADAYLAR[isim] = fn


def tum_adaylar() -> dict[str, Callable]:
    return dict(_ADAYLAR)


def aday_sinyali(isim: str, seri, params: dict) -> int:
    """Kayırlı adayı verilen seri/params ile çalıştırıp sinyal döndürür."""
    if isim not in _ADAYLAR:
        raise KeyError(f"aday kayıtlı değil: {isim}")
    return int(_ADAYLAR[isim](seri, params))
