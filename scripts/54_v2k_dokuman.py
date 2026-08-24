"""V2-K bilinen-cevap testleri — dokümantasyon özet/rapor. Çıkış: 0=hepsi geçti."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant.v2 import dokuman as dk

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
    s.ok("K1 modül listesi dolu", len(dk.modul_listesi()) >= 14)
    s.ok("K1 hepsi benzersiz", len(set(dk.modul_listesi()))==len(dk.modul_listesi()))
    ozet = dk.sistem_ozeti({"44":20,"48":16,"54":5})
    s.ok("K2 toplam test", ozet["toplam_test"]==41)
    s.ok("K2 modül sayısı", ozet["modul_sayisi"]==len(dk.MODULLER))
    s.ok("K2 fazlar V2-A..V2-K", "V2-A" in ozet["fazlar"] and "V2-K" in ozet["fazlar"])
    rap = dk.rapor_taslak(ozet)
    s.ok("K3 rapor başlık", rap.startswith("# QUANT V2"))
    s.ok("K3 rapor modül içerir", "emir_gunlugu" in rap)
    s.ok("K3 rapor mainnet notu", "MAINNET" in rap)
    print(f"\nTOPLAM {s.t} · GEÇEN {s.g} · HATA {len(s.h)}")
    return 1 if s.h else 0

if __name__=="__main__":
    raise SystemExit(main())
