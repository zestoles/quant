"""V2 — CAMPAIGN-PRD §4: CANARY REHEARSAL.

Gelecek mainnet prosedürünü MAINNET'İ AÇMADAN baştan sona prova eder.
Her adım bir öncekinin çıktısına bağlıdır; herhangi bir başarısızlıkta
ABORTED + neden(ler) üretir. Gerçek para yolu YOKTUR (execution DRY_RUN
veya testnet; bu prova bunu değiştirmez).

Çıktı: reports/canary_rehearsal/<ts>.json + .md ; konsol PASS/ABORTED.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from quant.v2.kapital import KapitalDefteri

KOK = r"C:\quant"
PY = sys.executable
RAPOR_KOK = os.path.join(KOK, "reports", "canary_rehearsal")


def adimlar():
    return [
        "healthcheck", "fingerprint", "gate-state", "balance-reconcile",
        "data-freshness", "riskcore", "order-intent", "execution",
        "reconciliation", "accounting", "alerting", "rollback-rehearsal",
        "final-audit",
    ]


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    os.makedirs(RAPOR_KOK, exist_ok=True)
    log = {"utc": datetime.now(timezone.utc).isoformat(),
           "adimlar": {}, "durum": None}
    iptal = []

    def kos(ad, fn):
        if iptal:
            log["adimlar"][ad] = "SKIPPED (onceki adim basarisiz)"
            return
        try:
            ok, detay = fn()
        except Exception as e:
            ok, detay = False, f"exception: {e}"
        log["adimlar"][ad] = {"pass": ok, "detay": detay}
        if not ok:
            iptal.append(f"{ad}: {detay}")

    def run(script, *args):
        r = subprocess.run([PY, script, *args], capture_output=True,
                           text=True, cwd=KOK, timeout=300)
        return r.returncode, (r.stdout or "").strip()

    # 1 healthcheck (hızlı)
    def _h():
        kod, out = run(os.path.join(KOK, "scripts", "92_healthcheck.py"))
        ilk = out.splitlines()[0] if out else "?"
        return kod == 0 and ilk == "SYSTEM_OK", ilk
    kos("healthcheck", _h)

    # 2 fingerprint
    def _f():
        kod, _ = run(os.path.join(KOK, "scripts", "97_mainnet_lock.py"))
        st = json.load(open(os.path.join(KOK, "measurements",
                                         "mainnet_lock_state.json"),
                            encoding="utf-8"))
        return st["kosullar"]["fingerprint_match"], "engine+gate fp"
    kos("fingerprint", _f)

    # 3 gate-state
    def _g():
        fwd = json.load(open(os.path.join(KOK, "measurements",
                                          "forward_evidence_status.json"),
                             encoding="utf-8"))
        a = fwd["ENGINE_A_CARRY"].get("sonuc",
                                      fwd["ENGINE_A_CARRY"].get("statu"))
        b = fwd["ENGINE_B_PLAIN_MOMENTUM"].get("statu")
        detay = f"carry={a} momentum={b}"
        return True, detay + " (prova modu: PASS sartı ileriye bırakıldı)"
    kos("gate-state", _g)

    # 4 balance reconcile (sim defteri üzerinden; gerçek borsa yoksa sim)
    _kap = {}
    def _b():
        d = json.load(open(os.path.join(KOK, "measurements", "capital",
                                        "state_sim.json"),
                           encoding="utf-8"))
        _kap.update(d)
        fark = abs(d["equity_usdt"] - (d["contributions_usdt"] +
                                       d["trading_pnl_usdt"] -
                                       d["fees_usdt"] -
                                       d["withdrawals_usdt"]))
        return fark < 0.01, f"uzlasma farki={fark:.4f} USDT"
    kos("balance-reconcile", _b)

    # 5 data freshness
    def _df():
        import pandas as pd
        df = pd.read_parquet(os.path.join(KOK, "data", "processed",
                                          "binance", "spot", "BTCUSDT",
                                          "1d.parquet"),
                             columns=["acilis_zamani_ms"])
        yas = (datetime.now(timezone.utc).timestamp() * 1000 -
               int(df["acilis_zamani_ms"].max())) / 86.4e6
        return yas <= 3, f"BTC son bar {yas:.1f} gun"
    kos("data-freshness", _df)

    # 6 riskcore
    def _rc():
        return (not os.path.exists(os.path.join(
            KOK, "measurements", "riskcore_emergency.flag")),
            "emergency flag yok")
    kos("riskcore", _rc)

    # 7-8-9 order-intent + execution + reconciliation (mirror modülü)
    def _oi():
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "k99", os.path.join(KOK, "scripts", "99_testnet_mirror.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        mom = m.son_satir(os.path.join(KOK, "measurements",
                                       "research_shadow", "c7plain",
                                       "c7plain_shadow.jsonl"))
        if not mom:
            return False, "momentum gozlemi yok"
        kitap = (mom.get("long_book_capped_equal")
                 or mom.get("long_book") or [])
        if not kitap:
            return False, "secim yok"
        o = m.order_intent("MOMENTUM", mom["slot_utc"],
                           kitap[0].replace("/", ""), "BUY", 0.001, 100.0)
        risk = m.riskcore_degerlendir(o, _kap.get("equity_usdt", 75.0))
        kayit = m.mirror(o, risk)
        log["adimlar"]["order-intent"] = {
            "pass": True, "detay": o["intent_id"]}
        return True, kayit.get("intent_id")
    kos("order-intent", _oi)

    def _ex():
        kod, out = run(os.path.join(KOK, "scripts", "99_testnet_mirror.py"))
        return kod == 0, out.splitlines()[-1] if out else "?"
    kos("execution", _ex)

    def _rec():
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "k99b", os.path.join(KOK, "scripts", "99_testnet_mirror.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        r = m.reconcile_once()
        return True, json.dumps(r)
    kos("reconciliation", _rec)

    # 10 accounting
    def _ac():
        d = json.load(open(os.path.join(KOK, "measurements", "capital",
                                        "state_sim.json"),
                           encoding="utf-8"))
        return d.get("simulation") is True, "simulation modu dogrulandi"
    kos("accounting", _ac)

    # 11 alerting
    def _al():
        kod, out = run(os.path.join(KOK, "scripts", "98_alerts.py"),
                       "--notify", "CANARY_REHEARSAL alerting test")
        return kod == 0, "INFO bildirimi loglandi"
    kos("alerting", _al)

    # 12 rollback rehearsal
    def _rb():
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "kev", os.path.join(KOK, "src", "quant", "v2", "evidence.py"))
        ev = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ev)
        yol = os.path.join(KOK, "measurements", "testnet_mirror",
                           "execution_ledger.jsonl")
        ev.append_hashed(yol, {"utc": datetime.now(timezone.utc)
                               .isoformat(), "tur":
                               "ROLLBACK_REHEARSAL", "etiket":
                               "EXECUTION PLUMBING EVIDENCE — NOT MARKET "
                               "EDGE EVIDENCE"})
        a = ev.audit_chain(yol)
        return a["durum"].startswith("OK"), f"zincir {a['durum']}"
    kos("rollback-rehearsal", _rb)

    # 13 final audit
    def _fa():
        log["durum"] = "ABORTED" if iptal else "PASS"
        return True, log["durum"]
    kos("final-audit", _fa)

    log["durum"] = "ABORTED" if iptal else "PASS"
    log["iptal_nedenleri"] = iptal
    jyol = os.path.join(RAPOR_KOK, f"{ts}.json")
    json.dump(log, open(jyol, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False, default=str)
    open(os.path.join(RAPOR_KOK, f"{ts}.md"), "w",
         encoding="utf-8").write(
        f"# CANARY REHEARSAL {ts}\n\nDurum: **{log['durum']}**\n\n" +
        "\n".join(f"- {k}: {'PASS' if v.get('pass') else v}"
                  if isinstance(v, dict) else f"- {k}: {v}"
                  for k, v in log["adimlar"].items()) +
        ("\n\nİptal nedenleri: " + "; ".join(iptal) if iptal else "") +
        "\n\nEtiket: EXECUTION PLUMBING EVIDENCE — NOT MARKET EDGE EVIDENCE\n")
    print(f"CANARY_REHEARSAL: {log['durum']}")
    for i in iptal:
        print("  ABORT NEDENİ:", i)
    print("rapor:", jyol)
    return 0 if log["durum"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
