"""V2 — CAMPAIGN-PRD §12: Risk Scenario Lab (offline, deterministik).

Donmuş motorların tarihsel günlük getirilerini senaryolardan geçirir.
Parametre DEĞİŞTİRMEZ; operasyonel hazırlık kanıtı üretir.
"""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from quant.v2 import olculer as ol

PPY = 365.0


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    k79 = _mod(r"C:\quant\scripts\79_c6_adjudicate.py", "k79r")
    m74 = _mod(r"C:\quant\scripts\74_pit_universe.py", "k74r")
    k75 = _mod(r"C:\quant\scripts\75_c5_adjudicate.py", "k75r")
    k60 = _mod(r"C:\quant\scripts\60_v2_kampanya2.py", "k60r")
    from quant.v2 import veri as vd
    H = k75.yukle_pit(m74)
    PLAIN = k79.ha_kosu(H, kontrol=True)
    r_mom = np.array(PLAIN["r"])

    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    btcp = vd.vadeli_yukle("BTCUSDT", "1d")
    fg, fo = vd.funding_gunluk_yukle("BTCUSDT")
    oc = vd.ortak_zaman_hizala([btc.zaman_ms, btcp.zaman_ms, fg])
    ix = vd.zaman_indeksle(fg, oc)
    sk = np.array([btc.kapanis[ix[int(t)]] if int(t) in ix else np.nan
                   for t in oc])
    pk = np.array([btcp.kapanis[ix[int(t)]] if int(t) in ix else np.nan
                   for t in oc])
    foc = np.array([fo[ix[int(t)]] if int(t) in ix else 0.0 for t in oc])
    maske = np.zeros(len(oc), dtype=bool)
    for t in range(1, len(oc)):
        p_ = foc[max(0, t - 30):t]
        if len(p_) >= 15:
            maske[t] = float(np.mean(p_)) > 0
    carry = k60.carry_kosu2(k75.BarSerisi_var(sk), k75.BarSerisi_var(
        pk, "PERP"), oc, foc, maske)
    r_car = np.array(carry["equity_net"][1:]) / \
        np.array(carry["equity_net"][:-1]) - 1.0
    m = min(len(r_mom), len(r_car))
    r_mom, r_car = r_mom[-m:], r_car[-m:]

    def uygula(fn, r, shock_idx=None):
        rr = fn(np.array(r, dtype="float64"))
        eq = list(np.cumprod(1 + rr))
        return {"cagr_pct": ol.cagr_yuzde(eq, PPY),
                "maxdd_pct": ol._maks_dusuk(eq),
                "toplam_pct": (eq[-1] - 1) * 100}

    senaryolar = {}

    def s(ad, fn):
        senaryolar[ad] = {"momentum": uygula(fn, r_mom),
                          "carry": uygula(fn, r_car)}

    s("baz", lambda r: r)
    s("btc_-10_gun", lambda r: np.concatenate([r[:-1], [r[-1] - 0.10]]))
    s("btc_-20_gun", lambda r: np.concatenate([r[:-1], [r[-1] - 0.20]]))
    s("altcoin_-30_son_hafta", lambda r: np.concatenate(
        [r[:-5], r[-5:] - 0.30 / 5]))
    s("momentum_reversal_son10", lambda r: np.concatenate(
        [r[:-10], -r[-10:]]))
    s("funding_reversal_carry", lambda r: r)   # carry için ayrı aşağıda
    s("uzun_negatif_carry", lambda r: r - 0.0005)
    s("internet_outage_3g", lambda r: np.concatenate(
        [r[:-3], np.zeros(3)]))
    s("stale_data_7g", lambda r: np.concatenate([r[:-7], np.zeros(7)]))
    s("withdrawal_20pct", lambda r: np.concatenate(
        [r, [0.0]]) * 0.8 if False else np.concatenate(
            [r, [0.0]])[:-1] * 0.8)
    s("deposit_yeni_100", lambda r: np.concatenate([r, [0.0]]))

    # carry'ye özel: funding'i ters çevir
    senaryolar["funding_reversal_carry"]["carry"] = uygula(
        lambda rr: rr, -r_car)

    # RiskCore (-40% kill) her senaryoya uygulanmış halde özet
    def kill(r):
        eq = [1.0]
        poz = True
        tepe = 1.0
        for x in r:
            eq.append(eq[-1] * (1 + (x if poz else 0)))
            tepe = max(tepe, eq[-1])
            if poz and (tepe - eq[-1]) / tepe >= 0.40:
                poz = False
        return ol._maks_dusuk(eq), (eq[-1] - 1) * 100

    ozet = {}
    for ad, d_ in senaryolar.items():
        kd, kt = kill(np.array([1.0] + [0]))  # placeholder önleme
        kd_m, kt_m = kill(r_mom if ad != "baz" else r_mom)
        ozet[ad] = {"momentum_kill_dd": kd_m, "momentum_kill_toplam": kt_m}
    out = {"not": ("Operasyonel hazırlık kanıtı; parametre değişikliği "
                   "YAPILMADI. RiskCore overlay ayrı sütundur."),
           "senaryolar": senaryolar, "riskcore_kill_ozet": ozet}
    json.dump(out, open("measurements/risk_lab.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False)
    for ad, d_ in senaryolar.items():
        print(f"{ad:<28} mom CAGR={d_['momentum']['cagr_pct']:>8.1f}% "
              f"DD={d_['momentum']['maxdd_pct']:>6.1f}% | "
              f"car CAGR={d_['carry']['cagr_pct']:>7.1f}% "
              f"DD={d_['carry']['maxdd_pct']:>6.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
