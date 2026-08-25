"""V2 — CAMPAIGN-8 §14: Yedekleme + geri-yükleme kanıtı.

Kritik durum (config, mühürler, ledger'lar, forward gözlemleri, gate durumu,
shadow state, sermaye sim) tek zipe alınır; sır saklanmaz (taranır). Restore
geçici konuma açılır ve dosya sayısı/boyut karşılaştırmasıyla KANITLANIR.
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone

KOK = r"C:\quant"
HEDEF = os.path.join(KOK, "backups")

KALIP = [
    ("config", "*.yaml"), ("config", "*.json"),
    ("measurements", "research_ledger_*.jsonl"),
    ("measurements", "*fingerprint*.json"),
    ("measurements", "*gate*.json"),
    ("measurements", "forward_evidence_status.json"),
    ("measurements", "engine_fingerprints.json"),
    ("measurements", "ops_health.json"),
    ("measurements", "dr_results.json"),
    ("measurements", "first_campaign.json"),
    ("measurements", "second_campaign.json"),
    ("measurements", "carry_adversarial.json"),
    ("measurements", "campaign4.json"),
    ("measurements", "campaign5.json"),
    ("measurements", "campaign6.json"),
    ("measurements", "campaign7.json"),
    ("measurements/shadow", "*.jsonl"),
    ("measurements/shadow", "*.json"),
    ("measurements/research_shadow", "**/*.jsonl"),
    ("measurements/research_shadow", "**/*.json"),
    ("measurements/capital", "*.json"),
]


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    zip_yol = os.path.join(HEDEF, f"quant_backup_{ts}.zip")
    os.makedirs(HEDEF, exist_ok=True)
    eklenen_dik = {}
    with zipfile.ZipFile(zip_yol, "w", zipfile.ZIP_DEFLATED) as z:
        for alt, kalip in KALIP:
            kok_dir = os.path.join(KOK, alt)
            for yol in glob.glob(os.path.join(kok_dir, kalip),
                                 recursive=True):
                arc = os.path.relpath(yol, KOK)
                if arc in eklenen_dik:
                    continue
                eklenen_dik[arc] = yol
                z.write(yol, arc)
    eklenen = list(eklenen_dik.keys())
    prov_guncelle = eklenen_dik
    sifre_bulgusu = []
    with zipfile.ZipFile(zip_yol) as z:
        for ad in z.namelist():
            try:
                icerik = z.read(ad).decode("utf-8", errors="ignore")
            except Exception:
                continue
            for desen in ("apiKey", "api_key", "secret", "BEGIN RSA",
                          "BEGIN OPENSSH", "password"):
                if desen.lower() in icerik.lower():
                    sifre_bulgusu.append((ad, desen))
    if sifre_bulgusu:
        print("BACKUP DURDURULDU — olası sır:", sifre_bulgusu[:5])
        return 1

    # ---- restore kanıtı ------------------------------------------------------
    hedef = tempfile.mkdtemp(prefix="quant_restore_")
    with zipfile.ZipFile(zip_yol) as z:
        z.extractall(hedef)

    def ozet(kok):
        c, b = 0, 0
        for k, _, ds in os.walk(kok):
            for d_ in ds:
                p = os.path.join(k, d_)
                c += 1
                b += os.path.getsize(p)
        return c, b

    def ozet_zip(yol):
        with zipfile.ZipFile(yol) as z:
            infos = z.infolist()
            return len(infos), sum(i.file_size for i in infos)

    c1, b1 = ozet_zip(zip_yol)
    c2, b2 = ozet(hedef)
    tamam = (c1 == c2 and b1 == b2)
    sha_zip = hashlib.sha256(open(zip_yol, "rb").read()).hexdigest()
    json.dump({
        "utc": datetime.now(timezone.utc).isoformat(),
        "zip": zip_yol, "sha256": sha_zip,
        "dosya_sayisi": c1, "bayt": b1,
        "restore_klasor": hedef, "eslesme": tamam,
        "eklenen_ornek": eklenen[:8],
    }, open(os.path.join(KOK, "measurements", "last_backup.json"), "w",
            encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"BACKUP OK: {os.path.basename(zip_yol)} ({c1} dosya) "
          f"RESTORE {'DOĞRULANDI' if tamam else 'HATALI'} -> {hedef}")
    return 0 if tamam else 1


if __name__ == "__main__":
    raise SystemExit(main())
