"""V2-A/A2 — Dayanıklı emir günlüğü (order journal).

Güvenlik gerekçesi:
  Bir emir borsaya GİTTİ ama yanıt diske yazılmadan süreç öldüyse, yeniden
  başlamada "acaba emir gerçekleşti mi?" sorusu yanıtsız kalır. Bu modül,
  her emir niyetini ve borsa yanıtını SONA-EKLEMELİ, fsync'li bir günlüğe
  yazar; böylece çökmeden sonra günlük REPLAY edilerek gerçek durum
  yeniden inşa edilebilir — ve aynı niyet için ASLA ikinci bir ekonomik
  emir üretilmez.

Müşteri emir kimliği (client-order-id) deterministiktir:
  "V2A-{sembol}-{bar_ms}-{yon}"
Aynı (sembol, bar, yön) için her zaman aynı kimlik üretilir; bu hem
borsanın tekrar emri reddetmesini (idempotency) sağlar hem de çökme
sonrası niyetin zaten gönderilip gönderilmediğini tespit etmemizi kolaylaştırır.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from quant.kayit import JsonlKaydedici


def musteri_emir_id(sembol: str, bar_ms: int, yon: str) -> str:
    """Deterministik müşteri emir kimliği (idempotency anahtarı)."""
    return f"V2A-{sembol}-{int(bar_ms)}-{yon}"


@dataclass
class EmirGunlugu:
    """Sona-eklemeli, dayanıklı emir günlüğü.

    Her olay JSONL satırı olarak yazılır (fsync ile diskte). Süreç ölse
    bile yazılan satırlar kaybolmaz (bkz. quant.kayit).
    """

    yol: Path
    _k: JsonlKaydedici | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.yol = Path(self.yol)
        self.yol.parent.mkdir(parents=True, exist_ok=True)

    # -- yaşam döngüsü ------------------------------------------------------

    def _ac(self) -> JsonlKaydedici:
        if self._k is None:
            self._k = JsonlKaydedici(self.yol)
        return self._k

    def kapat(self) -> None:
        if self._k is not None:
            self._k.kapat()
            self._k = None

    def __enter__(self) -> "EmirGunlugu":
        return self

    def __exit__(self, *_e: object) -> None:
        self.kapat()

    # -- yazma --------------------------------------------------------------

    def niyet_yaz(self, *, sembol: str, bar_ms: int, yon: str,
                  miktar: float, fiyat_ref: float, oturum: str | None = None) -> str:
        """Yeni bir emir NİYETİ kaydeder; deterministik müşteri id döner."""
        mid = musteri_emir_id(sembol, bar_ms, yon)
        self._ac().yaz({
            "tur": "niyet",
            "musteri_emir_id": mid,
            "sembol": sembol,
            "bar_ms": int(bar_ms),
            "yon": yon,
            "miktar": miktar,
            "fiyat_ref": fiyat_ref,
            "zaman_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "oturum_id": oturum or "",
        })
        return mid

    def yanit_yaz(self, *, musteri_emir_id: str, durum: str,
                  borsa_emir_id: str | None = None, dolum_miktar: float = 0.0,
                  ortalama_fiyat: float = 0.0, ucret: float = 0.0,
                  hata: str | None = None) -> None:
        """Borsa yanıtını (veya hatayı) günlüğe işler."""
        self._ac().yaz({
            "tur": "yanit",
            "musteri_emir_id": musteri_emir_id,
            "durum": durum,                 # NEW/PARTIALLY_FILLED/FILLED/...
            "borsa_emir_id": borsa_emir_id,
            "dolum_miktar": dolum_miktar,
            "ortalama_fiyat": ortalama_fiyat,
            "ucret": ucret,
            "hata": hata,
            "zaman_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })

    # -- okuma / replay -----------------------------------------------------

    def olaylari_oku(self) -> Iterator[dict[str, Any]]:
        if not self.yol.is_file():
            return
        with open(self.yol, "r", encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                try:
                    yield json.loads(satir)
                except json.JSONDecodeError:
                    continue

    def son_durum(self, musteri_emir_id: str) -> dict[str, Any] | None:
        """Bir müşteri emir id'si için en son bilinen yanıt durumunu döndürür."""
        son: dict[str, Any] | None = None
        for o in self.olaylari_oku():
            if o.get("tur") == "yanit" and o.get("musteri_emir_id") == musteri_emir_id:
                son = o
        return son

    def gonderildi_mi(self, sembol: str, bar_ms: int, yon: str) -> bool:
        """Bu (sembol, bar, yön) için bir niyet ZATEN günlükte mi?

        Çökme sonrası tekrar çalıştırmada, aynı bar için ikinci bir ekonomik
        emir üretilmesini ENGELLEMEK için kullanılır (A2).
        """
        mid = musteri_emir_id(sembol, bar_ms, yon)
        for o in self.olaylari_oku():
            if o.get("tur") == "niyet" and o.get("musteri_emir_id") == mid:
                return True
        return False

    def toplam_dolum(self, sembol: str) -> float:
        """Günlükten yeniden inşa edilmiş NET dolum miktarı (taban varlık).

        AL pozitif, SAT negatif olarak toplanır. Bu, çökme sonrası yerel
        durum kaybolsa bile borsa gerçeğine yakın bir pozisyon tahmini verir.
        Yalnızca FILLED (ve PARTIALLY_FILLED) durumları sayılır; NEW/CANCELED
        sayılmaz.
        """
        toplam = 0.0
        for o in self.olaylari_oku():
            if o.get("tur") != "yanit":
                continue
            d = str(o.get("durum", ""))
            if d in ("FILLED", "PARTIALLY_FILLED") and o.get("dolum_miktar"):
                yon = self._yon_bul(o["musteri_emir_id"])
                toplam += o["dolum_miktar"] if yon == "AL" else -o["dolum_miktar"]
        return toplam

    @staticmethod
    def _yon_bul(musteri_emir_id: str) -> str:
        # V2A-BTCUSDT-123-AL  -> AL
        return musteri_emir_id.rsplit("-", 1)[-1]
