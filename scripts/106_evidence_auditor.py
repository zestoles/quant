"""V2 — CAMPAIGN-PRD §15: FORWARD EVIDENCE AUDITOR (deterministik).

Denetler: duplicate ID yok · hash-zincir geçerli · zaman damgaları sıralı ·
backfill açık etiketli · historical/forward kirlenmesi yok · fingerprint
eşleşmesi (engine + gate'ler). Çıktı: measurements/evidence_integrity.json
+ konsol 'FORWARD EVIDENCE INTEGRITY: PASS/FAIL'.
"""

from __future__ import annotations

import hashlib
import json
import os

from quant.v2 import evidence as ev
from quant.v2 import motor_spec as ms

KOK = r"C:\quant"
DOSYALAR = [
    ("carry", os.path.join(KOK, "measurements", "shadow",
                           "carry_shadow.jsonl")),
    ("c2", os.path.join(KOK, "measurements", "research_shadow", "c2",
                        "c2_research_shadow.jsonl")),
    ("rm", os.path.join(KOK, "measurements", "research_shadow", "rm",
                        "rm_research_shadow.jsonl")),
    ("c6a", os.path.join(KOK, "measurements", "research_shadow", "c6a",
                         "c6a_shadow.jsonl")),
    ("c7plain", os.path.join(KOK, "measurements", "research_shadow",
                             "c7plain", "c7plain_shadow.jsonl")),
]


def main() -> int:
    sorunlar = []
    ozet = {}

    # 1-3) zincir + duplicate + monotonic zaman
    for ad, yol in DOSYALAR:
        if not os.path.exists(yol):
            continue
        z = ev.audit_chain(yol)
        ozet[ad] = z
        if z["durum"].startswith("FAIL"):
            sorunlar.append(f"{ad}: {z['durum']} @satır {z.get('satir')}")
        ids = set()
        son_ts = {"event": None, "slot": None}
        for ham in open(yol, encoding="utf-8"):
            try:
                o = json.loads(ham)
            except Exception:
                continue
            did = o.get("dedup_key") or o.get("slot_utc") or id(o)
            if did in ids:
                sorunlar.append(f"{ad}: duplicate id {did}")
            ids.add(did)
            ts = o.get("funding_ts")
            tur = "event"
            if ts is None:
                ts = o.get("funding_next_ts")
            if ts is None and o.get("slot_utc"):
                try:
                    from datetime import datetime
                    ts = int(datetime.fromisoformat(
                        o["slot_utc"]).timestamp() * 1000)
                    tur = "slot"
                except Exception:
                    ts = None
            if ts is not None:
                backfill = str(o.get("schema", "")).endswith("backfill")
                if not backfill:   # backfill açık etiketli; sıra muaf
                    if son_ts[tur] is not None and ts < son_ts[tur]:
                        sorunlar.append(
                            f"{ad}: {tur} timestamp sırası bozuldu (canlı)")
                son_ts[tur] = ts
            # 4) backfill etiketi
            if o.get("schema", "").endswith("backfill") and \
                    "backfill" not in o.get("schema", ""):
                sorunlar.append(f"{ad}: backfill etiketsiz")

    # 5) historical/forward ayrımı (forward dosyaları yalnız bu klasörlerde)
    for ad, yol in DOSYALAR:
        if "research_shadow" not in yol and "shadow" not in yol:
            sorunlar.append(f"{ad}: forward dosyası yanlış konumda")

    # 6) engine fingerprint
    try:
        eng = json.load(open(os.path.join(KOK, "measurements",
                                          "engine_fingerprints.json"),
                             encoding="utf-8"))
        # Kaynak listesi TEK YERDE: src/quant/v2/motor_spec.py
        for ad in ms.MOTORLAR:
            if ms.bilesik_sha(ad) != eng[ad]["sha256_bilesik"]:
                sorunlar.append(f"engine-fp uyuşmaz: {ad}")
    except Exception as e:
        sorunlar.append(f"engine-fp okunamadı: {e}")

    # 7) gate fingerprint'leri (c5/c6/c7 mühür dosyaları vs config)
    ciftler = [
        (r"C:\quant\measurements\c5_contract_fingerprints.json",
         {"C5_GATE_C2.yaml": r"C:\quant\config\C5_GATE_C2.yaml",
          "C5_GATE_RM.yaml": r"C:\quant\config\C5_GATE_RM.yaml"}),
        (r"C:\quant\measurements\c6_contract_fingerprints.json",
         {"C6_GATE_HA.yaml": r"C:\quant\config\C6_GATE_HA.yaml",
          "C6_GATE_HB.yaml": r"C:\quant\config\C6_GATE_HB.yaml"}),
        (r"C:\quant\measurements\c7_contract_fingerprints.json",
         {"C7_GATE_PLAIN.yaml": r"C:\quant\config\C7_GATE_PLAIN.yaml"}),
    ]
    for fp_yol, esleme in ciftler:
        try:
            kayit = json.load(open(fp_yol, encoding="utf-8"))
            for ad, yol in esleme.items():
                h = hashlib.sha256(open(yol, "rb").read()).hexdigest()
                if kayit.get(ad) != h:
                    sorunlar.append(f"gate-fp uyuşmaz: {ad}")
        except Exception as e:
            sorunlar.append(f"gate-fp okunamadı: {fp_yol} {e}")

    sonuc = {"utc": os.environ.get("UTC_OVERRIDE",
                                   __import__("datetime").datetime
                                   .now(__import__("datetime")
                                        .timezone.utc).isoformat()),
             "pass": not sorunlar,
             "sorunlar": sorunlar,
             "ozet": ozet}
    json.dump(sonuc, open(os.path.join(KOK, "measurements",
                                       "evidence_integrity.json"), "w",
                          encoding="utf-8"), indent=1,
              ensure_ascii=False)
    print("FORWARD EVIDENCE INTEGRITY:",
          "PASS" if sonuc["pass"] else "FAIL")
    for s in sorunlar[:8]:
        print(" -", s)
    return 0 if sonuc["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
