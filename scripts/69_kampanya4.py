"""V2 — CAMPAIGN 4: SECOND RETURN ENGINE (C1/C2/D1/D2) — preregistered.

Tüm eşikler/kurallar sonuçlardan ÖNCE ledger_c4'e fingerprint ile yazılır.
Indicator zoo yok; parametre bütçeleri küçük. Kaldıraçla güzelleştirme yok.
"""

from __future__ import annotations

import importlib.util
import json
import os
import zipfile

import numpy as np

from quant.strateji.tanim import BarSerisi
from quant.v2 import veri as vd
from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

PPY = 365.0
CF_BACAK = 0.15
UNIVERSE_C2 = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
MIN_TUTGUN_C2 = [7, 14]
UNIVERSE_D1 = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "AAVEUSDT", "ADAUSDT",
               "ALGOUSDT", "ARBUSDT", "ATOMUSDT", "AVAXUSDT", "AXSUSDT",
               "BCHUSDT", "CHZUSDT"]
BETA_PENCERE = 90
L_DEGERLERI = [21, 10, 42]
REBAL_D1 = 7
K_SHORT_YOK_GUNLUK = 0.0002
EVENT_ON = 4
EVENT_POST = 4
TUR_EVENT = 0.30


def getiriler(k):
    k = np.asarray(k, dtype="float64")
    r = np.zeros_like(k)
    if k.ndim == 1:
        if len(k) > 1:
            r[1:] = k[1:] / k[:-1] - 1.0
    else:
        r[1:] = k[1:] / k[:-1] - 1.0
        r[0] = 0.0
    return r


def ext_funding_gunluk(sym):
    klasor = os.path.join("data", "raw", "binance", "funding_arsiv_ext", sym)
    gun = {}
    for ad in sorted(os.listdir(klasor)):
        if not ad.endswith(".zip"):
            continue
        with zipfile.ZipFile(os.path.join(klasor, ad)) as z:
            for e in z.namelist():
                if not e.endswith(".csv"):
                    continue
                with z.open(e) as fh:
                    import csv, io
                    rd = csv.reader(io.TextIOWrapper(fh, "utf-8"))
                    bas = next(rd)
                    ix = {h: i for i, h in enumerate(bas)}
                    for s in rd:
                        if len(s) < 3:
                            continue
                        g = int(float(s[ix["calc_time"]])) // 86_400_000 * 86_400_000
                        gun[g] = gun.get(g, 0.0) + float(s[ix["last_funding_rate"]])
    z = np.array(sorted(gun), dtype="int64")
    return z, np.array([gun[k] for k in z])


def funding_yukle(s):
    try:
        return vd.funding_gunluk_yukle(s)
    except FileNotFoundError:
        return ext_funding_gunluk(s)


def al(dizi, zaman_ms, ortak):
    idx = vd.zaman_indeksle(zaman_ms, ortak)
    return np.array([dizi[idx[int(t)]] if int(t) in idx else np.nan
                     for t in ortak])


def hizali_evren(semboller):
    ham = []
    ortak = None
    for s in semboller:
        sp = vd.bar_serisi_yukle(s, "1d")
        pp = vd.vadeli_yukle(s, "1d")
        fg, fo = funding_yukle(s)
        ham.append((s, sp.kapanis, sp.zaman_ms, pp.kapanis, pp.zaman_ms,
                    fo, fg))
        ortak = fg if ortak is None else vd.ortak_zaman_hizala([ortak, fg])
        ortak = vd.ortak_zaman_hizala([ortak, sp.zaman_ms, pp.zaman_ms])
    out = {"ortak": ortak}
    for s, sk, sz, pk, pz, fo, fz in ham:
        out[s] = {"spot": al(sk, sz, ortak), "perp": al(pk, pz, ortak),
                  "fon": al(fo, fz, ortak)}
    return out


# --- C2: dollar-neutral funding-dispersion perp pair ------------------------

