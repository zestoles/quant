"""Bilinen cevaplı öz-test çatısı (K6).

`docs/sessiz_hata_kurallari.md` K6:
    Her ölçüm/analiz modülü, sonucu ÖNCEDEN BİLİNEN bir girdiyle test edilir
    ve doğru cevabı verdiği gösterilir. Test geçmeden modül ölçüm için
    kullanılmaz.

Bu dosya o testlerin ortak iskeletidir. Kasten küçük tutulmuştur: amaç bir test
çerçevesi yazmak değil, "kendi aracına güvenmeden ölçme" alışkanlığını koda
gömmektir.

Kullanım:

    d = Dogrulayici("modul_adi")
    d.esit("yuzdelik p50", yuzdelik([1,2,3,4,5], 50), 3.0,
           "elle hesaplandı: 5 elemanlı sıralı dizinin ortancası 3")
    d.dogru("erisilebilir hedef", sonuc["basarili"],
            "1.1.1.1:443 herkese açık ve erişilebilir olmalı")
    d.bitir()   # hepsi geçmezse SystemExit(1)
"""

from __future__ import annotations

import math
from typing import Any, Callable


class Dogrulayici:
    """Bilinen cevaplı testleri toplar, sonucu raporlanabilir biçimde tutar."""

    def __init__(self, modul: str, log=None):
        self.modul = modul
        self.log = log
        self.sonuclar: list[dict[str, Any]] = []

    # -- kayıt --------------------------------------------------------------

    def _ekle(self, ad: str, gecti: bool, beklenen: Any, alinan: Any,
              gerekce: str) -> bool:
        self.sonuclar.append({
            "modul": self.modul,
            "test": ad,
            "gecti": bool(gecti),
            "beklenen": _kisalt(beklenen),
            "alinan": _kisalt(alinan),
            "gerekce": gerekce,
        })
        if self.log:
            self.log.info("  %-46s %s", ad,
                          "GEÇTİ" if gecti else "*** KALDI ***")
            if not gecti:
                self.log.error("      beklenen=%r  alınan=%r  (%s)",
                               _kisalt(beklenen), _kisalt(alinan), gerekce)
        return bool(gecti)

    # -- iddialar -----------------------------------------------------------

    def esit(self, ad: str, alinan: Any, beklenen: Any, gerekce: str) -> bool:
        return self._ekle(ad, alinan == beklenen, beklenen, alinan, gerekce)

    def yaklasik(self, ad: str, alinan: float, beklenen: float,
                 tolerans: float, gerekce: str) -> bool:
        try:
            ok = alinan is not None and math.isclose(
                float(alinan), float(beklenen), abs_tol=tolerans)
        except (TypeError, ValueError):
            ok = False
        return self._ekle(ad, ok, f"{beklenen} ±{tolerans}", alinan, gerekce)

    def dogru(self, ad: str, alinan: Any, gerekce: str) -> bool:
        return self._ekle(ad, bool(alinan), True, alinan, gerekce)

    def yanlis(self, ad: str, alinan: Any, gerekce: str) -> bool:
        return self._ekle(ad, not alinan, False, alinan, gerekce)

    def sifirdan_buyuk(self, ad: str, alinan: Any, gerekce: str) -> bool:
        """K1: 'sıfır sonuç' beklenmediği yerde sıfır çıkarsa test KALIR."""
        try:
            ok = alinan is not None and len(alinan) > 0
            alinan_gosterim = f"{len(alinan)} öğe"
        except TypeError:
            ok = alinan is not None and alinan > 0
            alinan_gosterim = alinan
        return self._ekle(ad, ok, "> 0", alinan_gosterim, gerekce)

    def hata_verir(self, ad: str, cagri: Callable[[], Any],
                   beklenen_hata: type[BaseException], gerekce: str) -> bool:
        """Hatalı girdide SESSİZCE devam etmek yerine hata fırlatıldığını sınar."""
        try:
            sonuc = cagri()
        except beklenen_hata as e:
            return self._ekle(ad, True, beklenen_hata.__name__,
                              f"{type(e).__name__}: {str(e)[:80]}", gerekce)
        except BaseException as e:
            return self._ekle(ad, False, beklenen_hata.__name__,
                              f"farklı hata: {type(e).__name__}", gerekce)
        return self._ekle(ad, False, beklenen_hata.__name__,
                          f"hata YOK, döndü: {_kisalt(sonuc)}", gerekce)

    # -- sonuç --------------------------------------------------------------

    @property
    def gecen(self) -> int:
        return sum(1 for s in self.sonuclar if s["gecti"])

    @property
    def toplam(self) -> int:
        return len(self.sonuclar)

    @property
    def hepsi_gecti(self) -> bool:
        return self.gecen == self.toplam and self.toplam > 0

    def ozet(self) -> dict[str, Any]:
        return {
            "modul": self.modul,
            "toplam": self.toplam,
            "gecen": self.gecen,
            "kalan": self.toplam - self.gecen,
            "hepsi_gecti": self.hepsi_gecti,
            "testler": self.sonuclar,
        }


def _sadelestir(x: Any) -> Any:
    """numpy/pandas skalerlerini Python türlerine indirger.

    Gerekçe: `numpy.bool_` ve `numpy.int64` JSON'a yazılamıyor. Testler geçtiği
    hâlde sonuç dosyası yazılamamış ve script hata vermişti — ölçüm sonucunun
    diske ulaşmaması, ölçümün kendisi kadar ciddi bir kayıptır (TK-1).
    """
    if hasattr(x, "item") and getattr(x, "shape", None) == ():
        try:
            return x.item()
        except Exception:
            return repr(x)
    if isinstance(x, (list, tuple)):
        return [_sadelestir(v) for v in x]
    if isinstance(x, dict):
        return {str(k): _sadelestir(v) for k, v in x.items()}
    if isinstance(x, (str, int, float, bool, type(None))):
        return x
    return repr(x)


def _kisalt(x: Any, n: int = 160) -> Any:
    x = _sadelestir(x)
    s = repr(x)
    return x if len(s) <= n else s[:n] + "…"


def yuzdelik(degerler: list[float], p: float) -> float | None:
    """Doğrusal interpolasyonlu yüzdelik.

    Ölçüm scriptlerinde kopyalanmak yerine burada tek noktada tutulur ki
    K6 testi tek bir uygulamayı doğrulasın.
    """
    if not degerler:
        return None
    s = sorted(degerler)
    if len(s) == 1:
        return round(float(s[0]), 6)
    k = (len(s) - 1) * (p / 100.0)
    alt, ust = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[alt] + (s[ust] - s[alt]) * (k - alt), 6)
