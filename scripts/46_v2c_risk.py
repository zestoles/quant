"""V2-C bilinen-cevap testleri — tek deterministik RiskCore (sermaye & portföy).

Ağ GEREKTİRMEZ. Tüm doğrulamalar sabit girdi/sabit çıktı (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/46_v2c_risk.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import risk as rk


class _Sonuc:
    def __init__(self) -> None:
        self.gecen = 0
        self.hatalar: list[str] = []

    def ok(self, ad: str, kosul: bool, detay: str = "") -> None:
        if kosul:
            self.gecen += 1
            print(f"  ✓ {ad}")
        else:
            self.hatalar.append(f"{ad} :: {detay}")
            print(f"  ✗ {ad} :: {detay}")

    @property
    def toplam(self) -> int:
        return self.gecen + len(self.hatalar)


def _yak(x, y, tol=1e-9) -> bool:
    return abs(x - y) <= tol


def main() -> int:
    s = _Sonuc()

    # C1 — kill-switch (sınır DAHİL)
    s.ok("C1 tam -%40 tetikler", rk.kill_switch_gerekli(100.0, 60.0, 40.0) is True)
    s.ok("C1 -%39 tetiklemez", rk.kill_switch_gerekli(100.0, 61.0, 40.0) is False)
    s.ok("C1 -%50 tetikler", rk.kill_switch_gerekli(100.0, 50.0, 40.0) is True)
    try:
        rk.kill_switch_gerekli(-1.0, 50.0, 40.0)
        s.ok("C1 negatif giriş hata", False, "ValueError yok")
    except ValueError:
        s.ok("C1 negatif giriş hata", True)

    # C2 — aylık işlem hakkı (§6.2 S4)
    s.ok("C2 limit dolu", rk.aylik_islem_hakki(4, 4).izin is False)
    s.ok("C2 3/4 açık", rk.aylik_islem_hakki(3, 4).izin is True)

    # C3 — emir izni (minimum notional / miktar)
    s.ok("C3 notional altı", rk.emir_izni(emir_usdt=4.0, min_emir_usdt=5.0).izin is False)
    s.ok("C3 notional tam sınır", rk.emir_izni(emir_usdt=5.0, min_emir_usdt=5.0).izin is True)
    s.ok("C3 miktar altı", rk.emir_izni(
        emir_usdt=100.0, min_emir_usdt=5.0,
        emir_miktar=1e-6, min_miktar_borsa=1e-5).izin is False)
    s.ok("C3 ikisi de tamam", rk.emir_izni(
        emir_usdt=100.0, min_emir_usdt=5.0,
        emir_miktar=1e-4, min_miktar_borsa=1e-5).izin is True)

    # C4 — pozisyon boyutu (spot, kaldıraçsız, AŞAĞI yuvarlama)
    b = rk.pozisyon_boyutu(calisma_usdt=75.0, risk_yuzde=100.0, fiyat=75_000.0,
                           min_notional=5.0, hassasiyet=8, min_miktar=1e-5)
    s.ok("C4 tam bütçe boyut", _yak(b, 0.001), str(b))
    # maliyet kontrolü: miktar*fiyat <= butce
    s.ok("C4 bütçe aşımı yok", b * 75_000.0 <= 75.0 + 1e-9, str(b * 75_000.0))
    b2 = rk.pozisyon_boyutu(75.0, 50.0, 75_000.0, 5.0, 8, 1e-5)
    s.ok("C4 %50 risk boyut", _yak(b2, 0.0005), str(b2))
    # yetersiz bütçe → sıfır (fail-safe)
    s.ok("C4 yetersiz bütçe → 0", _yak(
        rk.pozisyon_boyutu(75.0, 100.0, 75.0, 100.0, 8, 1e-5), 0.0))
    try:
        rk.pozisyon_boyutu(75.0, 100.0, 0.0, 5.0, 8, 1e-5)
        s.ok("C4 sıfır fiyat hata", False, "ValueError yok")
    except ValueError:
        s.ok("C4 sıfır fiyat hata", True)

    # C5 — RiskCore tek kapı (entegrasyon sözleşmesi)
    core = rk.RiskCore(maks_islem_per_ay=4, kill_switch_dusus_yuzde=40.0,
                       min_emir_usdt=5.0, islem_ucreti_yuzde=0.1)
    s.ok("C5 kill tetikler", core.kill_switch(100.0, 60.0) is True)
    s.ok("C5 kap dolu", core.aylik_kap(4).izin is False)
    s.ok("C5 izin MIN", core.izin(emir_usdt=4.0).izin is False)
    s.ok("C5 boyut", _yak(core.boyut(75.0, 75_000.0, 5.0, 8, 1e-5), 0.001))

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