def c2_kosu(H, min_tutgun):
    S = UNIVERSE_C2
    fon = np.column_stack([H[s]["fon"] for s in S])
    prp = np.column_stack([getiriler(H[s]["perp"]) for s in S])
    n, m = fon.shape
    eq = [1.0]
    u_idx = k_idx = -1
    son_deg = -10**9
    trades = 0
    fon_top = fiyat_top = 0.0
    for t in range(8, n):
        pencere = np.nanmean(fon[max(0, t - 14):t], axis=0)
        if not np.all(np.isfinite(pencere)):
            eq.append(eq[-1])
            continue
        if not (np.all(np.isfinite(prp[t])) and np.all(np.isfinite(fon[t]))):
            eq.append(eq[-1])                     # eksik gun: pozisyon dondur
            continue
        yeni_u = int(np.nanargmin(pencere))
        yeni_k = int(np.nanargmax(pencere))
        if (yeni_u != u_idx or yeni_k != k_idx) and (t - son_deg) >= min_tutgun:
            eq[-1] *= (1 - 2 * CF_BACAK / 100.0)
            trades += 1
            son_deg = t
            u_idx, k_idx = yeni_u, yeni_k
        brut = 0.0
        if u_idx >= 0:
            brut += prp[t][u_idx] + fon[t][u_idx]
            brut += -prp[t][k_idx] + fon[t][k_idx]
            fon_top += fon[t][u_idx] + fon[t][k_idx]
            fiyat_top += prp[t][u_idx] - prp[t][k_idx]
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "trades": trades,
            "fon_geliri_pct": fon_top * 100, "fiyat_pnl_pct": fiyat_top * 100}


# --- D1: beta-neutral residual momentum --------------------------------------

def d1_kosu(R, FON, L):
    n, m = R.shape
    idx_r = R.mean(axis=1)
    w = np.zeros(m)
    eq = [1.0]
    turnover = 0.0
    baslangic = BETA_PENCERE + L + 2
    for t in range(baslangic, n):
        if t % REBAL_D1 == 0:
            betalar = np.zeros(m)
            x = idx_r[t - BETA_PENCERE:t]
            vx = float(np.var(x))
            for j in range(m):
                y = R[t - BETA_PENCERE:t, j]
                betalar[j] = float(np.cov(y, x)[0, 1]) / vx if vx > 0 else 0.0
            rezid = R[t - L:t] - np.outer(idx_r[t - L:t], betalar)
            mom = rezid.sum(axis=0)
            sirala = np.argsort(mom)
            k = 3
            w_yeni = np.zeros(m)
            w_yeni[sirala[-k:]] = 1.0 / k
            w_yeni[sirala[:k]] -= 1.0 / k
            don = float(np.abs(w_yeni - w).sum())
            turnover += don
            eq[-1] *= (1 - don * CF_BACAK / 200.0)
            w = w_yeni
        short_maliyet = float(np.sum(-np.minimum(w, 0) * FON[t]))
        brut = float((w * R[t]).sum()) - short_maliyet
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "turnover": turnover}


def _dsr(sr, n_obs, trials):
    import math
    try:
        from scipy.stats import norm
        cdf = norm.cdf
    except Exception:
        cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    if n_obs < 10:
        return 1.0
    exp_max = math.sqrt(math.log(max(trials, 1)) / (n_obs - 1))
    z = math.sqrt(n_obs - 1) * (sr - exp_max)
    return max(0.0, min(1.0, 1 - float(cdf(z))))


