"""Teşhis: Faz6 adaptörü hangi adımda takılıyor? (zaman damgalı)"""
import sys, time
sys.stdout.reconfigure(line_buffering=True)
t0 = time.time()
def log(m): print(f"[{time.time()-t0:7.1f}s] {m}", flush=True)

log("ccxt import")
import ccxt
from quant.config import yukle
cfg = yukle()
f6 = cfg["faz6"]
log("adapter kurulumu")
ad = __import__("quant.faz6.emir_adapter", fromlist=["EmirAdapter"]).EmirAdapter(
    f6["sembol"], testnet=bool(f6.get("testnet", True)))
log("kurulum bitti")
k = ad.piyasa_kurallari(); log(f"filtreler: {k}")
b = ad.bakiye(); log(f"bakiye: {b}")
f = ad.son_fiyat(); log(f"son fiyat: {f}")
log("TAMAM")
