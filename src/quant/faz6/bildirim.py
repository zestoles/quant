"""Faz 6 — Telegram uyarısı.

Anahtarlar ortam değişkenlerinden okunur: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.
Tanımlı değilse `bildir` sessizce no-op olur (uyarı altyapısı opsiyoneldir,
amaç sistemden haber kesilmemesi). Ağ hatası asla yukarı fırlatılmaz:
uyarının başarısızlığı ticaret döngüsünü durdurmaz (kayda geçer).
"""

from __future__ import annotations

import os
from typing import Any

import requests

_ZAMAN_ASIMI = 10


def bildir(mesaj: str) -> dict[str, Any]:
    """Mesajı Telegram'a gönderir; sonucu raporlar (asla hata fırlatmaz)."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        return {"gonderildi": False, "sebep": "ortam değişkenleri tanımsız"}
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": mesaj},
            timeout=_ZAMAN_ASIMI)
        return {"gonderildi": r.ok, "http": r.status_code}
    except Exception as e:
        return {"gonderildi": False, "hata": f"{type(e).__name__}: {e}"[:200]}
