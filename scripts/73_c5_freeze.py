"""V2 — CAMPAIGN-5 PART A+H: Evidence Freeze mühürü.

Dört sözleşme/gate YAML'ını sha256 ile parmak izler ve araştırma defterine
'freeze' kaydı düşer. Sonraki koşularda dosya değişmişse ÇALIŞMA REDDEDİLİR.
"""

from __future__ import annotations

import hashlib
import json
import os

from quant.v2 import ledger as lg
from quant.v2 import prereg as pr

DOSYALAR = [
    r"C:\quant\config\C5_CONTRACT_C2.yaml",
    r"C:\quant\config\C5_CONTRACT_RM.yaml",
    r"C:\quant\config\C5_GATE_C2.yaml",
    r"C:\quant\config\C5_GATE_RM.yaml",
]
FP = r"C:\quant\measurements\c5_contract_fingerprints.json"


def main() -> int:
    mevcut = {}
    if os.path.exists(FP):
        mevcut = json.load(open(FP, encoding="utf-8"))
    yeni = {}
    for yol in DOSYALAR:
        metin = open(yol, encoding="utf-8").read()
        h = hashlib.sha256(metin.encode("utf-8")).hexdigest()
        yeni[os.path.basename(yol)] = h
        eski = mevcut.get(os.path.basename(yol))
        if eski and eski != h:
            raise SystemExit(f"MÜHÜR İHLALİ: {yol} donduktan sonra değişti!")
    json.dump(yeni, open(FP, "w", encoding="utf-8"), indent=2)

    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c5.jsonl")
    if not any(k.deney_id == "C5-EVIDENCE-FREEZE" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C5-EVIDENCE-FREEZE", aile="Adjudication",
            ekonomik_gerekce="Değerlendirme sözleşmeleri ve forward gate'lerin "
                             "yeni kanıt görülmeden dondurulması.",
            sembol_evreni=["C2-DISPERSION", "RESIDUAL-MOMENTUM"],
            zaman_dilimi="1d", sinyal_mantigi="sözleşme dosyaları",
            parametre_araligi=yeni, maks_deneme_sayisi=1,
            egitim_donemi="Campaign-1..4 tarihsel", oos_donemi="forward",
            walk_forward_plani="n/a", maliyet_modeli="sözleşmede",
            benchmark="sözleşmede", birincil_metrikler=["muhur"],
            reddetme_kriterleri=["mühür ihlali"],
            terfi_kriterleri=["sözleşmeye tam uyum"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN", "fingerprints": yeni,
                        "not": "RM birincil L=21 (apriori); C4-L42 mahalle"})
        defter.kaydet_deney(pre, 1, {"muhur": "tamam"}, "PASS",
                            not_="4 dosya mühürlendi")
    print("FREEZE OK:", json.dumps({k: v[:12] for k, v in yeni.items()},
                                   indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
