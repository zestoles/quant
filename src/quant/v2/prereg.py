"""V2 — Araştırma preregistration (ön-kayıt) ve parmak izi.

İlk Edge Keşif Kampanyası'nın omurgası: her deneyden ÖNCE machine-readable bir
preregistration oluşturulur, tüm alanları sabitlenir ve şifrelenmiş bir
parmak izi (fingerprint) üretilir. Sonuç görüldükten sonra preregistration
DEĞİŞTİRİLEMEZ; değişiklik gerekirse yeni deney ID'si açılır.

Bağlantı: kampanya bu yapıyı `ledger` (araştırma defteri) ve `arkatest`
(doğrulama motoru) ile bağlar — bkz. `57_v2_ledger_baglanti.py`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Any


ZORUNLU_ALANLAR = (
    "ekonomik_gerekce",
    "sembol_evreni",
    "zaman_dilimi",
    "sinyal_mantigi",
    "parametre_araligi",
    "maks_deneme_sayisi",
    "egitim_donemi",
    "oos_donemi",
    "walk_forward_plani",
    "maliyet_modeli",
    "benchmark",
    "birincil_metrikler",
    "reddetme_kriterleri",
    "terfi_kriterleri",
)


@dataclass
class Preregistration:
    """Bir araştırma programının değişmez ön-kaydı."""

    deney_id: str
    aile: str
    ekonomik_gerekce: str
    sembol_evreni: list[str]
    zaman_dilimi: str
    sinyal_mantigi: str
    parametre_araligi: dict[str, Any]
    maks_deneme_sayisi: int
    egitim_donemi: str
    oos_donemi: str
    walk_forward_plani: str
    maliyet_modeli: str
    benchmark: str
    birincil_metrikler: list[str]
    reddetme_kriterleri: list[str]
    terfi_kriterleri: list[str]
    ek_alanlar: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for alan in ZORUNLU_ALANLAR:
            if not getattr(self, alan):
                raise ValueError(f"Preregistration eksik zorunlu alan: {alan}")
        if self.maks_deneme_sayisi < 1:
            raise ValueError("maks_deneme_sayisi >= 1 olmalı")

    def sabit_metin(self) -> str:
        """Parmak izi için sıralı, kararlı JSON serileştirme."""
        govde = {
            "deney_id": self.deney_id,
            "aile": self.aile,
            "ekonomik_gerekce": self.ekonomik_gerekce,
            "sembol_evreni": sorted(self.sembol_evreni),
            "zaman_dilimi": self.zaman_dilimi,
            "sinyal_mantigi": self.sinyal_mantigi,
            "parametre_araligi": self.parametre_araligi,
            "maks_deneme_sayisi": self.maks_deneme_sayisi,
            "egitim_donemi": self.egitim_donemi,
            "oos_donemi": self.oos_donemi,
            "walk_forward_plani": self.walk_forward_plani,
            "maliyet_modeli": self.maliyet_modeli,
            "benchmark": self.benchmark,
            "birincil_metrikler": sorted(self.birincil_metrikler),
            "reddetme_kriterleri": self.reddetme_kriterleri,
            "terfi_kriterleri": self.terfi_kriterleri,
            "ek_alanlar": self.ek_alanlar,
        }
        return json.dumps(govde, sort_keys=True, ensure_ascii=False, default=str)

    def parmak_izi(self) -> str:
        """Değişmez SHA-256 fingerprint."""
        return hashlib.sha256(self.sabit_metin().encode("utf-8")).hexdigest()

    def sozluk(self) -> dict[str, Any]:
        d = asdict(self)
        d["parmak_izi"] = self.parmak_izi()
        return d
