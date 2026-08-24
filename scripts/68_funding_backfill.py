"""V2 — Derivatives funding backfill (Campaign-4 Part B).

Kaynak: data.binance.vision (Binance resmî public arşivi) — USDT-M aylık
fundingRate zip'leri. Idempotent: var olan ay atlanır; refresh görevi de bu
dosyayı kullanır. Her dosya için sha256 + URL + UTC provenance yazılır.
Synthetic/imputed veri ÜRETİLMEZ; olmayan ay 'yok' bırakılır.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timezone

import requests

KOK = r"C:\quant\data\raw\binance\funding_arsiv_ext"
BASE = ("https://data.binance.vision/data/futures/um/monthly/"
        "fundingRate/{sym}/{sym}-fundingRate-{ay}.zip")
SEMBOLLER = ["SOLUSDT", "XRPUSDT"]
ILK_YIL_AY = (2020, 1)


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def indir(sym: str) -> dict:
    hedef_klasor = os.path.join(KOK, sym)
    os.makedirs(hedef_klasor, exist_ok=True)
    provenans = os.path.join(hedef_klasor, "_provenance.json")
    prov = {}
    if os.path.exists(provenans):
        prov = json.load(open(provenans, encoding="utf-8"))
    y, a = ILK_YIL_AY
    simdi = datetime.now(timezone.utc).isoformat()
    yeni = 0
    while (y, a) <= datetime.now(timezone.utc).timetuple()[:2] or True:
        if (y, a) > datetime.now(timezone.utc).timetuple()[:2]:
            break
        ad = f"{sym}-fundingRate-{y:04d}-{a:02d}.zip"
        yol = os.path.join(hedef_klasor, ad)
        if not os.path.exists(yol):
            url = BASE.format(sym=sym, ay=f"{y:04d}-{a:02d}")
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and r.content[:2] == b"PK":
                with open(yol, "wb") as f:
                    f.write(r.content)
                prov[ad] = {"url": url, "sha256": _sha256(r.content),
                            "indirme_utc": simdi, "bayt": len(r.content)}
                yeni += 1
        y, a = (y + 1, 1) if a == 12 else (y, a + 1)
    prov["_guncelleme_utc"] = simdi
    prov["_kaynak"] = "data.binance.vision (resmi Binance public arsivi)"
    json.dump(prov, open(provenans, "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)
    return {"yeni_ay": yeni, "toplam_dosya": len(
        [f for f in os.listdir(hedef_klasor) if f.endswith(".zip")])}


def main() -> int:
    ozet = {}
    for s in SEMBOLLER:
        ozet[s] = indir(s)
        print(f"[OK] {s}: {ozet[s]}")
    json.dump({"utc": datetime.now(timezone.utc).isoformat(), "ozet": ozet},
              open(r"C:\quant\measurements\funding_backfill_son.json", "w",
                   encoding="utf-8"), indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
