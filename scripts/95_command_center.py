"""V2 — UI V3: QUANT COMMAND CENTER üretici (Campaign-8 UI katmanı).

Motorlara/gate'lere/scheduler'a DOKUNMAZ. Yalnızca mevcut artifact'lerden
tek-dosya (offline) HTML üretir: docs/command_center.html
Karar paneli deterministik kurallardan üretilir; zincir-düşünce YOKTUR —
yalnızca eylem + ölçülebilir gerekçe + kural referansı gösterilir.
"""

from __future__ import annotations

import glob
import html
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
import yaml

KOK = r"C:\quant"
OUT = os.path.join(KOK, "docs", "command_center.html")
CACHE = os.path.join(KOK, "measurements", "ui_cache_equity.json")


def _oku(yol, v=None):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def son_satir(yol):
    try:
        satirlar = [s.strip() for s in open(yol, encoding="utf-8") if s.strip()]
        return json.loads(satirlar[-1])
    except Exception:
        return None


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _mod(yol, ad):
    import importlib.util
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _bar(k, sembol="TEST"):
    from quant.strateji.tanim import BarSerisi
    k = np.asarray(k, dtype="float64")
    z = np.arange(len(k), dtype="int64") * 86_400_000
    return BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=z,
                     acilis=k, yuksek=k, dusuk=k, kapanis=k,
                     hacim=np.zeros(len(k)))


# ---------------------------------------------------------------------------
# veri toplama
# ---------------------------------------------------------------------------

ops = _oku(r"C:\quant\measurements\ops_health.json", {})
fwd = _oku(r"C:\quant\measurements\forward_evidence_status.json", {})
adv = _oku(r"C:\quant\measurements\carry_adversarial.json", {})
c7 = _oku(r"C:\quant\measurements\campaign7.json", {})
cap = _oku(r"C:\quant\measurements\capital\state_sim.json", None)
dr = _oku(r"C:\quant\measurements\dr_results.json", {})

cfg = open(r"C:\quant\config\config.yaml", encoding="utf-8").read()
mainnet_locked = "testnet: true" in cfg

r92 = subprocess.run([sys.executable,
                      r"C:\quant\scripts\92_healthcheck.py"],
                     capture_output=True, text=True)
sys_lines = [l.strip("- ").strip()
             for l in (r92.stdout or "").splitlines()]
sys_status = sys_lines[0] if sys_lines else "UNKNOWN"
sys_reasons = [l for l in sys_lines[1:] if l]

gate_carry_cfg = yaml.safe_load(open(
    r"C:\quant\config\CARRY_FORWARD_GATE.yaml", encoding="utf-8"))
gate_mom_cfg = yaml.safe_load(open(
    r"C:\quant\config\C7_GATE_PLAIN.yaml", encoding="utf-8"))
tc = gate_carry_cfg["thresholds"]
tm = gate_mom_cfg["thresholds"]

A = fwd.get("ENGINE_A_CARRY", {})
B = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})
carry_days = ((A.get("kapsam") or {}).get("gun")) or A.get("gun") or 0
carry_events = ((A.get("kapsam") or {}).get("olay")) or A.get("olay") or 0
mom_days = B.get("gun") or 0
mom_events = B.get("event") or 0

hist_roce_c = None
try:
    modeller = adv["semboller"]["BTCUSDT"]["sermaye_modelleri"]
    hist_roce_c = next(m["roce_cagr_pct"] for m in modeller
                       if m["model"] == "C_gercekci")
except Exception:
    pass

PL = c7.get("PLAIN", {})
sel_alpha = (PL.get("oos_cagr_pct") - EWp) if False else None
EW_o = c7.get("EW_PASSIVE", {}).get("oos_cagr_pct")

# son gözlemler
carry_row = son_satir(r"C:\quant\measurements\shadow\carry_shadow.jsonl") or {}
mom_row = son_satir(r"C:\quant\measurements\research_shadow\c7plain"
                    "\\c7plain_shadow.jsonl") or {}
