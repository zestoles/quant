"""V2-A/A4 — Durum deposu: atomik yazma + günlük entegrasyonu.

Mevcut `42` zaten `provenance.atomik_yaz` kullanıyordu (tmp+fsync+os.replace),
bu yüzden durum dosyası atomik. Bu modül o ilkeyi koruyup, günlükle (journal)
entegrasyonunu ve başlangıçta pozisyon uzlaştırmasını tek noktadan sunar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from quant.provenance import atomik_yaz
from quant.v2 import emir_gunlugu as eg
from quant.v2 import mutabakat as mb


def durum_yukle(yol: Path) -> dict[str, Any]:
    """Durum JSON'unu okur; yoksa boş sözlük."""
    yol = Path(yol)
    if not yol.is_file():
        return {}
    return json.loads(yol.read_text(encoding="utf-8"))


def durum_kaydet(yol: Path, durum: dict[str, Any]) -> None:
    """Durumu atomik olarak yazar (truncate-and-rewrite DEĞİL)."""
    atomik_yaz(yol, json.dumps(durum, ensure_ascii=False, indent=1).encode("utf-8"))


def baslangic_uzlasmasi(
    *,
    durum_yolu: Path,
    gunluk: eg.EmirGunlugu,
    borsa_pozisyon: float | None = None,
    acik_emirler: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], mb.MutabakatSonucu]:
    """Süreç başında (veya çökme sonrası) yerel durumu doğrula.

    GERÇEKÇİ SERMAYE MODELİ KORUNUR: bot yalnızca `calisma_sermaye_usdt`
    kadarlık bütçeyle çalışır; borsadaki musluk (faucet) bakiyesi GÖRMEZDEN
    gelinir. Bu yüzden açık pozisyon BORSANIN TOPLAM BAKİYESİNDEN alınmaz —
    botun KENDİ yerel muhasebesi ve emir günlüğü yetkilidir.

    Güvenlik felsefesi:
      * Açık emir VARSA → durum finansal olarak belirsiz → FAIL-CLOSED.
      * Günlük (journal) BOŞSA → çelişme kanıtı yok → yerel durum korunur.
      * Günlük DOLUYSA ve yerel ile ÇELİŞİYORSA → FAIL-CLOSED (çökme sonrası
        belirsizlik; otomatik onarım emri YOK).
    """
    acik_emirler = acik_emirler or []
    durum = durum_yukle(durum_yolu)
    yerel = float(durum.get("calisma_taban", 0.0))
    if acik_emirler:
        return durum, mb.MutabakatSonucu(
            mb.MutabakatSinif.BELIRSIZ,
            "Borsada açık emir var; başlangıç durumu belirsiz → fail-closed.",
            yerel_pozisyon=yerel,
            acik_emir_sayisi=len(acik_emirler),
        )
    gunluk_toplam = gunluk.toplam_dolum("")
    if gunluk_toplam != 0.0 and abs(gunluk_toplam - yerel) > 1e-9:
        return durum, mb.MutabakatSonucu(
            mb.MutabakatSinif.BELIRSIZ,
            "Emir günlüğü ile yerel pozisyon ÇELİŞİYOR; otomatik onarım yok.",
            yerel_pozisyon=yerel,
            borsa_pozisyon=gunluk_toplam,
        )
    # Açık emir yok ve günlük çelişmiyor → yerel durum korunur (faucet yok sayılır).
    return durum, mb.MutabakatSonucu(
        mb.MutabakatSinif.TAMAM,
        "Açık emir yok; günlük/yerel tutarlı → yerel durum korundu.",
        yerel_pozisyon=yerel,
    )
