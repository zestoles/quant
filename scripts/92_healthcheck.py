"""V2 — CAMPAIGN-8 §13: TEK KOMUTLUK SAĞLIK KONTROLÜ.

Kullanım:
  python 92_healthcheck.py            # hızlı denetim (~sn)
  python 92_healthcheck.py --full-tests   # + tam 23-suite regresyon

Çıktı: SYSTEM_OK veya ACTION_REQUIRED (+gerekçeler). Exit kodu buna göre.
"""

from __future__ import annotations

import json
import hashlib
import os
import subprocess
import sys

from quant.v2 import motor_spec as ms
from datetime import datetime, timezone

KOK = r"C:\quant"
PY = sys.executable
SEBEP: list[str] = []


def kontrol(kosul, ad, hata):
    if not kosul:
        SEBEP.append(f"{ad}: {hata}")
    return bool(kosul)


def main() -> int:
    full = "--full-tests" in sys.argv
    # 1) testler
    if full:
        suite = ["00_temel_dogrula", "08_modul_oz_testleri",
                 "20_strateji_sozlesme_testi", "43_faz6_oz_testleri",
                 "12_capraz_dogrulama", "44_v2a_yurutme_dayanikliligi",
                 "45_v2b_maliyet", "46_v2c_risk", "47_v2d_sinyal",
                 "48_v2e_arkatest", "49_v2f_rejim", "50_v2g_orkestrasyon",
                 "51_v2h_izleme", "52_v2i_uyari", "53_v2j_guvenlik",
                 "54_v2k_dokuman", "56_v2_panel", "57_v2_ledger_baglanti",
                 "62_carry_pnl_audit", "70_carry_gate_eval",
                 "74_pit_universe", "78_c6_freeze", "82_c7_freeze"]
        fail = []
        for s in suite:
            r = subprocess.run([PY, os.path.join(KOK, "scripts", s + ".py")],
                               capture_output=True)
            if r.returncode != 0:
                fail.append(s)
        kontrol(not fail, "regresyon", f"fail={fail}")
    else:
        kontrol(True, "regresyon", "hızlı mod (--full-tests ile koşulur)")

    # 2) config / mühürler
    for yol in (r"C:\quant\config\CARRY_FORWARD_GATE.yaml",
                r"C:\quant\config\C7_GATE_PLAIN.yaml",
                r"C:\quant\config\CAPITAL_POLICY.json"):
        kontrol(os.path.exists(yol), "config", yol)
    eng = json.load(open(os.path.join(KOK, "measurements"
                         "\\engine_fingerprints.json"), encoding="utf-8"))
    # Kaynak listesi TEK YERDE: src/quant/v2/motor_spec.py
    # (bu DÖRDÜNCÜ kopyaydı; 86/87/106 ile bağımsız sürükleniyordu ve
    #  forward kolektörü kapsamıyordu)
    for ad in ms.MOTORLAR:
        kontrol(ms.bilesik_sha(ad) == eng[ad]["sha256_bilesik"],
                "engine-spec", ad)

    # 3) mainnet kilidi
    cfg = open(os.path.join(KOK, "config", "config.yaml"),
               encoding="utf-8").read()
    kontrol("testnet: true" in cfg, "mainnet-lock", "testnet:true bulunamadı")

    # 4) görevler
    import subprocess as sp
    for g in ("QuantV2-CarryShadow", "QuantV2-DataRefresh",
              "QuantV2-ResearchShadow", "QuantV2-C6Shadow",
              "QuantV2-C7Shadow"):
        q = sp.run(["schtasks", "/Query", "/TN", g],
                   capture_output=True, text=True)
        kontrol(q.returncode == 0, "task", g)

    # 5) veri tazeliği (BTC son bar ≤3 gün)
    import pandas as pd
    df = pd.read_parquet(os.path.join(KOK, "data", "processed", "binance",
                                      "spot", "BTCUSDT", "1d.parquet"),
                         columns=["acilis_zamani_ms"])
    son = int(df["acilis_zamani_ms"].max())
    yas_gun = (datetime.now(timezone.utc).timestamp() * 1000 - son) / 86.4e6
    kontrol(yas_gun <= 3, "veri-tazelik", f"BTC son bar {yas_gun:.1f} gün")

    # 6) shadow kalpleri
    ops = json.load(open(os.path.join(KOK, "measurements", "ops_health.json"),
                         encoding="utf-8")) \
        if os.path.exists(os.path.join(KOK, "measurements",
                                       "ops_health.json")) else {}
    hb = ops.get("heartbeat_yas_saat", {})
    # c6a da izlenen bir kolektordur; denetim disinda kalmisti
    for ad in ("carry", "research_shadow", "c7plain", "c6a"):
        v = hb.get(ad)
        kontrol(v is not None and v <= 26, "shadow-heartbeat",
                f"{ad}={v}")

    # 7) forward gates / zincirler
    st = json.load(open(os.path.join(KOK, "measurements",
                                     "forward_evidence_status.json"),
                        encoding="utf-8")) \
        if os.path.exists(os.path.join(KOK, "measurements",
                                         "forward_evidence_status.json")) \
        else {}
    kontrol(bool(st), "forward-gates", "status dosyası yok")
    for ad, z in st.get("zincir_butunlugu", {}).items():
        kontrol(not z["durum"].startswith("FAIL"), "zincir",
                f"{ad}: {z['durum']}")
    kontrol(not st.get("engine_fingerprint_uyumsuz"), "engine-fp",
            str(st.get("engine_fingerprint_uyumsuz")))

    # 8) ledger bütünlüğü
    import glob
    for yol in glob.glob(os.path.join(KOK, "measurements",
                                      "research_ledger_*.jsonl")):
        ids = set()
        for satir in open(yol, encoding="utf-8"):
            try:
                k = json.loads(satir)
                kontrol(k["deney_id"] not in ids, "ledger-duplikasyon",
                        os.path.basename(yol))
                ids.add(k["deney_id"])
            except Exception as e:
                kontrol(False, "ledger-json", f"{yol}: {e}")

    # 9) dashboard
    dash = os.path.join(KOK, "docs", "dashboard.html")
    kontrol(os.path.exists(dash), "dashboard", "docs/dashboard.html yok")

    # 10) Command Center HTTP servisi (8086)
    import urllib.request
    try:
        r = urllib.request.urlopen("http://127.0.0.1:8086/api/health",
                                   timeout=4)
        kontrol(r.status == 200, "cc-server", "health endpoint")
        body = urllib.request.urlopen(
            "http://127.0.0.1:8086/", timeout=4).read().decode("utf-8",
                                                                 "ignore")
        kontrol("QUANT V2" in body, "cc-page", "ana sayfa marker")
        snap = json.loads(urllib.request.urlopen(
            "http://127.0.0.1:8086/api/snapshot.json",
            timeout=4).read().decode("utf-8"))
        kontrol(bool(snap.get("utc")), "cc-snapshot", "snapshot utc")
        kontrol(snap.get("mainnet_locked") is True, "cc-mainnet",
                "snapshot lock")
    except Exception as e:
        kontrol(False, "cc-server",
                f"Command Center HTTP service unavailable ({e})")

    # 11) Forward evidence integrity
    eff = json.load(open(os.path.join(KOK, "measurements",
                                       "evidence_integrity.json"),
                          encoding="utf-8")) \
        if os.path.exists(os.path.join(KOK, "measurements",
                                       "evidence_integrity.json")) \
        else {}
    kontrol(eff.get("pass") is True, "evidence-integrity",
            "forward evidence integrity check")

    # 12) Alerts unresolved file exists
    kontrol(os.path.exists(os.path.join(KOK, "measurements",
                              "alerts", "unresolved.json")),
             "alerts-file", "unresolved alerts file")

    # 13) Mirror ledger exists
    mirror = os.path.exists(os.path.join(KOK, "measurements",
                          "mirror_ledger.jsonl"))
    kontrol(mirror, "mirror-ledger", "mirror ledger present")

    # 14) Backup rotation freshness (<30h)
    bak = json.load(open(os.path.join(KOK, "measurements",
                                       "backup_rotation.json"),
                          encoding="utf-8")) \
        if os.path.exists(os.path.join(KOK, "measurements",
                                         "backup_rotation.json")) else {}
    bak_utc = bak.get("utc")
    if bak_utc:
        from datetime import timedelta
        dt = datetime.fromisoformat(bak_utc)
        fresh = datetime.now(timezone.utc) - dt < timedelta(hours=30)
        kontrol(fresh, "backup-freshness", f"backup utc age={(datetime.now(timezone.utc)-dt).total_seconds()/3600:.1f}h")
    else:
        kontrol(False, "backup-freshness", "no backup rotation record")

    # 15) Mainnet lock quick check (config + env)
    cfg2 = open(os.path.join(KOK, "config", "config.yaml"),
               encoding="utf-8").read()
    kontrol("testnet: true" in cfg2, "mainnet-lock-quick",
            "config testnet enabled")

    # SONUÇ
    if SEBEP:
        print("ACTION_REQUIRED")
        for s in SEBEP:
            print(" -", s)
        return 1
    print("SYSTEM_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())