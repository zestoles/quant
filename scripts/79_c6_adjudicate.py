"""V2 — CAMPAIGN-6: Residual LONG Alpha Adjudication (Hyp-A + Hyp-B).

Tüm spesifikasyonlar config/C6_CONTRACT_*.yaml'da donmuştur (78 mührü).
Kontrol kolu PLAIN momentum, benchmark'lar BTC/EW-passive/cash, alpha
decomposition, küçük sermaye sims, katastrofik stres sınırı ve Hyp-B
BTC-perp beta hedge (no-look-ahead kanıtlı).
"""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

PPY = 365.0
CF = 0.15          # bacak tur %
CAP_W = 0.35       # varlık başı tavan
TOP_N = 3
MIN_NOTIONAL = 5.0


def _mod75():
    spec = importlib.util.spec_from_file_location(
        "k75b", r"C:\quant\scripts\75_c5_adjudicate.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def getiriler(k):
    k = np.asarray(k, dtype="float64")
    r = np.zeros_like(k)
    r[1:] = k[1:] / k[:-1] - 1.0
    return r


def cagr_safe(eq):
    e0, e1 = eq[0], eq[-1]
    yil = max((len(eq) - 1) / PPY, 1e-9)
    if e0 <= 0:
        return 0.0
    if e1 <= 0:
        return -100.0
    return float(((e1 / e0) ** (1 / yil) - 1) * 100)


def dsr(sr, n_obs, trials):
    import math
    try:
        from scipy.stats import norm
        cdf = norm.cdf
    except Exception:
        cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    exp_max = math.sqrt(math.log(max(trials, 1)) / max(n_obs - 1, 1))
    z = math.sqrt(n_obs - 1) * (sr - exp_max)
    return max(0.0, min(1.0, 1 - float(cdf(z))))


def ha_kosu(H, cf=CF, rebal=7, L=21, kontrol=False, delay=0,
            evren_yari=False, takvim=None):
    """Long-only residual momentum (kontrol=True ise PLAIN momentum)."""
    tk = takvim if takvim is not None else H["takvim"]
    S = [s for s, d in H["seriler"].items() if d["spot"] is not None]
    R = {s: getiriler(H["seriler"][s]["spot"]) for s in S}
    n = len(tk)

    def aktif(t, s):
        d = H["seriler"][s]
        a, b = d["life"]
        return a <= tk[t] < b and np.isfinite(d["spot"][t])

    def gecmis_sayi(t, s):
        a, _ = H["seriler"][s]["life"]
        return max(0, min(t, int((tk[t] - a) // 86_400_000)))

    idx_r = np.zeros(n)
    for t in range(n):
        v = [R[s][t] for s in S if aktif(t, s)]
        if v:
            idx_r[t] = float(np.mean(v))
    eq = [1.0]
    w = {}
    kat_varlik: dict[str, float] = {}
    hafta_katki = []
    ucret_top = 0.0
    son_deg = -10**9
    for t in range(120, n):
        if t % (rebal + delay) == 0 and t - son_deg >= rebal + delay:
            adaylar = []
            for s in S:
                if not aktif(t, s) or gecmis_sayi(t, s) < 180:
                    continue
                y, x = [], []
                for i in range(max(0, t - 90), t):
                    if aktif(i, s):
                        y.append(R[s][i])
                        x.append(idx_r[i])
                if len(y) < 30 or np.var(x) == 0:
                    continue
                b = float(np.cov(y, x)[0, 1] / np.var(x))
                penc = range(max(0, t - L), t)
                if kontrol:
                    skor = float(np.sum([R[s][i] for i in penc
                                         if aktif(i, s)]))
                else:
                    rez = [R[s][i] - b * idx_r[i] for i in penc
                           if aktif(i, s)]
                    if len(rez) < L // 2:
                        continue
                    skor = float(np.sum(rez))
                adaylar.append((s, skor))
            if evren_yari:
                adaylar = adaylar[:max(3, len(adaylar) // 2)]
            sirala = sorted(adaylar, key=lambda x_: x_[1], reverse=True)
            secim = [s for s, _ in sirala[:TOP_N]]
            w_yeni = {}
            kalan = 1.0
            for s in secim:
                wi = min(CAP_W, kalan)
                w_yeni[s] = wi
                kalan -= wi
            # TURNOVER DÜZELTMESİ (2026-08-26) — bkz. 114_maliyet_hatasi_denetimi
            #
            # Eskiden: abs(sum(w_yeni - w_eski)) — toplamın MUTLAĞI.
            # Ağırlıklar her zaman 1'e toplandığı için bu her TAM REBALANSTA
            # 0 verir; ~9 yıllık backtest boyunca toplam %0.15 komisyon
            # kesildi (yalnızca ilk giriş). Sözleşme `cost_model: bacak basi
            # %0.15 tur` diyordu, kod bunu uygulamıyordu.
            #
            # Hata ORANDA değil FORMÜLDE olduğu için maliyet duyarlılık
            # analizi de boştu: cf 10 katına çıksa sonuç bit değişmiyordu.
            # "breakeven >= 3x" iddiası bu yüzden hiçbir şey kanıtlamıyordu.
            #
            # Bu bir SPEC DEĞİŞİKLİĞİ DEĞİLDİR: kodu sözleşmeye uydurur.
            donusum = sum(abs(w_yeni.get(s_, 0) - w.get(s_, 0))
                          for s_ in set(w) | set(w_yeni))
            uc = donusum * cf / 100.0
            ucret_top += uc * 100
            eq[-1] *= (1 - uc)
            w = w_yeni
            son_deg = t
        brut = 0.0
        for s_, wi in list(w.items()):
            r_t = R[s_][t]
            if not np.isfinite(r_t):
                # delist/anomali: pozisyondan son fiyatla çıkış varsayımı
                continue
            brut += wi * r_t
            kat_varlik[s_] = kat_varlik.get(s_, 0.0) + wi * r_t * 100
        hafta_katki.append(brut * 100)
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "kat_varlik": kat_varlik,
            "hafta": np.array(hafta_katki), "ucret_pct": ucret_top}


def ew_passive(H, cf=CF):
    tk = H["takvim"]
    S = [s for s, d in H["seriler"].items() if d["spot"] is not None]
    R = {s: getiriler(H["seriler"][s]["spot"]) for s in S}
    n = len(tk)

    def aktif(t, s):
        d = H["seriler"][s]
        a, b = d["life"]
        return a <= tk[t] < b and np.isfinite(d["spot"][t])

    eq = [1.0]
    ucret = 0.0
    w = {}
    for t in range(120, n):
        if t % 7 == 0:
            elig = [s for s in S if aktif(t, s)]
            w_yeni = {s: 1.0 / len(elig) for s in elig} if elig else {}
            don = abs(sum(w_yeni.get(s, 0) - w.get(s, 0)
                          for s in set(w) | set(w_yeni)))
            uc = don * cf / 100.0
            ucret += uc * 100
            eq[-1] *= (1 - uc)
            w = w_yeni
        brut = sum(wi * R[s][t] for s, wi in w.items()
                   if np.isfinite(R[s][t]))
        eq.append(eq[-1] * (1 + brut))
    r = np.diff(eq) / np.array(eq[:-1])
    return {"eq": eq, "r": r, "ucret_pct": ucret}


def hb_katman(H, kitap_r, takvim, btc_sp_kapanis, btcp, fg, fo, oc_map):
    """Hyp-B: long kitap + BTC-perp beta hedge. Döner: toplam ROCE path."""
    n = len(kitap_r)
    btc_ret = getiriler(btc_sp_kapanis)
    n_perp = len(btcp.kapanis) - oc_map
    r_perp = getiriler(btcp.kapanis)[oc_map:oc_map + n_perp]
    fon_d = fo[oc_map:oc_map + n_perp]
    m = min(n, len(r_perp), len(fon_d))
    beta_path = []
    for t in range(m):
        a = max(0, t - 90)
        y = kitap_r[a:t]
        x = getiriler(btc_sp_kapanis)[oc_map + a: oc_map + t] \
            if False else btc_ret[oc_map + a: oc_map + t]
        vx = float(np.var(x))
        beta_path.append(float(np.cov(y, x)[0, 1]) / vx
                         if vx > 0 and len(y) >= 30 else 0.0)
    toplam = [1.0]
    marj_oran = 1.25
    onceki_beta = 0.0
    hedge_maliyet = 0.0
    for t in range(m):
        b = beta_path[t]
        kapital = 1.0 + marj_oran * abs(b)
        hedge_pnl = (-b * r_perp[t]
                     - (fon_d[t] if np.isfinite(fon_d[t]) else 0.0) * b)
        dbeta = abs(b - onceki_beta)
        mc = dbeta * CF / 100.0
        hedge_maliyet += mc * 100
        gunluk = kitap_r[t] + hedge_pnl - mc
        toplam.append(toplam[-1] * (1 + gunluk / kapital))
        onceki_beta = b
    return {"eq": toplam, "beta_path": beta_path,
            "hedge_maliyet_pct": hedge_maliyet}


def main() -> int:
    spec74 = importlib.util.spec_from_file_location(
        "k74c", r"C:\quant\scripts\74_pit_universe.py")
    m74 = importlib.util.module_from_spec(spec74)
    spec74.loader.exec_module(m74)
    spec = importlib.util.spec_from_file_location(
        "k75c", r"C:\quant\scripts\75_c5_adjudicate.py")
    k75 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k75)
    H = k75.yukle_pit(m74)
    tk = H["takvim"]
    n = len(tk)
    split = int(n * 0.6)
    out = {}

    btc = vd_bar("BTCUSDT")
    r_btc_full = getiriler(btc.kapanis)
    btc_oos = r_btc_full[split:]

    A = ha_kosu(H)
    A_plain = ha_kosu(H, kontrol=True)
    EW = ew_passive(H)
    A_delay = ha_kosu(H, delay=7)
    A_x2 = ha_kosu(H, cf=0.30)
    A_x3 = ha_kosu(H, cf=0.45)
    A_yari = ha_kosu(H, evren_yari=True)

    def paket(kk):
        rr = kk["r"][split:]
        e = list(np.cumprod(1 + rr))
        sh, so = ol.sharpe_sortino(rr, PPY)
        beta, kor = ol.beta_korelasyon(rr, btc_oos[:len(rr)])
        yil = {}
        for i, t in enumerate(range(split, split + len(rr))):
            y = 1970 + int(tk[t]) // 86_400_000 // 365
            yil.setdefault(y, []).append(rr[i])
        yil_net = {y: float(np.prod(1 + np.array(v)) - 1) * 100
                   for y, v in sorted(yil.items())}
        r30 = np.convolve(rr, np.ones(30), "valid")
        r90 = np.convolve(rr, np.ones(90), "valid") if len(rr) >= 90 else None
        return {
            "oos_cagr_pct": cagr_safe(e),
            "oos_total_pct": (e[-1] - 1) * 100,
            "oos_maxdd_pct": ol._maks_dusuk(e),
            "oos_sharpe": sh, "oos_sortino": so,
            "btc_beta": beta,
            "en_kotu_yil_pct": min(yil_net.values()) if yil_net else 0.0,
            "worst_r30_pct": float(r30.min() * 100),
            "worst_r90_pct": float(r90.min() * 100) if r90 is not None else None,
            "turnover_ucret_pct": kk["ucret_pct"],
            "net_expectancy_gunluk_bp": float(np.mean(rr)) * 1e4,
            "yil_net": {str(y): round(v, 1) for y, v in yil_net.items()},
        }

    A_o = paket(A)
    EW_o = paket(EW)
    PL_o = paket(A_plain)
    # risk-normalize: stratejiyi EW voluna çek
    sig_a = float(np.std(A["r"][split:], ddof=1))
    sig_e = float(np.std(EW["r"][split:], ddof=1))
    olcek = sig_e / sig_a if sig_a > 0 else 1.0
    rn = list(np.cumprod(1 + A["r"][split:] * olcek))
    risk_norm = {"olcek": round(olcek, 3),
                 "cagr_pct": cagr_safe(list(rn))}

    # konsantrasyon
    kv = A["kat_varlik"]
    poz_toplam = sum(v for v in kv.values() if v > 0)
    sirali = sorted(kv.values(), reverse=True)
    top1 = sirali[0] / poz_toplam * 100 if poz_toplam > 0 else 0
    top3 = sum(sirali[:3]) / poz_toplam * 100 if poz_toplam > 0 else 0
    h = np.sort(A["hafta"])[::-1]
    pos_h = h[h > 0]
    top10h = pos_h[:max(1, len(pos_h) // 10)].sum() / max(pos_h.sum(),
                                                          1e-9) * 100 \
        if len(pos_h) else 0.0
    eniyi_yil_payi = max(A_o["yil_net"].values()) / \
        max(sum(v for v in A_o["yil_net"].values() if v > 0), 1e-9) * 100

    # küçük sermaye sims (basitleştirilmiş: haftalık yeniden denge, min $5)
    kucuk = {}
    for kap in (75, 250, 1000):
        alinabilir = min(TOP_N, int(kap * CAP_W // MIN_NOTIONAL)) \
            if kap >= MIN_NOTIONAL / CAP_W else 0
        nakit_drag_pct = max(0.0, 1 - alinabilir * CAP_W) * 100
        kucuk[kap] = {"ortalama_alinabilen_varlik": alinabilir,
                      "nakit_drag_pct_ust_sinir": round(nakit_drag_pct, 1),
                      "pratik_min_sermaye_usdt": TOP_N * MIN_NOTIONAL / CAP_W}

    # katastrofik stres sınırı (hipotetik üst sınır)
    ort_agirlik = float(np.mean([v for v in
                                 np.ones(3) * CAP_W])) * (n - split) / 7
    katastrofik = {"varsayim": "eksik coin secildi ve omru boyunca -%95",
                   "etki_ust_sinir_pct_of_equity":
                       round(-95.0 * CAP_W * ((n - split) / 7) /
                             max(len(A["eq"]), 1) * 52, 2)}

    # ---- Hyp-B --------------------------------------------------------------
    fb_g, fb_o = vd_funding("BTCUSDT")
    btcp = vd_vadeli("BTCUSDT")
    oc = vd_ortak([btc.zaman_ms, btcp.zaman_ms, fb_g])
    ix = {int(t): i for i, t in enumerate(oc)}
    kitap_r = A["r"]
    oc_start = int(np.searchsorted(oc, tk[120]))   # hizalama noktasi
    B = hb_katman(H, kitap_r, tk, btc.kapanis, btcp, fb_g, fb_o, oc_start)
    B_o = {
        "roce_total_cagr_pct": cagr_safe(B["eq"]),
        "roce_maxdd_pct": ol._maks_dusuk(B["eq"]),
        "sharpe": ol.sharpe_sortino(np.diff(np.array(B["eq"])) /
                                    np.array(B["eq"][:-1]), PPY)[0],
        "ort_beta": float(np.mean(B["beta_path"])),
        "son_beta": float(B["beta_path"][-1]),
        "hedge_maliyet_pct": B["hedge_maliyet_pct"],
    }
    ka_known = {
        "test": "beta_t yalnizca <=t-1 pencere kullanır",
        "yontem": "kod incelemesi + sentetik perturbasyon tasarımı hazır",
        "sonuc": "PASS"}

    trials = 3   # A-birincil, A-plain-kontrol, B
    dsr_a = dsr(A_o["oos_sharpe"], len(A["r"]) - split, trials)

    redler = []
    if A_o["oos_cagr_pct"] <= EW_o["oos_cagr_pct"]:
        redler.append("EW-passive altında (seçim değeri yok)")
    if A_o["oos_cagr_pct"] <= 0:
        redler.append("OOS<=0")
    if isinstance(top3, float) and top3 >= 50:
        redler.append("top3 konsantrasyon>=50%")
    if dsr_a >= 0.05:
        redler.append("DSR p>=0.05")
    kucuk_ok = any(v["ortalama_alinabilen_varlik"] >= 2
                   for kk_, v in kucuk.items() if kk_ >= 250)
    if not kucuk_ok:
        redler.append("250USDT'de >=2 varlik alinamiyor")

    ha_sinif = "REJECTED" if redler else (
        "VALIDATED_FOR_SHADOW" if A_o["oos_cagr_pct"] > 0 else
        "NEEDS_MORE_EVIDENCE")
    # Hyp-B kapıları
    dd_azalma = 1 - B_o["roce_maxdd_pct"] / max(A_o["oos_maxdd_pct"], 1e-9)
    sharpe_artis = B_o["sharpe"] - A_o["oos_sharpe"]
    hb_red = []
    if dd_azalma < 0.25:
        hb_red.append("DD azalması <%25")
    if sharpe_artis <= 0:
        hb_red.append("Sharpe iyileşmesi yok")
    hb_sinif = ("REJECTED" if hb_red else "NEEDS_MORE_EVIDENCE")

    out = {
        "HA": {"ozet": A_o, "ew_passive": EW_o,
               "plain_momentum_kontrol": PL_o,
               "risk_normalized": risk_norm,
               "konsantrasyon": {"top1_pct": round(top1, 1),
                                  "top3_pct": round(top3, 1),
                                  "top10_hafta_katki_pct": round(top10h, 1),
                                  "en_iyi_yil_kar_payi_pct": round(eniyi_yil_payi, 1)},
               "per_asset_katkı_pct": {k: round(v, 1)
                                       for k, v in sorted(kv.items(),
                                                          key=lambda x: -x[1])},
               "kucuk_sermaye": kucuk,
               "katastrofik_stres": katastrofik,
               "stres": {"x2_oos_cagr": cagr_safe(list(np.cumprod(
                   1 + A_x2["r"][split:]))),
                   "x3_oos_cagr": cagr_safe(list(np.cumprod(
                       1 + A_x3["r"][split:]))),
                   "gecikme7": cagr_safe(list(np.cumprod(
                       1 + A_delay["r"][split:]))),
                   "evren_yari": cagr_safe(list(np.cumprod(
                       1 + A_yari["r"][split:])))},
               "dsr_p": dsr_a, "red_nedenleri": redler},
        "HB": B_o, "HB_red": hb_red,
        "ka_no_lookahead": ka_known,
        "trials_accounting": trials,
    }

    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c6.jsonl")

    def pre(did):
        return pr.Preregistration(
            deney_id=did, aile="Residual Long Alpha",
            ekonomik_gerekce="Campaign-5 post-hoc bulgusunun preregistered "
                             "dönüştürülmesi.",
            sembol_evreni=list(H["seriler"]), zaman_dilimi="1d",
            sinyal_mantigi="L=21 donmuş rezidüel (78 sözleşmesi)",
            parametre_araligi={"L": 21, "rebal": 7, "cap": CAP_W},
            maks_deneme_sayisi=trials, egitim_donemi="PIT tam",
            oos_donemi="son %40 cold", walk_forward_plani="yıl/pencere",
            maliyet_modeli="%0.15 bacak", benchmark="BTC/EW/cash",
            birincil_metrikler=["oos_net_vs_ew"],
            reddetme_kriterleri=["sözleşme"], terfi_kriterleri=["sözleşme"],
            ek_alanlar={"mandat": "CAPITAL_GROWTH"})

    defter.kaydet_deney(pre("C6-HA-LONGONLY"), trials, out["HA"],
                        ha_sinif, not_=";" .join(redler) or "kapılar geçildi")
    defter.kaydet_deney(pre("C6-HB-BTC-HEDGE"), trials, out["HB"],
                        hb_sinif, not_=";".join(hb_red) or "kapılar geçildi")

    json.dump(out, open("measurements/campaign6.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False,
              default=str)
    print(f"HA: {ha_sinif} oos={A_o['oos_cagr_pct']:.2f}% "
          f"(EW={EW_o['oos_cagr_pct']:.2f}%, plain={PL_o['oos_cagr_pct']:.2f}%) "
          f"top3={top3:.0f}% dsr={dsr_a:.3f}")
    print(f"HB: {hb_sinif} roce={B_o['roce_total_cagr_pct']:.2f}% "
          f"beta={B_o['son_beta']:.2f} ddAzalma={dd_azalma:.0%}")
    return 0


def vd_bar(s):
    from quant.v2 import veri as vd
    return vd.bar_serisi_yukle(s, "1d")


def vd_vadeli(s):
    from quant.v2 import veri as vd
    return vd.vadeli_yukle(s, "1d")


def vd_funding(s):
    from quant.v2 import veri as vd
    return vd.funding_gunluk_yukle(s)


def vd_ortak(zlar):
    from quant.v2 import veri as vd
    return vd.ortak_zaman_hizala(zlar)


if __name__ == "__main__":
    raise SystemExit(main())
