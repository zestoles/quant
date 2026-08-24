"""V2-G bilinen-cevap testleri — araştırma→doğrulama→canlı orkestrasyon.

Ağ GEREKTİRMEZ. Tüm doğrulamalar sabit girdi/sabit çıktı (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/50_v2g_orkestrasyon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import orkestrasyon as ok
from quant.v2 import rejim as rj
from quant.v2 import sinyal as sy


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


def main() -> int:
    s = _Sonuc()

    # Aday: idx1→AL, idx3→SAT (walk-forward pencere içi kârlı dizilişde)
    def takvim(pk, pz):
        idx = len(pk) - 1
        if idx == 1:
            return sy.AL
        if idx == 3:
            return sy.SAT
        return None

    # --- G1: NO ROBUST EDGE (düz seri) → YOK ---
    duz = [100.0] * 12
    z = list(range(12))
    og1 = rj.CevrimiciAgirlik(adaylar=["T"], alfa=0.1, min_w=0.05)
    k1 = ok.pipeline_degerlendir(
        kapanislar=duz, zamanlar_ms=z, aday_fns={"T": takvim}, og=og1,
        egitim_boyu=2, test_boyu=4)
    s.ok("G1 robust_kenar=False", k1.robust_kenar is False)
    s.ok("G1 sinyal=YOK", k1.sinyal == sy.YOK)
    s.ok("G1 neden NO ROBUST EDGE", "NO ROBUST EDGE" in k1.nedeni)

    # --- G2: ROBUST EDGE var → karar üretilir ---
    # İki kârlı pencere: her 4-bar pencerede idx1<idx3.
    k2seri = [0.0, 0.0, 100.0, 100.0, 150.0, 200.0,
              100.0, 100.0, 150.0, 200.0]
    z2 = list(range(len(k2seri)))
    og2 = rj.CevrimiciAgirlik(adaylar=["T"], alfa=0.1, min_w=0.05)
    k2 = ok.pipeline_degerlendir(
        kapanislar=k2seri, zamanlar_ms=z2, aday_fns={"T": takvim}, og=og2,
        egitim_boyu=2, test_boyu=4)
    s.ok("G2 robust_kenar=True", k2.robust_kenar is True)
    s.ok("G2 neden edge doğrulandı", "edge doğrulandı" in k2.nedeni)
    s.ok("G2 rejim hesaplandı", k2.rejim in (rj.TREND, rj.VOLATIL, rj.DURAKSAMA, rj.YETERSIZ))

    # --- G3: canli_karar kapısı (edge yok → YOK, var → oy) ---
    og3 = rj.CevrimiciAgirlik(adaylar=["A", "B"], alfa=0.1, min_w=0.05)
    k3yok = ok.canli_karar(aday_sinyalleri={"A": 1, "B": 1}, og=og3,
                           robust_kenar=False, rejim=rj.DURAKSAMA)
    s.ok("G3 edge yok → YOK", k3yok.sinyal == sy.YOK and k3yok.robust_kenar is False)
    k3var = ok.canli_karar(aday_sinyalleri={"A": 1, "B": 1}, og=og3,
                           robust_kenar=True, rejim=rj.DURAKSAMA)
    s.ok("G3 edge var → AL", k3var.sinyal == sy.AL and k3var.robust_kenar is True)
    k3var2 = ok.canli_karar(aday_sinyalleri={"A": -1, "B": -1}, og=og3,
                            robust_kenar=True, rejim=rj.DURAKSAMA)
    s.ok("G3 edge var → SAT", k3var2.sinyal == sy.SAT)

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
