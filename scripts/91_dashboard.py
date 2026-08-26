"""V2 — CAMPAIGN-8 §11: Tek operations dashboard üretici.

Girdi: ops_health.json, forward_evidence_status.json, engine_fingerprints.json,
research_ledger_*.jsonl, riskcore_tradeoffs.json, capital sim durumu.
Çıktı: docs/dashboard.html — LLM/zincir-düşünce YOK; yalnızca karar+metrik.
"""

from __future__ import annotations

import glob
import json
import os

KOK = r"C:\quant"


def _oku(yol, varsayilan):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return varsayilan


def main() -> int:
    ops = _oku(os.path.join(KOK, "measurements", "ops_health.json"), {})
    fwd = _oku(os.path.join(KOK, "measurements",
                            "forward_evidence_status.json"), {})
    eng = _oku(os.path.join(KOK, "measurements",
                            "engine_fingerprints.json"), {})
    dr = _oku(os.path.join(KOK, "measurements", "dr_results.json"), {})
    rtc = _oku(os.path.join(KOK, "measurements", "riskcore_tradeoffs.json"),
               {})
    cap = _oku(os.path.join(KOK, "measurements", "capital", "state_sim.json"),
               None)

    # ledger özeti
    ledger_satirlar = []
    toplam_trial = 0
    for yol in sorted(glob.glob(os.path.join(
            KOK, "measurements", "research_ledger_c*.jsonl"))):
        deney = 0
        trial = 0
        for satir in open(yol, encoding="utf-8"):
            try:
                k = json.loads(satir)
                deney += 1
                trial += int(k.get("trial_sayisi", 0))
            except Exception:
                pass
        ledger_satirlar.append((os.path.basename(yol), deney, trial))
        toplam_trial += trial

    def statu_renk(s):
        s = str(s).upper()
        if s in ("PASS", "OK", "COLLECTING"):
            return "#0a0"
        if s.startswith("INSUFFICIENT"):
            return "#c80"
        return "#c00"

    H = ["<html><head><meta charset='utf-8'><title>QuantV2 Ops</title>",
         "<style>body{font-family:Consolas;background:#111;color:#ddd}",
         "table{border-collapse:collapse}td,th{border:1px solid #444;padding:4px 8px}",
         ".ok{color:#0c0}.bad{color:#f66}.warn{color:#fc0}</style></head><body>",
         "<h1>QUANT V2 — OPERATIONS DASHBOARD</h1>",
         f"<small>{ops.get('utc','')}</small>", "<h2>SYSTEM</h2><table>"]
    gorevler = ops.get("gorevler", {})
    for g, d in gorevler.items():
        renk = "ok" if d.get("var") else "bad"
        H.append(f"<tr><td>{g}</td><td class='{renk}'>"
                 f"{'VAR' if d.get('var') else 'YOK'}</td></tr>")
    hb = ops.get("heartbeat_yas_saat", {})
    for ad, yas in hb.items():
        renk = "ok" if (yas is not None and yas <= 26) else "bad"
        H.append(f"<tr><td>heartbeat {ad}</td>"
                 f"<td class='{renk}'>{yas} sa</td></tr>")
    H.append(f"<tr><td>engine fingerprint uyumsuz</td><td>{fwd.get('engine_fingerprint_uyumsuz', 'n/a')}</td></tr>")
    H.append("</table><h2>CARRY (Engine A)</h2><table>")
    ca = fwd.get("ENGINE_A_CARRY", {})
    for k in ("statu", "sonuc", "gun", "olay", "kapsam", "integrity",
              "roce_yillik_pct_capitalC", "net_pnl_pct_capitalC",
              "forward_dd_pct_capitalC", "maliyet_mult_vekil",
              "olculemeyen_esikler"):
        if k in ca:
            H.append(f"<tr><td>{k}</td><td>{ca[k]}</td></tr>")
    H.append("</table><h2>MOMENTUM (Engine B)</h2><table>")
    mo = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})
    for k in ("statu", "gun", "rebalans_olayi",
              "ortalama_rebalans_secim_degeri_pp", "top3_kar_payi_pct",
              "forward_dd_pct", "integrity", "cost_calibration",
              "olculemeyen_esikler"):
        if k in mo:
            H.append(f"<tr><td>{k}</td><td>{mo[k]}</td></tr>")
    H.append("</table><h2>RISKCORE TRADE-OFF (kanıt; seçim yapılmadı)</h2><table>"
             "<tr><th>eşik%</th><th>CAGR%</th><th>maxDD%</th><th>nakit oranı</th>"
             "<th>kaçan artış%</th></tr>")
    for t in rtc.get("senaryolar", []):
        H.append(f"<tr><td>{t['esik_pct']}</td><td>{t['cagr_pct']}</td>"
                 f"<td>{t['maxdd_pct']}</td><td>{t['nakit_gun_orani']}</td>"
                 f"<td>{t['kacan_artisi_pct']}</td></tr>")
    H.append("</table><h2>CAPITAL (SIMULATION)</h2>")
    if cap:
        H.append(f"<p>contrib={cap['contributions_usdt']} · pnl="
                 f"{round(cap['trading_pnl_usdt'],2)} · fees="
                 f"{round(cap['fees_usdt'],2)} · equity={cap['equity_usdt']} · "
                 f"HWM={cap['hwm_usdt']} · INCOME=DISABLED</p>")
    else:
        H.append("<p>Simülasyon durumu henüz oluşturulmadı.</p>")
    H.append("<h2>RESEARCH (Campaign 1–7)</h2><table><tr><th>ledger</th>"
             "<th>deney</th><th>trial</th></tr>")
    for ad, d, t in ledger_satirlar:
        H.append(f"<tr><td>{ad}</td><td>{d}</td><td>{t}</td></tr>")
    H.append(f"</table><p><b>Birleşik momentum-ailesi trial:</b> "
             f"{toplam_trial} (aile içi sayaç ayrıca korunur)</p>")
    H.append(f"<h2>DR FAULT KAMPANYASI</h2><p>{dr.get('ozet', 'koşulmadı')}</p>")
    H.append("<h2>MOTOR PARMAK İZLERİ</h2><table><tr><th>motor</th><th>sha</th></tr>")
    for ad, m in eng.items():
        H.append(f"<tr><td>{ad}</td><td>{m['sha256_bilesik'][:16]}…</td></tr>")
    H.append("</table><p style='color:#888'>MAINNET: LOCKED · PASS != LIVE · "
             "Bu panel yalnızca karar/metrik/kanıt gösterir.</p></body></html>")

    hedef_klasor = os.path.join(KOK, "docs")
    os.makedirs(hedef_klasor, exist_ok=True)
    open(os.path.join(hedef_klasor, "dashboard.html"), "w",
         encoding="utf-8").write("\n".join(H))
    print("dashboard -> docs/dashboard.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
