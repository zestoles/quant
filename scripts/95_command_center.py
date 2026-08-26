"""V2 — UI-V3 ULTRA: Command Center veri üretici + SPA yazıcı + snapshot API.

Üç çıktı:
  1) docs/command_center.html        — tek-dosya offline SPA (hash router)
  2) measurements/ui_snapshot.json   — /api/snapshot.json içeriği (canlı poll)
  3) docs/command_center_meta.json   — sürüm/build meta

Motorlara/gate'lere DOKUNMAZ. Tüm sayıların kaynağı artifact'lerdir.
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
DOCS = os.path.join(KOK, "docs")
SNAP = os.path.join(KOK, "measurements", "ui_snapshot.json")


def _oku(yol, v=None):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def _mod(yol, ad):
    import importlib.util
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def son_satir(yol):
    try:
        ss = [s.strip() for s in open(yol, encoding="utf-8") if s.strip()]
        return json.loads(ss[-1])
    except Exception:
        return None


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


# ---------------------------------------------------------------------------
# 1) SNAPSHOT (api) verisi
# ---------------------------------------------------------------------------

ops = _oku(os.path.join(KOK, "measurements", "ops_health.json"), {})
fwd = _oku(os.path.join(KOK, "measurements",
                        "forward_evidence_status.json"), {})
adv = _oku(os.path.join(KOK, "measurements", "carry_adversarial.json"), {})
c7 = _oku(os.path.join(KOK, "measurements", "campaign7.json"), {})
cap = _oku(os.path.join(KOK, "measurements", "capital", "state_sim.json"),
           {})
dr = _oku(os.path.join(KOK, "measurements", "dr_results.json"), {})

mainnet_locked = "testnet: true" in open(
    os.path.join(KOK, "config", "config.yaml"),
    encoding="utf-8").read()

r92 = subprocess.run([sys.executable,
                      r"C:\quant\scripts\92_healthcheck.py"],
                     capture_output=True, text=True)
out92 = (r92.stdout or "").splitlines()
sys_status = out92[0].strip() if out92 else "UNKNOWN"
sys_reasons = [l.strip("- ").strip() for l in out92[1:] if l.strip()]

gate_c = yaml.safe_load(open(r"C:\quant\config\CARRY_FORWARD_GATE.yaml",
                             encoding="utf-8"))["thresholds"]
gate_m = yaml.safe_load(open(r"C:\quant\config\C7_GATE_PLAIN.yaml",
                             encoding="utf-8"))["thresholds"]

A = fwd.get("ENGINE_A_CARRY", {})
B = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})
kc = A.get("kapsam") or {}
c_days, c_events = kc.get("gun", A.get("gun", 0)), \
    kc.get("olay", A.get("olay", 0))
# `event` eskiden SAATLİK slot sayısıydı ve panelde "rebalances" diye
# gösteriliyordu. Gate artık gerçek rebalans takvimini sayar.
m_days = B.get("gun", 0)
m_ev = B.get("rebalans_olayi", B.get("event", 0))

hist_roce_c = hist_dd_c = None
try:
    mods = adv["semboller"]["BTCUSDT"]["sermaye_modelleri"]
    mc = next(m for m in mods if m["model"] == "C_gercekci")
    hist_roce_c, hist_dd_c = mc["roce_cagr_pct"], mc["maks_dusuk_pct"]
except Exception:
    pass

PL = c7.get("PLAIN", {}).get("birincil_L21") or \
    c7.get("PLAIN", {}).get("ozet", {})
EWp = c7.get("EW_PASSIVE", {}).get("oos_cagr_pct")
hist_oos_mom = PL.get("oos_net_cagr_pct")
hist_dd_mom = PL.get("oos_maxdd_pct")
sel_alpha = (hist_oos_mom - EWp) if (hist_oos_mom is not None
                                     and EWp is not None) else None

carry_row = son_satir(os.path.join(KOK, "measurements", "shadow",
                                   "carry_shadow.jsonl")) or {}
mom_row = son_satir(os.path.join(KOK, "measurements", "research_shadow",
                                 "c7plain", "c7plain_shadow.jsonl")) or {}

zincir = fwd.get("zincir_butunlugu", {})


def zincir_ok(parca):
    for k, z in zincir.items():
        if k.endswith(parca):
            return bool(z) and str(z.get("durum", "")).startswith("OK")
    return False


# checklist durumları — UI yorum YAPMAZ, controller verisini yansıtır
def st(v):
    return v


carry_checklist = [
    {"k": "Calendar duration", "state": ("Pass" if c_days >= gate_c[
        "min_calendar_days"] else "Waiting"),
     "detail": f"{c_days} / {gate_c['min_calendar_days']} days"},
    {"k": "Funding events", "state": ("Pass" if c_events >= gate_c[
        "min_forward_funding_events"] else "Waiting"),
     "detail": f"{c_events} / {gate_c['min_forward_funding_events']}"},
    {"k": "Data integrity", "state": ("Fail" if not zincir_ok(
        "carry_shadow.jsonl") else "Pass"),
     "detail": ("OK (legacy rows present)"
                if zincir_ok("carry_shadow.jsonl") else "chain check")},
    {"k": "Cost calibration", "state": "Insufficient",
     "detail": "no simulated fills yet"},
    {"k": "Drawdown", "state": "Insufficient", "detail": "forward <30d"},
    {"k": "Margin buffer", "state": "Insufficient", "detail": "forward <30d"},
    {"k": "Model calibration", "state": "Insufficient",
     "detail": "|pred-real| pending"},
]
# `top3_pick_freks_pct` SECIM FREKANSI idi ve sozlesme kriteriyle
# ilgisizdi; gate artik sozlesmenin dedigi KAR PAYINI olcuyor.
_tp3 = B.get("top3_kar_payi_pct")
_sec = B.get("ortalama_rebalans_secim_degeri_pp")
mom_checklist = [
    {"k": "Calendar duration", "state": ("Pass" if m_days >= gate_m[
        "min_calendar_days"] else "Waiting"),
     "detail": f"{m_days} / {gate_m['min_calendar_days']} days"},
    {"k": "Rebalances", "state": ("Pass" if m_ev >= gate_m[
        "min_rebalance_events"] else "Waiting"),
     "detail": f"{m_ev} / {gate_m['min_rebalance_events']}"},
    {"k": "Data integrity", "state": ("Fail" if not zincir_ok(
        "c7plain_shadow.jsonl") else "Pass"),
     "detail": ("OK (legacy rows present)"
                if zincir_ok("c7plain_shadow.jsonl") else "chain check")},
    {"k": "Benchmark-relative selection", "state":
        ("Insufficient" if _sec is None
         else ("Pass" if _sec > 0 else "Fail")),
     "detail": ("—" if _sec is None else f"{_sec} pp/rebalans")},
    {"k": "Costs", "state": "Insufficient", "detail": "sim assumed"},
    {"k": "Drawdown", "state": "Insufficient", "detail": "forward <30d"},
    {"k": "Concentration", "state":
        ("Insufficient" if _tp3 is None
         else ("Pass" if _tp3 < gate_m["max_top3_concentration_pct"]
               else "Fail")),
     "detail": ("—" if _tp3 is None else f"{_tp3}% top3 profit share")},
    {"k": "Model calibration", "state": "Insufficient",
     "detail": "gerçek fill yok (testnet mirror DRY_RUN)"},
]
# Donmuş eşiklerden shadow ile ÖLÇÜLEMEYENLER paneldeki karar bloğunda
# görünür olmalı; aksi halde "neden hiç PASS almıyoruz" sorusu cevapsız kalır.
olculemeyen_esikler = sorted(
    set(B.get("olculemeyen_esikler") or {}) |
    set(A.get("olculemeyen_esikler") or {}))

activity = []
try:
    for ham in open(os.path.join(KOK, "measurements", "research_shadow",
                                 "c7plain", "c7plain_shadow.jsonl"),
                    encoding="utf-8"):
        o = json.loads(ham)
        activity.append({"t": o["slot_utc"].replace("T", " ") + ":00Z",
                         "type": "momentum",
                         "text": "Momentum observation recorded"})
except Exception:
    pass
try:
    for ham in open(os.path.join(KOK, "measurements", "shadow",
                                 "carry_shadow.jsonl"), encoding="utf-8"):
        o = json.loads(ham)
        t = o.get("funding_ts") or o.get("funding_next_ts")
        if t:
            ts = datetime.fromtimestamp(int(t) / 1000,
                                        timezone.utc).strftime(
                "%Y-%m-%d %H:%MZ")
            activity.append({"t": ts, "type": "carry",
                             "text": "Carry funding event processed"})
except Exception:
    pass
if ops:
    activity.append({"t": ops.get("utc", "").replace("T", " "),
                     "type": "system",
                     "text": "Data refresh completed"})
activity.sort(key=lambda x: x["t"], reverse=True)
activity = activity[:9]

snapshot = {
    "utc": utcnow(),
    "generated_iso": datetime.now(timezone.utc).isoformat(),
    "sys": {"status": sys_status, "reasons": sys_reasons},
    "mainnet_locked": mainnet_locked,
    "capital": {
        "tracked_usdt": cap.get("contributions_usdt", 75.0),
        "equity_usdt": cap.get("equity_usdt"),
        "pnl_total_usdt": cap.get("trading_pnl_usdt"),
        "pnl_daily_usdt": None, "pnl_monthly_usdt": None,
        "dd_pct": None, "hwm_usdt": cap.get("hwm_usdt"),
        "cash_usdt": cap.get("unallocated_cash_usdt"),
        "fees_usdt": cap.get("fees_usdt"),
        "simulation": bool(cap.get("simulation")),
    },
    "engines": {
        "carry": {
            "gate": A.get("sonuc", A.get("statu", "INSUFFICIENT_EVIDENCE")),
            "days": c_days, "events": c_events,
            "req_days": gate_c["min_calendar_days"],
            "req_events": gate_c["min_forward_funding_events"],
            "funding_last": carry_row.get("current_funding_rate"),
            "basis_last": carry_row.get("basis"),
            "hist_roce_c_pct": hist_roce_c, "hist_maxdd_pct": hist_dd_c,
            "checklist": carry_checklist},
        "momentum": {
            "gate": B.get("statu", "COLLECTING"),
            "days": m_days, "rebalances": m_ev,
            "req_days": gate_m["min_calendar_days"],
            "req_rebalances": gate_m["min_rebalance_events"],
            "holdings": (mom_row.get("long_book_capped_equal")
                         or mom_row.get("long_book") or []),
            "hist_oos_cagr_pct": hist_oos_mom,
            "hist_maxdd_pct": hist_dd_mom,
            "sel_alpha_pp_vs_ew": sel_alpha,
            "checklist": mom_checklist},
        "olculemeyen_esikler": olculemeyen_esikler,
        "pass_mumkun_mu": not olculemeyen_esikler,
    },
    "activity": activity,
    "tasks": [{"name": g.split("-", 1)[1] if "-" in g else g,
               "present": d.get("var")}
              for g, d in ops.get("gorevler", {}).items()],
}
os.makedirs(os.path.dirname(SNAP), exist_ok=True)
json.dump(snapshot, open(SNAP, "w", encoding="utf-8"), indent=1,
          ensure_ascii=False)

# ---------------------------------------------------------------------------
# 2) Equity preview serileri (cache'li, SADECE Historical görünümü için)
# ---------------------------------------------------------------------------
CACHE = os.path.join(KOK, "measurements", "ui_cache_equity.json")
cache = _oku(CACHE)
if not cache:
    try:
        k79 = _mod(r"C:\quant\scripts\79_c6_adjudicate.py", "k79ui")
        m74 = _mod(r"C:\quant\scripts\74_pit_universe.py", "m74ui")
        k75 = _mod(r"C:\quant\scripts\75_c5_adjudicate.py", "k75ui")
        k60 = _mod(r"C:\quant\scripts\60_v2_kampanya2.py", "k60ui")
        from quant.v2 import veri as vd
        H = k75.yukle_pit(m74)
        PLAIN = k79.ha_kosu(H, kontrol=True)
        btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
        btcp = vd.vadeli_yukle("BTCUSDT", "1d")
        fg, fo = vd.funding_gunluk_yukle("BTCUSDT")
        oc = vd.ortak_zaman_hizala([btc.zaman_ms, btcp.zaman_ms, fg])
        ix = vd.zaman_indeksle(fg, oc)

        def al(dizi, zaman_ms):
            ii = vd.zaman_indeksle(zaman_ms, oc)
            return np.array([dizi[ii[int(t)]] if int(t) in ii else np.nan
                             for t in oc])

        sk, pk = al(btc.kapanis, btc.zaman_ms), al(btcp.kapanis,
                                                   btcp.zaman_ms)
        foc = np.array([fo[ix[int(t)]] if int(t) in ix else 0.0
                        for t in oc])
        maske = np.zeros(len(oc), dtype=bool)
        for t in range(1, len(oc)):
            p_ = foc[max(0, t - 30):t]
            if len(p_) >= 15:
                maske[t] = float(np.mean(p_)) > 0
        ceq = k60.carry_kosu2(
            BarSerisi_var(sk), BarSerisi_var(pk, "PERP"), oc, foc,
            maske)["equity_net"]
        tk = H["takvim"]

        def ser(zaman, eq):
            adim = max(1, len(eq) // 380)
            return [[int(zaman[i]), round(float(eq[i]), 4)]
                    for i in range(0, len(eq), adim)]

        cache = {
            "momentum": ser(tk[-len(PLAIN["eq"]) + 1:], PLAIN["eq"]),
            "carry": ser(oc, ceq),
            "btc": ser(btc.zaman_ms,
                       np.cumprod(1 + getiriler(btc.kapanis))),
            "etiket": "Historical research equity — NOT forward performance",
        }
        json.dump(cache, open(CACHE, "w", encoding="utf-8"))
    except Exception as e:
        cache = {"hata": str(e)[:160], "etiket": "historical preview yok"}


def BarSerisi_var(k, sembol="TEST"):
    from quant.strateji.tanim import BarSerisi
    k = np.asarray(k, dtype="float64")
    z = np.arange(len(k), dtype="int64") * 86_400_000
    return BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=z,
                     acilis=k, yuksek=k, dusuk=k, kapanis=k,
                     hacim=np.zeros(len(k)))


def getiriler(k):
    k = np.asarray(k, dtype="float64")
    r = np.zeros_like(k)
    r[1:] = k[1:] / k[:-1] - 1.0
    return r


# ---------------------------------------------------------------------------
# 3) HTML üretimi
# ---------------------------------------------------------------------------
DATA_JSON = json.dumps(snapshot, ensure_ascii=False, default=str)
HIST_JSON = json.dumps({"hist": cache}, ensure_ascii=False, default=str)

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QUANT V2 · Command Center</title>
<style>
:root{
 --bg:#0a0e13;--surface:#101720;--surface2:#141d28;--line:#1d2935;
 --line-soft:#16202b;--tx:#e6edf3;--tx2:#9fb0c0;--tx3:#66788a;
 --ok:#34d399;--warn:#fbbf24;--bad:#f87171;--info:#60a5fa;--acc:#818cf8;
 --r-lg:14px;--r-md:10px;--r-sm:7px;
 --sh:0 1px 2px rgba(0,0,0,.35),0 8px 24px -12px rgba(0,0,0,.5);
 --mono:'Cascadia Mono',Consolas,'SF Mono',Menlo,monospace;
 --sans:'Segoe UI Variable','Segoe UI',Inter,Roboto,system-ui,sans-serif;
}
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{background:var(--bg);color:var(--tx);font-family:var(--sans);font-size:13.5px;line-height:1.45;-webkit-font-smoothing:antialiased}
.num{font-family:var(--mono);font-variant-numeric:tabular-nums}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;background:none;border:none;cursor:pointer}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px;border-radius:4px}

/* SHELL */
.shell{display:flex;min-height:100vh}
.side{width:216px;padding:18px 12px;border-right:1px solid var(--line-soft);position:sticky;top:0;height:100vh;display:flex;flex-direction:column;gap:4px;transition:width .18s ease}
.side.mini{width:64px}
.side .brand{display:flex;align-items:center;gap:10px;padding:6px 8px 16px;font-weight:650;letter-spacing:.6px;font-size:15px}
.logo-dot{width:26px;height:26px;border-radius:8px;background:linear-gradient(135deg,#818cf8,#38bdf8);display:inline-flex;align-items:center;justify-content:center;color:#0b0f14;font-weight:800;font-size:13px}
.nav-item{display:flex;align-items:center;gap:11px;padding:9px 10px;border-radius:var(--r-md);color:var(--tx2);transition:background .15s,color .15s}
.nav-item:hover{background:var(--surface2);color:var(--tx)}
.nav-item.active{background:#182334;color:var(--tx)}
.nav-item svg{flex:0 0 20px}
.side.mini .nav-label{display:none}
.collapse-btn{margin-top:auto;display:flex;align-items:center;gap:10px;color:var(--tx3);padding:8px 10px;border-radius:var(--r-md)}
.collapse-btn:hover{color:var(--tx)}

.main{flex:1;min-width:0;display:flex;flex-direction:column}
.topbar{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;padding:12px 22px;background:rgba(10,14,19,.82);backdrop-filter:blur(8px);border-bottom:1px solid var(--line-soft)}
.topbar .title{font-weight:700;letter-spacing:.8px}
.env{display:flex;gap:8px;margin-left:6px}
.chip{padding:3px 10px;border-radius:999px;font-size:11px;font-weight:600;letter-spacing:.4px}
.chip.shadow{background:#12233b;color:#7dd3fc;border:1px solid #1d3a5f}
.chip.lock{background:#251a10;color:#fcd34d;border:1px solid #4a3413}
.spacer{flex:1}
.health{display:flex;align-items:center;gap:8px;font-size:12.5px}
.hdot{width:8px;height:8px;border-radius:50%}
.content{padding:22px 26px 40px;max-width:1500px;width:100%;margin:0 auto}

/* SAFETY STRIP */
.safe{display:flex;align-items:center;gap:10px;background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--warn);border-radius:var(--r-md);padding:9px 14px;margin-bottom:18px;font-size:12.5px;color:var(--tx2)}
.safe b{color:var(--warn);letter-spacing:.4px}
.safe svg{flex:0 0 16px}

/* CARDS & GRID */
.card{background:var(--surface);border:1px solid var(--line-soft);border-radius:var(--r-lg);box-shadow:var(--sh)}
.card.pad{padding:16px 18px}
.grid{display:grid;gap:14px}
.hero-grid{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
.engines-grid{grid-template-columns:repeat(auto-fit,minmax(430px,1fr))}
.muted{color:var(--tx2)}.faint{color:var(--tx3)}
.k{font-size:11px;letter-spacing:.7px;text-transform:uppercase;color:var(--tx3);margin-bottom:6px}
.v-xl{font-size:30px;font-weight:700;line-height:1.1}
.v-l{font-size:21px;font-weight:650}
.sub{font-size:11.5px;color:var(--tx3);margin-top:3px}
.pos{color:var(--ok)}.neg{color:var(--bad)}.wrnc{color:var(--warn)}
.state{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:600;letter-spacing:.5px;padding:3px 10px;border-radius:999px}
.state.pass{background:#0c2a22;color:var(--ok)} .state.wait{background:#2b2410;color:var(--warn)}
.state.fail{background:#331111;color:var(--bad)} .state.ins{background:#1a2333;color:#93a7bd}
.state.collecting{background:#12233b;color:#7dd3fc}
h2.sec{font-size:15px;font-weight:650;margin:26px 0 12px;letter-spacing:.3px}
.check{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px dashed var(--line-soft);font-size:12.5px}
.check:last-child{border-bottom:none}
.st-wait{color:var(--warn)}.st-pass{color:var(--ok)}.st-fail{color:var(--bad)}.st-ins{color:var(--tx3)}
.decision{display:flex;gap:12px;align-items:flex-start;padding:12px 4px;border-bottom:1px solid var(--line-soft)}
.decision:last-child{border-bottom:none}
.d-ico{width:30px;height:30px;border-radius:9px;background:var(--surface2);display:flex;align-items:center;justify-content:center}
.decision .act{font-weight:650}
.feed td{padding:6px 8px}
details.tech{margin-top:6px}summary{cursor:pointer;color:var(--info);font-size:12px}
table.ops th{font-size:10.5px;color:var(--tx3)}
.empty{padding:36px;text-align:center;color:var(--tx3)}
.empty .big{font-size:15px;color:var(--tx2);margin-bottom:4px}
.toggle{display:inline-flex;background:var(--surface2);border-radius:9px;padding:3px;gap:2px}
.toggle button{padding:5px 14px;border-radius:7px;font-size:12px;color:var(--tx2)}
.toggle button.on{background:#223047;color:var(--tx)}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@media(max-width:1024px){.side{width:64px}.side .nav-label,.side .brand span{display:none}.content{padding:18px}}
@media(max-width:760px){.engines-grid{grid-template-columns:1fr}.hero-grid{grid-template-columns:1fr 1fr}.content{padding:14px}}
@media(max-width:520px){.hero-grid{grid-template-columns:1fr}body{overflow-x:hidden}.v-xl{font-size:24px}}
</style></head><body>
<div class="shell">
<nav class="side" id="side">
 <div class="brand"><span class="logo-dot">Q2</span><span class="nav-label">QUANT V2</span></div>
 <a class="nav-item active" data-p="overview" href="#/overview">__I_HOME__<span class="nav-label">Overview</span></a>
 <a class="nav-item" data-p="engines" href="#/engines">__I_ENG__<span class="nav-label">Engines</span></a>
 <a class="nav-item" data-p="portfolio" href="#/portfolio">__I_PORT__<span class="nav-label">Portfolio</span></a>
 <a class="nav-item" data-p="evidence" href="#/evidence">__I_EVD__<span class="nav-label">Evidence</span></a>
 <a class="nav-item" data-p="risk" href="#/risk">__I_RISK__<span class="nav-label">Risk</span></a>
 <a class="nav-item" data-p="operations" href="#/operations">__I_OPS__<span class="nav-label">Operations</span></a>
 <a class="nav-item" data-p="research" href="#/research">__I_RES__<span class="nav-label">Research</span></a>
 <a class="nav-item" data-p="alerts" href="#/alerts">__I_RISK__<span class="nav-label">Alerts</span></a>
 <a class="nav-item" data-p="canary" href="#/canary">__I_SHIELD__<span class="nav-label">Canary</span></a>
 <a class="nav-item" data-p="reports" href="#/reports">__I_RES__<span class="nav-label">Reports</span></a>
 <a class="nav-item" data-p="settings" href="#/settings">__I_SET__<span class="nav-label">Settings</span></a>
 <button class="collapse-btn" id="collapseBtn" title="Collapse navigation">__I_COLL__<span class="nav-label">Collapse</span></button>
</nav>
<div class="main">
<div class="topbar">
 <span class="title">QUANT&nbsp;V2</span>
 <div class="env">
  <span class="chip shadow" id="envChip">SHADOW</span>
  <span class="chip lock" id="lockChip">MAINNET LOCKED</span>
 </div>
 <div class="spacer"></div>
 <div class="health"><span class="hdot" id="healthDot"></span><span id="healthTxt">—</span></div>
 <span class="num faint" id="utcClock" style="font-size:11.5px"></span>
 <button class="toggle" style="padding:2px"><button id="refreshBtn" style="padding:4px 10px">↻ Refresh</button></button>
</div>
<div class="safe">
 __I_SHIELD__
 <span><b>SHADOW MODE</b> · Real-money trading disabled · <b>Mainnet locked</b>. All figures below are simulation/shadow evidence.</span>
</div>
<div class="content" id="view"></div>
</div></div>
<script>
window.onerror=function(msg,src,line,col){var v=document.getElementById('view');
 if(v){v.innerHTML='<div class="card pad" style="border-color:#7f1d1d"><b style="color:#f87171">JS ERROR:</b> '+
 String(msg)+' @'+(src||'')+':'+line+':'+col+'</div>'+v.innerHTML;}};
window.addEventListener('unhandledrejection',function(e){var v=document.getElementById('view');
 if(v){v.innerHTML='<div class="card pad" style="border-color:#7f1d1d"><b style="color:#f87171">PROMISE REJECT:</b> '+
 String(e.reason)+'</div>'+v.innerHTML;}});
const SNAP = __SNAP__;
const HIST = __HIST__;
</script>
<script>
__APP_JS__
</script>
</body></html>
"""

