"""V2-H — İzleme (sağlık/uyarı koruyucuları). Deterministik, test edilebilir.

Canlı sistemin sağlık durumunu SAYISAL göstergelerle değerlendirir; her
koruyucu saf bir fonksiyondur (rastgelelik yok, K6). Uyarı ÜRETMEZ — yalnızca
tetiklenen koruyucuların neden listesini döndürür; asıl bildirim V2-I'de.
"""

from __future__ import annotations


def cekme_dususu(yazi: float, tepe: float) -> float:
    """Mevcut/tepe equity'den düşüş yüzdesi (0..100)."""
    if tepe <= 0:
        return 0.0
    return max(0.0, (tepe - yazi) / tepe * 100.0)


def nabiz_gap_ms(son_basarili_ms: float, simdi_ms: float) -> float:
    return max(0.0, float(simdi_ms) - float(son_basarili_ms))


def izleme_koruyucular(
    *,
    son_basarili_ms: float,
    simdi_ms: float,
    nabiz_esik_ms: float,
    equity: float,
    tepe_equity: float,
    dusuk_esik_yuzde: float,
    uzlasma_belirsiz: bool = False,
    acik_emir_varsa_belirsiz: bool = False,
) -> list[str]:
    """Tetiklenen koruyucuların nedenlerini döndürür (boş = sağlıklı)."""
    nedenler: list[str] = []
    if nabiz_gap_ms(son_basarili_ms, simdi_ms) > nabiz_esik_ms:
        nedenler.append(
            f"NABIZ_KOPUK: son başarılı döngü {nabiz_gap_ms(son_basarili_ms, simdi_ms):.0f}ms "
            f"önce (eşik {nabiz_esik_ms:.0f}ms)")
    if cekme_dususu(equity, tepe_equity) > dusuk_esik_yuzde:
        nedenler.append(
            f"PORTFOY_DUSUSU: %{cekme_dususu(equity, tepe_equity):.2f} "
            f"(eşik %{dusuk_esik_yuzde:.2f})")
    if uzlasma_belirsiz:
        nedenler.append("UZLASMA_BELIRSIZ: başlangıç uzlaştırması belirsiz (fail-closed)")
    if acik_emir_varsa_belirsiz:
        nedenler.append("ACIK_EMIR: borsada açık emir var (belirsizlik)")
    return nedenler


def saglikli_mi(nedenler: list[str]) -> bool:
    return len(nedenler) == 0
