"""V2 — Dashboard V2 veri katmanı (deterministik snapshot).

Ölçüm dosyalarından (kalp_atisi.json, durum.json, emir_gunlugu.jsonl) ve
config'ten TEK bir JSON snapshot üretir. Tüm okuma SAFE'dir: dosya yoksa
varsayılan değer döner (panel hiçbir zaman patlamaz). Borsaya GİTMEZ.

Bu modül yalnızca veri toplar; HTTP sunumu `55_v2_panel.py`'dir.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from quant.v2 import guvenlik as gv


def _oku_json(yol, varsayilan=None):
    try:
        p = Path(yol)
        if not p.is_file():
            return varsayilan
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return varsayilan


def _oku_jsonl_son(yol, n: int = 5) -> list[dict]:
    try:
        p = Path(yol)
        if not p.is_file():
            return []
        satirlar = p.read_text(encoding="utf-8").splitlines()
        out = []
        for s in satirlar[-n:]:
            s = s.strip()
            if not s:
                continue
            try:
                out.append(json.loads(s))
            except Exception:
                continue
        return out
    except Exception:
        return []


def snapshot(
    *,
    kalp_yolu: str,
    durum_yolu: str,
    gunluk_yolu: str,
    faz6_config: dict,
    log_metni: str = "",
    pipeline_durum: dict | None = None,
) -> dict[str, Any]:
    """Panel için yapısal snapshot döndürür."""
    kalp = _oku_json(kalp_yolu, {}) or {}
    durum = _oku_json(durum_yolu, {}) or {}
    gunluk = _oku_jsonl_son(gunluk_yolu, 5)

    guv = gv.guvenlik_raporu(faz6_config=faz6_config, log_metni=log_metni)

    return {
        "uretildi_utc": kalp.get("uretildi_utc"),
        "process_alive": bool(kalp.get("process_alive", False)),
        "son_dongu_basari_ms": kalp.get("last_successful_cycle_ms"),
        "uzlasma": {
            "sinif": (kalp.get("uzlasma") or {}).get("sinif"),
            "neden": (kalp.get("uzlasma") or {}).get("neden"),
        },
        "portfoy": {
            "calisma_deger_usdt": durum.get("calisma_deger_usdt"),
            "calisma_taban": durum.get("calisma_taban"),
            "pozisyon": durum.get("pozisyon"),
            "islem_sayisi": durum.get("islem_sayisi"),
            "durdu": bool(durum.get("durdu", False)),
        },
        "emir_gunlugu_son": gunluk,
        "guvenlik": {
            "testnet_kilitli": guv["testnet_kilitli"],
            "mainnet_aktif": guv["mainnet_aktif"],
            "gizli_sizintisi": guv["gizli_sizintisi"],
        },
        "pipeline": pipeline_durum or {},
    }
