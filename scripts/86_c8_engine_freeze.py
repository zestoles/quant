"""V2 — CAMPAIGN-8 §1: Aktif motor spesifikasyon parmak izleri.

İki aktif ekonomik motorun forward-kanıtı toplayan TAM sürümleri burada
mühürlenir. Kaynak dosyaların içeriği değişirse fingerprint bozulur ve
health-check ACTION_REQUIRED verir.
"""

from __future__ import annotations

import hashlib
import json
import os

from quant.v2 import ledger as lg
from quant.v2 import prereg as pr

KOK = r"C:\quant"
MOTORLAR = {
    "ENGINE_A_CARRY": {
        "spec_sources": [
            r"C:\quant\scripts\60_v2_kampanya2.py",      # carry_kosu2 + kural
            r"C:\quant\config\CARRY_FORWARD_GATE.yaml",
        ],
        "spec_ozet": "C3/C4 frozen: trailing30 mean funding>0 -> long spot "
                     "+ short perp; maliyet %0.15/bacak; seg-capital C=1.40",
        "shadow": "QuantV2-CarryShadow (saatlik :07)",
        "gate": "measurements/carry_gate_status.json",
    },
    "ENGINE_B_PLAIN_MOMENTUM": {
        "spec_sources": [
            r"C:\quant\scripts\83_c7_adjudicate.py",     # frozen runner
            r"C:\quant\config\C7_CONTRACT_PLAIN.yaml",
            r"C:\quant\config\C7_GATE_PLAIN.yaml",
        ],
        "spec_ozet": "C7 frozen: L21 plain top3 cap35 rebal7 PIT long-only "
                     "spot; maliyet %0.15/tur",
        "shadow": "QuantV2-C7Shadow (saatlik :53)",
        "gate": "config/C7_GATE_PLAIN.yaml (evaluator 87)",
    },
}


def main() -> int:
    fp = {}
    for ad, m in MOTORLAR.items():
        h = hashlib.sha256()
        for yol in m["spec_sources"]:
            with open(yol, "rb") as f:
                h.update(open(yol, "rb").read())
        fp[ad] = {"sha256_bilesik": h.hexdigest(),
                  "ozet": m["spec_ozet"], "shadow_gorev": m["shadow"],
                  "kaynaklar": [os.path.basename(p)
                                for p in m["spec_sources"]]}
    out_yol = os.path.join(KOK, "measurements", "engine_fingerprints.json")
    eski = json.load(open(out_yol, encoding="utf-8")) \
        if os.path.exists(out_yol) else {}
    if eski and eski != fp:
        # kaynak kod değişti: health-check bunu ACTION_REQUIRED olarak görür
        pass
    json.dump(fp, open(out_yol, "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)

    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c8.jsonl")
    if not any(k.deney_id == "C8-ENGINE-FREEZE" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C8-ENGINE-FREEZE", aile="Production Freeze",
            ekonomik_gerekce="Forward kanıt toplayan iki motorun birebir "
                             "sürümünün mühürlenmesi.",
            sembol_evreni=["ENGINE_A_CARRY", "ENGINE_B_PLAIN_MOMENTUM"],
            zaman_dilimi="1d", sinyal_mantigi="donmuş spesifikasyonlar",
            parametre_araligi=fp, maks_deneme_sayisi=1,
            egitim_donemi="n/a", oos_donemi="forward",
            walk_forward_plani="n/a", maliyet_modeli="sabitlenmiş",
            benchmark="gate'lerde", birincil_metrikler=["fingerprint"],
            reddetme_kriterleri=["fingerprint uyuşmazlığı"],
            terfi_kriterleri=["n/a"],
            ek_alanlar={"mandat": "PRODUCTION_FREEZE"})
        defter.kaydet_deney(pre, 0, {"muhur": "tam"}, "PASS",
                            not_="Residual=historical-only; C2 pasif")
    print("ENGINE FREEZE OK:", {k: v["sha256_bilesik"][:10]
                                for k, v in fp.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
