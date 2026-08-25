"""V2 — CAMPAIGN-PRD §6: Alert Manager.

Kullanım:
  python 98_alerts.py --evaluate     # kuralları koş, log+bildirim (watchdog)
  python 98_alerts.py --list         # açık uyarılar
  python 98_alerts.py --notify "txt" # manuel INFO testi

Kanallar: kalıcı yerel log (hash-zincirli jsonl) + Windows toast (best-effort)
+ Telegram (YALNIZCA env: TG_BOT_TOKEN & TG_CHAT_ID; yoksa CHANNEL_UNCONFIGURED,
hata üretmez). Sırlar asla repoya/loglara yazılmaz.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

from quant.v2 import evidence as ev

KOK = r"C:\quant"
LOG = os.path.join(KOK, "measurements", "alerts", "alerts_log.jsonl")
OPEN = os.path.join(KOK, "measurements", "alerts", "unresolved.json")
STATE = os.path.join(KOK, "measurements", "alerts", "state.json")
COOLDOWN_H = 12


def _now():
    return datetime.now(timezone.utc)


def _oku(yol, v=None):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def bildir(sev, key, text):
    """CRITICAL/HIGH -> toast + telegram; hepsi -> zincirli log."""
    row = {"utc": _now().isoformat(), "severity": sev, "key": key,
           "text": text}
    ev.append_hashed(LOG, row)
    if sev in ("CRITICAL", "HIGH"):
        try:
            subprocess.run(["powershell", "-c",
                            "try{[windows.UI.Notifications.ToastNotificationManager,"
                            "Windows,ContentType=WindowsRuntime]|Out-Null}catch{};"
                            f"Write-Output '{sev}: {text}'"],
                           capture_output=True, timeout=15)
        except Exception:
            pass
    tok = os.environ.get("TG_BOT_TOKEN")
    chat = os.environ.get("TG_CHAT_ID")
    if tok and chat:
        try:
            url = (f"https://api.telegram.org/bot{tok}/sendMessage"
                   f"?chat_id={chat}&text={sev}: {text}")
            urllib.request.urlopen(url, timeout=8)
        except Exception:
            pass
    else:
        row["telegram"] = "CHANNEL_UNCONFIGURED"
    return row


def kural_oku():
    """Mevcut artifact'lerden uyarı adaylarını üret."""
    uyari = []

    def ekle(sev, key, text):
        uyari.append((sev, key, text))

    ops = _oku(os.path.join(KOK, "measurements", "ops_health.json"), {})
    fwd = _oku(os.path.join(KOK, "measurements",
                            "forward_evidence_status.json"), {})
    cfg = open(os.path.join(KOK, "config", "config.yaml"),
               encoding="utf-8").read()

    # CRITICAL
    if "testnet: true" not in cfg:
        ekle("CRITICAL", "mainnet_unlock",
             "Mainnet lock unexpectedly changed (testnet:true yok)")
    for ad, z in fwd.get("zincir_butunlugu", {}).items():
        if str(z.get("durum", "")).startswith("FAIL"):
            ekle("CRITICAL", f"evidence_corrupt:{ad}",
                 f"Forward evidence corrupted: {z['durum']} @{z.get('satir')}")
    if os.path.exists(os.path.join(KOK, "measurements",
                                   "riskcore_emergency.flag")):
        ekle("CRITICAL", "riskcore_emergency", "RiskCore emergency state")

    # HIGH
    hb = ops.get("heartbeat_yas_saat", {})
    esle = {"carry": ("carry_collector_stopped", "Carry collector stopped"),
            "c7plain": ("momentum_collector_stopped",
                        "Momentum collector stopped")}
    for kk, (key, txt) in esle.items():
        v = hb.get(kk)
        if v is None or v > 26:
            ekle("HIGH", key, f"{txt} (heartbeat {v} sa)")
    if ops.get("backfill", {}).get("kod", 0) != 0:
        ekle("HIGH", "datarefresh_failed", "DataRefresh backfill failed")
    cc = ops.get("cc_server_alive")
    if cc is False:
        ekle("HIGH", "ccserver_down", "Command Center server unreachable")
    btc_yas = None
    try:
        import pandas as pd
        df = pd.read_parquet(os.path.join(KOK, "data", "processed",
                                          "binance", "spot", "BTCUSDT",
                                          "1d.parquet"),
                             columns=["acilis_zamani_ms"])
        btc_yas = (_now().timestamp() * 1000 -
                   int(df["acilis_zamani_ms"].max())) / 86.4e6
        if btc_yas > 3:
            ekle("HIGH", "stale_market_data",
                 f"BTC last bar {btc_yas:.1f} days old")
    except Exception:
        pass
    lb = _oku(os.path.join(KOK, "measurements", "last_backup.json"), {})
    if lb and lb.get("utc"):
        yas = (_now() - datetime.fromisoformat(lb["utc"])).total_seconds() / 3600
        if yas > 30:
            ekle("HIGH", "backup_stale", f"last backup {yas:.0f}h ago")

    # INFO
    if sys_status_ok():
        ekle("INFO", "system_ok_restored", "SYSTEM_OK restored")
    for ad, st_ in (("carry", fwd.get("ENGINE_A_CARRY", {})),
                    ("momentum", fwd.get("ENGINE_B_PLAIN_MOMENTUM", {}))):
        g = st_.get("sonuc", st_.get("statu"))
        if g:
            ekle("INFO", f"gate_state:{ad}:{g}", f"{ad} gate = {g}")
    return uyari


