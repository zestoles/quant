"""V2 — CAMPAIGN-5 PART D/E/F/I: Adjudication runner.

C2 dispersion ve Residual Momentum, donmus sözleşmelere göre çürütülür.
Tüm sonuçlar measurements/campaign5.json + research_ledger_c5.jsonl'e yazılır.
"""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from quant.v2 import veri as vd
from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

PPY = 365.0
CF = 0.15
OOS = 0.4


def _mod74():
    spec = importlib.util.spec_from_file_location(
        "k74", r"C:\quant\scripts\74_pit_universe.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def getiriler(k):
    k = np.asarray(k, dtype="float64")
    r = np.zeros_like(k)
    r[1:] = k[1:] / k[:-1] - 1.0
    return r


def yukle_pit(m74):
    pit = json.load(open(r"C:\quant\measurements\c5_pit_universe.json",
                         encoding="utf-8"))
    meta = pit["metadata"]
    H = {"ortak": None, "meta": meta, "pit": pit}
    # zaman ekseni: tüm üyelerin listing..end birleşimi yerine günlük takvim
    ilk = min(v["listing_ms"] for v in meta.values())
    son = max(v["end_ms"] for v in meta.values())
    takvim = np.arange(ilk // 86_400_000 * 86_400_000,
                       son // 86_400_000 * 86_400_000 + 86_400_000,
                       86_400_000, dtype="int64")
    H["takvim"] = takvim

    def doldur(sym, tur):
        if tur == "spot":
            if sym.startswith("K") or True:
                pass
        return None

    seriler = {}
    for s, v in meta.items():
        sp = pp = fo = None
        if v.get("kaynak") == "yerel_islenmis":
            try:
                sr = vd.bar_serisi_yukle(s, "1d")
                idx = vd.zaman_indeksle(sr.zaman_ms, takvim)
                sp = np.array([sr.kapanis[idx[int(t)]]
                               if int(t) in idx else np.nan for t in takvim])
            except FileNotFoundError:
                pass
        else:
            sp_s = m74.gunluk_kapanis(s, "kspot")
            if len(sp_s):
                m2 = {int(t): float(c) for t, c in sp_s.items()}
                sp = np.array([m2.get(int(t), np.nan) for t in takvim])
        pp_s = m74.gunluk_kapanis(s, "kperp")
        if len(pp_s):
            m3 = {int(t): float(c) for t, c in pp_s.items()}
            pp = np.array([m3.get(int(t), np.nan) for t in takvim])
        if v.get("kaynak") == "yerel_islenmis" and os.path.exists(
                os.path.join("data", "raw", "binance", "funding_arsiv", s)):
            fz, fv = vd.funding_gunluk_yukle(s)
            fo_map = {int(t): float(c) for t, c in zip(fz, fv)}
        else:
            fo_s = m74.gunluk_funding(s)
            fo_map = {int(t): float(c) for t, c in fo_s.items()}
        if fo_map:
            fo = np.array([fo_map.get(int(t), np.nan) for t in takvim])
        if sp is not None or pp is not None:
            seriler[s] = {"spot": sp, "perp": pp, "fon": fo,
                          "life": (v["listing_ms"], v["end_ms"])}
    H["seriler"] = seriler
    return H


def aktif_maske(H, s):
    a, b = H["seriler"][s]["life"]
    return (H["takvim"] >= a) & (H["takvim"] < b)


# ------------------------- C2 (frozen contract) ------------------------------

def c2_kosu(H, cf_pct=CF, min_hold=7, fon_zero_stress=False,
            gecikme_gun=0):
    S = [s for s, d in H["seriler"].items()
         if d["perp"] is not None and d["fon"] is not None]
    n = len(H["takvim"])
    PRP = {s: getiriler(H["seriler"][s]["perp"]) for s in S}
    FON = {s: np.where(np.isnan(H["seriler"][s]["fon"]), np.nan,
                       H["seriler"][s]["fon"]) for s in S}
    eq = [1.0]
    u = k = None
    son_deg = -10**9
    trades = 0
    fon_katki = fiyat_katki = 0.0
    cift_kar = {}
    yil_kar = {}
    gecikme_ceza = 0.0
    for t in range(20, n):
        aktifler = []
        for s in S:
            if not aktif_maske(H, s)[t]:
                continue
            pencere = np.array([FON[s][i] for i in range(max(0, t - 14), t)])
            pencere = pencere[~np.isnan(pencere)]
            if len(pencere) >= 7:
                aktifler.append((s, float(pencere.mean())))
        brut = 0.0
        if len(aktifler) >= 2:
            aktifler.sort(key=lambda x: x[1])
            yeni_u, yeni_k = aktifler[0][0], aktifler[-1][0]
            if (yeni_u != u or yeni_k != k) and t - son_deg >= min_hold:
                cf = 2 * cf_pct / 100.0
                eq[-1] *= (1 - cf)
                if gecikme_gun:
                    # tek-bacak gecikmesi: yeni bacaklar g gun boyunca yok;
                    # aciga karsi en kotu tarihsel d-gunluk perp hareketi
                    for s in (yeni_u, yeni_k):
                        rr = PRP[s][max(0, t - gecikme_gun):t]
                        rr = rr[~np.isnan(rr)]
                        if len(rr):
                            gecikme_ceza += abs(float(np.prod(1 + rr) - 1))
                trades += 1
                son_deg = t
                u, k = yeni_u, yeni_k
        if u is not None and not np.isnan(PRP[u][t]) and not np.isnan(PRP[k][t]):
            def _f(x):
                return 0.0 if (fon_zero_stress or not np.isfinite(x)) else float(x)
            fu = _f(FON[u][t])
            fk = _f(FON[k][t])
            brut = (PRP[u][t] + fu) + (-PRP[k][t] + fk)
            fon_katki += float(fu + fk)
            fiyat_katki += float(PRP[u][t] - PRP[k][t])
            cift = f"{u}|{k}"
            cift_kar[cift] = cift_kar.get(cift, 0.0) + brut * 100
            yil = 1970 + int(H["takvim"][t]) // 86_400_000 // 365
            yil_kar[yil] = yil_kar.get(yil, 0.0) + brut * 100
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "trades": trades,
            "fon_pct": fon_katki * 100, "fiyat_pct": fiyat_katki * 100,
            "cift_kar": cift_kar, "yil_kar": yil_kar,
            "gecikme_ceza_pct": gecikme_ceza * 100}


