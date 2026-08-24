"""V2 Panel bilinen-cevap + entegrasyon testi. Çıkış: 0=hepsi geçti.

- snapshot() yapısal doğrulaması (sahte dosyalarla).
- 55_v2_panel_sunucu.py canlı smoke testi (urllib ile /api/v2).
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import panel_verisi as pv
from quant.v2 import guvenlik as gv


class _S:
    def __init__(self):
        self.g = 0; self.h = []
    def ok(self, a, k, d=""):
        if k:
            self.g += 1; print(f"  ✓ {a}")
        else:
            self.h.append(f"{a}::{d}"); print(f"  ✗ {a}::{d}")
    @property
    def t(self):
        return self.g + len(self.h)


def _yaz(d, icerik):
    d.write_text(json.dumps(icerik, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    s = _S()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        kalp = td / "kalp.json"
        durum = td / "durum.json"
        gunluk = td / "gunluk.jsonl"
        _yaz(kalp, {"process_alive": True, "last_successful_cycle_ms": 123,
                    "uzlasma": {"sinif": "TAMAM", "neden": "ok"},
                    "uretildi_utc": "x"})
        _yaz(durum, {"calisma_deger_usdt": 76.4, "calisma_taban": 0.00096,
                     "pozisyon": 1, "islem_sayisi": 1, "durdu": False})
        gunluk.write_text(json.dumps({"musteri_emir_id": "a", "yon": "AL"})
                          + "\n" + json.dumps({"musteri_emir_id": "b", "yon": "SAT"}),
                          encoding="utf-8")
        snap = pv.snapshot(kalp_yolu=str(kalp), durum_yolu=str(durum),
                           gunluk_yolu=str(gunluk),
                           faz6_config={"testnet": True})
        s.ok("P1 process_alive", snap["process_alive"] is True)
        s.ok("P1 portfoy deger", abs((snap["portfoy"]["calisma_deger_usdt"] or 0) - 76.4) < 1e-9)
        s.ok("P1 uzlasma TAMAM", snap["uzlasma"]["sinif"] == "TAMAM")
        s.ok("P1 gunluk 2 kayit", len(snap["emir_gunlugu_son"]) == 2)
        s.ok("P1 testnet kilitli", snap["guvenlik"]["testnet_kilitli"] is True)

        # Eksik dosya → çökmez, varsayılan
        snap2 = pv.snapshot(kalp_yolu=str(td / "yok.json"),
                            durum_yolu=str(td / "yok2.json"),
                            gunluk_yolu=str(td / "yok3.jsonl"),
                            faz6_config={"testnet": False})
        s.ok("P2 eksik → process_alive False", snap2["process_alive"] is False)
        s.ok("P2 eksik → mainnet aktif", snap2["guvenlik"]["mainnet_aktif"] is True)

    # --- Sunucu smoke testi ---
    try:
        import urllib.request
        from http.server import HTTPServer
        from quant import config as konfig
        cfg = konfig.yukle()
        f6 = cfg.get("faz6", {})
        kok = Path(cfg.get("measurements_kok", "measurements"))
        kalp = str(kok / "faz6" / "kalp_atisi.json")
        durum = str(kok / "faz6" / "durum.json")
        gunluk = str(kok / "faz6" / "emir_gunlugu.jsonl")
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "v2panel_mod", str(Path(__file__).resolve().parents[1]
                                / "scripts" / "55_v2_panel_sunucu.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        srv = HTTPServer(("127.0.0.1", 8099),
                         mod._handler_factory(kalp, durum, gunluk, f6))
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        with urllib.request.urlopen("http://127.0.0.1:8099/api/v2", timeout=5) as r:
            veri = json.loads(r.read().decode("utf-8"))
        srv.shutdown()
        s.ok("P3 sunucu JSON anahtarları", "portfoy" in veri and "guvenlik" in veri)
        s.ok("P3 sunucu testnet lock", "testnet_kilitli" in veri["guvenlik"])
    except Exception as e:  # pragma: no cover
        s.ok("P3 sunucu smoke", False, str(e))

    print(f"\nTOPLAM {s.t} · GEÇEN {s.g} · HATA {len(s.h)}")
    return 1 if s.h else 0


if __name__ == "__main__":
    raise SystemExit(main())
