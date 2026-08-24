"""V2-H bilinen-cevap testleri — izleme koruyucuları. Çıkış: 0=hepsi geçti."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant.v2 import izleme as iz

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
    s.ok("H1 çekme_dususu %10", abs(iz.cekme_dususu(90,100)-10.0)<1e-9)
    s.ok("H1 çekme_dususu 0", abs(iz.cekme_dususu(100,100)-0.0)<1e-9)
    s.ok("H1 nabiz_gap", abs(iz.nabiz_gap_ms(1000,1500)-500.0)<1e-9)
    # sağlıklı: hiçbir koruyucu tetiklenmez
    n=iz.izleme_koruyucular(son_basarili_ms=1000, simdi_ms=1200, nabiz_esik_ms=60000,
        equity=100.0, tepe_equity=100.0, dusuk_esik_yuzde=40.0)
    s.ok("H2 sağlıklı (boş)", len(n)==0 and iz.saglikli_mi(n))
    # nabız kopuk
    n=iz.izleme_koruyucular(son_basarili_ms=0, simdi_ms=120000, nabiz_esik_ms=60000,
        equity=100.0, tepe_equity=100.0, dusuk_esik_yuzde=40.0)
    s.ok("H3 nabiz kopuk", any("NABIZ_KOPUK" in x for x in n))
    # portföy düşüşü
    n=iz.izleme_koruyucular(son_basarili_ms=1000, simdi_ms=1200, nabiz_esik_ms=60000,
        equity=50.0, tepe_equity=100.0, dusuk_esik_yuzde=40.0)
    s.ok("H4 portföy düşüşü", any("PORTFOY_DUSUSU" in x for x in n))
    # uzlaşma belirsiz
    n=iz.izleme_koruyucular(son_basarili_ms=1000, simdi_ms=1200, nabiz_esik_ms=60000,
        equity=100.0, tepe_equity=100.0, dusuk_esik_yuzde=40.0, uzlasma_belirsiz=True)
    s.ok("H5 uzlaşma belirsiz", any("UZLASMA_BELIRSIZ" in x for x in n))
    # açık emir
    n=iz.izleme_koruyucular(son_basarili_ms=1000, simdi_ms=1200, nabiz_esik_ms=60000,
        equity=100.0, tepe_equity=100.0, dusuk_esik_yuzde=40.0, acik_emir_varsa_belirsiz=True)
    s.ok("H6 açık emir", any("ACIK_EMIR" in x for x in n))
    print(f"\nTOPLAM {s.t} · GEÇEN {s.g} · HATA {len(s.h)}")
    return 1 if s.h else 0

if __name__=="__main__":
    raise SystemExit(main())
