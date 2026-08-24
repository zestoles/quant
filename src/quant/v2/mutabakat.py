"""V2-A/A1+A3 — Yerel durum ↔ borsa gerçeği uzlaştırması (reconciliation).

Doğruluk kuralları:
  * Bilinmeyen/uzlaşmaz bir durum ASLA "otomatik onarım emri" ile kapatılmaz.
  * Kısmi dolum (PARTIALLY_FILLED) ASLA tam pozisyon olarak yorumlanmaz.
  * Uzlaşılamayan durum FAIL-CLOSED döndürür; çağıran taraf işlemi durdurur.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class EmirDurum(str, Enum):
    """ccxt emir durumunun normalize edilmiş hâli (A3)."""

    YENI = "NEW"
    KISMİ_DOLUM = "PARTIALLY_FILLED"
    DOLDU = "FILLED"
    IPTAL = "CANCELED"
    SURESI_DOLDU = "EXPIRED"
    REDDEDILDI = "REJECTED"
    BILINMEYEN = "UNKNOWN"

    @classmethod
    def from_ccxt(cls, raw: str | None) -> "EmirDurum":
        if not raw:
            return cls.BILINMEYEN
        try:
            return cls(str(raw).upper())
        except ValueError:
            return cls.BILINMEYEN

    @property
    def doldu_mu(self) -> bool:
        """Yalnızca TAM dolum tam pozisyona sayılır (A3)."""
        return self is EmirDurum.DOLDU

    @property
    def kismi_mi(self) -> bool:
        return self is EmirDurum.KISMİ_DOLUM


class MutabakatSinif(str, Enum):
    TAMAM = "OK"                      # yerel ve borsa tutarlı
    BELIRSIZ = "AMBIGUOUS"            # uzlaşılamıyor → FAIL-CLOSED
    UYUSMAZLIK = "DISCREPANCY"        # belli ama beklenmedik (log + insan)


@dataclass
class MutabakatSonucu:
    sinif: MutabakatSinif
    mesaj: str
    yerel_pozisyon: float = 0.0
    borsa_pozisyon: float = 0.0
    acik_emir_sayisi: int = 0
    kismi_dolum_var: bool = False
    detay: dict[str, Any] = None  # type: ignore

    @property
    def fail_closed(self) -> bool:
        return self.sinif in (MutabakatSinif.BELIRSIZ,)


def _bots_pozisyonu(adapter_pozisyon: float) -> float:
    """Borsa bakiyesinden taban-varlık pozisyonu (kısa desteklenmez)."""
    return float(adapter_pozisyon)


def mutabakat_et(
    *,
    yerel_pozisyon: float,
    borsa_pozisyon: float,
    acik_emirler: list[dict[str, Any]] | None = None,
    son_dolumlar: list[dict[str, Any]] | None = None,
    tolerans: float = 1e-9,
) -> MutabakatSonucu:
    """Yerel pozisyon ile borsa gerçeğini karşılaştırır.

    acik_emirler: borsadaki açık emirler (ccxt fetch_open_orders çıktısı).
    son_dolumlar: ilgili son emirlerin durum sözlükleri (durum alanı).

    Dönüş: uzlaşılamazsa BELIRSIZ (fail-closed); küçük farklar/çoklu emir
    bekleniyorsa UYUSMAZLIK; tutarlıysa TAMAM.
    """
    acik_emirler = acik_emirler or []
    son_dolumlar = son_dolumlar or []
    kismi = any(EmirDurum.from_ccxt(d.get("durum")).kismi_mi for d in son_dolumlar)

    # 1) Açık emir varsa ve henüz dolmamışsa durum BELİRLİ ama bekleyen —
    #    bu tek başına fail-closed DEĞİLDİR; yalnızca "bekle" anlamındadır.
    #    Ancak yerel pozisyon AÇIK emir varken kesin değilse BELİRSİZ.
    if acik_emirler and kismi:
        return MutabakatSonucu(
            MutabakatSinif.BELIRSIZ,
            "Açık emir + kısmi dolum var; durum finansal olarak belirsiz.",
            yerel_pozisyon=yerel_pozisyon,
            borsa_pozisyon=borsa_pozisyon,
            acik_emir_sayisi=len(acik_emirler),
            kismi_dolum_var=True,
            detay={"acik": acik_emirler, "son_dolumlar": son_dolumlar},
        )

    fark = abs(yerel_pozisyon - borsa_pozisyon)
    if fark <= tolerans:
        sinif = MutabakatSinif.TAMAM
        msg = "Yerel ve borsa pozisyonu tutarlı."
    else:
        # Fark var. Eğer borsada AÇIK emir yoksa bu beklenmedik bir uyuşmazlık.
        if acik_emirler:
            sinif = MutabakatSinif.BELIRSIZ
            msg = ("Pozisyon farkı var VE açık emir var; hangi tarafın "
                   "doğru olduğu çözülemiyor → fail-closed.")
        else:
            sinif = MutabakatSinif.UYUSMAZLIK
            msg = (f"Pozisyon uyuşmazlığı: yerel={yerel_pozisyon} "
                   f"borsa={borsa_pozisyon} (açık emir yok).")
    return MutabakatSonucu(
        sinif, msg,
        yerel_pozisyon=yerel_pozisyon,
        borsa_pozisyon=borsa_pozisyon,
        acik_emir_sayisi=len(acik_emirler),
        kismi_dolum_var=kismi,
        detay={"fark": fark},
    )


def pozisyonu_emin_et(
    *,
    yerel_pozisyon: float,
    borsa_pozisyon: float,
    gunluk_toplam_dolum: float,
) -> MutabakatSonucu:
    """Başlangıçta (veya çökme sonrası) yerel durumu borsaya senkronla.

    Üç bağımsız kaynak çelişirse FAIL-CLOSED. Günlük (journal) en güvenilir
    kayıttır; borsa gerçeği ile karşılaştırılır.
    """
    # Günlük ve borsa birbirini tutuyorsa pozisyonu onayla.
    if abs(gunluk_toplam_dolum - borsa_pozisyon) <= 1e-9:
        return MutabakatSonucu(
            MutabakatSinif.TAMAM,
            "Günlük ve borsa pozisyonu uyumlu.",
            yerel_pozisyon=yerel_pozisyon,
            borsa_pozisyon=borsa_pozisyon,
        )
    # Günlük ile borsa çelişiyor → fail-closed (otomatik onarım YOK).
    return MutabakatSonucu(
        MutabakatSinif.BELIRSIZ,
        "Günlük ve borsa pozisyonu ÇELİŞİYOR; otomatik onarım yok.",
        yerel_pozisyon=yerel_pozisyon,
        borsa_pozisyon=borsa_pozisyon,
        detay={"gunluk_toplam_dolum": gunluk_toplam_dolum},
    )