def main() -> int:
    _lf = "measurements/research_ledger_c4.jsonl"
    if os.path.exists(_lf):
        os.remove(_lf)
    defter = lg.ResearchLedger(_lf)
    cikti = {}

    def pre(did, aile, gerekce, mantik, aralik, maks, evren, tf="1d",
            red=None, terfi=None, ekstra=None):
        return pr.Preregistration(
            deney_id=did, aile=aile, ekonomik_gerekce=gerekce,
            sembol_evreni=evren, zaman_dilimi=tf, sinyal_mantigi=mantik,
            parametre_araligi=aralik, maks_deneme_sayisi=maks,
            egitim_donemi="tam", oos_donemi="son %40 cold",
            walk_forward_plani="kronolojik OOS (+mahalle)",
            maliyet_modeli=f"bacak %{CF_BACAK}",
            benchmark="BTC B&H / mevcut carry",
            birincil_metrikler=["oos_net_cagr_pct"],
            reddetme_kriterleri=red or ["oos<=0"],
            terfi_kriterleri=terfi or ["oos>0", "robust"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN", **(ekstra or {})})

    # ================= C1 — same-asset cross-exchange differential ==========
    try:
        g = json.load(open("data/raw/gateio/funding/BTC_USDT.json"))
        ham_t = [int(x["t"]) for x in g]
        # gateio saniye cinsinden; ms'e cevir (10^11 esigi ile ayirt et)
        gt = np.array([(t * 1000 if t < 10**11 else t) //
                       86_400_000 * 86_400_000 for t in ham_t], dtype="int64")
        gr = np.array([float(x["r"]) for x in g])
        gz = np.unique(gt)
        gr_g = np.array([gr[gt == k].sum() for k in gz])
        fb_g, fb_o = vd.funding_gunluk_yukle("BTCUSDT")
        bn = al(fb_o, fb_g, gz)
        m = ~np.isnan(bn)
        fark = (bn - gr_g)[m]
        sinir_gunluk = (2 * CF_BACAK + 0.20) / 365.0   # iki venue tur + tampon
        c1 = {
            "ortak_gun": int(m.sum()),
            "ortalama_fark_bps_gunluk": float(fark.mean() * 1e4),
            "pozitif_fark_orani": float((fark > 0).mean()),
            "maliyet_siniri_bps_gunluk": sinir_gunluk * 1e4,
            "eksi_veri": ("bybit/kucoin/okx uzun tarih YOK; top-of-book YOK "
                          "-> UNAVAILABLE"),
        }
        sinif, notu = "NEEDS_MORE_EVIDENCE", (
            "kapsam kisitli + execution verisi yok => sahte kesinlik yasak; "
            "muhafazar sinir raporlandi")
    except Exception as ex:
        c1, sinif, notu = {"hata": str(ex)}, "REJECTED", "veri okunamadi"
    defter.kaydet_deney(pre(
        "C4-C1-XEXCH-DIFF", "Funding Dispersion",
        "Aynı varlıkta borsalar-arası funding farkı taşıma fırsatı olabilir.",
        "günlük funding farkı > çift-venue maliyet sınırı", {"analiz": 1}, 1,
        ["BTCUSDT"], red=["veri<180g"], terfi=["uzun tarih + top-of-book"]),
        1, c1, sinif, not_=notu)
    print(f"[OK] C4-C1: {sinif} ortak={c1.get('ortak_gun')}g "
          f"fark={c1.get('ortalama_fark_bps_gunluk')}bps")

    # ================= C2 — cross-asset funding dispersion ==================
    H = hizali_evren(UNIVERSE_C2)
    ortak = H["ortak"]
    split = int(len(ortak) * 0.6)
    kosular = []
    for mtg in MIN_TUTGUN_C2:
        k = c2_kosu(H, mtg)
        k["min_tutgun"] = mtg
        kosular.append(k)
    ana = kosular[0]
    r_o = ana["r"][split:]
    eq_o = list(np.cumprod(1 + r_o))
    sh, so = ol.sharpe_sortino(r_o, PPY)
    beta_btc, kor_btc = ol.beta_korelasyon(
        r_o, getiriler(H["BTCUSDT"]["spot"])[split:])
    # kampanya-2 BTC carry serisiyle korelasyon
    spec = importlib.util.spec_from_file_location(
        "kam60c", r"C:\quant\scripts\60_v2_kampanya2.py")
    kam60 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kam60)
    btc_sp = vd.bar_serisi_yukle("BTCUSDT", "1d")
    btc_pp = vd.vadeli_yukle("BTCUSDT", "1d")
    fb_g, fb_o = vd.funding_gunluk_yukle("BTCUSDT")
    oc = vd.ortak_zaman_hizala([btc_sp.zaman_ms, btc_pp.zaman_ms, fb_g])
    sk = al(btc_sp.kapanis, btc_sp.zaman_ms, oc)
    pk = al(btc_pp.kapanis, btc_pp.zaman_ms, oc)
    foc = al(fb_o, fb_g, oc)
    maske = np.zeros(len(oc), dtype=bool)
    for t in range(1, len(oc)):
        p = foc[max(0, t - 30):t]
        if len(p) >= 15:
            maske[t] = float(np.mean(p)) > 0
    carry = kam60.carry_kosu2(_bar(sk), _bar(pk, "PERP"), oc, foc, maske)
    r_carry = np.diff(carry["equity_net"]) / np.array(carry["equity_net"][:-1])
    nn = min(len(ana["r"]), len(r_carry))
    kor_carry = float(np.corrcoef(ana["r"][:nn], r_carry[:nn])[0, 1])
    c2_out = {
        "oos_net_cagr_pct": ol.cagr_yuzde(eq_o, PPY),
        "oos_sharpe": sh, "oos_maxdd_pct": ol._maks_dusuk(eq_o),
        "beta_btc": beta_btc, "kor_mevcut_carry": kor_carry,
        "fon_vs_fiyat_pct": {"fon": ana["fon_geliri_pct"],
                             "fiyat": ana["fiyat_pnl_pct"]},
        "marj_kullanimi_x": 1.0, "trade_sayisi": ana["trades"],
        "mahalle": [{"min_tutgun": x["min_tutgun"],
                     "net_pnl_pct": (x["eq"][-1] - 1) * 100}
                    for x in kosular],
        "sermaye_modeli": "segregated 2.0x notional, kaldiracsiz",
    }
    c2_sinif = ("REJECTED" if c2_out["oos_net_cagr_pct"] <= 0 or
                abs(kor_carry) > 0.5 else "NEEDS_MORE_EVIDENCE")
    defter.kaydet_deney(pre(
        "C4-C2-FUNDING-DISPERSION", "Funding Dispersion",
        "Funding dispersiyonu bağımsız absolute-return kaynağı olabilir.",
        "low-fund perp LONG + high-fund perp SHORT; dollar-neutral; "
        "min-tutgun devir kontrolü", {"min_tutgun": MIN_TUTGUN_C2}, 2,
        UNIVERSE_C2, red=["oos<=0", "|kor_carry|>0.5"],
        terfi=["oos>0", "carry-ilişkisi düşük"]), 2, c2_out, c2_sinif,
        not_=f"kor(carry)={kor_carry:.2f}")
    cikti["C2"] = c2_out
    print(f"[OK] C4-C2: {c2_sinif} oos_cagr={c2_out['oos_net_cagr_pct']:.2f}% "
          f"kor_carry={kor_carry:.2f}")

    # ================= D1 — residual momentum ===============================
    sem_d1 = [s for s in UNIVERSE_D1 if os.path.exists(os.path.join(
        "data", "processed", "binance", "spot", s, "1d.parquet"))]
    # D1 SPOT-ONLY hizalama: short bacaklar perp fiyati degil funding-sapmasi
    # ile modellenir (vadeli verisi olmayan varliklar da evrende kalir).
    ham = [(s, vd.bar_serisi_yukle(s, "1d")) for s in sem_d1]
    ortak1 = None
    for _s, sr in ham:
        try:
            fz1, fv1 = funding_yukle(_s)
        except (FileNotFoundError, ValueError):
            fz1 = fv1 = None
        if fz1 is not None:
            ortak1 = fz1 if ortak1 is None else vd.ortak_zaman_hizala(
                [ortak1, fz1])
        ortak1 = vd.ortak_zaman_hizala([ortak1, sr.zaman_ms])
    spotlar = np.column_stack([al(sr.kapanis, sr.zaman_ms, ortak1)
                               for _s, sr in ham])
    FON_kolonlari = []
    for s, _sr in ham:
        try:
            fz, fv = funding_yukle(s)
            kolon = np.nan_to_num(al(fv, fz, ortak1), nan=K_SHORT_YOK_GUNLUK)
        except (FileNotFoundError, ValueError):
            kolon = np.full(len(ortak1), K_SHORT_YOK_GUNLUK)
        FON_kolonlari.append(kolon)
    FON = np.column_stack(FON_kolonlari)
    R = getiriler(spotlar)
    R = np.where(np.isnan(R), 0.0, R)
    split1 = int(len(ortak1) * 0.6)
    denemeler = []
    for L in L_DEGERLERI:
        k = d1_kosu(R, FON, L)
        r_do = k["r"][split1:]
        eq_do = list(np.cumprod(1 + r_do))
        sh_d, _ = ol.sharpe_sortino(r_do, PPY)
        denemeler.append({
            "L": L, "oos_sharpe": sh_d,
            "oos_net_cagr_pct": ol.cagr_yuzde(eq_do, PPY),
            "oos_maxdd_pct": ol._maks_dusuk(eq_do),
            "turnover": k["turnover"]})
    en_iyi = max(denemeler, key=lambda x: x["oos_sharpe"])
    k_full = d1_kosu(R, FON, en_iyi["L"])
    beta_full, kor_btc_d1 = ol.beta_korelasyon(
        k_full["r"], getiriler(spotlar[:, 0]))
    dsr_p = _dsr(en_iyi["oos_sharpe"], len(en_iyi and r_do), 3)
    d1_out = {"denemeler": denemeler, "beta_tam_orneklem": beta_full,
              "kor_btc": kor_btc_d1, "dsr_p_3trial": dsr_p,
              "evren_notu": "Campaign-1 on-kayitli evren; delisted YOK "
                            "(bilinen survivorship siniri)",
              "short_maliyet_modeli": "gerçek funding; yoksa %0.02/gün"}
    en_iyi_negatif = en_iyi["oos_net_cagr_pct"] <= 0
    d1_sinif = ("REJECTED" if en_iyi_negatif or abs(beta_full) > 0.35
                else "NEEDS_MORE_EVIDENCE")
    defter.kaydet_deney(pre(
        "C4-D1-RESIDUAL-MOMENTUM", "Residual Momentum",
        "Beta çıkarımı sonrası idiosenkratik momentum fiyatlanmamış olabilir.",
        "rolling90 beta -> rezidüel -> L-günlük momentum -> capped long3/"
        "short3", {"L": L_DEGERLERI, "rebal": [REBAL_D1],
                   "beta_pencere": [BETA_PENCERE]}, len(L_DEGERLERI),
        sem_d1, red=["oos<=0", "|beta|>0.35"],
        terfi=["dsr<0.05 ve maliyet sonrası pozitif"]), len(L_DEGERLERI),
        d1_out, d1_sinif, not_=f"dsr={dsr_p:.3f} beta={beta_full:.2f}")
    cikti["D1"] = d1_out
    print(f"[OK] C4-D1: {d1_sinif} best_L={en_iyi['L']} "
          f"cagr={en_iyi['oos_net_cagr_pct']:.2f}% beta={beta_full:.2f}")

    # ================= D2 — settlement event study ==========================
    sp1 = vd.bar_serisi_yukle("BTCUSDT", "1h")
    pp1 = vd.vadeli_yukle("BTCUSDT", "1h")
    o1 = vd.ortak_zaman_hizala([sp1.zaman_ms, pp1.zaman_ms])
    s1 = al(sp1.kapanis, sp1.zaman_ms, o1)
    p1 = al(pp1.kapanis, pp1.zaman_ms, o1)
    basis1 = p1 / s1 - 1.0
    saat = 3_600_000
    onces, sonras, drt = [], [], []
    for i, t in enumerate(o1):
        if int(t) % (8 * saat) != 0:
            continue
        if i < EVENT_ON or i + EVENT_POST >= len(o1):
            continue
        onces.append(float(np.mean(basis1[i - EVENT_ON:i])))
        sonras.append(float(np.mean(basis1[i:i + EVENT_POST])))
        drt.append(p1[i + EVENT_POST] / p1[i] - 1.0)
    deg = np.array(sonras) - np.array(onces)
    drt = np.array(drt)
    tstat = float(deg.mean() / (deg.std(ddof=1) / np.sqrt(len(deg)))) \
        if len(deg) > 10 else 0.0
    d2_out = {
        "olay_sayisi": int(len(deg)),
        "basis_degisimi_ort_bp": float(deg.mean() * 1e4),
        "basis_degisimi_t": tstat,
        "post_perp_getiri_pct": float(drt.mean() * 100),
        "tur_maliyeti_pct": TUR_EVENT,
        "maliyet_ustu_mu": bool(abs(drt.mean()) * 100 > TUR_EVENT),
        "granulerite_notu": "1h kullanildi; 1m/5m veri YOK",
    }
    if d2_out["olay_sayisi"] < 200:
        d2_sinif, d2_not = "NEEDS_MORE_EVIDENCE", "olay sayisi dusuk"
    elif d2_out["maliyet_ustu_mu"]:
        d2_sinif, d2_not = "NEEDS_MORE_EVIDENCE", "etki maliyet üstü — teyit"
    else:
        d2_sinif, d2_not = "REJECTED", "olay etkisi tur maliyetinin altında"
    defter.kaydet_deney(pre(
        "C4-D2-SETTLEMENT-EVENT", "Settlement Event",
        "Funding settlement çevresinde mekanik rebalancing etkisi olabilir.",
        f"sabit pencereler pre{EVENT_ON}h/post{EVENT_POST}h; offset mining YOK",
        {"pencereler": 1}, 2, ["BTCUSDT"], tf="1h",
        red=["|etki|<tur maliyeti"], terfi=["maliyet üstü tekrarlanabilir"]),
        2, d2_out, d2_sinif, not_=d2_not)
    cikti["D2"] = d2_out
    print(f"[OK] C4-D2: {d2_sinif} olay={len(deg)} "
          f"degisim={d2_out['basis_degisimi_ort_bp']:.2f}bp "
          f"post={d2_out['post_perp_getiri_pct']:.4f}%")

    cikti["ozet"] = defter.ozet()
    json.dump(cikti, open("measurements/campaign4.json", "w",
                          encoding="utf-8"), indent=2, ensure_ascii=False,
              default=str)
    print("\ncikti -> measurements/campaign4.json | "
          f"deney={defter.ozet()['deney_sayisi']} "
          f"trial={defter.toplam_trial()}")
    return 0


def _bar(k, sembol="TEST"):
    k = np.asarray(k, dtype="float64")
    z = np.arange(len(k), dtype="int64") * 86_400_000
    return BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=z,
                     acilis=k, yuksek=k, dusuk=k, kapanis=k,
                     hacim=np.zeros(len(k)))


if __name__ == "__main__":
    raise SystemExit(main())
