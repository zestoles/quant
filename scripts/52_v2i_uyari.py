"""V2-I bilinen-cevap testleri — uyarı yöneticisi (soğutma). Çıkış: 0=hepsi geçti."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant.v2 import uyari as uy

class _S:
    def __init__(self):
        self.g=0; self.h=[]
    def ok(self,a,k,d=""):
        if k: self.g+=1; print(f"  ✓ {a}")
        else: self.h.append(f"{a}::{d}"); print(f"  ✗ {a}::{d}")
    @property
    def t(self): return self.g+len(self.h)

def main():
    s=_S()
    y=uy.UyariYonetici(sogutma_sn=300.0)
    s.ok("I1 ilk gönderilir", y.gonder("X","m",simdi_sn=0.0) is True)
    s.ok("I2 hemen tekrar bastırılır", y.gonder("X","m",simdi_sn=10.0) is False)
    s.ok("I3 soğutma sonra geçer", y.gonder("X","m",simdi_sn=400.0) is True)
    s.ok("I4 farklı kod ayrı", y.gonder("Y","m",simdi_sn=10.0) is True)
    # kritik her zaman
    s.ok("I5 kritik her zaman", y.gonder("Z","m",simdi_sn=20.0,oncelik=2) is True)
    s.ok("I6 kritik hemen tekrar da", y.gonder("Z","m",simdi_sn=25.0,oncelik=2) is True)
    s.ok("I7 sayac", y.sayi("X")==2)
    print(f"\nTOPLAM {s.t} · GEÇEN {s.g} · HATA {len(s.h)}")
    return 1 if s.h else 0

if __name__=="__main__":
    raise SystemExit(main())