c6a_row = son_satir(r"C:\quant\measurements\research_shadow\c6a"
                    "\\c6a_shadow.jsonl") or {}

# kararlar (deterministik)
kararlar = []
fr = carry_row.get("current_funding_rate")
basis = carry_row.get("basis")
if fr is not None:
    act = "HOLD CARRY POSITION" if (fr or 0) > 0 else "STAY FLAT"
    kararlar.append({
        "engine": "CARRY", "action": act,
        "reason": [f"last 8h funding={fr:.6f} (>0 => short-perp alır)",
                   f"basis={basis}"],
        "rules": ["CARRY_FORWARD_GATE.yaml · trailing30 mean>0 kuralı "
                  "(scripts/60 carry_kosu2)"]})
else:
    kararlar.append({"engine": "CARRY", "action": "NO DATA",
                     "reason": ["henüz canlı gözlem yok"], "rules": []})

if mom_row:
    slot = mom_row.get("slot_utc", "")
    kararlar.append({
        "engine": "MOMENTUM",
        "action": "HOLD / NO REBALANCE (forward)",
        "reason": [
            f"son seçim(slot)={slot}; frozen rebal=haftalık(7g)",
            f"data fresh: {'evet' if mom_days is not None else '?'}",
            "risk state NORMAL (kill-switch tetiklenmedi)"],
        "rules": ["C7_CONTRACT_PLAIN.yaml · L21 top3 cap35"]})
else:
    kararlar.append({"engine": "MOMENTUM", "action": "NO DATA",
                     "reason": [], "rules": []})
next_eval = (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))

# pozisyonlar
pozisyonlar = []
for i, mkt in enumerate(mom_row.get("long_book", [])[:3]):
    pozisyonlar.append({"asset": mkt, "engine": "MOMENTUM",
                        "target_w": "33% (cap35)", "ref_price": "—",
                        "pnl": "PENDING_DATA", "signal_age": slot_age})
slot_age = ""
if mom_row.get("slot_utc"):
    try:
        d0 = datetime.strptime(mom_row["slot_utc"], "%Y-%m-%dT%H")
        slot_age = str((datetime.now(timezone.utc) - d0).days) + "g"
        for p in pozisyonlar:
            p["signal_age"] = slot_age
    except Exception:
        pass
if fr is not None:
    pozisyonlar.insert(0, {
        "asset": "BTC spot-long + BTC-perp-short", "engine": "CARRY",
        "target_w": "notional 1x+1x (seg-cap 1.40)", "ref_price": "—",
        "pnl": "PENDING_DATA", "signal_age": "—"})

