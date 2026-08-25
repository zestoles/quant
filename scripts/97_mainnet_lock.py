"""V2 — CAMPAIGN-PRD §5: MAINNET LOCK HARDENING.

Gerçek para işlemleri için 7 BAĞIMSIZ koşul gerekir; bugün hepsi bloke.
Bu modül 'unlock değeri ÜRETMEZ'; yalnızca koşulları denetler.
Kullanım:
  python 97_mainnet_lock.py             # durum raporu (exit 0 = blocked-safe)
  python 97_mainnet_lock.py --selftest  # negatif durum kanıtları
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

KOK = r"C:\quant"


def kosullar() -> dict:
    """7 bağımsız koşul; her biri şu an False olmalı (mainnet imkânsız)."""
    d = {}

    # 1) config kilidi
    cfg = open(os.path.join(KOK, "config", "config.yaml"),
               encoding="utf-8").read()
    d["config_unlock"] = "testnet: false" in cfg

    # 2) ortam kilidi — değer bilinçli olarak BELİRTİLMEDİ; yalnızca varlık
    #    kontrolü yapılır (boş/eksik => kilitli)
    d["env_unlock"] = bool(os.environ.get("QUANT_V2_MAINNET_UNLOCK"))

    # 3) forward gate PASS (her iki motor)
    try:
        fwd = json.load(open(os.path.join(
            KOK, "measurements", "forward_evidence_status.json"),
            encoding="utf-8"))
        a = str(fwd["ENGINE_A_CARRY"].get("sonuc",
                                          fwd["ENGINE_A_CARRY"].get("statu")))
        b = str(fwd["ENGINE_B_PLAIN_MOMENTUM"].get("statu"))
        d["gates_pass"] = (a == "PASS" and b == "PASS")
    except Exception:
        d["gates_pass"] = False

    # 4) healthcheck PASS
    try:
        import subprocess
        r = subprocess.run([sys.executable,
                            os.path.join(KOK, "scripts",
                                         "92_healthcheck.py")],
                           capture_output=True, text=True, timeout=180)
        d["healthcheck_pass"] = r.stdout.strip().startswith("SYSTEM_OK")
    except Exception:
        d["healthcheck_pass"] = False

    # 5) fingerprint match
    try:
        import hashlib
        eng = json.load(open(os.path.join(KOK, "measurements",
                                          "engine_fingerprints.json"),
                             encoding="utf-8"))
        kaynaklar = {
            "ENGINE_A_CARRY": [r"C:\quant\scripts\60_v2_kampanya2.py",
                               r"C:\quant\config\CARRY_FORWARD_GATE.yaml"],
            "ENGINE_B_PLAIN_MOMENTUM": [
                r"C:\quant\scripts\83_c7_adjudicate.py",
                r"C:\quant\config\C7_CONTRACT_PLAIN.yaml",
                r"C:\quant\config\C7_GATE_PLAIN.yaml"]}
        ok = True
        for ad, ks in kaynaklar.items():
            h = hashlib.sha256()
            for y in ks:
                h.update(open(y, "rb").read())
            ok &= (h.hexdigest() == eng[ad]["sha256_bilesik"])
        d["fingerprint_match"] = ok
    except Exception:
        d["fingerprint_match"] = False

    # 6) RiskCore sağlıklı (acil durum yok)
    d["riskcore_healthy"] = not os.path.exists(os.path.join(
        KOK, "measurements", "riskcore_emergency.flag"))

    # 7) uzlaşma sağlıklı (son denetimde belirsizlik yok)
    try:
        st = json.load(open(os.path.join(KOK, "measurements",
                                         "forward_evidence_status.json"),
                            encoding="utf-8"))
        d["recon_healthy"] = all(
            not str(v.get("durum", "")).startswith("FAIL")
            for v in st.get("zincir_butunlugu", {}).values())
    except Exception:
        d["recon_healthy"] = False
    return d


def armed(k: dict) -> bool:
    return all(k.values())


def main() -> int:
    k = kosullar()
    rapor = {"utc": datetime.now(timezone.utc).isoformat(),
        "kosullar": k, "armed": armed(k),
        "not": ("armed=true olsa bile gerçek emir için ayrıca insan onaylı "
                "runbook adımları gerekir (docs/MAINNET_CANARY_RUNBOOK.md). "
                "Env değeri bu projede ÜRETİLMEDİ.")}
    json.dump(rapor, open(os.path.join(KOK, "measurements",
                                       "mainnet_lock_state.json"), "w",
                          encoding="utf-8"), indent=1, ensure_ascii=False)

    if "--selftest" in sys.argv:
        # Negatif kanıtlar:
        #  (a) bugün armed OLAMAZ
        #  (b) herhangi TEK koşulu simülasyonla TRUE çekmek armed yapmaz
        #      (kalan koşullar False kaldığı sürece)
        hatalar = []
        if armed(k):
            hatalar.append("bugün armed olmamalıydı")
        for ad in k:
            sim = dict(k)
            sim[ad] = True
            if armed(sim):
                hatalar.append(f"tek-başına '{ad}' armed üretti")
        if hatalar:
            print("LOCK SELFTEST FAIL:", "; ".join(hatalar))
            return 1
        print("LOCK SELFTEST PASS: armed=False; 7 tekil override denemesinin "
              "hiçbiri mainnet'i açmadı (çoklu-koşul kilidi sağlam).")
        return 0

    print(json.dumps(rapor, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
