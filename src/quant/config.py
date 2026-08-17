"""Merkezî yapılandırmayı okur ve yolları çözer.

Tek kural: kodun hiçbir yerinde sabit parametre değeri bulunmaz.
İhtiyaç duyulan her değer config/config.yaml'dan gelir.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# Proje kökü: bu dosya  <kök>/src/quant/config.py  konumunda.
KOK = Path(__file__).resolve().parents[2]

VARSAYILAN_CONFIG = KOK / "config" / "config.yaml"


class Config:
    """config.yaml'ın okunur bir sarmalayıcısı.

    Sözlük gibi gezinilir ama yolları mutlak Path olarak döndürür,
    böylece scriptler nereden çalıştırılırsa çalıştırılsın aynı yere yazar.
    """

    def __init__(self, veri: dict[str, Any], kaynak_dosya: Path):
        self._veri = veri
        self.kaynak_dosya = kaynak_dosya

    # -- erişim ------------------------------------------------------------

    def __getitem__(self, anahtar: str) -> Any:
        return self._veri[anahtar]

    def get(self, anahtar: str, varsayilan: Any = None) -> Any:
        return self._veri.get(anahtar, varsayilan)

    def al(self, yol: str, varsayilan: Any = None) -> Any:
        """Noktalı yol ile değer okur: cfg.al("dayaniklilik.sonda_araligi_saniye")"""
        dugum: Any = self._veri
        for parca in yol.split("."):
            if not isinstance(dugum, dict) or parca not in dugum:
                return varsayilan
            dugum = dugum[parca]
        return dugum

    @property
    def ham(self) -> dict[str, Any]:
        """Yapılandırmanın tamamı — provenance dosyalarına gömmek için."""
        return self._veri

    # -- yollar ------------------------------------------------------------

    def yol(self, ad: str) -> Path:
        """config'deki 'yollar' bölümünden mutlak bir Path döndürür ve klasörü oluşturur."""
        goreceli = self._veri["yollar"][ad]
        p = (KOK / goreceli).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def kok(self) -> Path:
        return KOK


def yukle(dosya: str | Path | None = None) -> Config:
    """Yapılandırmayı yükler.

    Öncelik sırası:
      1. fonksiyona verilen `dosya`
      2. QUANT_CONFIG ortam değişkeni
      3. <kök>/config/config.yaml
    """
    if dosya is None:
        dosya = os.environ.get("QUANT_CONFIG", VARSAYILAN_CONFIG)
    p = Path(dosya).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Yapılandırma dosyası bulunamadı: {p}")
    with p.open("r", encoding="utf-8") as f:
        veri = yaml.safe_load(f)
    if not isinstance(veri, dict):
        raise ValueError(f"Yapılandırma dosyası bir sözlük değil: {p}")
    return Config(veri, p)