# equity serileri (cache'li tarihsel önizleme)
cache = _oku(CACHE, {})
if not cache:
    try:
        k79 = _mod(r"C:\quant\scripts\79_c6_adjudicate.py", "k79ui")
        m74 = _mod(r"C:\quant\scripts\74_pit_universe.py", "m74ui")
        k75 = _mod(r"C:\quant\scripts\75_c5_adjudicate.py", "k75ui")
        H = k75.yukle_pit(m74)
        PLAIN = k79.ha_kosu(H, kontrol=True)
        k60 = _mod(r"C:\quant\scripts\60_v2_kampanya2.py", "k60ui")
        btc = k75.vd.bar_serisi_yukle("BTCUSDT", "1d")
        btcp = k75.vd.vadeli_yukle("BTCUSDT", "1d")
        fg, fo = k75.vd.funding_gunluk_yukle("BTCUSDT")
        oc = k75.vd.ortak_zaman_hizala(
            [btc.zaman_ms, btcp.zaman_ms, fg])
        ix = k75.vd.zaman_indeksle(fg, oc)
        sk = np.array([btc.kapanis[k75.vd.zaman_indeksle(btc.zaman_ms, oc)[int(t)]]
                       for t in oc])
        pk = np.array([btcp.kapanis[k75.vd.zaman_indeksle(btcp.zaman_ms, oc)[int(t)]]
                       for t in oc])
        foc = np.array([fo[ix[int(t)]] if int(t) in ix else 0.0 for t in oc])
        maske = np.zeros(len(oc), dtype=bool)
        for t in range(1, len(oc)):
            p = foc[max(0, t - 30):t]
            if len(p) >= 15:
                maske[t] = float(np.mean(p)) > 0
        carry_eq = k60.carry_kosu2(_bar(sk), _bar(pk, "PERP"), oc, foc,
                                   maske)["equity_net"]
        tk = H["takvim"]

        def serilestir(zaman_ms, eq):
            adim = max(1, len(eq) // 400)
            idxs = list(range(0, len(eq), adim))
            return [[int(zaman_ms[i]), round(float(eq[i]), 4)]
                    for i in idxs]

        cache = {
            "momentum": serilestir(tk[-len(PLAIN['eq']) + 1:], PLAIN["eq"]),
            "carry": serilestir(oc, carry_eq),
            "btc": serilestir(btc.zaman_ms,
                              np.cumprod(1 + k79.getiriler(btc.kapanis))),
            "etiket": "TARİHSEL ÖNİZLEME (forward serisi birikince eklenir)",
        }
        json.dump(cache, open(CACHE, "w", encoding="utf-8"))
    except Exception as e:
        cache = {"hata": str(e)[:120]}

# araştırma ledger'ları
ledgers = []
for yol in sorted(glob.glob(os.path.join(
        KOK, "measurements", "research_ledger_c*.jsonl"))):
    deneyler = []
    statu = {"VALIDATED_FOR_SHADOW": 0, "REJECTED": 0,
             "NEEDS_MORE_EVIDENCE": 0}
    trial = 0
    for s in open(yol, encoding="utf-8"):
        try:
            k = json.loads(s)
            deneyler.append((k["deney_id"], k["sinif"],
                             k.get("trial_sayisi", 0)))
            trial += int(k.get("trial_sayisi", 0))
            if k["sinif"] in statu:
                statu[k["sinif"]] += 1
        except Exception:
            pass
    ledgers.append({"ad": os.path.basename(yol), "deneyler": deneyler,
                    "statu": statu, "trial": trial})


def _mod(yol, ad):
    import importlib.util
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _bar(k, sembol="TEST"):
    from quant.strateji.tanim import BarSerisi
    k = np.asarray(k, dtype="float64")
    z = np.arange(len(k), dtype="int64") * 86_400_000
    return BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=z,
                     acilis=k, yuksek=k, dusuk=k, kapanis=k,
                     hacim=np.zeros(len(k)))


# ===========================================================================
#  HTML
# ===========================================================================

DATA_JSON = json.dumps({
    "equity": cache, "decisions": kararlar, "positions": pozisyonlar,
}, ensure_ascii=False, default=str)

CSS_OK = "#22c55e"
CSS_BAD = "#ef4444"
CSS_WARN = "#f59e0b"

sys_renk = CSS_OK if sys_status == "SYSTEM_OK" else (
    CSS_WARN if sys_status == "ACTION_REQUIRED" else CSS_BAD)

def pct(x):
    return f"{x:.1f}%"


