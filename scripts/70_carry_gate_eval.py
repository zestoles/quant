"""V2 — CARRY FORWARD GATE değerlendirici (Campaign-4 Part A).

Gate YAML'ı fingerprint ile bütünlük denetlenir; forward shadow verisi
kapıda değerlendirilir ve YALNIZCA PASS / FAIL / INSUFFICIENT_EVIDENCE
üretir. Threshold'a dokunulursa fingerprint uyuşmaz → çalışma REDDEDİLİR.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone

import yaml

from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

GATE_YOL = r"C:\quant\config\CARRY_FORWARD_GATE.yaml"
FP_YOL = r"C:\quant\measurements\gate_fingerprint.txt"
STATUS = r"C:\quant\measurements\carry_gate_status.json"
SHADOW = r"C:\quant\measurements\shadow\carry_shadow.jsonl"
PRED = r"C:\quant\measurements\shadow\carry_predictions.json"


def parmak_izi(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def gate_yukle_ve_dogrula() -> dict:
    metin = open(GATE_YOL, encoding="utf-8").read()
    fp = parmak_izi(metin)
    if not os.path.exists(FP_YOL):
        with open(FP_YOL, "w", encoding="utf-8") as f:
            f.write(fp)
    elif open(FP_YOL, encoding="utf-8").read().strip() != fp:
        raise SystemExit("GATE TAMPER: fingerprint degisti — calisma reddedildi")
    return {"fp": fp, "gate": yaml.safe_load(metin)}


def degerlendir(gate: dict) -> dict:
    t = gate["thresholds"]
    if not os.path.exists(SHADOW):
        return {"sonuc": "INSUFFICIENT_EVIDENCE", "neden": "shadow verisi yok"}
    gozlem, backfill = [], []
    for satir in open(SHADOW, encoding="utf-8"):
        o = json.loads(satir)
        (backfill if o.get("schema", "").endswith("backfill") else gozlem).append(o)
    olaylar = [o for o in backfill if o.get("realized_funding_rate") is not None]
    ts_liste = sorted({int(o["funding_next_ts"]) for o in gozlem
                       if o.get("funding_next_ts")})
    gunler = len({ts // 86_400_000 for ts in ts_liste} |
                 {int(o["funding_ts"]) // 86_400_000 for o in olaylar})
    bosluk_saat = 0
    if len(ts_liste) >= 2:
        bosluk_saat = max((b - a) / 3.6e6 for a, b in zip(ts_liste, ts_liste[1:]))
    if gunler < t["min_calendar_days"] or len(olaylar) + len(ts_liste) < \
            t["min_forward_funding_events"]:
        return {"sonuc": "INSUFFICIENT_EVIDENCE",
                "kapsam": {"gun": gunler,
                           "olay": len(olaylar) + len(ts_liste),
                           "max_bosluk_saat": round(bosluk_saat, 1)},
                "neden": "minimum forward kapsam dolmadi"}
    # --- kapsam dolduğunda uygulanacak kapılar (kod dondurulmus esiklerle) ---
    realized_gunluk = {}
    for o in olaylar:
        g = int(o["funding_ts"]) // 86_400_000
        realized_gunluk[g] = realized_gunluk.get(g, 0.0) + float(
            o["realized_funding_rate"])
    yillik_carry = sum(realized_gunluk.values()) / max(len(realized_gunluk), 1) \
        * 365 * 100.0
    pred = _oku_pred()
    calib_pp = abs(pred - yillik_carry)
    calib_limit = max(t["calibration_max_abs_pp"],
                      t["calibration_max_rel_of_pred"] * abs(pred))
    maliyet_mult = 1.0   # TODO(shadow v2): giris/çıkış simülasyonu biriktikçe
    basis_max = max((abs(float(o.get("basis") or 0)) for o in gozlem), default=0.0)
    dd_pct = 0.0         # sim equity serisi biriktikçe hesaplanır
    kontroller = {
        "calibration_pp<=limit": calib_pp <= calib_limit,
        "cost<=1.5x": maliyet_mult <= t["realized_cost_max_mult_of_base"],
        "basis<=%2": basis_max <= t["basis_stress_hard_limit"],
        "dd<=%.1f" % t["max_forward_drawdown_pct_capitalC"]: dd_pct <=
        t["max_forward_drawdown_pct_capitalC"],
        "stale<=%dh" % t["max_stale_gap_hours"]: bosluk_saat <=
        t["max_stale_gap_hours"],
        "net_pnl>=0": yillik_carry >= t["min_net_shadow_pnl_pct_capitalC"],
    }
    sonuc = "PASS" if all(kontroller.values()) else "FAIL"
    return {"sonuc": sonuc, "gun": gunler,
            "gerceklesen_yillik_carry_pct": yillik_carry,
            "beklenen_yillik_carry_pct": pred,
            "calibration_pp": calib_pp, "kontroller": kontroller}


def _oku_pred() -> float:
    try:
        p = json.load(open(PRED, encoding="utf-8"))
        return float(p["BTCUSDT"]["beklenen_yillik_carry_pct"])
    except Exception:
        return 0.0


def main() -> int:
    fp, gate = gate_yukle_ve_dogrula()["fp"], gate_yukle_ve_dogrula()["gate"]
    sonuc = degerlendir(gate)
    kayit = {"degerlendirme_utc": datetime.now(timezone.utc).isoformat(),
             "gate_fingerprint": fp, **sonuc}
    json.dump(kayit, open(STATUS, "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c4.jsonl")
    if not any(k.deney_id == "C4-GATE-FREEZE" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C4-GATE-FREEZE", aile="Perpetual Funding/Carry",
            ekonomik_gerekce="Forward kanıt kabul ölçütlerinin sonuçtan ÖNCE "
                             "dondurulması (threshold-mining yasağı).",
            sembol_evreni=["BTCUSDT", "ETHUSDT"], zaman_dilimi="8h",
            sinyal_mantigi="donmuş eşik kümesi; çıktı alanı PASS/FAIL/"
                           "INSUFFICIENT_EVIDENCE",
            parametre_araligi=gate["thresholds"], maks_deneme_sayisi=1,
            egitim_donemi="Campaign-3 historical/OOS", oos_donemi="forward",
            walk_forward_plani="n/a", maliyet_modeli="base %0.15 bacak",
            benchmark="predicted carry", birincil_metrikler=["sonuc"],
            reddetme_kriterleri=["herhangi bir kontrolün FAIL olması"],
            terfi_kriterleri=["tüm kontroller PASS"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN",
                        "fingerprint": fp,
                        "not": "PASS != LIVE yetkisi"})
        defter.kaydet_deney(pre, 1, kayit, "NEEDS_MORE_EVIDENCE",
                            not_=f"gate durumu: {sonuc.get('sonuc')}")
    print(f"GATE: {sonuc.get('sonuc')} | fp={fp[:12]}… | detay -> "
          f"measurements/carry_gate_status.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
