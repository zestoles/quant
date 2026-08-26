"""V2 — CARRY FORWARD GATE değerlendirici (Campaign-4 Part A).

Gate YAML'ı fingerprint ile bütünlük denetlenir; forward shadow verisi
kapıda değerlendirilir ve YALNIZCA PASS / FAIL / INSUFFICIENT_EVIDENCE
üretir. Threshold'a dokunulursa fingerprint uyuşmaz → çalışma REDDEDİLİR.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from datetime import datetime, timezone

import numpy as np
import yaml

from quant.v2 import prereg as pr
from quant.v2 import ledger as lg
from quant.v2 import yurutme as yur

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


GUN_MS = 86_400_000
SERMAYE_C = 1.40            # 1.0 spot + 0.30 perp marj + 0.10 rezerv
PERP_MARJ_C = 0.30
TABAN_BACAK = 0.0015        # %0.10 taker + %0.05 kayma (donmuş maliyet modeli)
REPLAY = r"C:\quant\scripts\109_carry_forward_replay.py"


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _satirlar():
    gozlem, backfill = [], []
    for satir in open(SHADOW, encoding="utf-8"):
        s = satir.strip()
        if not s:
            continue
        o = json.loads(s)
        (backfill if o.get("schema", "").endswith("backfill")
         else gozlem).append(o)
    return gozlem, backfill


def _funding_olaylari(gozlem, backfill) -> dict:
    """Gözlenen funding olayları, ÇAKIŞMASIZ.

    Eski kod `len(olaylar) + len(ts_liste)` topluyordu: aynı 8 saatlik funding
    olayı hem ileriye dönük (`funding_next_ts`) hem geriye dönük (`funding_ts`)
    görüldüğünde İKİ KEZ sayılıyordu — 90 olaylık eşik ~45 gerçek olayla
    doluyordu. Artık olaylar takas zaman damgasına göre tekilleştirilir.
    """
    olay = {}
    for o in backfill:
        if o.get("realized_funding_rate") is not None:
            olay[int(o["funding_ts"])] = float(o["realized_funding_rate"])
    for o in gozlem:
        ts = o.get("funding_next_ts")
        if ts is not None:
            olay.setdefault(int(ts), None)      # gerçekleşen varsa ezilmez
    return olay


def degerlendir(gate: dict) -> dict:
    t = gate["thresholds"]
    if not os.path.exists(SHADOW):
        return {"sonuc": "INSUFFICIENT_EVIDENCE", "neden": "shadow verisi yok"}
    gozlem, backfill = _satirlar()
    olay = _funding_olaylari(gozlem, backfill)

    simdi_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    # Takvim kapsamı yalnızca GEÇMİŞ olaylardan sayılır. Eski kod
    # `funding_next_ts`'i de sayıyordu; o GELECEK bir zaman damgasıdır ve
    # kapsamı yapay olarak şişiriyordu.
    gecmis = [ts for ts in olay if ts <= simdi_ms]
    gunler = len({ts // GUN_MS for ts in gecmis})
    ts_sirali = sorted(gecmis)
    bosluk_saat = max(((b - a) / 3.6e6
                       for a, b in zip(ts_sirali, ts_sirali[1:])), default=0.0)

    # Shadow verisiyle ÖLÇÜLEMEYEN donmuş eşik. Sessizce atlanamaz (K1);
    # ölçülemeyen eşik varken statü PASS olamaz.
    # Fill gerektiren eşikler YÜRÜTME KANITINDAN türetilir (testnet ledger).
    yd = yur.durum()
    olculemeyen = {}
    if not yd["mutabakat"]["gecerli"]:
        olculemeyen["recon_abs_error_tol_per_event"] = (
            yd["mutabakat"].get("neden") or "mutabakat kaydı yok")
    if not yd["maliyet"]["gecerli"]:
        olculemeyen["realized_cost_max_mult_of_base"] = (
            yd["maliyet"].get("neden") or "maliyet kalibrasyonu yok")

    if gunler < t["min_calendar_days"] or \
            len(gecmis) < t["min_forward_funding_events"]:
        return {"sonuc": "INSUFFICIENT_EVIDENCE",
                "kapsam": {"gun": gunler, "olay": len(gecmis),
                           "gerekli_gun": t["min_calendar_days"],
                           "gerekli_olay": t["min_forward_funding_events"],
                           "max_bosluk_saat": round(bosluk_saat, 1)},
                "olculemeyen_esikler": olculemeyen,
                "neden": "minimum forward kapsam dolmadi"}

    if bosluk_saat > t["max_stale_gap_hours"]:
        return {"sonuc": "INSUFFICIENT_EVIDENCE",
                "kapsam": {"gun": gunler, "olay": len(gecmis),
                           "max_bosluk_saat": round(bosluk_saat, 1),
                           "izin_verilen": t["max_stale_gap_hours"]},
                "olculemeyen_esikler": olculemeyen,
                "neden": "gozlem boslugu esigi asti"}

    # --- forward ekonomisi: DONMUŞ MOTORU ileri pencerede koştur ----------
    # Eski kod bunu shadow satırlarından türetmeye çalışıyor, başaramayınca
    # `maliyet_mult = 1.0` ve `dd_pct = 0.0` sabitleriyle iki eşiği OTOMATİK
    # GEÇİRİYORDU. Artık gerçek günlük serilerle motorun kendi kodu koşuyor.
    import ccxt
    k109 = _mod(REPLAY, "k109_gate")
    ex_s = ccxt.binance({"enableRateLimit": True})
    ex_p = ccxt.binanceusdm({"enableRateLimit": True})
    pencere_bas = min(gecmis) if gecmis else simdi_ms
    replaylar, olgun = {}, True
    for sym in ("BTCUSDT", "ETHUSDT"):
        r = k109.replay(sym, pencere_bas, ex_s, ex_p)
        replaylar[sym] = r
        if not (r or {}).get("olgun"):
            olgun = False
    if not olgun:
        return {"sonuc": "INSUFFICIENT_EVIDENCE",
                "kapsam": {"gun": gunler, "olay": len(gecmis)},
                "replay": replaylar,
                "olculemeyen_esikler": olculemeyen,
                "neden": "forward penceresinde kapanmis gun yetersiz"}

    net_notional = float(np.mean([r["net_getiri_notional_pct"]
                                  for r in replaylar.values()]))
    dd_pct_notional = float(max(r["forward_dd_pct"]
                                for r in replaylar.values()))
    pencere_gun = int(min(r["pencere_gun"] for r in replaylar.values()))

    net_pnl_pct_C = net_notional / SERMAYE_C
    dd_pct_C = dd_pct_notional / SERMAYE_C
    roce_yillik_pct_C = net_pnl_pct_C * 365.0 / max(pencere_gun, 1)

    pred = _oku_pred()
    calib_pp = abs(pred - roce_yillik_pct_C * SERMAYE_C)
    calib_limit = max(t["calibration_max_abs_pp"],
                      t["calibration_max_rel_of_pred"] * abs(pred))

    # --- maliyet: gerçek fill yok, ama GÖZLENEN SPREAD ölçülebilir --------
    # `realized_cost` fill gerektirir; yerine piyasa yarı-spread'i + komisyon
    # donmuş taban maliyetle kıyaslanır. Bu bir VEKİLDİR, öyle etiketlenir.
    spreadler = []
    for o in gozlem:
        try:
            for bid, ask in ((o["spot_bid"], o["spot_ask"]),
                             (o["perp_bid"], o["perp_ask"])):
                orta = (float(bid) + float(ask)) / 2.0
                if orta > 0:
                    spreadler.append((float(ask) - float(bid)) / 2.0 / orta)
        except (KeyError, TypeError, ValueError):
            continue
    if spreadler:
        gozlenen_bacak = 0.0010 + float(np.mean(spreadler))
        maliyet_mult = gozlenen_bacak / TABAN_BACAK
    else:
        gozlenen_bacak = maliyet_mult = None

    basis_max = max((abs(float(o.get("basis_mid", o.get("basis")) or 0))
                     for o in gozlem), default=0.0)

    # --- yapısal (sermaye modelinden türer, veriye bağlı değil) -----------
    marj_kullanim = 1.0 / PERP_MARJ_C
    serbest_tampon_frac = (SERMAYE_C - 1.0 - PERP_MARJ_C) / SERMAYE_C

    kontroller = {
        "net_pnl_C>=esik": net_pnl_pct_C >= t["min_net_shadow_pnl_pct_capitalC"],
        "roce_C>=esik": roce_yillik_pct_C >= t["min_annualized_roce_pct_capitalC"],
        "calibration_pp<=limit": calib_pp <= calib_limit,
        "cost<=1.5x_taban": (None if maliyet_mult is None else
                             maliyet_mult <= t["realized_cost_max_mult_of_base"]),
        "basis<=%2": basis_max <= t["basis_stress_hard_limit"],
        "dd_C<=esik": dd_pct_C <= t["max_forward_drawdown_pct_capitalC"],
        "stale<=esik": bosluk_saat <= t["max_stale_gap_hours"],
        "marj_kullanim<=esik": marj_kullanim <= t["max_margin_utilization_x"],
        "serbest_tampon>=esik":
            serbest_tampon_frac >= t["min_free_margin_buffer_frac_C"],
    }
    basarisiz = [k for k, v in kontroller.items() if v is False]
    olculemez = [k for k, v in kontroller.items() if v is None]

    if basarisiz:
        sonuc = "FAIL"
    elif olculemez or olculemeyen:
        sonuc = "INSUFFICIENT_EVIDENCE"
    else:
        sonuc = "PASS"
    return {"sonuc": sonuc, "gun": gunler, "olay": len(gecmis),
            "pencere_gun": pencere_gun,
            "net_pnl_pct_capitalC": net_pnl_pct_C,
            "roce_yillik_pct_capitalC": roce_yillik_pct_C,
            "forward_dd_pct_capitalC": dd_pct_C,
            "beklenen_yillik_carry_pct": pred,
            "calibration_pp": calib_pp,
            "gozlenen_bacak_maliyet": gozlenen_bacak,
            "maliyet_mult_vekil": maliyet_mult,
            "maliyet_notu": "VEKIL: gercek fill yok; taker + gozlenen yari-spread",
            "basis_max": basis_max,
            "marj_kullanim_x": marj_kullanim,
            "serbest_tampon_frac_C": serbest_tampon_frac,
            "max_bosluk_saat": round(bosluk_saat, 1),
            "replay": replaylar,
            "kontroller": kontroller,
            "basarisiz_kontroller": basarisiz,
            "olculemeyen_kontroller": olculemez,
            "olculemeyen_esikler": olculemeyen}


def _oku_pred() -> float:
    """Kalibrasyon referansı: C3'ün beklediği yıllık carry.

    Eskiden herhangi bir hatada sessizce 0.0 dönüyordu; o durumda kalibrasyon
    kontrolü "gerçekleşen carry sıfıra 3 puan yakın mı" gibi tamamen başka bir
    teste dönüşüyordu. Artık okunamıyorsa bu AÇIKÇA bildirilir.
    """
    p = json.load(open(PRED, encoding="utf-8"))
    return float(p["BTCUSDT"]["beklenen_yillik_carry_pct"])


def main() -> int:
    yuklenen = gate_yukle_ve_dogrula()   # tek kez: eskiden iki kez çağrılıyordu
    fp, gate = yuklenen["fp"], yuklenen["gate"]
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