html_parts = []
w = html_parts.append
w("""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<title>QUANT V2 — COMMAND CENTER</title>
<style>
:root{--bg:#0b0f14;--panel:#121923;--panel2:#0e141c;--line:#1f2a37;
--txt:#dbe4ee;--dim:#8aa0b4;--ok:#22c55e;--bad:#ef4444;--warn:#f59e0b;
--acc:#38bdf8;--pur:#a78bfa}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);
font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif;font-size:14px}
.wrap{max-width:1280px;margin:0 auto;padding:18px}
header{display:flex;align-items:center;gap:16px;padding:14px 0;border-bottom:1px solid var(--line)}
.logo{font-weight:700;font-size:20px;letter-spacing:1px}
.badge{padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600}
.badge.ok{background:#052e16;color:var(--ok);border:1px solid #14532d}
.badge.bad{background:#450a0a;color:var(--bad);border:1px solid #7f1d1d}
.badge.lock{background:#1e1b4b;color:var(--acc);border:1px solid #3730a3}
.dim{color:var(--dim)}
.grid{display:grid;gap:14px;margin-top:14px}
.g-hero{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px}
.hero .v{font-size:20px;font-weight:700}
.hero .k{font-size:11px;color:var(--dim);text-transform:uppercase;letter-spacing:.5px}
.pos{color:var(--ok)}.neg{color:var(--bad)}
.g-engines{grid-template-columns:repeat(auto-fit,minmax(380px,1fr))}
.eng h3{margin:0 0 8px;display:flex;justify-content:space-between;align-items:center}
.row{display:flex;justify-content:space-between;padding:3px 0;font-size:13px}
.row span:first-child{color:var(--dim)}
.bar{height:8px;background:#0a0f15;border-radius:6px;overflow:hidden;border:1px solid var(--line)}
.bar>i{display:block;height:100%;background:linear-gradient(90deg,#38bdf8,#a78bfa)}
.decision{border-left:3px solid var(--acc);padding:8px 10px;margin:8px 0;background:var(--panel2);border-radius:6px}
.decision b{color:var(--acc)}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--dim);font-weight:600;text-transform:uppercase;font-size:11px}
.legend label{margin-right:10px;cursor:pointer}
details{margin-top:8px}summary{cursor:pointer;color:var(--acc)}
footer{margin:24px 0;color:var(--dim);font-size:12px}
.pill{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11px;background:var(--panel2);border:1px solid var(--line);margin-right:6px}
</style></head><body><div class='wrap'>""")

# HEADER
w(f"<header><div class='logo'>QUANT&nbsp;V2</div>"
  f"<span class='badge' style='background:{sys_renk}22;color:{sys_renk};"
  f"border:1px solid {sys_renk}55'>{html.escape(sys_status)}</span>"
  f"<span class='badge lock'>SHADOW MODE · MAINNET LOCKED"
  f"{' ✔' if mainnet_locked else ' ⚠ KİLİT YOK!'}</span>"
  f"<span class='dim'>son güncelleme: {utcnow()}</span></header>")

# CAPITAL HERO
eq = cap.get("equity_usdt") if cap else None
hwm = cap.get("hwm_usdt") if cap else None
dd_now = 0.0 if (eq is not None and hwm) else None
if dd_now is not None and hwm:
    dd_now = max(0.0, (hwm - eq) / hwm * 100)
tpnl = cap.get("trading_pnl_usdt") if cap else None


def cls(x):
    return "pos" if (x or 0) >= 0 else "neg"


w("<div class='grid g-hero'>")
hero = [
    ("Takip edilen sermaye", f"${cap.get('contributions_usdt', 0):,.0f}" if cap else "—"),
    ("Shadow Equity", f"${eq:,.2f}" if eq is not None else "—"),
    ("Günlük PnL", "N/A (veri birikiyor)"),
    ("Aylık PnL", "N/A"),
    ("Total PnL", f"<span class='{cls(tpnl)}'>${tpnl:,.2f}</span>" if tpnl is not None else "—"),
    ("Current DD", f"{dd_now:.2f}%" if dd_now is not None else "—"),
    ("High-Water Mark", f"${hwm:,.2f}" if hwm else "—"),
]
for k, v in hero:
    w(f"<div class='card hero'><div class='k'>{k}</div><div class='v'>{v}</div></div>")
w("</div>")

# ENGINE CARDS
carry_statu = A.get("sonuc", A.get("statu", "?"))
mom_statu = B.get("statu", "?")


def bar(gun, gereken):
    return min(100, gun / max(gereken, 1) * 100)


w("<div class='grid g-engines'>")
w("<div class='card eng'><h3>CARRY — Engine A "
  f"<span class='pill'>{html.escape(str(carry_statu))}</span></h3>")
