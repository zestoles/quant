"""V2 — Veri tazeleme + WATCHDOG (Campaign-4 Part G).

Ox Alpha olmadan da çalışacak günlük rutin:
  1. Funding arşivlerini güncelle (data.binance.vision aylık zip'ler).
  2. Carry forward-gate durumunu yeniden değerlendir.
  3. Carry SHADOW heartbeat'ini denetle; >26 saat sessizse görevi tetikle.
  4. Panel/dashboard için küçük bir durum anlık görüntüsü yaz.

Kural: bu betik YENİ hipotez araştırması BAŞLATMAZ; yalnızca donmuş,
preregistered soy hatların veri/durum bakımını yapar.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

PY = sys.executable
KOK = r"C:\quant"
HEARTBEAT = os.path.join(KOK, "measurements", "shadow", "heartbeat.json")
PANEL = os.path.join(KOK, "measurements", "shadow", "panel_snapshot.json")


def calistir(args):
    r = subprocess.run([PY] + args, capture_output=True, text=True,
                       cwd=KOK)
    return r.returncode, (r.stdout or "").strip().splitlines()[-1:] 


def main() -> int:
    rapor = {"utc": datetime.now(timezone.utc).isoformat()}
    kod, cikti = calistir([r"C:\quant\scripts\68_funding_backfill.py"])
    rapor["backfill"] = {"kod": kod, "son": cikti}

    kod, cikti = calistir([r"C:\quant\scripts\70_carry_gate_eval.py"])
    rapor["gate"] = {"kod": kod, "son": cikti}
    gate_durumu = {}
    try:
        gate_durumu = json.load(open(os.path.join(
            KOK, "measurements", "carry_gate_status.json"), encoding="utf-8"))
        rapor["gate"]["sonuc"] = gate_durumu.get("sonuc")
    except Exception:
        pass

    # SHADOW watchdog
    gecikme_saat = None
    try:
        hb = json.load(open(HEARTBEAT, encoding="utf-8"))
        son = datetime.fromisoformat(hb["son_kosultma_utc"])
        gecikme_saat = (datetime.now(timezone.utc) - son).total_seconds() / 3600.0
        if gecikme_saat > 26.0:
            subprocess.run(["schtasks", "/Run", "/TN", "QuantV2-CarryShadow"],
                           capture_output=True, text=True)
            rapor["watchdog"] = f"gorev tetiklendi ({gecikme_saat:.1f}h sessizlik)"
        else:
            rapor["watchdog"] = f"saglikli ({gecikme_saat:.1f}h)"
    except Exception as e:
        rapor["watchdog"] = f"heartbeat okunamadi: {e}"

    satir = 0
    try:
        with open(os.path.join(KOK, "measurements", "shadow",
                               "carry_shadow.jsonl"), encoding="utf-8") as f:
            for _ in f:
                satir += 1
    except Exception:
        pass
    rapor["shadow_kayit"] = satir
    json.dump(rapor, open(PANEL, "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)
    print(json.dumps(rapor, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