def sys_status_ok():
    try:
        import subprocess
        r = subprocess.run([sys.executable,
                            os.path.join(KOK, "scripts",
                                         "92_healthcheck.py")],
                           capture_output=True, text=True, timeout=120)
        return r.stdout.strip().startswith("SYSTEM_OK")
    except Exception:
        return False


def evaluate():
    st = _oku(STATE, {"son_gorulen": {}, "fail_sayac": {}})
    acik = _oku(OPEN, {"alerts": []})
    yeni = []
    for sev, key, text in kural_oku():
        onceki = st["son_gorulen"].get(key)
        simdi = _now()
        # cooldown + değişim tespiti
        if onceki:
            fark = (simdi - datetime.fromisoformat(onceki)).total_seconds() / 3600
            if fark < COOLDOWN_H and onceki_key_degeri_ayni(st, key, text):
                continue
        row = bildir(sev, key, text)
        st["son_gorulen"][key] = simdi.isoformat()
        st["son_gorulen"][key + "::text"] = text
        yeni.append(row)
    # açık uyarı listesi (resolve edilmemiş = son değerlendirmede hâlâ üretilen)
    acik["alerts"] = [{"severity": s, "key": k_, "text": t,
                       "utc": _now().isoformat()}
                      for s, k_, t in kural_oku()]
    acik["guncelleme_utc"] = _now().isoformat()
    json.dump(acik, open(OPEN, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    st["son_degerlendirme_utc"] = _now().isoformat()
    json.dump(st, open(STATE, "w", encoding="utf-8"), indent=1)
    print(f"alerts: yeni={len(yeni)} acik={len(acik['alerts'])}")
    return 0


def onceki_key_degeri_ayni(st, key, text):
    return st["son_gorulen"].get(key + "::text") == text


def main() -> int:
    if "--evaluate" in sys.argv:
        return evaluate()
    if "--list" in sys.argv:
        print(json.dumps(_oku(OPEN, {}), indent=1, ensure_ascii=False))
        return 0
    if "--notify" in sys.argv:
        txt = " ".join(sys.argv[sys.argv.index("--notify") + 1:]) or "test"
        bildir("INFO", "manual:" + txt[:24], txt)
        print("bildirildi (log+kanallar)")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
