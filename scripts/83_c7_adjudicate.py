"""V2 — CAMPAIGN-7: Plain Momentum Final Adjudication runner."""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

PPY = 365.0


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    k79 = _mod(r"C:\quant\scripts\79_c6_adjudicate.py", "k79d")
    m74 = _mod(r"C:\quant\scripts\74_pit_universe.py", "k74d")
    from quant.v2 import veri as vd
    H = k75_yukle(m74)

    tk = H["takvim"]
    n = len(tk)
    split = int(n * 0.6)
    out = {}

    # --- koşular (frozen) ---------------------------------------------------
    PLAIN = k79.ha_kosu(H, kontrol=True)
    RESID = k79.ha_kosu(H, kontrol=False)          # apples-to-apples
    EW = k79.ew_passive(H)
    P_x2 = k79.ha_kosu(H, kontrol=True, cf=0.30)
    P_x3 = k79.ha_kosu(H, kontrol=True, cf=0.45)
    P_delay = k79.ha_kosu(H, kontrol=True, delay=7)
    P_yari = k79.ha_kosu(H, kontrol=True, evren_yari=True)

    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    r_btc_full = k79.getiriler(btc.kapanis)

    def paket(kk):
        rr = kk["r"][split:]
        e = list(np.cumprod(1 + rr))
        sh, so = ol.sharpe_sortino(rr, PPY)
        beta, kor = ol.beta_korelasyon(rr, r_btc_full[split:][:len(rr)])
        yil = {}
        for i, t in enumerate(range(split, split + len(rr))):
            y = 1970 + int(tk[t]) // 86_400_000 // 365
            yil.setdefault(y, []).append(rr[i])
        yil_net = {y: float(np.prod(1 + np.array(v)) - 1) * 100
                   for y, v in sorted(yil.items())}
        return {
            "oos_cagr_pct": k79.cagr_safe(e),
            "oos_maxdd_pct": ol._maks_dusuk(e),
            "oos_sharpe": sh, "oos_sortino": so,
            "btc_beta": beta,
            "en_kotu_yil_pct": min(yil_net.values()) if yil_net else 0.0,
            "yil_net": {str(y): round(v, 1) for y, v in yil_net.items()},
            "turnover_ucret_pct": kk["ucret_pct"],
        }

    PL_o = paket(PLAIN)
    RS_o = paket(RESID)
    EW_o = paket(EW)

    # breakeven
    noktalar = [(1, PLAIN), (2, P_x2), (3, P_x3)]
    be = None
    for (m1, k1), (m2v, k2v) in zip(noktalar, noktalar[1:]):
        a_, b_ = paket(k1)["oos_cagr_pct"], paket(k2v)["oos_cagr_pct"]
        if a_ > 0 >= b_:
            be = round(m1 + a_ / (a_ - b_) * (m2v - m1), 2)
            break
    if be is None and paket(P_x3)["oos_cagr_pct"] > 0:
        be = ">=3"

    # konsantrasyon
    kv = PLAIN["kat_varlik"]
    poz_toplam = sum(v for v in kv.values() if v > 0)
    sirali = sorted(kv.values(), reverse=True)
    top1 = sirali[0] / poz_toplam * 100 if poz_toplam else 0
    top3 = sum(sirali[:3]) / poz_toplam * 100 if poz_toplam else 0
    h = np.sort(PLAIN["hafta"])[::-1]
    pos_h = h[h > 0]
    top10h = pos_h[:max(1, len(pos_h) // 10)].sum() / max(pos_h.sum(), 1e-9) \
        * 100 if len(pos_h) else 0.0
    eniyi = max(PL_o["yil_net"].values())
    enkotu = min(PL_o["yil_net"].values())

    # küçük sermaye
    kucuk = {}
    for kap in (75, 125, 250, 500, 1000):
        alinabilir = min(3, int(kap * 0.35 // 5))
        kucuk[kap] = {"varlik": alinabilir,
                      "nakit_drag_pct": round(max(0, 1 - alinabilir * .35) * 100, 1)}
    min_pratik = next((k for k, v in kucuk.items()
                       if v["varlik"] >= 2), None)

    # DD audit + RiskCore gölge simülasyonu
    eq_full = list(np.cumprod(1 + PLAIN["r"]))
    dd_i = int(np.argmax((np.maximum.accumulate(eq_full) -
                          np.array(eq_full)) /
                         np.maximum.accumulate(eq_full)))
    tepe = float(np.maximum.accumulate(eq_full)[dd_i])
    pencere_baslangic_tarihi = int(tk[max(0, dd_i - 180)])
    pencere_bitis_tarihi = int(tk[min(n - 1, dd_i + 90)])
    idx_dd_ayni = float((idx_dd(dd_i, EW["eq"])) * 100) if False else None
    riskcore_sim = riskcore_overlay(PLAIN["r"])
    dd_audit = {
        "dd_pencere_tarih_araligi_utc_ms": [pencere_baslangic_tarihi,
                                            pencere_bitis_tarihi],
        "ayni_donernde_EW_dd_pct": None,
        "riskcore_shadow": riskcore_sim,
        "not": ("RiskCore overlay AYRI simulasyondur; strateji getirisiyle "
                "karıştırılmaz"),
    }
    # aynı dönem EW dd
    ew_eq = np.array(EW["eq"])
    ew_dd = float(np.max((np.maximum.accumulate(
        ew_eq[dd_i - 180:min(n - 120, dd_i + 90)]) -
        ew_eq[dd_i - 180:min(n - 120, dd_i + 90)]) /
        np.maximum.accumulate(ew_eq[dd_i - 180:min(n - 120, dd_i + 90)]))) * 100
    dd_audit["ayni_donernde_EW_dd_pct"] = round(ew_dd, 1)

    # DSR — momentum ailesi birleşik trials = 11
    rr = PLAIN["r"][split:]
    dsr_p = k79.dsr(paket(PLAIN)["oos_sharpe"], len(rr), 11)

    redler = []
    if PL_o["oos_cagr_pct"] <= EW_o["oos_cagr_pct"]:
        redler.append("EW-passive altında")
    if PL_o["oos_cagr_pct"] <= 0:
        redler.append("OOS<=0")
    if top3 >= 50:
        redler.append("top3>=50%")
    if dsr_p >= 0.05:
        redler.append("DSR p>=0.05")
    if min_pratik is None:
        redler.append("min pratik sermaye tanımsız")
    sinif = "REJECTED" if redler else (
        "VALIDATED_FOR_SHADOW"
        if PL_o["oos_cagr_pct"] > 0 and not redler else "NEEDS_MORE_EVIDENCE")

    # ---- Carry relation diagnostics (sabit dağılımlar) ---------------------
    spec60 = importlib.util.spec_from_file_location(
        "k60z", r"C:\quant\scripts\60_v2_kampanya2.py")
    k60 = _mod(spec60.__dict__.get("__file__") or
               r"C:\quant\scripts\60_v2_kampanya2.py", "k60z") \
        if False else _mod(r"C:\quant\scripts\60_v2_kampanya2.py", "k60z")
    btc_p = vd.vadeli_yukle("BTCUSDT", "1d")
    fg, fo = vd.funding_gunluk_yukle("BTCUSDT")
    oc = vd.ortak_zaman_hizala([btc.zaman_ms, btc_p.zaman_ms, fg])
    sk = np.array([btc.kapanis[vd.zaman_indeksle(btc.zaman_ms, oc)[int(t)]]
                   for t in oc])
    pk = np.array([btc_p.kapanis[vd.zaman_indeksle(btc_p.zaman_ms, oc)[int(t)]]
                   for t in oc])
    ix = vd.zaman_indeksle(fg, oc)
    foc = np.array([fo[ix[int(t)]] if int(t) in ix else 0.0 for t in oc])
    maske = np.zeros(len(oc), dtype=bool)
    for t in range(1, len(oc)):
        p_ = foc[max(0, t - 30):t]
        if len(p_) >= 15:
            maske[t] = float(np.mean(p_)) > 0
    k75x = _mod(r"C:\\quant\\scripts\\75_c5_adjudicate.py", "k75f")
    carry = k60.carry_kosu2(k75x.BarSerisi_var(sk), k75x.BarSerisi_var(pk, "PERP"),
                            oc, foc, maske)
    r_car = np.diff(carry["equity_net"]) / np.array(carry["equity_net"][:-1])
    m = min(len(r_car), len(PLAIN["r"]))
    r_car = r_car[-m:]
    r_pln = PLAIN["r"][-m:]
    kor_carry = float(np.corrcoef(r_car, r_pln)[0, 1])
    karilar = {}
    for ad, wc in (("100/0", 1.0), ("75/25", 0.75), ("50/50", 0.5)):
        pf = ol.portfoy_istatistik(wc, 1 - wc, r_car, r_pln, PPY)
        karilar[ad] = {"cagr_pct": pf["cagr_pct"],
                       "maxdd_pct": pf["maks_dusuk_pct"],
                       "sharpe": pf["sharpe"]}
    solo_mom = ol.portfoy_istatistik(0.0, 1.0, r_car, r_pln, PPY)
    solo_car = ol.portfoy_istatistik(1.0, 0.0, r_car, r_pln, PPY)

    out = {
        "PLAIN": {**PL_o, "breakeven_x": be,
                  "konsantrasyon": {"top1": round(top1, 1),
                                    "top3": round(top3, 1),
                                    "top10_hafta": round(top10h, 1)},
                  "per_asset": {k: round(v, 1) for k, v in sorted(
                      kv.items(), key=lambda x: -x[1])},
                  "kucuk_sermaye": kucuk,
                  "MINIMUM_PRACTICAL_CAPITAL_USDT": min_pratik,
                  "dd_audit": dd_audit},
        "RESIDUAL_same_timeline": RS_o,
        "EW_PASSIVE": EW_o,
        "dsr_p_aile11": dsr_p,
        "red_nedenleri": redler,
        "carry_relation": {"kor": round(kor_carry, 3),
                           "dagilimlar": karilar,
                           "yalniz_momentum": solo_mom,
                           "yalniz_carry": solo_car},
    }

    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c7.jsonl")

    def pre(did):
        return pr.Preregistration(
            deney_id=did, aile="Cross-sectional momentum",
            ekonomik_gerekce="C6-plain-kontrolünün bağımsız adjudikasyonu.",
            sembol_evreni=list(H["seriler"]), zaman_dilimi="1d",
            sinyal_mantigi="L21 plain top3 capped-eq (82 sözleşmesi)",
            parametre_araligi={"L": 21}, maks_deneme_sayisi=2,
            egitim_donemi="PIT tam", oos_donemi="son %40 cold",
            walk_forward_plani="yıl", maliyet_modeli="%0.15 bacak",
            benchmark="BTC/EW/residual/cash", birincil_metrikler=["oos_vs_ew"],
            reddetme_kriterleri=["sözleşme"], terfi_kriterleri=["sözleşme"],
            ek_alanlar={"mandat": "CAPITAL_GROWTH"})

    defter.kaydet_deney(pre("C7-PLAIN-ADJUDICATION"), 2, out["PLAIN"],
                        sinif, not_=";".join(redler) or "kapılar geçildi")

    json.dump(out, open("measurements/campaign7.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False,
              default=str)
    print(f"PLAIN: {sinif} oos={PL_o['oos_cagr_pct']:.2f}% "
          f"(EW={EW_o['oos_cagr_pct']:.2f}%, RESID={RS_o['oos_cagr_pct']:.2f}%) "
          f"be={be} dsr={dsr_p:.4f} minKap={min_pratik}")
    print(f"carry-kor={kor_carry:.2f} dagilimlar={list(karilar)}")
    return 0


def k75_yukle(m74):
    spec = importlib.util.spec_from_file_location(
        "k75e", r"C:\quant\scripts\75_c5_adjudicate.py")
    k75 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k75)
    return k75.yukle_pit(m74)


def idx_dd(i, eq):
    eq = np.array(eq[:i + 1]) if i < len(eq) else np.array(eq)
    tepeler = np.maximum.accumulate(eq)
    return float(np.max((tepeler - eq) / tepeler))


def riskcore_overlay(r):
    """Deterministic Risk Core gölge simülasyonu: tepeiden -%40'ta nakde."""
    eq = [1.0]
    poz = True
    tepe = 1.0
    for x in r:
        if poz:
            gunluk = x
        else:
            gunluk = 0.0
        eq.append(eq[-1] * (1 + gunluk))
        tepe = max(tepe, eq[-1])
        if poz and (tepe - eq[-1]) / tepe >= 0.40:
            poz = False
    sh, _so = ol.sharpe_sortino(np.diff(np.array(eq)) /
                                np.array(eq[:-1]), PPY)
    return {"roce_total_pct": (eq[-1] - 1) * 100,
            "maxdd_pct": ol._maks_dusuk(eq), "sharpe": sh,
            "not": "-%40 kill-switch tetiklenince NAKIT; yeniden giris YOK "
                   "(deterministic S5)"}


if __name__ == "__main__":
    raise SystemExit(main())
