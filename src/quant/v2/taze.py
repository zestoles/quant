"""V2-A/A5 — Bayat veri → fail-closed kapısı.

Amaç: piyasa verisi bayatsa, beklenen bar kapanmadıysa, veri sürekliliği
kopuksa veya borsaya erişilemiyorsa YENİ BİR EMİR ÜRETMEMEMEK.

Süreç: her actionable emirden ÖNCE buradaki kapılar geçilmelidir. Birisi
başarısız olursa çağıran taraf emir kurmaz ve durumu loglar.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any


_ZAMAN_DILIMI_MS = {
    "1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000,
    "4h": 14_400_000, "1d": 86_400_000,
}


def _simdi_ms() -> int:
    return int(time.time() * 1000)


def beklenen_bar_kapanis_ms(son_bar_ms: int, zaman_dilimi: str) -> int:
    """Son kapalı barın zaman damgasının hemen sonrası = beklenen kapanış."""
    aralik = _ZAMAN_DILIMI_MS.get(zaman_dilimi)
    if aralik is None:
        raise ValueError(f"bilinmeyen zaman dilimi: {zaman_dilimi}")
    return int(son_bar_ms) + aralik


def bar_taze_mi(
    son_bar_ms: int,
    zaman_dilimi: str,
    simdi_ms: int | None = None,
    tolerans_carpan: float = 1.5,
) -> tuple[bool, str]:
    """Son bar, şu an itibarıyla "taze" mi?

    Bir bar, `tolerans_carpan * aralik` kadar süre içinde kapanmışsa tazedir.
    Örnek: 1d bar için 1.5 günlük pencere. Bundan eski bar = bayat → False.
    """
    aralik = _ZAMAN_DILIMI_MS.get(zaman_dilimi)
    if aralik is None:
        return False, f"bilinmeyen zaman dilimi: {zaman_dilimi}"
    simdi = _simdi_ms() if simdi_ms is None else int(simdi_ms)
    gecen = simdi - int(son_bar_ms)
    if gecen < 0:
        return False, "gelecek zaman damgası (sistem saati yanlış olabilir)"
    if gecen > aralik * tolerans_carpan:
        return False, (f"son bar {gecen/aralik:.1f}x aralık önce "
                       f"(bayat, tolerans {tolerans_carpan}x)")
    return True, "taze"


def veri_surekliligi_yeterli(
    son_bar_ms: int,
    onceki_bar_ms: int | None,
    zaman_dilimi: str,
) -> tuple[bool, str]:
    """İki ardışık bar arasında beklenen aralık var mı (kopukluk tespiti)."""
    if onceki_bar_ms is None:
        return True, "önceki bar yok (ilk çalışma)"
    aralik = _ZAMAN_DILIMI_MS.get(zaman_dilimi)
    if aralik is None:
        return False, f"bilinmeyen zaman dilimi: {zaman_dilimi}"
    fark = int(son_bar_ms) - int(onceki_bar_ms)
    if fark <= 0:
        return False, "bar zamanları ters/aynı"
    # küçük kaymalara容忍: 0.5x..2x aralık kabul
    if aralik * 0.5 <= fark <= aralik * 2.0:
        return True, "süreklilik yeterli"
    return False, f"bar aralığı beklenenden sapmış ({fark/aralik:.2f}x)"


def borsa_erisilebilir_mi(borsa_ping, zaman_asimi_saniye: float = 10.0) -> tuple[bool, str]:
    """Borsaya basit erişim kontrolü. `borsa_ping` çağrılabilir bir nesne
    (gerçek adaptörde `load_markets`/ticker); ağ hatasını yakalar."""
    try:
        borsa_ping()
        return True, "borsaya erişilebilir"
    except Exception as e:  # noqa: BLE001 — her türlü ağ hatası fail-closed
        return False, f"borsaya erişilemiyor: {e}"


def kapilar_acik_mi(
    *,
    son_bar_ms: int,
    onceki_bar_ms: int | None,
    zaman_dilimi: str,
    borsa_ping=None,
    simdi_ms: int | None = None,
) -> tuple[bool, list[str]]:
    """Tüm A5 kapılarını tek seferde dener. Hepsini geçerse (True, []).

    Her başarısız kapı için açıklama listeye eklenir. Çağıran; liste doluysa
    emir KURMAZ.
    """
    hatalar: list[str] = []
    taze, neden = bar_taze_mi(son_bar_ms, zaman_dilimi, simdi_ms=simdi_ms)
    if not taze:
        hatalar.append(f"BAYAT_VERI: {neden}")
    sur, neden2 = veri_surekliligi_yeterli(
        son_bar_ms, onceki_bar_ms, zaman_dilimi)
    if not sur:
        hatalar.append(f"VERI_KOPUKLUGU: {neden2}")
    if borsa_ping is not None:
        eris, neden3 = borsa_erisilebilir_mi(borsa_ping)
        if not eris:
            hatalar.append(f"BORSA_ERISIM: {neden3}")
    return (len(hatalar) == 0, hatalar)
