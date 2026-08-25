"""V2 — CAMPAIGN-7 freeze mührü (contract + gate + lineage-audit kaydı)."""

from __future__ import annotations

import hashlib
import json
import os

from quant.v2 import ledger as lg
from quant.v2 import prereg as pr

DOSYALAR = [r"C:\quant\config\C7_CONTRACT_PLAIN.yaml",
            r"C:\quant\config\C7_GATE_PLAIN.yaml"]
FP = r"C:\quant\measurements\c7_contract_fingerprints.json"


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

    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c7.jsonl")
    if not any(k.deney_id == "C7-LINEAGE-AUDIT" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C7-LINEAGE-AUDIT", aile="Cross-sectional momentum",
            ekonomik_gerekce="C1-CSM ile C6-plain-kontrol arasındaki aile "
                             "ilişkisinin resmi kaydı ve bütçe devamlılığı.",
            sembol_evreni=["PIT-universe"], zaman_dilimi="1d",
            sinyal_mantigi="aynı aile; implementasyon farklı (pair-rotation "
                           "vs PIT top-3 long-only)",
            parametre_araligi={"aile_trials_birikimli": {"C1": 3, "C4-D1": 3,
                                                         "C6": 3, "C7": 2}},
            maks_deneme_sayisi=11, egitim_donemi="n/a", oos_donemi="n/a",
            walk_forward_plani="n/a", maliyet_modeli="%0.15 bacak",
            benchmark="n/a", birincil_metrikler=["audit"],
            reddetme_kriterleri=["bütçe sıfırlama girişimi"],
            terfi_kriterleri=["birikimli sayaç korunur"],
            ek_alanlar={"mandat": "CAPITAL_GROWTH", "fingerprints": yeni})
        defter.kaydet_deney(pre, 0, {
            "ekonomik_hipotez_ayni_mi": True,
            "signal_ayni_mi": False,
            "long_only_farki": "var (C1 long/short rotasyon)",
            "pit_univers_farki": "var (Vision PIT genişletildi)",
            "cost_model_farki": "yok (benzer)",
            "portfoy_yapisi_farki": "var",
            "karar": "AYNI AİLE — birikimli trials=11 ile devam"},
            "PASS", not_=("trial sayacı sıfırlanmadı; momentum ailesi "
                          "birleşik bütçe: 11"))
    print("FREEZE OK:", {k: v[:10] for k, v in yeni.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