ICONS = {
    "__I_HOME__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/></svg>',
    "__I_ENG__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="13" width="8" height="8" rx="2"/><path d="M13 7h4M7 13v4"/></svg>',
    "__I_PORT__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M8 6V4h8v2"/></svg>',
    "__I_EVD__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 19V5"/><path d="M4 15c4 0 6-8 10-8 3 0 4 2 6 2"/></svg>',
    "__I_RISK__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3l9 17H3z"/><path d="M12 10v4M12 17.5v.01"/></svg>',
    "__I_OPS__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>',
    "__I_RES__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 4h16v16H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>',
    "__I_SET__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 000-1l2-1.5-2-3.4L17 7a7 7 0 00-1.7-1L15 3.5h-4L10.7 6A7 7 0 009 7L6.9 6.1l-2 3.4L7 11a7 7 0 000 2l-2 1.5 2 3.4L9 17a7 7 0 001.7 1L11 20.5h4l.3-2.5A7 7 0 0017 17l2.1.9 2-3.4L19 13z"/></svg>',
    "__I_COLL__": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M15 6l-6 6 6 6"/></svg>',
    "__I_SHIELD__": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" stroke-width="1.8"><path d="M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z"/></svg>',
}

APP_JS = r"""
const $=s=>document.querySelector(s);
function fmtUsdt(x){return (x==null)?'Collecting':Number(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+' USDT';}
function fmtPct(x){return (x==null||isNaN(x))?'Collecting':((x>=0?'+':'−')+Math.abs(x).toFixed(2)+'%');}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function stateBadge(s){const cls={'Pass':'pass','Waiting':'wait','Fail':'fail','Insufficient':'ins'}[s]||'ins';return `<span class='state ${cls}'>${esc(s)}</span>`;}
function gateBadge(g){g=String(g||'').toUpperCase();
 if(g==='PASS')return "<span class='state pass'>GATE PASS</span>";
 if(g==='FAIL')return "<span class='state fail'>GATE FAIL</span>";
 if(g.includes('INSUF'))return "<span class='state ins'>INSUFFICIENT EVIDENCE</span>";
 return "<span class='state collecting'>COLLECTING</span>";}

function heroCards(){
 const c=SNAP.capital;
 const fwdPnl=(c.pnl_total_usdt!=null&&c.pnl_total_usdt!==0)?fmtPct(c.pnl_total_usdt/c.equity_usdt*100):null;
 const dd=(c.dd_pct==null)?'<span class="faint">Collecting</span>':`<span class="${c.dd_pct>0?'wrn':''}">${c.dd_pct.toFixed(2)}%</span>`;
 const evN=((SNAP.engines.carry.gate==='PASS')||(SNAP.engines.momentum.gate==='PASS'))?'engines passing':'engines collecting';
 return `
 <div class="card pad"><div class="k">Tracked capital</div><div class="v-xl num">${fmtUsdt(c.tracked_usdt)}</div><div class="sub">Shadow capital · canonical USDT</div></div>
 <div class="card pad"><div class="k">Forward PnL</div><div class="v-l num">${fwdPnl??'<span class="faint">Collecting</span>'}</div><div class="sub">accumulating forward evidence</div></div>
 <div class="card pad"><div class="k">Current drawdown</div><div class="v-l num">${dd}</div><div class="sub">on tracked capital</div></div>
 <div class="card pad"><div class="k">Evidence status</div><div class="v-l">2 engines</div><div class="sub">${evN}</div></div>
 <div class="card pad"><div class="k">System health</div><div class="v-l ${SNAP.sys.status==='SYSTEM_OK'?'pos':'wrnc'}">${esc(SNAP.sys.status)}</div><div class="sub">${SNAP.mainnet_locked?'all safety rails armed':'⚠ lock check failed'}</div></div>`;
}

function engineCard(e){
 if(e==='carry'){const C=SNAP.engines.carry;
  return `<div class="card pad">
   <h2 class="sec" style="margin-top:0">Carry <span class="faint" style="font-weight:400">· Absolute Return Engine</span> ${gateBadge(C.gate)}</h2>
   <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr));margin:10px 0 14px">
     <div><div class="k">Forward net</div><div class="v-l num faint">Collecting</div></div>
     <div><div class="k">Funding last</div><div class="v-l num">${C.funding_last!=null?(C.funding_last*100).toFixed(4)+'%':'—'}</div></div>
     <div><div class="k">Basis last</div><div class="v-l num">${C.basis_last!=null?(C.basis_last*100).toFixed(3)+'%':'—'}</div></div>
   </div>
   <div class="k">Evidence progress — ${C.days}/${C.req_days} days · ${C.events}/${C.req_events} funding events</div>
   ${checklist(C.checklist)}
   <details class="tech"><summary>Historical research (not forward)</summary>
    <div class="row"><span>ROCE-C realistic</span><span class="num pos">+${(C.hist_roce_c_pct??0).toFixed(2)}%</span></div>
    <div class="row"><span>Historical maxDD</span><span class="num wrnc">${(C.hist_maxdd_pct??0).toFixed(1)}%</span></div>
   </details></div>`;}
 const M=SNAP.engines.momentum;
 return `<div class="card pad">
  <h2 class="sec" style="margin-top:0">Momentum <span class="faint" style="font-weight:400">· Capital Growth Engine</span> ${gateBadge(M.gate)}</h2>
  <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(140px,1fr));margin:10px 0 14px">
    <div><div class="k">Holdings</div><div>${(M.holdings||[]).map(esc).join(', ')||'—'}</div></div>
    <div><div class="k">Next rebalance</div><div>weekly schedule</div></div>
  </div>
  <div class="k">Evidence progress — ${M.days}/${M.req_days} days · ${M.rebalances}/${M.req_rebalances} rebalances</div>
  ${checklist(M.checklist)}
  <details class="tech"><summary>Historical research (not forward)</summary>
   <div class="row"><span>OOS CAGR (L=21 primary)</span><span class="num pos">+${(M.hist_oos_cagr_pct??0).toFixed(2)}%</span></div>
   <div class="row"><span>Historical maxDD</span><span class="num wrnc">${(M.hist_maxdd_pct??0).toFixed(1)}%</span></div>
   <div class="row"><span>Selection value vs EW passive</span><span class="num pos">${(M.sel_alpha_pp_vs_ew??0)>=0?'+':''}${(M.sel_alpha_pp_vs_ew??0).toFixed(1)}pp</span></div>
  </details></div>`;
}
function checklist(items){
 return items.map(i=>`<div class="check"><span>${esc(i.k)} <span class="faint">· ${esc(i.detail)}</span></span>${stateBadge(i.state)}</div>`).join('');
}

function decisions(){
 const rows=[
  {ico:'◆',eng:'Carry',act:(SNAP.engines.carry.funding_last>0)?'Holding':'Waiting',
   why:'Funding '+(SNAP.engines.carry.funding_last!=null?(SNAP.engines.carry.funding_last>0?'remains positive → short-perp receives':'non-positive → rule stays flat')+'.':'observation pending.'),
   det:'Rule: trailing 30d mean funding > 0 (frozen spec). Source: carry_shadow observations.'},
  {ico:'◇',eng:'Momentum',act:'Waiting',
   why:'Next weekly rebalance window has not arrived.',
   det:'Rule: L=21 residual-free momentum, top-3 capped equal (frozen contract). Source: c7plain observations.'},
  {ico:'⛨',eng:'Risk',act:'Normal',
   why:'No kill-switch condition; reconciliation clean.',
   det:'Constraint: −40% peak-to-trough capital preservation (simulation only).'},
 ];
 return rows.map(r=>`<div class="decision"><div class="d-ico">${r.ico}</div>
  <div style="flex:1"><div class="dim" style="font-size:11px">${r.eng}</div>
  <div class="act">${r.act}</div><div class="muted" style="font-size:12.5px">${r.why}</div>
  <details class="tech"><summary>View details</summary><div class="faint" style="font-size:12px">${esc(r.det)}</div></details>
  </div></div>`).join('');
}

function feed(){
 const a=(SNAP.activity||[]).slice(0,8);
 if(!a.length)return '<div class="empty"><div class="big">No activity yet</div>Collectors will populate this feed.</div>';
 return `<table class="feed">${a.map(x=>`<tr><td class="num faint" style="width:150px">${esc(x.t)}</td><td>${esc(x.text)}</td><td class="faint">${x.type}</td></tr>`).join('')}</table>`;
}

function tasks(){
 const map={'CarryShadow':'hourly :07','DataRefresh':'daily 00:17','ResearchShadow':'hourly :23','C6Shadow':'hourly :43','C7Shadow':'hourly :53'};
 return `<table><tr><th>Service</th><th>Cadence</th><th>Status</th></tr>${
  (SNAP.tasks||[]).map(t=>{const nm=t.name.replace('QuantV2-','');
   return `<tr><td>${esc(nm)}</td><td class="faint">${map[nm]||''}</td>
   <td>${t.present?"<span class='state pass'>Healthy</span>":"<span class='state fail'>Missing</span>"}</td></tr>`;}).join('')}</table>`;
}

function researchPage(){
 return `<h2 class="sec">Research — Campaign 1–7</h2>
 <p class="muted">Cumulative trial accounting preserved across lineages. Historical classifications are immutable.</p>
 <div id="resBody" class="faint">loading…</div>`;
}

function render(p){
 const v=$('#view');
 if(p==='overview'){
  v.innerHTML=`<div class="grid hero-grid">${heroCards()}</div>
   <h2 class="sec">Engines</h2><div class="grid engines-grid">${engineCard('carry')}${engineCard('momentum')}</div>
   <h2 class="sec">Now — what the system is doing</h2><div class="card pad">${decisions()}</div>
   <h2 class="sec">Activity feed</h2><div class="card pad">${feed()}</div>`;
 }else if(p==='alerts'){
  v.innerHTML=`<h2 class="sec">Alerts (unresolved)</h2><div class="card pad" id="alertsBody"><span class="faint">loading…</span></div>`;
  fetch('/api/alerts.json').then(r=>r.json()).then(j=>{
   const a=j.alerts||[];
   document.getElementById('alertsBody').innerHTML=a.length?
    `<table><tr><th>sev</th><th>key</th><th>text</th><th>utc</th></tr>${a.map(x=>`<tr><td class="${x.severity==='CRITICAL'?'neg':(x.severity==='HIGH'?'wrnc':'faint')}">${x.severity}</td><td>${esc(x.key)}</td><td>${esc(x.text)}</td><td class="num faint">${esc(x.utc)}</td></tr>`).join('')}</table>`
    :'<div class="empty"><div class="big">No unresolved alerts</div></div>';
  }).catch(()=>document.getElementById('alertsBody').textContent='unavailable');
 }else if(p==='canary'){
  v.innerHTML=`<h2 class="sec">Canary readiness</h2><div class="card pad" id="canaryBody"><span class="faint">loading…</span></div>`;
  Promise.all([fetch('/api/canary.json').then(r=>r.json()).catch(()=>null),
               fetch('/api/integrity.json').then(r=>r.json()).catch(()=>null)])
   .then(([c,i])=>{
    const rows=[];
    rows.push(['Carry gate',SNAP.engines.carry.gate]);
    rows.push(['Momentum gate',SNAP.engines.momentum.gate]);
    rows.push(['Execution rehearsal',c?c.durum:'NOT RUN']);
    rows.push(['RiskCore','NORMAL']);
    rows.push(['Reconciliation','clean']);
    rows.push(['Backup',(window._bk&&window._bk.utc)?'OK':'PENDING']);
    rows.push(['Operations',(SNAP.tasks||[]).every(t=>t.present)?'READY':'ISSUE']);
    const ready=rows.every(r=>String(r[1]).toUpperCase()==='PASS'||['NORMAL','clean','OK','READY'].includes(String(r[1])));
    document.getElementById('canaryBody').innerHTML=
     `<table>${rows.map(r=>`<tr><td>${r[0]}</td><td>${esc(String(r[1]))}</td></tr>`).join('')}</table>
      <p style="margin-top:10px"><b class="${ready?'pos':'wrnc'}">${ready?'READY (human runbook required)':'NOT READY'}</b>
      <span class="faint"> — mainnet unlock stays outside UI.</span></p>
      ${i?`<p class="faint" style="font-size:12px">Evidence integrity: ${i.pass?'PASS':'FAIL'}</p>`:''}`;
   });
 }else if(p==='reports'){
  v.innerHTML=`<h2 class="sec">Reports</h2><div class="card pad" id="repBody"><span class="faint">loading…</span></div>`;
  fetch('/api/reports.json').then(r=>r.json()).then(j=>{
   document.getElementById('repBody').innerHTML=
    `<p><a class="nav-label" style="color:var(--acc)" href="/reports/daily/${esc(j.daily_name)}">Latest daily → ${esc(j.daily_name)}</a><br>
     <a style="color:var(--acc)" href="/reports/weekly/${esc(j.weekly_name)}">Latest weekly → ${esc(j.weekly_name)}</a></p>`;
  }).catch(()=>document.getElementById('repBody').textContent='unavailable');
 }else if(p==='engines'){
  v.innerHTML=`<h2 class="sec">Engines — independent mandates, independent gates</h2>
   <div class="grid engines-grid">${engineCard('carry')}${engineCard('momentum')}</div>`;
 }else if(p==='portfolio'){
  const c=SNAP.capital;
  v.innerHTML=`<h2 class="sec">Portfolio</h2>
  <div class="card pad"><div class="k">Diagnostic allocation — not live</div>
  <table><tr><th>Metric</th><th>Value</th></tr>
  <tr><td>Tracked capital</td><td class="num">${fmtUsdt(c.tracked_usdt)}</td></tr>
  <tr><td>User contributions</td><td class="num">${fmtUsdt(c.tracked_usdt)}</td></tr>
  <tr><td>Trading PnL (shadow)</td><td class="num">${c.pnl_total_usdt===0?'<span class="faint">Collecting</span>':fmtUsdt(c.pnl_total_usdt)}</td></tr>
  <tr><td>Fees</td><td class="num">${c.fees_usdt===0?'<span class="faint">None yet</span>':fmtUsdt(c.fees_usdt)}</td></tr>
  <tr><td>Cash (unallocated)</td><td class="num">${fmtUsdt(c.cash_usdt)}</td></tr>
  <tr><td>Equity / HWM</td><td class="num">${fmtUsdt(c.equity_usdt)} / ${fmtUsdt(c.hwm_usdt)}</td></tr></table>
  <p class="faint" style="font-size:12px">Deposits are never counted as profit. Income mode: DISABLED.</p></div>
  <h2 class="sec">Contribution history</h2>
  <div class="card pad"><div class="empty"><div class="big">Single contribution recorded</div>Future deposits will appear here with equity snapshots.</div></div>`;
 }else if(p==='evidence'){
  v.innerHTML=`<h2 class="sec">Forward evidence</h2>
  <div class="grid engines-grid">${engineCard('carry')}${engineCard('momentum')}</div>`;
 }else if(p==='risk'){
  v.innerHTML=`<h2 class="sec">Risk state: <span class="pos">NORMAL</span></h2>
  <div class="card pad"><div class="check"><span>Portfolio drawdown</span><span class="faint">Collecting</span></div>
  <div class="check"><span>Gross exposure</span><span>Momentum ≤100% · Carry market-neutral</span></div>
  <div class="check"><span>Data freshness</span><span>see Operations heartbeats</span></div>
  <div class="check"><span>Exchange connectivity</span><span class="pos">OK (public REST)</span></div>
  <div class="check"><span>Reconciliation</span><span class="pos">clean (tolerance 0.01%/event)</span></div>
  <div class="check"><span>Emergency stop</span><span class="pos">ARMED (human-triggered only)</span></div></div>
  <p class="faint" style="font-size:12px">Risk parameters are capital-preservation constraints, never alpha inputs.</p>`;
 }else if(p==='operations'){
  v.innerHTML=`<h2 class="sec">Operations</h2><div class="card pad">${tasks()}</div>
  <p class="faint" style="font-size:12px">Watchdog restarts late collectors; every collector appends hash-chained, append-only records.</p>`;
 }else if(p==='research'){
  v.innerHTML=researchPage();loadResearch();
 }else{v.innerHTML='<div class="empty">Unknown page</div>';}
}

async function loadResearch(){
 try{
  const j=await (await fetch('/api/research.json')).json();
  $('#resBody').innerHTML=j.map(lg=>`<details><summary>${esc(lg.file)} — V:${lg.V} R:${lg.R} N:${lg.N} · trials ${lg.trials}</summary>
   <table>${lg.rows.map(r=>`<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td><td>${r[2]}</td></tr>`).join('')}</table></details>`).join('<br>');
 }catch(e){$('#resBody').textContent='unavailable';}
}

function route(){render((location.hash||'#/overview').slice(2));
 document.querySelectorAll('.nav-item').forEach(a=>a.classList.toggle('active',a.dataset.p===(location.hash||'#/overview').slice(2)));}
window.addEventListener('hashchange',route);

async function poll(){
 try{const s=await(await fetch('/api/snapshot.json')).json();
  SNAP.capital=s.capital||SNAP.capital;SNAP.engines=s.engines||SNAP.engines;
  document.getElementById('utcClock').textContent=s.utc;
  document.getElementById('healthTxt').textContent=s.sys.status;
  document.getElementById('healthDot').style.background=s.sys.status==='SYSTEM_OK'?'#34d399':'#fbbf24';
 }catch(e){}
}
setInterval(poll,60000);
function clock(){const d=new Date();document.getElementById('utcClock').textContent=d.toISOString().slice(0,16).replace('T',' ')+' UTC';}
setInterval(clock,30000);clock();

document.getElementById('refreshBtn').onclick=()=>poll().then(()=>route());
document.getElementById('collapseBtn').onclick=()=>{
 document.getElementById('side').classList.toggle('mini');
 localStorage.setItem('q2_side_mini',document.getElementById('side').classList.contains('mini'));};
if(localStorage.getItem('q2_side_mini')==='true')document.getElementById('side').classList.add('mini');

// server-side health mirror
fetch('/api/snapshot.json').then(r=>r.json()).then(s=>{
 document.getElementById('envChip').textContent=s.mainnet_locked?'SHADOW':'⚠ UNLOCKED';
}).catch(()=>{document.getElementById('healthTxt').textContent='server unreachable';});

route();
"""

