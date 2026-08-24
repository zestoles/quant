"""V2-J — Güvenlik denetimleri. Deterministik, test edilebilir.

Canlı sistemin GÜVENLİK sözleşmesini sayısal doğrular:
  * MAINNET KİLİDİ: config'te faz6.testnet=True OLMAK ZORUNDA (kilitli).
  * GİZLİ SIZINTISI: log/metin içinde API anahtarı veya gizli deseni var mı?
Bu modül hiçbir gizliyi SAKLAMAZ/yazdırmaz; yalnızca tarar.
"""

from __future__ import annotations

import re

# Binance apiKey/secret veya "apiKey=..." / "secret=..." desenleri (case-insensitive)
_GIZLI_DESEN = re.compile(
    r"(api[_-]?key\s*[=:]\s*[\w-]{8,})|(secret\s*[=:]\s*[\w-]{8,})"
    r"|(binance[a-z0-9]{10,})", re.IGNORECASE)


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
