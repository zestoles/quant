"""V2-F bilinen-cevap testleri — rejim tespiti + çevrimiçi ağırlık.

Ağ GEREKTİRMEZ. Tüm doğrulamalar sabit girdi/sabit çıktı (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/49_v2f_rejim.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import rejim as rj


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

    # F1 — rejim: yetersiz veri
    s.ok("F1 yetersiz", rj.rejim_tespit([100.0, 101.0], pencere=3) == rj.YETERSIZ)

    # F2 — rejim: düz (DURAKSAMA)
    s.ok("F2 düz → DURAKSAMA",
         rj.rejim_tespit([100.0, 100.0, 100.0, 100.0], pencere=3) == rj.DURAKSAMA)

    # F3 — rejim: yükselen trend (TREND)
    s.ok("F3 trend → TREND",
         rj.rejim_tespit([100.0, 105.0, 110.0, 115.0], pencere=3) == rj.TREND)

    # F4 — rejim: sert salınım (VOLATIL)
    s.ok("F4 salınım → VOLATIL",
         rj.rejim_tespit([100.0, 120.0, 90.0, 115.0], pencere=3) == rj.VOLATIL)

    # F5 — çevrimiçi ağırlık: deterministik güncelleme
    og = rj.CevrimiciAgirlik(adaylar=["A", "B"], alfa=0.1, min_w=0.05)
    s.ok("F5 başlangıç 1.0/1.0", _yak(og.w["A"], 1.0) and _yak(og.w["B"], 1.0))
    # Adım1: A=+1 (doğru, gerçek +1), B=-1 (yanlış)
    og.guncelle({"A": 1, "B": -1}, 1)
    s.ok("F5 adım1 A=1.1", _yak(og.w["A"], 1.1), str(og.w["A"]))
    s.ok("F5 adım1 B=0.9", _yak(og.w["B"], 0.9), str(og.w["B"]))
    # Adım2: tekrar aynı
    og.guncelle({"A": 1, "B": -1}, 1)
    s.ok("F5 adım2 A=1.2", _yak(og.w["A"], 1.2), str(og.w["A"]))
    s.ok("F5 adım2 B=0.8", _yak(og.w["B"], 0.8), str(og.w["B"]))

    # F6 — normalize
    norm = og.normalize_edilmis()
    s.ok("F6 normalize toplam=1", _yak(norm["A"] + norm["B"], 1.0), str(norm))
    s.ok("F6 A=0.6", _yak(norm["A"], 0.6), str(norm["A"]))

    # F7 — ağırlıklı oy (V2-D ile tutarlı)
    s.ok("F7 A baskın → AL", og.sinyal({"A": 1, "B": -1}) == 1)
    # A=-1 (w=0.6), B=+1 (w=0.4) → net = -0.6+0.4 = -0.2 → SAT(-1)
    s.ok("F7 net SAT(-1)", og.sinyal({"A": -1, "B": 1}) == -1)

    # F8 — min_w alt sınırı (ceza clamp)
    og2 = rj.CevrimiciAgirlik(adaylar=["X"], alfa=0.1, min_w=0.05)
    for _ in range(50):
        og2.guncelle({"X": 0}, 1)  # X hep yanlış (0 hiç doğru sayılmaz)
    s.ok("F8 min_w clamp >=0.05", og2.w["X"] >= 0.05 - 1e-12, str(og2.w["X"]))

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