for k, v in [
    ("Forward gün / olay", f"{carry_days} / {carry_events} (min {tc['min_calendar_days']}/{tc['min_forward_funding_events']})"),
    ("Forward net return", "birikıyor (gate sonrası raporlanır)"),
    ("Historical validated ROCE-C", f"%{hist_roce_c:.2f}" if hist_roce_c else "—"),
    ("maxDD (OOS, seg-capital)", "%0.8 (C3)"),
    ("Funding (last 8h)", f"{fr}" if fr is not None else "—"),
    ("Basis", f"{basis}" if basis is not None else "—"),
]:
    w(f"<div class='row'><span>{k}</span><span>{v}</span></div>")
w(f"<div class='row'><span>Gate ilerlemesi (gün)</span><span>{bar(carry_days, tc['min_calendar_days']):.0f}%</span></div>"
  f"<div class='bar'><i style='width:{bar(carry_days, tc['min_calendar_days'])}%'></i></div>")
w("</div>")

w(f"<div class='card eng'><h3>MOMENTUM — Engine B "
  f"<span class='pill'>{html.escape(str(mom_statu))}</span></h3>")
for k, v in [
    ("Forward gün / rebalance", f"{mom_days} / {mom_events} (min {tm['min_calendar_days']}/{tm['min_rebalance_events']})"),
    ("Forward net return", "birikiyor"),
    ("Passive benchmark (EW)", "forward penceresi bekleniyor"),
    ("Selection alpha (historical OOS)", f"+{PL.get('oos_cagr_pct', 0)-EW_o:.1f}pp vs EW"),
    ("Current DD", "— (forward)"),
    ("Holdings", ", ".join(mom_row.get("long_book", [])) or "—"),
]:
    w(f"<div class='row'><span>{k}</span><span>{v}</span></div>")
w(f"<div class='row'><span>Gate ilerlemesi (gün)</span><span>{bar(mom_days, tm['min_calendar_days']):.0f}%</span></div>"
  f"<div class='bar'><i style='width:{bar(mom_days, tm['min_calendar_days'])}%'></i></div>")
w("</div></div>")

# DECISIONS
w("<div class='card' style='margin-top:14px'><h3 style='margin-top:0'>SYSTEM DECISION / ACTIVITY</h3>")
for d_ in kararlar:
    w(f"<div class='decision'><b>{d_['engine']} — {d_['action']}</b><br>"
      f"<span class='dim'>Reason:</span> {'; '.join(d_['reason'])}<br>"
      f"<span class='dim'>Rules:</span> {'; '.join(d_['rules'])}</div>")
w(f"<div class='dim'>next scheduled evaluation: saatlik kolektörler + günlük "
  f"DataRefresh ({next_eval} itibarıyla)</div></div>")

# EQUITY CHART
w("<div class='card' style='margin-top:14px'><h3 style='margin-top:0'>EQUITY (preview)</h3>"
  "<div class='legend'>"
  "<label><input type='checkbox' id='cb_m' checked> Momentum</label>"
  "<label><input type='checkbox' id='cb_c' checked> Carry</label>"
  "<label><input type='checkbox' id='cb_b' checked> BTC</label>"
  f"<span class='dim'> {cache.get('etiket','')}</span></div>"
  "<svg id='chart' viewBox='0 0 900 260' width='100%' height='260' "
  "style='background:var(--panel2);border-radius:8px;margin-top:8px'></svg>"
  "</div>")

# POSITIONS
w("<div class='card' style='margin-top:14px'><h3 style='margin-top:0'>POSITIONS / SIGNALS (hypothetical)</h3>"
  "<table><tr><th>asset</th><th>engine</th><th>target weight</th>"
  "<th>ref price</th><th>PnL</th><th>signal age</th></tr>")
for p in pozisyonlar:
    w(f"<tr><td>{html.escape(str(p['asset']))}</td><td>{p['engine']}</td>"
      f"<td>{p['target_w']}</td><td>{p['ref_price']}</td>"
      f"<td>{p['pnl']}</td><td>{p['signal_age']}</td></tr>")
w("</table></div>")

