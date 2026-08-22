"""Faz 6 — borsa emir adaptörü (ccxt / Binance spot).

GÜVENLİK SÖZLEŞMESİ:
  * API anahtarları YALNIZCA ortam değişkenlerinden okunur:
      BINANCE_API_KEY, BINANCE_API_SECRET
    Dosyaya yazılmaz, loglanmaz, döndürülmez. Eksikse `hazir_mi()` False
    döner — kod asla uydurma anahtarla koşmaz.
  * `testnet=True` iken istekler testnet.binance.vision'a gider; gerçek
    paraya dokunulamaz. Canlıya geçiş config'teki bayrakla yapılır ve bu
    bilinçli bir karardır.

Tüm borsa yanıtlarından yalnızca ölçüm için gereken alanlar çıkarılır
(fiyat, miktar, ücret, zaman); ham yanıt saklanmaz.
"""

from __future__ import annotations

import os
from typing import Any

import ccxt


class AnahtarYok(RuntimeError):
    """Ortam değişkenlerinde API anahtarı yok."""


def _anahtarlar() -> tuple[str, str]:
    key = os.environ.get("BINANCE_API_KEY", "").strip()
    secret = os.environ.get("BINANCE_API_SECRET", "").strip()
    if not key or not secret:
        raise AnahtarYok(
            "BINANCE_API_KEY / BINANCE_API_SECRET ortam değişkenleri tanımsız")
    return key, secret


class EmirAdapter:
    """Binance spot emir arayüzü. Kurulumdan sonra tüm metotlar ağa gider."""

    def __init__(self, sembol: str, testnet: bool):
        self.sembol = sembol
        self.testnet = testnet
        key, secret = _anahtarlar()
        self.borsa = ccxt.binance({
            "apiKey": key,
            "secret": secret,
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        })
        if testnet:
            self.borsa.set_sandbox_mode(True)
        self.borsa.load_markets()

    # -- sorgu --------------------------------------------------------------

    def bakiye(self) -> dict[str, float]:
        """Serbest USDT ve taban varlık bakiyesi."""
        b = self.borsa.fetch_balance()
        return {
            "USDT": float(b.get("free", {}).get("USDT", 0.0) or 0.0),
            "TABAN": float(b.get("free", {}).get(self.sembol.split("/")[0], 0.0) or 0.0),
        }

    def son_fiyat(self) -> float:
        return float(self.borsa.fetch_ticker(self.sembol)["last"])

    def piyasa_kurallari(self) -> dict[str, float]:
        """Emir kurulmadan önce uyulacak borsa filtreleri."""
        m = self.borsa.market(self.sembol)
        return {
            "min_miktar": float(m["limits"]["amount"]["min"] or 0.0),
            "min_notional": float((m["limits"].get("cost", {}) or {}).get("min") or 10.0),
            "miktar_hassasiyeti": int(m["precision"].get("amount", 8)),
        }

    # -- emir ---------------------------------------------------------------

    def piyasa_emri(self, yon: str, miktar: float) -> dict[str, Any]:
        """MARKET emir gönderir; gerçekleşme özetini döndürür.

        yon: 'AL' | 'SAT'. Dönen sözlük: fiyat, miktar, ucret, emir_id,
        zaman_utc — kayıt (JSONL) buradan yazılır.
        """
        taraf = "buy" if yon == "AL" else "sell"
        emir = self.borsa.create_order(
            self.sembol, "market", taraf, miktar)
        dolum = emir.get("info", {})
        ortalama = emir.get("average")
        if ortalama is None:
            ortalama = self.borsa.fetch_order(emir["id"], self.sembol).get("average")
        ucretler = emir.get("fee") or {}
        return {
            "emir_id": str(emir.get("id")),
            "yon": yon,
            "fiyat": float(ortalama or emir.get("price") or 0.0),
            "miktar": float(emir.get("filled") or miktar),
            "ucret": float(ucretler.get("cost") or 0.0),
            "durum": str(emir.get("status")),
        }