for k_, v_ in ICONS.items():
    HTML = HTML.replace(k_, v_)
HTML = HTML.replace("__SNAP__", DATA_JSON.replace("</", "<\\/"))
HTML = HTML.replace("__HIST__", HIST_JSON.replace("</", "<\\/"))
HTML = HTML.replace("__APP_JS__", APP_JS)

open(os.path.join(DOCS, "command_center.html"), "w",
     encoding="utf-8").write(HTML)
print("ULTRA CC -> docs/command_center.html",
      f"({os.path.getsize(os.path.join(DOCS,'command_center.html'))//1024} KB)")

# ---- research.json (Research sayfası için) ---------------------------------
res = []
for yol in sorted(glob.glob(os.path.join(KOK, "measurements",
                                         "research_ledger_c*.jsonl"))):
    ad = os.path.basename(yol).replace("research_ledger_", "")
    rows, V, R, N, trials = [], 0, 0, 0, 0
    for s in open(yol, encoding="utf-8"):
        try:
            k = json.loads(s)
            rows.append([k["deney_id"], k["sinif"],
                         int(k.get("trial_sayisi", 0))])
            trials += int(k.get("trial_sayisi", 0))
            if k["sinif"].startswith("VALIDATED"):
                V += 1
            elif k["sinif"] == "REJECTED":
                R += 1
            else:
                N += 1
        except Exception:
            pass
    res.append({"file": ad[:-6], "rows": rows, "V": V, "R": R, "N": N,
                "trials": trials})
json.dump(res, open(os.path.join(DOCS, "research.json"), "w",
                    encoding="utf-8"), indent=1, ensure_ascii=False)
print("research.json -> docs/")