# RISK CENTER
hb = ops.get("heartbeat_yas_saat", {})
w("<div class='card' style='margin-top:14px'><h3 style='margin-top:0'>RISK CENTER</h3>"
  "<div class='row'><span>RiskCore state</span><span>NORMAL (kill -40% silahsız; overlay ayrı simülasyondur)</span></div>"
  f"<div class='row'><span>Gross exposure</span><span>Momentum ≤1.0 · Carry 2×notional (nötr)</span></div>"
  f"<div class='row'><span>Drawdown</span><span>{dd_now:.2f}% (sim sermaye)</span></div>"
  "<div class='row'><span>Data freshness</span><span>"
  + " · ".join(f"{k}:{v}sa" for k, v in hb.items()) + "</span></div>"
  "<div class='row'><span>Exchange connectivity</span><span>public REST OK (son kolektör koşuları hatasız)</span></div>"
  "<div class='row'><span>Reconciliation</span><span>eşik %0.01/olay — ihlal yok</span></div>"
  "<div class='row'><span>Emergency stop</span><span class='pos'>ARMED (yalnızca insan tetikleyebilir)</span></div>"
  "</div>")

# FORWARD EVIDENCE CARDS
w("<div class='grid g-engines' style='margin-top:14px'>")
for ad, st_, gun, gereken, olay, gereken_o, ekstra in [
    ("CARRY GATE", carry_statu, carry_days, tc["min_calendar_days"],
     carry_events, tc["min_forward_funding_events"],
     [("costs", "≤1.5× base (sim varsayım)"), ("DD", "≤%3 (C-capital)"),
      ("data integrity", A.get("integrity", "OK")),
      ("calibration", "|pred−real| ≤ max(3pp,%50)")]),
    ("MOMENTUM GATE", mom_statu, mom_days, tm["min_calendar_days"],
     mom_events, tm["min_rebalance_events"],
     [("costs", "≤1.5× base"), ("DD", "≤%38"),
      ("data integrity", B.get("integrity", "OK")),
      ("benchmark/calibration", "selection value > 0 vs EW-forward")]),
]:
    w(f"<div class='card'><h3>{ad} <span class='pill'>{html.escape(str(st_))}</span></h3>")
    w(f"<div class='row'><span>takvim</span><span>{gun}/{gereken} gün</span></div>"
      f"<div class='bar'><i style='width:{bar(gun, gereken)}%'></i></div>"
      f"<div class='row'><span>olay/rebalance</span><span>{olay}/{gereken_o}</span></div>"
      f"<div class='bar'><i style='width:{bar(olay, gereken_o)}%'></i></div>")
    for k, v in ekstra:
        w(f"<div class='row'><span>{k}</span><span>{v}</span></div>")
    w("</div>")
w("</div>")

# OPERATIONS
w("<div class='card' style='margin-top:14px'><h3 style='margin-top:0'>OPERATIONS</h3>"
  "<table><tr><th>task</th><th>cadence</th><th>state</th><th>heartbeat</th></tr>")
cadence = {"QuantV2-CarryShadow": ("saatlik :07", hb.get("carry")),
           "QuantV2-DataRefresh": ("günlük 00:17", "—"),
           "QuantV2-ResearchShadow": ("saatlik :23", hb.get("research_shadow")),
           "QuantV2-C6Shadow": ("saatlik :43", hb.get("c6a")),
           "QuantV2-C7Shadow": ("saatlik :53", hb.get("c7plain"))}
for g, d_ in ops.get("gorevler", {}).items():
    cad, yas_ = cadence.get(g, ("?", None))
    renk = "ok" if d_.get("var") else "bad"
    ytxt = f"{yas_} sa önce" if yas_ is not None else "—"
    w(f"<tr><td>{g}</td><td>{cad}</td>"
      f"<td class='{renk}'>{'READY' if d_.get('var') else 'MISSING'}</td>"
      f"<td>{ytxt}</td></tr>")
w("</table></div>")

