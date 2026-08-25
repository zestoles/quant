"""V2 — CAMPAIGN-6 freeze mührü (contracts + gates)."""

from __future__ import annotations

import hashlib
import json
import os

from quant.v2 import ledger as lg
from quant.v2 import prereg as pr

DOSYALAR = [r"C:\quant\config\C6_" + f for f in
            ("CONTRACT_HA.yaml", "CONTRACT_HB.yaml",
             "GATE_HA.yaml", "GATE_HB.yaml")]
FP = r"C:\quant\measurements\c6_contract_fingerprints.json"


def main() -> int:
    eski = json.load(open(FP, encoding="utf-8")) if os.path.exists(FP) else {}
    yeni = {}
    for yol in DOSYALAR:
        h = hashlib.sha256(open(yol, "rb").read()).hexdigest()
        ad = os.path.basename(yol)
        if ad in eski and eski[ad] != h:
            raise SystemExit(f"MÜHÜR İHLALİ: {ad}")
        yeni[ad] = h
    json.dump(yeni, open(FP, "w", encoding="utf-8"), indent=2)
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c6.jsonl")
    if not any(k.deney_id == "C6-EVIDENCE-FREEZE" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C6-EVIDENCE-FREEZE", aile="Residual Long Alpha",
            ekonomik_gerekce="Hyp-A/B sözleşme ve gate'lerinin kanıttan önce "
                             "dondurulması.",
            sembol_evreni=["PIT-universe"], zaman_dilimi="1d",
            sinyal_mantigi="L=21 donmus rezidüel; capped equal-weight; "
                           "kontrol: plain-momentum",
            parametre_araligi=yeni, maks_deneme_sayisi=1,
            egitim_donemi="PIT tam", oos_donemi="son %40 cold",
            walk_forward_plani="yıl/pencere", maliyet_modeli="%0.15 bacak",
            benchmark="BTC B&H / EW-passive / cash",
            birincil_metrikler=["oos_net_vs_ew"], reddetme_kriterleri=["sözleşme"],
            terfi_kriterleri=["sözleşme"],
            ek_alanlar={"mandat": "CAPITAL_GROWTH", "fingerprints": yeni})
        defter.kaydet_deney(pre, 1, {"muhur": "tam"}, "PASS",
                            not_="4 dosya")
    print("FREEZE OK:", {k: v[:10] for k, v in yeni.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
