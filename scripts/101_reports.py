"""V2 — CAMPAIGN-PRD §8/§9: Günlük + haftalık otonom raporlar.

reports/daily/YYYY-MM-DD.md  (her koşta aynı güne yazar — idempotent)
reports/weekly/YYYY-Www.md
Kaynak: ui_snapshot.json + ops_health.json + forward_evidence_status.json
+ capital/state_sim.json. Tarihsel ↔ forward ayrımı korunur.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
from datetime import datetime, timezone

KOK = r"C:\quant"


def _oku(y, v=None):
    try:
        return json.load(open(y, encoding="utf-8"))
    except Exception:
        return v


def veri_topla():
    snap = _oku(os.path.join(KOK, "measurements", "ui_snapshot.json"), {})
    ops = _oku(os.path.join(KOK, "measurements", "ops_health.json"), {})
    fwd = _oku(os.path.join(KOK, "measurements",
                            "forward_evidence_status.json"), {})
    cap = _oku(os.path.join(KOK, "measurements", "capital",
                            "state_sim.json"), {})
    return snap, ops, fwd, cap


def gunluk_rapor(snap, ops, fwd, cap):
    bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    klasor = os.path.join(KOK, "reports", "daily")
    os.makedirs(klasor, exist_ok=True)
    yol = os.path.join(klasor, f"{bugun}.md")
    hb = ops.get("heartbeat_yas_saat", {})
    A = fwd.get("ENGINE_A_CARRY", {})
    B = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})
    kc = A.get("kapsam") or {}
    L = [f"# Daily — {bugun} (UTC)", "",
         f"SYSTEM: **{snap.get('sys', {}).get('status')}** · mainnet_locked="
         f"{snap.get('mainnet_locked')}",
         f"Tasks: {sum(1 for t in ops.get('gorevler', {}).values() if t.get('var'))}"
         f"/{len(ops.get('gorevler', {}))} hazır · heartbeats: {hb}",
         f"Failures/recoveries: {ops.get('cc_selfheal', '—')}", "",
         "## CARRY",
         f"- forward gün/olay: {kc.get('gun', A.get('gun', 0))}/"
         f"{kc.get('olay', A.get('olay', 0))}",
         f"- gate: {A.get('sonuc', A.get('statu'))}",
         "- forward PnL/DD: collecting (yeterli pencere yok)", "",
         "## MOMENTUM",
         f"- forward gün/rebalance: {B.get('gun', 0)}/"
         f"{B.get('rebalans_olayi', 0)}",
         f"- gate: {B.get('statu')}",
         f"- holdings: {B.get('holdings') or '—'}",
         f"- benchmark-relative: "
         f"{B.get('ortalama_rebalans_secim_degeri_pp')} pp/rebalans",
         "- forward PnL/DD: collecting", "",
         "## EVIDENCE",
         f"- integrity: {fwd.get('zincir_butunlugu') and all(not str(v['durum']).startswith('FAIL') for v in fwd['zincir_butunlugu'].values())}",
         "", "_Forward evidence — not market edge evidence._"]
    open(yol, "w", encoding="utf-8").write("\n".join(L) + "\n")
    # docs/reports kopyası + index (CC Reports sayfası için)
    doklasor = os.path.join(KOK, "docs", "reports")
    os.makedirs(os.path.join(doklasor, "daily"), exist_ok=True)
    shutil.copy(yol, os.path.join(doklasor, "daily",
                                  f"{bugun}.md"))
    json.dump({"daily_name": f"{bugun}.md",
               "weekly_name": None},
              open(os.path.join(KOK, "docs", "reports_index.json"), "w",
                   encoding="utf-8"), ensure_ascii=False)
    return yol


def haftalik_rapor(snap, ops, fwd, cap):
    iso = datetime.now(timezone.utc).isocalendar()
    yol = os.path.join(KOK, "reports", "weekly",
                       f"{iso[0]}-W{iso[1]:02d}.md")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    A = fwd.get("ENGINE_A_CARRY", {})
    B = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})
    L = [f"# Weekly {iso[0]}-W{iso[1]:02d}", "",
         "## CAPITAL (simulation)",
         f"- contributions={cap.get('contributions_usdt')} · "
         f"equity={cap.get('equity_usdt')} · fees={cap.get('fees_usdt')} · "
         f"HWM={cap.get('hwm_usdt')}", "",
         "## ENGINES (forward)",
         f"- Carry: {A.get('sonuc', A.get('statu'))} — "
         f"{(A.get('kapsam') or {})}",
         f"- Momentum: {B.get('statu')} — gün {B.get('gun')} / rebal "
         f"{B.get('rebalans_olayi')} · holdings {B.get('holdings')}", "",
         "## BENCHMARK",
         "- Forward BTC/EW karşılaştırması pencere doldukça eklenecek.", "",
         "## OPERATIONS",
         f"- uptime gözlemi: {ops.get('utc')}",
         f"- kaçan gözlem: heartbeat >26h olanlar "
         f"{[k for k, v in (ops.get('heartbeat_yas_saat') or {}).items() if v is None or v > 26]}",
         "", "## RISK", "- RiskCore NORMAL (kill -40% silahsız, overlay ayrı).", "",
         "_Historical research raporlarıyla KARIŞTIRMA._"]
    open(yol, "w", encoding="utf-8").write("\n".join(L) + "\n")
    # docs/reports weekly kopyası + index
    doklasor = os.path.join(KOK, "docs", "reports")
    os.makedirs(os.path.join(doklasor, "weekly"), exist_ok=True)
    shutil.copy(yol, os.path.join(doklasor, "weekly",
                                  os.path.basename(yol)))
    json.dump({"daily_name": None,
               "weekly_name": os.path.basename(yol)},
              open(os.path.join(KOK, "docs", "reports_index.json"), "w",
                   encoding="utf-8"), ensure_ascii=False)
    return yol


def main() -> int:
    s, o, f, c = veri_topla()
    g = gunluk_rapor(s, o, f, c)
    h = haftalik_rapor(s, o, f, c)
    print("daily:", g)
    print("weekly:", h)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())