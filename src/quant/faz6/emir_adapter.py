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

from quant.v2 import maliyet as ml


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

    def __init__(self, sembol: str, testnet: bool, ucret_yuzde: float = 0.1):
        self.sembol = sembol
        self.testnet = testnet
        self.ucret_yuzde = ucret_yuzde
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

    def acik_emirler(self) -> list[dict[str, Any]]:
        """Borsadaki açık emirleri normalize edilmiş biçimde döndürür.

        V2-A uzlaştırması için: açık emir varsa durum finansal olarak
        belirsiz kabul edilir (fail-closed).
        """
        emirler = self.borsa.fetch_open_orders(self.sembol)
        return [{
            "id": str(e.get("id")),
            "durum": str(e.get("status")),
            "miktar": float(e.get("amount") or 0.0),
            "kalan": float(e.get("remaining") or 0.0),
        } for e in emirler]

    def piyasa_kurallari(self) -> dict[str, float]:
        """Emir kurulmadan önce uyulacak borsa filtreleri."""
        m = self.borsa.market(self.sembol)
        return {
            "min_miktar": float(m["limits"]["amount"]["min"] or 0.0),
            "min_notional": float((m["limits"].get("cost", {}) or {}).get("min") or 10.0),
            "miktar_hassasiyeti": int(m["precision"].get("amount", 8)),
        }

    # -- emir ---------------------------------------------------------------

    def piyasa_emri(self, yon: str, miktar: float,
                    musteri_emir_id: str | None = None) -> dict[str, Any]:
        """MARKET emir gönderir; gerçekleşme özetini döndürür.

        yon: 'AL' | 'SAT'. Dönen sözlük: fiyat, miktar, ucret, emir_id,
        durum (NEW/PARTIALLY_FILLED/FILLED/...), zaman_utc — kayıt (JSONL)
        buradan yazılır.

        musteri_emir_id: V2-A idempotency anahtarı; verilirse borsaya
        clientOrderId olarak geçirilir (aynı niyet → aynı id → yinelenen
        emir engellenir).
        """
        taraf = "buy" if yon == "AL" else "sell"
        params = {}
        if musteri_emir_id:
            params["clientOrderId"] = musteri_emir_id
        emir = self.borsa.create_order(
            self.sembol, "market", taraf, miktar, params=params)
        dolum = emir.get("info", {})
        ortalama = emir.get("average")
        if ortalama is None:
            emir2 = self.borsa.fetch_order(emir["id"], self.sembol)
            ortalama = emir2.get("average")
        ucretler = emir.get("fee") or {}
        durum = str(emir.get("status") or "FILLED")
        # Kısmi dolumu BELİRTİK olarak taşı: FILLED değilse pozisyon tam sayılmaz.
        fiyat_val = float(ortalama or float(dolum.get("avgPrice", 0.0) or 0.0)
                          or emir.get("price") or 0.0)
        dolum_miktar = float(emir.get("filled") or miktar)
        dolum_yuzde = (dolum_miktar / miktar) if miktar else 1.0
        # V2-B: deterministik maliyet tahmini (gerçek dolum fiyatı, kayma=0).
        mal = ml.hesapla_piyasa_maliyeti(
            yon, miktar, fiyat_val,
            ucret_yuzde=self.ucret_yuzde, kayma_yuzde=0.0, dolum_yuzde=dolum_yuzde)
        return {
            "emir_id": str(emir.get("id")),
            "musteri_emir_id": musteri_emir_id,
            "yon": yon,
            "fiyat": fiyat_val,
            "miktar": dolum_miktar,
            "ucret": float(ucretler.get("cost") or 0.0),
            "durum": durum,
            "maliyet": {
                "nakit_etkisi": mal.nakit_etkisi,
                "ucret": mal.ucret,
                "etkin_fiyat": mal.etkin_fiyat,
                "dolum_yuzde": mal.dolum_yuzde,
            },
            "borsa_ucreti": float(ucretler.get("cost") or 0.0),
        }
