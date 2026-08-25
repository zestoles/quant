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

    # ---- Campaign-8: birleşik gate değerlendirici + görev denetimi ----------
    kod_g, cikti_g = calistir([r"C:\quant\scripts\87_gate_controller.py"])
    rapor["gate_controller"] = {"kod": kod_g, "son": cikti_g}

    gorevler = ["QuantV2-CarryShadow", "QuantV2-DataRefresh",
                "QuantV2-ResearchShadow", "QuantV2-C6Shadow",
                "QuantV2-C7Shadow", "QuantV2-CCServer"]
    # CCServer canlı mı? değilse görevi tetikle (tek-örnek, port kilidi var)
    import urllib.request as _ur
    try:
        _ur.urlopen("http://127.0.0.1:8086/api/health", timeout=3)
        cc_alive = True
    except Exception:
        cc_alive = False
        subprocess.run(["schtasks", "/Run", "/TN", "QuantV2-CCServer"],
                       capture_output=True)
    rapor["cc_server_alive"] = cc_alive
    gorev_durum = {}
    for g in gorevler:
        q = subprocess.run(["schtasks", "/Query", "/TN", g],
                           capture_output=True, text=True)
        gorev_durum[g] = {"var": q.returncode == 0}
    rapor["gorevler"] = gorev_durum

    # heartbeat yaşları
    def yas(yol):
        try:
            hb = json.load(open(yol, encoding="utf-8"))
            ts = (hb.get("son_kosultma_utc") or hb.get("guncelleme_utc")
                  or hb.get("son_utc"))
            return round((datetime.now(timezone.utc) -
                          datetime.fromisoformat(ts)).total_seconds() / 3600, 1)
        except Exception:
            return None
    rapor["heartbeat_yas_saat"] = {
        "carry": yas(os.path.join(KOK, "measurements", "shadow",
                                  "heartbeat.json")),
        "research_shadow": yas(os.path.join(KOK, "measurements",
                                            "research_shadow", "state.json")),
        "c6a": yas(os.path.join(KOK, "measurements", "research_shadow",
                                "c6a", "state.json")),
        "c7plain": yas(os.path.join(KOK, "measurements", "research_shadow",
                                    "c7plain", "state.json")),
    }
    # dashboard yenile (V2 statik + V3 command center)
    kod_d, cikti_d = calistir([r"C:\quant\scripts\91_dashboard.py"])
    rapor["dashboard"] = {"kod": kod_d, "son": cikti_d}
    kod_v3, cikti_v3 = calistir([r"C:\quant\scripts\95_command_center.py"])
    rapor["command_center"] = {"kod": kod_v3, "son": cikti_v3}
    json.dump(rapor, open(os.path.join(KOK, "measurements", "ops_health.json"),
                          "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    json.dump(rapor, open(PANEL, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)

    print(json.dumps(rapor, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
