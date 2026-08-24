"""V2-J bilinen-cevap testleri — güvenlik denetimi. Çıkış: 0=hepsi geçti."""

from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quant.v2 import guvenlik as gv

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
    s.ok("J1 testnet kilitli", gv.testnet_kilitli_mi({"testnet": True}) is True)
    s.ok("J2 mainnet AÇIK (kilit değil)", gv.testnet_kilitli_mi({"testnet": False}) is False)
    s.ok("J3 gizli yok (normal log)", gv.gizli_sizintisi_var_mi("tur sonu: bar=0 poz=1") is False)
    s.ok("J4 gizli VAR (apiKey)", gv.gizli_sizintisi_var_mi("apiKey=ABC123456789xyz") is True)
    s.ok("J5 gizli VAR (secret)", gv.gizli_sizintisi_var_mi("secret=supersecretvalue123") is True)
    rap = gv.guvenlik_raporu(faz6_config={"testnet": True}, log_metni="temiz log")
    s.ok("J6 rapor güvenli", rap["guvenli"] is True and rap["testnet_kilitli"] is True)
    rap2 = gv.guvenlik_raporu(faz6_config={"testnet": False}, log_metni="apiKey=leak1234567890")
    s.ok("J7 rapor GÜVENSİZ", rap2["guvenli"] is False and rap2["gizli_sizintisi"] is True)
    print(f"\nTOPLAM {s.t} · GEÇEN {s.g} · HATA {len(s.h)}")
    return 1 if s.h else 0

if __name__=="__main__":
    raise SystemExit(main())