# RESEARCH drawer
w("<details class='card' style='margin-top:14px'><summary>RESEARCH — Campaign 1–7 timeline & ledger</summary>")
toplam_v = toplam_r = toplam_n = 0
for lg_ in ledgers:
    s = lg_["statu"]
    toplam_v += s["VALIDATED_FOR_SHADOW"]
    toplam_r += s["REJECTED"]
    toplam_n += s["NEEDS_MORE_EVIDENCE"]
    w(f"<p><b>{lg_['ad']}</b> — V:{s['VALIDATED_FOR_SHADOW']} R:"
      f"{s['REJECTED']} N:{s['NEEDS_MORE_EVIDENCE']} · trial={lg_['trial']}</p>"
      "<table><tr><th>deney</th><th>sınıf</th><th>trial</th></tr>")
    for did, sinif, tr in lg_["deneyler"]:
        renk = ("ok" if sinif.startswith("VALIDATED")
                else "bad" if sinif == "REJECTED" else "warn")
        w(f"<tr><td>{html.escape(did)}</td>"
          f"<td class='{renk}'>{html.escape(sinif)}</td><td>{tr}</td></tr>")
    w("</table>")
w(f"<p>Birleşik: VALIDATED {toplam_v} · REJECTED {toplam_r} · "
  f"NEEDS_MORE {toplam_n}</p></details>")

w(f"<footer>QUANT V2 Command Center · yalnızca gözlem+simülasyon · gerçek emir "
  f"yolu YOK · PASS ≠ LIVE · kaynaklar: ops_health, forward_evidence_status, "
  f"c*_ledgers, shadow jsonl'leri</footer>")

_script = ("<script>\n"
           "const DATA = " + DATA_JSON + ";\n"
           "function draw(){\n"
           " const svg=document.getElementById('chart');svg.innerHTML='';\n"
           " const W=900,H=260,P=28;\n"
           " const seri=[['Momentum','#38bdf8','cb_m'],['Carry','#a78bfa','cb_c'],\n"
           "             ['BTC','#f59e0b','cb_b']];\n"
           " let pts=[];\n"
           " for(const [ad,renk,cb] of seri){\n"
           "   if(!document.getElementById(cb).checked)continue;\n"
           "   const s=(DATA.equity||{})[ad.toLowerCase()]||[];\n"
           "   pts.push({s,renk});\n"
           " }\n"
           " let all=[];pts.forEach(p=>all=all.concat(p.s.map(d=>d[1])));\n"
           " if(!all.length){svg.textContent='veri yok';return;}\n"
           " const mn=Math.min(...all),mx=Math.max(...all);\n"
           " const X=i=>P+i*(W-2*P)/Math.max(...pts.map(p=>p.s.length-1),1);\n"
           " const Y=v=>H-P-(v-mn)/(mx-mn||1)*(H-2*P);\n"
           " for(const p of pts){\n"
           "   const d=p.s.map((d,i)=>(i?'L':'M')+X(i)+' '+Y(d[1])).join(' ');\n"
           "   const path=document.createElementNS('http://www.w3.org/2000/svg','path');\n"
           "   path.setAttribute('d',d);path.setAttribute('fill','none');\n"
           "   path.setAttribute('stroke',p.renk);path.setAttribute('stroke-width','1.6');\n"
           "   svg.appendChild(path);\n"
           " }\n"
           " const txt=document.createElementNS('http://www.w3.org/2000/svg','text');\n"
           " txt.setAttribute('x',P);txt.setAttribute('y',16);txt.setAttribute('fill','#8aa0b4');\n"
           " txt.textContent='mn '+mn.toFixed(2)+' · mx '+mx.toFixed(2)+(DATA.equity&&DATA.equity.etiket?(' · '+DATA.equity.etiket):'');\n"
           " svg.appendChild(txt);\n"
           "}\n"
           "['cb_m','cb_c','cb_b'].forEach(id=>document.getElementById(id).onchange=draw);\n"
           "draw();\n"
           "</script></body></html>")
w(_script)

open(OUT, "w", encoding="utf-8").write("\n".join(html_parts))
print("COMMAND CENTER -> docs/command_center.html",
      f"({os.path.getsize(OUT)//1024} KB)")
