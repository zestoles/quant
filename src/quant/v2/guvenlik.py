"""V2-J — Güvenlik denetimleri. Deterministik, test edilebilir.

Canlı sistemin GÜVENLİK sözleşmesini sayısal doğrular:
  * MAINNET KİLİDİ: config'te faz6.testnet=True OLMAK ZORUNDA (kilitli).
  * GİZLİ SIZINTISI: log/metin içinde API anahtarı veya gizli deseni var mı?
Bu modül hiçbir gizliyi SAKLAMAZ/yazdırmaz; yalnızca tarar.
"""

from __future__ import annotations

import re

# Binance apiKey/secret desenleri (case-insensitive).
#
# ESKI DESENIN ACIGI (2026-08-26'da fiilen sizinti bulundu): yalnizca
# `apiKey=...` / `secret=...` bicimini yakaliyordu. ccxt DEBUG logu ise HTTP
# BASLIGI yaziyor:
#     'X-MBX-APIKEY': 'aHpIos...'
# Burada `APIKEY` ile `:` arasinda bir tirnak var, dolayisiyla `\s*[=:]`
# eslesmiyordu ve 200 MB log icindeki gercek anahtar HIC yakalanmadi.
# Desen artik tirnak/bosluk araligini ve imza/authorization alanlarini da
# kapsar.
_AYIRAC = r"['\"]?\s*[=:]\s*['\"]?"
_GIZLI_DESEN = re.compile(
    r"(api[_-]?key" + _AYIRAC + r"[\w-]{8,})"
    r"|(secret" + _AYIRAC + r"[\w-]{8,})"
    r"|(x-mbx-apikey" + _AYIRAC + r"[\w-]{8,})"
    r"|(authorization" + _AYIRAC + r"[\w.-]{8,})"
    r"|(signature" + _AYIRAC + r"[0-9a-f]{32,})"
    r"|(binance[a-z0-9]{10,})", re.IGNORECASE)


MASKE = "***GIZLI***"


def _ortam_gizlileri() -> list[str]:
    """Ortamdaki gercek kimlik degerleri. Degerler ASLA doner/yazilmaz;
    yalnizca maskeleme icin karsilastirilir."""
    import os
    adlar = ("BINANCE_API_KEY", "BINANCE_API_SECRET",
             "BINANCE_TESTNET_KEY", "BINANCE_TESTNET_SECRET")
    return [v for v in (os.environ.get(a) for a in adlar) if v and len(v) >= 16]


def maskele(metin: str) -> str:
    """Metindeki gizlileri maskeler.

    Iki katman:
      1. DEGER tabanli — ortamdaki gercek anahtarin birebir gectigi her yer.
         Kesin; desen kacirsa bile yakalar.
      2. DESEN tabanli — bilinen gizli bicimleri (baska hesaplarin anahtari,
         imza, authorization) icin.
    """
    if not metin:
        return metin
    for gizli in _ortam_gizlileri():
        if gizli in metin:
            metin = metin.replace(gizli, MASKE)

    def _degistir(m):
        parca = m.group(0)
        # ayiractan sonrasini maskele, alan adini koru (teshis icin gerekli)
        for ay in ("=", ":"):
            if ay in parca:
                bas = parca.split(ay, 1)[0]
                return f"{bas}{ay} {MASKE}"
        return MASKE
    return _GIZLI_DESEN.sub(_degistir, metin)


def testnet_kilitli_mi(faz6_config: dict) -> bool:
    """True → mainnet KAPALI (testnet modunda). Güvenli taraf budur."""
    return bool(faz6_config.get("testnet", False))


def gizli_sizintisi_var_mi(metin: str) -> bool:
    """Metin içinde API anahtarı/gizli deseni var mı? (True = SIZINTI)."""
    if not metin:
        return False
    return bool(_GIZLI_DESEN.search(metin))


def guvenlik_raporu(*, faz6_config: dict, log_metni: str = "") -> dict:
    """Tek noktadan güvenlik özeti."""
    kilitli = testnet_kilitli_mi(faz6_config)
    sizinti = gizli_sizintisi_var_mi(log_metni)
    return {
        "testnet_kilitli": kilitli,
        "mainnet_aktif": not kilitli,
        "gizli_sizintisi": sizinti,
        "guvenli": kilitli and not sizinti,
    }