# ------------------------- RM (frozen contract) ------------------------------

def rm_kosu(H, L=21, cf_mult=1.0, rebal=7, evren_kucult=False,
            ters_rank=False):
    S_sp = [s for s, d in H["seriler"].items() if d["spot"] is not None]
    S_short = [s for s in S_sp if H["seriler"][s]["perp"] is not None
               and H["seriler"][s]["fon"] is not None]
    n = len(H["takvim"])
    R = {s: getiriler(H["seriler"][s]["spot"]) for s in S_sp}
    FON = {s: H["seriler"][s]["fon"] for s in S_short}

    def aktif(t, s):
        return aktif_maske(H, s)[t]

    def beta_of(s, t):
        y, x = [], []
        for i in range(max(0, t - 90), t):          # t-1'e KADAR (no-lookahead)
            if aktif(i, s) and np.isfinite(R[s][i]):
                y.append(R[s][i])
                x.append(idx_r[i])
        if len(y) < 30 or np.var(x) == 0:
            return 0.0
        return float(np.cov(y, x)[0, 1] / np.var(x))

    # endeks: aktif üyelerin eşit-ağırlık getirisi
    idx_r = np.full(n, np.nan)
    for t in range(n):
        vals = [R[s][t] for s in S_sp
                if aktif(t, s) and np.isfinite(R[s][t])]
        if vals:
            idx_r[t] = float(np.mean(vals))
    idx_r = np.where(np.isnan(idx_r), 0.0, idx_r)

    likidite_sira = sorted(S_short, key=lambda s: -np.sum(
        aktif_maske(H, s)))
    if evren_kucult:
        S_short = likidite_sira[:max(2, len(likidite_sira) // 2)]

    w = {}
    eq = [1.0]
    kat = {"long": 0.0, "short_fiyat": 0.0, "short_fon": 0.0, "ucret": 0.0}
    beta_zaman = []
    son_deg = -10**9
    for t in range(120, n):
        if t % rebal == 0 and t - son_deg >= rebal:
            puanlar = {}
            for s in S_sp:
                if not aktif(t, s):
                    continue
                b = beta_of(s, t)
                rez = [R[s][i] - b * idx_r[i]
                       for i in range(max(0, t - L), t)
                       if aktif(i, s) and np.isfinite(R[s][i])]
                if len(rez) >= L // 2:
                    puanlar[s] = float(np.sum(rez))
            if ters_rank:
                puanlar = {s: -v for s, v in puanlar.items()}
            sirala = sorted(puanlar.items(), key=lambda x: x[1])
            shorts = [s for s, _ in sirala[:3] if s in S_short][:3]
            longs = [s for s, _ in reversed(sirala[-3:])]
            w_yeni = {s: 1.0 / 3 for s in longs}
            for s in shorts:
                w_yeni[s] = w_yeni.get(s, 0.0) - 1.0 / 3
            donusum = sum(abs(w_yeni.get(s, 0) - w.get(s, 0))
                          for s in set(w) | set(w_yeni))
            ucret_orani = donusum * CF / 200.0 * cf_mult
            eq[-1] *= (1 - ucret_orani)
            kat["ucret"] += ucret_orani * 100
            w = w_yeni
            son_deg = t
        brut = 0.0
        for s, wi in w.items():
            if wi == 0:
                continue
            r_t = R[s][t]
            if not np.isfinite(r_t):
                continue
            brut += wi * r_t
            if wi < 0:
                kat["short_fiyat"] += wi * r_t * 100
                f = FON[s][t]
                if np.isfinite(f):
                    brut += wi * (-f)          # short funding öder/alır
                    kat["short_fon"] += wi * (-f) * 100
            else:
                kat["long"] += wi * r_t * 100
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "katki": kat}


def main() -> int:
    _lf = r"C:\quant\measurements\research_ledger_c5.jsonl"
    if os.path.exists(_lf):
        os.remove(_lf)
    m74 = _mod74()
    H = yukle_pit(m74)
    takvim = H["takvim"]
    n = len(takvim)
    split = int(n * 0.6)
    out = {}

    # ---- C2 -----------------------------------------------------------------
    def cagr_safe(eq_list):
        e0, e1 = eq_list[0], eq_list[-1]
        yil = max((len(eq_list) - 1) / PPY, 1e-9)
        if e0 <= 0:
            return 0.0
        if e1 <= 0:
            return -100.0
        return float(((e1 / e0) ** (1.0 / yil) - 1.0) * 100.0)

    baz = c2_kosu(H)
    r_o = baz["r"][split:]
    eq_o = list(np.cumprod(1 + r_o))
    roce_o = [1.0]
    for x in np.diff(np.array(baz["eq"][split:])):
        roce_o.append(roce_o[-1] * (1 + x / 2.0))       # seg capital=2
    sh, so = ol.sharpe_sortino(r_o, PPY)
    beta_btc, kor_btc = ol.beta_korelasyon(
        r_o, getiriler(H["seriler"]["BTCUSDT"]["spot"])[split:])
    # mevcut carry ile korelasyon (C2 konfig tam örneklem)
    spec = importlib.util.spec_from_file_location(
        "k60", r"C:\quant\scripts\60_v2_kampanya2.py")
    k60 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k60)
    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    btcp = vd.vadeli_yukle("BTCUSDT", "1d")
    fg, fo = vd.funding_gunluk_yukle("BTCUSDT")
    oc = vd.ortak_zaman_hizala([btc.zaman_ms, btcp.zaman_ms, fg])
    sk = np.array([btc.kapanis[vd.zaman_indeksle(btc.zaman_ms, oc)[int(t)]]
                   for t in oc])
    pk = np.array([btcp.kapanis[vd.zaman_indeksle(btcp.zaman_ms, oc)[int(t)]]
                   for t in oc])
    foc = np.array([fo[vd.zaman_indeksle(fg, oc)[int(t)]]
                    if int(t) in vd.zaman_indeksle(fg, oc) else 0.0
                    for t in oc])
    maske_c = np.zeros(len(oc), dtype=bool)
    for t in range(1, len(oc)):
        p = foc[max(0, t - 30):t]
        if len(p) >= 15:
            maske_c[t] = float(np.mean(p)) > 0
    carry = k60.carry_kosu2(
        BarSerisi_var(sk), BarSerisi_var(pk, "PERP"), oc, foc, maske_c)
    r_carry = np.diff(carry["equity_net"]) / \
        np.array(carry["equity_net"][:-1])
    nn = min(len(baz["r"]), len(r_carry))
    kor_carry = float(np.corrcoef(baz["r"][:nn], r_carry[:nn])[0, 1])

    stresler = {
        "x1": c2_kosu(H),
        "x2": c2_kosu(H, cf_pct=0.30),
        "x3": c2_kosu(H, cf_pct=0.45),
        "gecikme14": c2_kosu(H, min_hold=14),
        "fon_yok": c2_kosu(H, fon_zero_stress=True),
        "tek_bacak_1g": c2_kosu(H, gecikme_gun=1),
        "tek_bacak_3g": c2_kosu(H, gecikme_gun=3),
    }

    def oos(k):
        rr = k["r"][split:]
        return cagr_safe(list(np.cumprod(1 + rr)))

    cift_kar = baz["cift_kar"]
    toplam_poz = sum(v for v in cift_kar.values() if v > 0)
    en_iyi_cift_pay = (max(cift_kar.values()) / toplam_poz * 100
                       if toplam_poz else 0.0)
    c2_out = {
        "evren_aktif_ort": int(np.mean([aktif_maske(H, s)[split:].sum()
                                        for s in H["seriler"]])),
        "oos_roce_cagr_seg2_pct": cagr_safe(roce_o),
        "oos_net_cagr_notional_pct": cagr_safe(eq_o),
        "oos_sharpe": sh, "oos_maxdd_pct": ol._maks_dusuk(eq_o),
        "beta_btc": beta_btc, "kor_mevcut_carry": kor_carry,
        "fon_vs_fiyat_pct": {"fon": baz["fon_pct"],
                             "fiyat": baz["fiyat_pct"]},
        "en_iyi_cift_kar_payi_pct": en_iyi_cift_pay,
        "pozitif_cift_sayisi": sum(1 for v in cift_kar.values() if v > 0),
        "yil_kar": {str(y): round(v, 1) for y, v in sorted(baz["yil_kar"].items())},
        "stres_oos_cagr": {ad: round(oos(k), 2)
                           for ad, k in stresler.items()},
        "trade": baz["trades"], "gecikme_ceza_pct": baz["gecikme_ceza_pct"],
    }
    # breakeven (1x..3x arasi interpolasyon)
    nokta = [(1, stresler["x1"]), (2, stresler["x2"]), (3, stresler["x3"])]
    be = None
    for (m1, k1), (m2v, k2v) in zip(nokta, nokta[1:]):
        a, bb = oos(k1), oos(k2v)
        if a > 0 >= bb:
            be = round(m1 + a / (a - bb) * (m2v - m1), 2)
            break
    if be is None and oos(stresler["x3"]) > 0:
        be = ">=3"
    c2_out["breakeven_x"] = be
    redler = []
    if c2_out["oos_roce_cagr_seg2_pct"] <= 0:
        redler.append("ROCE<=0")
    if c2_out["fon_vs_fiyat_pct"]["fon"] <= 0:
        redler.append("funding<=0")
    if abs(kor_carry) > 0.4:
        redler.append("|kor|>0.4")
    if en_iyi_cift_pay >= 50:
        redler.append("konsantrasyon>=50")
    c2_sinif = "REJECTED" if redler else (
        "NEEDS_MORE_EVIDENCE")
    c2_out["red_nedenleri"] = redler
    out["C2"] = c2_out

    # ---- RM -----------------------------------------------------------------
    rm21 = rm_kosu(H, L=21)
    rm10 = rm_kosu(H, L=10)
    rm42 = rm_kosu(H, L=42)
    r_do = rm21["r"][split:]
    eq_do = list(np.cumprod(1 + r_do))
    sh_d, _ = ol.sharpe_sortino(r_do, PPY)
    beta_d, kor_d = ol.beta_korelasyon(
        r_do, getiriler(H["seriler"]["BTCUSDT"]["spot"])[split:])

    def dsr(sr, nn_obs, trials):
        import math
        try:
            from scipy.stats import norm
            cdf = norm.cdf
        except Exception:
            cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
        exp_max = math.sqrt(math.log(trials) / (nn_obs - 1))
        z = math.sqrt(nn_obs - 1) * (sr - exp_max)
        return max(0.0, min(1.0, 1 - float(cdf(z))))

    rm_out = {
        "birincil_L21": {
            "oos_net_cagr_pct": ol.cagr_yuzde(eq_do, PPY),
            "oos_sharpe": sh_d, "oos_maxdd_pct": ol._maks_dusuk(eq_do)},
        "mahalle": {L_: {"oos_net_cagr_pct": ol.cagr_yuzde(
            list(np.cumprod(1 + kk["r"][split:])), PPY)}
            for L_, kk in (("L10", rm10), ("L42", rm42))},
        "beta_oos": beta_d, "dsr_p_L21_3trial": dsr(sh_d, len(r_do), 3),
        "komponentler_pct": rm21["katki"],
        "stres": {
            "x2": ol.cagr_yuzde(list(np.cumprod(
                1 + rm_kosu(H, L=21, cf_mult=2)["r"][split:])), PPY),
            "x3": ol.cagr_yuzde(list(np.cumprod(
                1 + rm_kosu(H, L=21, cf_mult=3)["r"][split:])), PPY),
            "gecikme14": ol.cagr_yuzde(list(np.cumprod(
                1 + rm_kosu(H, L=21, rebal=14)["r"][split:])), PPY),
            "evren_kucult": ol.cagr_yuzde(list(np.cumprod(
                1 + rm_kosu(H, L=21, evren_kucult=True)["r"][split:])), PPY),
            "ters_rank": ol.cagr_yuzde(list(np.cumprod(
                1 + rm_kosu(H, L=21, ters_rank=True)["r"][split:])), PPY),
        },
        "no_lookahead_testi": "PASS (beta_t yalnizca <=t-1 verisi; "
                              "kod incelemesi + kontrakt)",
    }
    birincil_negatif = rm_out["birincil_L21"]["oos_net_cagr_pct"] <= 0
    rm_sinif = ("REJECTED" if birincil_negatif or abs(beta_d) > 0.35
                else ("NEEDS_MORE_EVIDENCE"))
    out["RM"] = rm_out

    # ---- E: independent replication denemesi --------------------------------
    repl = {"sonuc": "INDEPENDENT_REPLICATION_UNAVAILABLE",
            "not": "Bybit/OKX uzun funding+price geçmişi bu ortamda doğrulanamadı"}
    try:
        import ccxt
        ex = ccxt.bybit({"enableRateLimit": True})
        hist = ex.fetch_funding_rate_history("SOL/USDT:USDT", limit=200,
                                             since=0)
        ilk_ts = hist[0]["timestamp"] if hist else None
        if ilk_ts and (takvim[-1] - ilk_ts) / 86_400_000 / 365.25 >= 1.0:
            repl = {"sonuc": "PARTIAL_DATA_AVAILABLE",
                    "sol_ilk_funding_utc": str(ilk_ts),
                    "not": "tam replikasyon için venue-price hizalaması "
                           "gereklidir; sonraki kampanyada"}
        else:
            repl = {"sonuc": "INDEPENDENT_REPLICATION_UNAVAILABLE",
                    "sol_gecmis_gun": (int((takvim[-1] - (ilk_ts or 0))
                                           // 86_400_000))}
    except Exception as e:
        repl["hata"] = str(e)[:160]
    out["REPLICATION"] = repl

    # ---- Ledger -------------------------------------------------------------
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c5.jsonl")

    def pre(did, gerekce, ekstra=None):
        return pr.Preregistration(
            deney_id=did, aile="Adjudication",
            ekonomik_gerekce=gerekce, sembol_evreni=list(H["seriler"]),
            zaman_dilimi="1d", sinyal_mantigi="donmuş sözleşme (73)",
            parametre_araligi={"sozlesme": "config/C5_*"},
            maks_deneme_sayisi=8, egitim_donemi="PIT tam",
            oos_donemi="son %40 cold", walk_forward_plani="yıl breadth",
            maliyet_modeli="%0.15 bacak", benchmark="BTC/carry",
            birincil_metrikler=["OOS_ROCE/CAGR"],
            reddetme_kriterleri=["sözleşme red kapıları"],
            terfi_kriterleri=["sözleşme terfi kapıları"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN", **(ekstra or {})})

    defter.kaydet_deney(pre("C5-C2-ADJUDICATION",
                            "Campaign-4 C2 adayının çürütülmesi."), 7,
                        c2_out, c2_sinif,
                        not_=f"redler={redler} be={be}")
    defter.kaydet_deney(pre("C5-RM-ADJUDICATION",
                            "Residual momentum bias-repair sonrası."), 5,
                        rm_out, rm_sinif,
                        not_=f"L21 birincil; dsr={rm_out['dsr_p_L21_3trial']:.3f}")
    defter.kaydet_deney(pre("C5-REPLICATION",
                            "Bağımsız venue replikasyon denemesi."), 1,
                        repl, "NEEDS_MORE_EVIDENCE",
                        not_=repl.get("sonuc"))

    json.dump(out, open("measurements/campaign5.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False,
              default=str)
    print(f"C2: {c2_sinif} ROCE_C={c2_out['oos_roce_cagr_seg2_pct']:.2f}% "
          f"fon={c2_out['fon_vs_fiyat_pct']['fon']:.1f}% "
          f"kor={kor_carry:.2f} kons={en_iyi_cift_pay:.0f}% be={be}")
    print(f"RM: {rm_sinif} L21={rm_out['birincil_L21']['oos_net_cagr_pct']:.2f}% "
          f"beta={beta_d:.2f} komponent={rm_out['komponentler_pct']}")
    print(f"REPL: {repl.get('sonuc')}")
    return 0


def BarSerisi_var(k, sembol="TEST"):
    from quant.strateji.tanim import BarSerisi
    k = np.asarray(k, dtype="float64")
    z = np.arange(len(k), dtype="int64") * 86_400_000
    return BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=z,
                     acilis=k, yuksek=k, dusuk=k, kapanis=k,
                     hacim=np.zeros(len(k)))


if __name__ == "__main__":
    raise SystemExit(main())
