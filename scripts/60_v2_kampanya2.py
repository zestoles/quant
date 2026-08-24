"""V2 — İKİNCİ EDGE KEŞİF KAMPANYASI: ortogonal getiri kaynakları.

Kampanya-1 sonucu KALICI: NO ROBUST EDGE FOUND (ledger'a dokunulmaz).
Bu soy yeni ledger dosyası kullanır: measurements/research_ledger_c2.jsonl

Aileler (ekonomik mekanizma bazlı):
  F1 Perpetual funding/carry   -> mandat ABSOLUTE_RETURN
  F2 Spot-perp basis/cash-carry-> mandat ABSOLUTE_RETURN
  F3 Borsalar-arası göreli değer-> ABSOLUTE_RETURN (KEŞİF üst sınırı)
  F4 Volatilite hedefleme      -> mandat DIVERSIFIER

Tüm kurallar PREREGISTRATION ile sonuçtan ÖNCE sabitlenir; mandate ve kabul
kapıları ek_alanlar içinde fingerprint'lenir. MAINNET KİLİTLİ.
"""

from __future__ import annotations

import json
import os
import numpy as np

from quant.strateji.tanim import BarSerisi
from quant.v2 import veri as vd
from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg
from quant.v2 import sinyal as sy

PPY = 365.0
UCRET_BACAK = 0.15      # % bacak başı tur maliyeti (komisyon 0.10 + kayma 0.05)
XEXCH_SINIR_EK = 0.10   # % transfer/envanter tamponu (F3 bağlıyor)
OOS_PAY = 0.4


def dilim_seri(seri: BarSerisi, bas: int, son: int) -> BarSerisi:
    return BarSerisi(
        sembol=seri.sembol, zaman_dilimi=seri.zaman_dilimi,
        zaman_ms=seri.zaman_ms[bas:son], acilis=seri.acilis[bas:son],
        yuksek=seri.yuksek[bas:son], dusuk=seri.dusuk[bas:son],
        kapanis=seri.kapanis[bas:son], hacim=seri.hacim[bas:son],
    )


def getiriler(k: np.ndarray) -> np.ndarray:
    r = np.zeros(len(k))
    r[1:] = k[1:] / k[:-1] - 1.0
    return r


# ---------------------------------------------------------------------------
#  F1/F2 motoru: long spot + short perp (nötr taşıma)
# ---------------------------------------------------------------------------

def carry_kosu2(spot: BarSerisi, perp: BarSerisi,
                fon_gun: np.ndarray, fon_oran: np.ndarray,
                acik_mask: np.ndarray, ucret_bacak: float = UCRET_BACAK):
    """Zaman hizalı nötr taşıma. spot/perp aynı zaman ekseninde olmalı;
    fon_gun/fon_oran günlük toplam funding (pozitif => short perp alır)."""
    n = len(spot)
    fmap = {int(t): float(o) for t, o in zip(fon_gun, fon_oran)}
    rs = getiriler(spot.kapanis)
    rp = getiriler(perp.kapanis)
    eq_net = [1.0]
    eq_gross = [1.0]
    trades = 0
    maliyet_toplam = 0.0
    acik_onceki = False
    fon_pozitif_gun = 0
    fon_gun_sayisi = 0
    fon_degerleri = []
    cf = 2 * ucret_bacak / 100.0          # iki bacak açılış/kapanış
    for t in range(1, n):
        acik = bool(acik_mask[t])
        if acik != acik_onceki:
            maliyet_toplam += eq_net[-1] * cf
            eq_net[-1] *= (1.0 - cf)
            trades += 1
        if acik:
            r_nor = rs[t] - rp[t]
            fon = fmap.get(int(spot.zaman_ms[t]), 0.0)
            fon_degerleri.append(fon)
            fon_gun_sayisi += 1
            if fon > 0:
                fon_pozitif_gun += 1
            brüt = r_nor + fon
        else:
            brüt = 0.0
        eq_net.append(eq_net[-1] * (1.0 + brüt))
        eq_gross.append(eq_gross[-1] * (1.0 + brüt))
        acik_onceki = acik
    return {
        "equity_net": eq_net, "equity_gross": eq_gross, "trades": trades,
        "maliyet_toplam": maliyet_toplam,
        "pozisyon_gun": fon_gun_sayisi, "pozitif_fon_gun": fon_pozitif_gun,
        "fon_serisi": np.array(fon_degerleri) if fon_degerleri else np.array([]),
    }


def acik_maske_funding(fon_gun: np.ndarray, fon_oran: np.ndarray,
                       ortak: np.ndarray, idx_fon: dict[int, int],
                       lookback: int, esik: float) -> np.ndarray:
    """acik[t]: son `lookback` günün (t-1 dahil DEĞİL, t-1'e kadar) ortalama
    funding'ı > esik ise True. Sadece geçmiş bilgisi kullanır."""
    n = len(ortak)
    maske = np.zeros(n, dtype=bool)
    deger = {}
    for i, t in enumerate(ortak):
        j = idx_fon.get(int(t))
        deger[int(t)] = float(fon_oran[j]) if j is not None else 0.0
    gun_list = [int(t) for t in ortak]
    for t in range(1, n):
        pencere = gun_list[max(0, t - lookback):t]     # t hariç (geçmiş)
        if len(pencere) >= max(3, lookback // 2):
            ort = float(np.mean([deger[g] for g in pencere]))
            maske[t] = ort > esik
    return maske


def acik_maske_basis(perp_k: np.ndarray, spot_k: np.ndarray,
                     giris_esik: float, cikis_esik: float,
                     maks_tutgun: int) -> np.ndarray:
    """basis[t-1] = perp/spot-1 < giris_esik => gir; basis >= cikis_esik veya
    maks_tutgun dolunca çık. Karar yalnızca t-1 kapanışıyla."""
    n = len(spot_k)
    maske = np.zeros(n, dtype=bool)
    acik = False
    tutgun = 0
    for t in range(1, n):
        basis_once = perp_k[t - 1] / spot_k[t - 1] - 1.0
        if not acik:
            if basis_once < giris_esik:
                acik = True
                tutgun = 0
        else:
            tutgun += 1
            if basis_once >= cikis_esik or tutgun >= maks_tutgun:
                acik = False
        maske[t] = acik
    return maske


# ---------------------------------------------------------------------------
#  F4 motoru: volatilite hedefleme
# ---------------------------------------------------------------------------

def voltgt_kosu(k: np.ndarray, lookback: int, hedef_yillik: float,
                ucret: float = UCRET_BACAK):
    """w_t = min(1, hedef/gerçekleşen vol(L,t-1)); maliyet |Δw| üzerinden."""
    n = len(k)
    r = getiriler(k)
    w = np.zeros(n)
    for t in range(1, n):
        if t >= lookback:
            pencere = r[t - lookback:t]
            std = float(np.std(pencere, ddof=1))
            vol_y = std * np.sqrt(PPY)
            w[t] = min(1.0, (hedef_yillik / 100.0) / vol_y) if vol_y > 0 else 0.0
    eq_net = [1.0]
    eq_gross = [1.0]
    maliyet_toplam = 0.0
    turnover = 0.0
    nakit_gun = 0
    for t in range(1, n):
        dw = abs(w[t] - w[t - 1])
        turnover += dw
        maliyet = dw * (ucret / 100.0)
        maliyet_toplam += eq_net[-1] * maliyet
        brut = w[t] * r[t]
        net = brut - maliyet
        eq_net.append(eq_net[-1] * (1.0 + net))
        eq_gross.append(eq_gross[-1] * (1.0 + brut))
        if w[t] < 0.05:
            nakit_gun += 1
    return {"equity_net": eq_net, "equity_gross": eq_gross, "agirlik": w,
            "turnover": turnover, "maliyet_toplam": maliyet_toplam,
            "nakit_gun": nakit_gun}


# ---------------------------------------------------------------------------
#  Ortak metrik paketi
# ---------------------------------------------------------------------------

def metrik_paketi(eq_net, eq_gross, r_strateji, r_btc, ppy=PPY):
    sh, so = ol.sharpe_sortino(np.asarray(r_strateji), ppy)
    beta, kor = ol.beta_korelasyon(np.asarray(r_strateji), np.asarray(r_btc))
    uc, dc = ol.yakalama_oranlari(np.asarray(r_strateji), np.asarray(r_btc))
    return {
        "net_return_pct": (eq_net[-1] / eq_net[0] - 1.0) * 100.0,
        "cagr_pct": ol.cagr_yuzde(eq_net, ppy),
        "vol_pct": ol.yillik_vol(np.asarray(r_strateji), ppy),
        "sharpe": sh, "sortino": so,
        "maks_dusuk_pct": ol._maks_dusuk(list(eq_net)),
        "gross_return_pct": (eq_gross[-1] / eq_gross[0] - 1.0) * 100.0,
        "btc_beta": beta, "btc_korelasyon": kor,
        "upside_capture_pct": uc, "downside_capture_pct": dc,
    }


def yil_alt_donerleri(zaman_ms: np.ndarray, r: np.ndarray) -> dict[str, float]:
    yillar: dict[int, list[float]] = {}
    for t, x in zip(zaman_ms, r):
        y = 1970 + int(t) // 86_400_000 // 365
        yillar.setdefault(y, []).append(float(x))
    return {str(y): float(np.prod(1.0 + np.array(v)) - 1.0) * 100.0
            for y, v in sorted(yillar.items())}


def wf_pencereler(r: np.ndarray, warmup: int, boy: int) -> list[float]:
    out = []
    bas = warmup
    while bas + boy <= len(r):
        p = r[bas:bas + boy]
        out.append(float(np.prod(1.0 + p) - 1.0) * 100.0)
        bas += boy
    return out


def siniflandir_abs(oos: dict, alt_yil: dict, wf_pos_oran: float,
                    trades: int) -> tuple[str, str]:
    if oos["cagr_pct"] <= 0:
        return "REJECTED", f"OOS net CAGR <= 0 ({oos['cagr_pct']:.2f}%)"
    if oos["maks_dusuk_pct"] > 25.0:
        return "REJECTED", f"OOS maxDD > %25 ({oos['maks_dusuk_pct']:.1f})"
    poz_yil = sum(1 for v in alt_yil.values() if v > 0)
    if poz_yil < 2 or len(alt_yil) < 3:
        return "NEEDS_MORE_EVIDENCE", f"Dönem tutarlılığı zayıf (pozitif yıl {poz_yil}/{len(alt_yil)})"
    if oos["sharpe"] < 0.8 or abs(oos["btc_korelasyon"]) > 0.3:
        return "NEEDS_MORE_EVIDENCE", (
            f"Sharpe {oos['sharpe']:.2f}/korelasyon {oos['btc_korelasyon']:.2f} "
            "ABSOLUTE_RETURN eşiğinin altında")
    if wf_pos_oran < 0.5:
        return "NEEDS_MORE_EVIDENCE", f"Walk-forward çoğunluk pozitif değil ({wf_pos_oran:.0%})"
    if trades < 10:
        return "NEEDS_MORE_EVIDENCE", f"Örneklem yetersiz (trade={trades})"
    return "VALIDATED_FOR_SHADOW", "ABSOLUTE_RETURN kapıları geçildi"


def siniflandir_div(oos: dict, bh: dict, wf_dd_iyilestirme_oran: float,
                    en_kotu_yil_s: float, en_kotu_yil_b: float
                    ) -> tuple[str, str]:
    dd_iyi = oos["maks_dusuk_pct"] <= 0.75 * bh["maks_dusuk_pct"]
    vol_iyi = oos["vol_pct"] <= 0.80 * bh["vol_pct"]
    sharpe_iyi = oos["sharpe"] >= bh["sharpe"]
    yakalama_iyi = oos["downside_capture_pct"] < oos["upside_capture_pct"]
    if not (dd_iyi or vol_iyi):
        return "REJECTED", "Anlamlı risk azaltımı yok (DD ve vol eşik altına inmedi)"
    if not sharpe_iyi:
        return "NEEDS_MORE_EVIDENCE", f"Sharpe pasifin altında ({oos['sharpe']:.2f} < {bh['sharpe']:.2f})"
    if not yakalama_iyi:
        return "NEEDS_MORE_EVIDENCE", "Downside capture upside'tan kötü"
    if wf_dd_iyilestirme_oran < 0.5:
        return "NEEDS_MORE_EVIDENCE", f"Pencere DD iyileştirmesi zayıf ({wf_dd_iyilestirme_oran:.0%})"
    if en_kotu_yil_s > en_kotu_yil_b:
        return "NEEDS_MORE_EVIDENCE", "En kötü yıl pasiften kötü"
    return "VALIDATED_FOR_SHADOW", "DIVERSIFIER kapıları geçildi"


# ---------------------------------------------------------------------------
#  Ana kampanya
# ---------------------------------------------------------------------------

def main() -> int:
    _lf = "measurements/research_ledger_c2.jsonl"
    if os.path.exists(_lf):
        os.remove(_lf)
    defter = lg.ResearchLedger(_lf)
    deneyler_out = []
    toplam_trial = 0
    carry_serisi: dict[str, np.ndarray] = {}

    def prereg_yap(did, aile, mandat, gerekce, evren, tf, mantik, aralik,
                   maks, oos_plani, wf_plani, maliyet, bench, metrikler,
                   red_krit, terfi_krit, ekstra):
        return pr.Preregistration(
            deney_id=did, aile=aile,
            ekonomik_gerekce=gerekce, sembol_evreni=evren, zaman_dilimi=tf,
            sinyal_mantigi=mantik, parametre_araligi=aralik,
            maks_deneme_sayisi=maks, egitim_donemi="veri kesişimi (tam)",
            oos_donemi=oos_plani, walk_forward_plani=wf_plani,
            maliyet_modeli=maliyet, benchmark=bench,
            birincil_metrikler=metrikler, reddetme_kriterleri=red_krit,
            terfi_kriterleri=terfi_kriterleri_fix(terfi_krit),
            ek_alanlar={"mandat": mandat, **ekstra})

    def terfi_kriterleri_fix(x):
        return x

    # ---- ortak veri -------------------------------------------------------
    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    eth = vd.bar_serisi_yukle("ETHUSDT", "1d")
    btc_perp = vd.vadeli_yukle("BTCUSDT", "1d")
    eth_perp = vd.vadeli_yukle("ETHUSDT", "1d")
    fon_btc_gun, fon_btc_oran = vd.funding_gunluk_yukle("BTCUSDT")
    fon_eth_gun, fon_eth_oran = vd.funding_gunluk_yukle("ETHUSDT")

    fp_set = {
        "BTC_spot_1d": vd.veri_parmak_izi(btc),
        "ETH_spot_1d": vd.veri_parmak_izi(eth),
        "BTC_perp_1d": vd.veri_parmak_izi(btc_perp),
        "ETH_perp_1d": vd.veri_parmak_izi(eth_perp),
        "funding_BTC": f"{fon_btc_gun[0]}..{fon_btc_gun[-1]} n={len(fon_btc_gun)}",
        "funding_ETH": f"{fon_eth_gun[0]}..{fon_eth_gun[-1]} n={len(fon_eth_gun)}",
    }

    # ======================================================================
    #  F1 — FUNDING / CARRY (BTC ve ETH)
    # ======================================================================
    for sembol, spot, perp, fg, fo in (
            ("BTCUSDT", btc, btc_perp, fon_btc_gun, fon_btc_oran),
            ("ETHUSDT", eth, eth_perp, fon_eth_gun, fon_eth_oran)):
        did = f"C2-F1-CARRY-{sembol}"
        ortak = vd.ortak_zaman_hizala([spot.zaman_ms, perp.zaman_ms, fg])
        if len(ortak) < 500:
            continue
        idx_s = vd.zaman_indeksle(spot.zaman_ms, ortak)
        idx_p = vd.zaman_indeksle(perp.zaman_ms, ortak)
        idx_f = vd.zaman_indeksle(fg, ortak)
        spot_a = dilim_seri(spot, min(idx_s.values()), len(spot))
        # ortak eksende yeniden kur
        spot_k = np.array([spot.kapanis[idx_s[int(t)]] for t in ortak])
        perp_k = np.array([perp.kapanis[idx_p[int(t)]] for t in ortak])
        fon_gun_a = ortak
        fon_oran_a = np.array([
            fo[idx_f[int(t)]] if int(t) in idx_f else 0.0 for t in ortak])
        spot_a = BarSerisi(sembol=sembol, zaman_dilimi="1d",
                           zaman_ms=ortak, acilis=spot_k, yuksek=spot_k,
                           dusuk=spot_k, kapanis=spot_k, hacim=np.zeros(len(ortak)))
        perp_a = BarSerisi(sembol=sembol + "-PERP", zaman_dilimi="1d",
                           zaman_ms=ortak, acilis=perp_k, yuksek=perp_k,
                           dusuk=perp_k, kapanis=perp_k, hacim=np.zeros(len(ortak)))
        n = len(ortak)
        split = int(n * (1 - OOS_PAY))
        r_btc_full = getiriler(spot_k)
        r_btc_oos = getiriler(spot_k[split:])

        plist = ([{"lookback": 7, "esik": 0.0}, {"lookback": 30, "esik": 0.0},
                  {"lookback": 30, "esik": 0.0002}]
                 if sembol == "BTCUSDT" else [{"lookback": 30, "esik": 0.0}])
        pre = prereg_yap(
            did, "Perpetual Funding/Carry", "ABSOLUTE_RETURN",
            "Pozitif funding rejimlerinde long spot + short perp, yön riskine "
            "az bağımlı taşıma getirisi üretir; adverse reversal maliyetle temsil edilir.",
            [sembol], "1d",
            "Trailing lookback günün ortalama günlük funding toplamı > eşik "
            "iken pozisyon AÇIK (karar t-1 bilgisiyle). Getiri = (r_spot - r_perp)"
            " + günün funding toplamı.",
            {"combos": plist}, len(plist),
            "son %40 kronolojik cold-start", "730g warmup + 365g pencereler",
            "bacak başı %0.15 tur (komisyon+slip); iki bacak giriş/çıkışta",
            "mutlak net expectancy (cash benzeri taban=%0); BTC beta/korelasyon",
            ["oos_cagr", "oos_maxdd", "oos_sharpe", "btc_corr", "wf_pos"],
            ["oos_cagr<=0", "oos_maxdd>25%", "pozitif yil<2"],
            ["oos_cagr>0", "maxdd<=25%", "sharpe>=0.8", "|corr|<=0.3",
             "wf_cogunluk_pozitif", "trades>=10", "yil>=2/3 pozitif"],
            {"veri_kapsam": f"{len(ortak)} gun", "kaldiracsiz_1x1x_varsayim":
             "%100 sermaye 1x spot + cross-margin 1x short perp; likidasyon "
             "1x/1x'te bağlayıcı değildir ama borsa riski vardır"})
        detay, trial = [], 0
        eniyi_sharpe = -1e9
        eniyi_r_full = None
        for cfg in plist:
            mask_full = acik_maske_funding(fg, fo, ortak, idx_f,
                                           cfg["lookback"], cfg["esik"])
            kos = carry_kosu2(spot_a, perp_a, fon_gun_a, fon_oran_a, mask_full)
            # OOS cold
            ortak_o = ortak[split:]
            mask_o = mask_full[split:]
            idx_fo = {int(t): i for i, t in enumerate(fg)}
            fon_oran_o = np.array([
                fo[idx_fo[int(t)]] if int(t) in idx_fo else 0.0 for t in ortak_o])
            spot_o = BarSerisi(sembol=sembol, zaman_dilimi="1d", zaman_ms=ortak_o,
                               acilis=spot_k[split:], yuksek=spot_k[split:],
                               dusuk=spot_k[split:], kapanis=spot_k[split:],
                               hacim=np.zeros(len(ortak_o)))
            perp_o = BarSerisi(sembol=sembol + "-PERP", zaman_dilimi="1d",
                               zaman_ms=ortak_o, acilis=perp_k[split:],
                               yuksek=perp_k[split:], dusuk=perp_k[split:],
                               kapanis=perp_k[split:], hacim=np.zeros(len(ortak_o)))
            kos_o = carry_kosu2(spot_o, perp_o, ortak_o, fon_oran_o, mask_o)
            eqn, eqg = kos["equity_net"], kos["equity_gross"]
            r_s = np.diff(eqn) / np.array(eqn[:-1])
            r_so = np.diff(kos_o["equity_net"]) / np.array(kos_o["equity_net"][:-1])
            met_f = metrik_paketi(eqn, eqg, r_s, r_btc_full)
            met_o = metrik_paketi(kos_o["equity_net"], kos_o["equity_gross"],
                                  r_so, r_btc_oos)
            alt_yil = yil_alt_donerleri(ortak, r_s)
            wf = wf_pencereler(r_s, 730, 365)
            wf_pos = (sum(1 for x in wf if x > 0) / len(wf)) if wf else 0.0
            fs = kos["fon_serisi"]
            kons = (float(np.sum(np.sort(fs)[-max(1, len(fs)//10):]) /
                          max(np.sum(fs), 1e-12)) if fs.size else 0.0)
            detay.append({
                "params": cfg, "full": met_f, "oos": met_o,
                "alt_yil_net_pct": alt_yil, "wf_pencere_net_pct": wf,
                "wf_pos_oran": wf_pos, "funding_konsantrasyon_top10": kons,
                "pozisyon_gun": kos["pozisyon_gun"],
                "pozitif_fon_gun_orani": (kos["pozitif_fon_gun"] /
                                          max(kos["pozisyon_gun"], 1)),
                "trades": kos["trades"], "maliyet_usdt": kos["maliyet_toplam"],
                "gozlem_sayisi": int(len(r_s)),
            })
            if met_f["sharpe"] > eniyi_sharpe:
                eniyi_sharpe = met_f["sharpe"]
                eniyi_r_full = r_s
            trial += 1
        carry_serisi[sembol] = eniyi_r_full
        med_oos = {
            k: float(np.median([d["oos"][k] for d in detay]))
            for k in ("cagr_pct", "maks_dusuk_pct", "sharpe", "btc_korelasyon")}
        wf_med = float(np.median([d["wf_pos_oran"] for d in detay]))
        trades_med = int(np.median([d["trades"] for d in detay]))
        alt_birlesik = {}
        for d in detay:
            for y, v in d["alt_yil_net_pct"].items():
                alt_birlesik[y] = alt_birlesik.get(y, 0.0) + v
        sinif, sebep = siniflandir_abs(med_oos, alt_birlesik, wf_med, trades_med)
        aday_id = None
        if sinif == "VALIDATED_FOR_SHADOW":
            aday_id = did
            sy.aday_kaydet(did, lambda s, p: 0)  # shadow sinyal üretici ayrı bağlanır
        kayit = defter.kaydet_deney(pre, trial, {
            "oos_medyan": med_oos, "wf_pos_oran_medyan": wf_med,
            "alt_yil_birlesik": alt_birlesik, "detay": detay,
        }, sinif, aday_id=aday_id, not_=sebep)
        deneyler_out.append(kayit.sozluk())
        toplam_trial += trial
        print(f"[OK] {did}: {sinif} oos_cagr={med_oos['cagr_pct']:.2f}% "
              f"dd={med_oos['maks_dusuk_pct']:.1f}% corr={med_oos['btc_korelasyon']:.2f}")

    # ======================================================================
    #  F2 — BASIS / CASH-AND-CARRY (BTC)
    # ======================================================================
    did = "C2-F2-BASIS-BTCUSDT"
    ortak = vd.ortak_zaman_hizala([btc.zaman_ms, btc_perp.zaman_ms])
    idx_s = vd.zaman_indeksle(btc.zaman_ms, ortak)
    idx_p = vd.zaman_indeksle(btc_perp.zaman_ms, ortak)
    spot_k = np.array([btc.kapanis[idx_s[int(t)]] for t in ortak])
    perp_k = np.array([btc_perp.kapanis[idx_p[int(t)]] for t in ortak])
    idx_f = vd.zaman_indeksle(fon_btc_gun, ortak)
    fon_oran_a = np.array([
        fon_btc_oran[idx_f[int(t)]] if int(t) in idx_f else 0.0 for t in ortak])
    spot_a = BarSerisi(sembol="BTCUSDT", zaman_dilimi="1d", zaman_ms=ortak,
                       acilis=spot_k, yuksek=spot_k, dusuk=spot_k,
                       kapanis=spot_k, hacim=np.zeros(len(ortak)))
    perp_a = BarSerisi(sembol="BTCUSDT-PERP", zaman_dilimi="1d", zaman_ms=ortak,
                       acilis=perp_k, yuksek=perp_k, dusuk=perp_k,
                       kapanis=perp_k, hacim=np.zeros(len(ortak)))
    n = len(ortak)
    split = int(n * (1 - OOS_PAY))
    r_btc_full = getiriler(spot_k)
    r_btc_oos = getiriler(spot_k[split:])
    plist = [{"giris_esik": -0.0005, "cikis_esik": 0.0, "maks_tutgun": 10},
             {"giris_esik": -0.0005, "cikis_esik": 0.0, "maks_tutgun": 30},
             {"giris_esik": -0.0015, "cikis_esik": 0.0, "maks_tutgun": 30}]
    pre = prereg_yap(
        did, "Basis/Cash-and-Carry", "ABSOLUTE_RETURN",
        "Perp iskonto dönemlerinde (basis<-esik) kurulan nötr pozisyon "
        "konverjansı yakalamayı hedefler; girişler hindsight'sız kurala bağlı.",
        ["BTCUSDT"], "1d",
        "basis(t-1)=perp/spot-1 < giris_esik => gir; basis>=cikis_esik veya "
        "maks_tutgun dolunca cik. Pozisyon açıkken getiri=(r_spot-r_perp)+funding.",
        {"combos": plist}, len(plist),
        "son %40 kronolojik cold-start", "730g warmup + 365g pencereler",
        "bacak başı %0.15 tur; iki bacak giriş/çıkışta",
        "mutlak net expectancy; BTC beta/korelasyon",
        ["oos_cagr", "oos_maxdd", "oos_sharpe", "btc_corr"],
        ["oos_cagr<=0", "oos_maxdd>25%", "pozitif yil<2"],
        ["oos_cagr>0", "maxdd<=25%", "sharpe>=0.8", "|corr|<=0.3",
         "wf_cogunluk_pozitif", "trades>=10", "yil>=2/3 pozitif"],
        {"not": "F1'den AYRI deney soyu (girişi basis kuralı belirler)"})
    detay, trial = [], 0
    for cfg in plist:
        mask_full = acik_maske_basis(perp_k, spot_k, cfg["giris_esik"],
                                     cfg["cikis_esik"], cfg["maks_tutgun"])
        kos = carry_kosu2(spot_a, perp_a, ortak, fon_oran_a, mask_full)
        mask_o = mask_full[split:]
        ortak_o = ortak[split:]
        idx_fo = {int(t): i for i, t in enumerate(fon_btc_gun)}
        fon_oran_o = np.array([
            fon_btc_oran[idx_fo[int(t)]] if int(t) in idx_fo else 0.0
            for t in ortak_o])
        spot_o = BarSerisi(sembol="BTCUSDT", zaman_dilimi="1d", zaman_ms=ortak_o,
                           acilis=spot_k[split:], yuksek=spot_k[split:],
                           dusuk=spot_k[split:], kapanis=spot_k[split:],
                           hacim=np.zeros(len(ortak_o)))
        perp_o = BarSerisi(sembol="BTCUSDT-PERP", zaman_dilimi="1d",
                           zaman_ms=ortak_o, acilis=perp_k[split:],
                           yuksek=perp_k[split:], dusuk=perp_k[split:],
                           kapanis=perp_k[split:], hacim=np.zeros(len(ortak_o)))
        kos_o = carry_kosu2(spot_o, perp_o, ortak_o, fon_oran_o, mask_o)
        eqn, eqg = kos["equity_net"], kos["equity_gross"]
        r_s = np.diff(eqn) / np.array(eqn[:-1])
        r_so = np.diff(kos_o["equity_net"]) / np.array(kos_o["equity_net"][:-1])
        met_f = metrik_paketi(eqn, eqg, r_s, r_btc_full)
        met_o = metrik_paketi(kos_o["equity_net"], kos_o["equity_gross"],
                              r_so, r_btc_oos)
        alt_yil = yil_alt_donerleri(ortak, r_s)
        wf = wf_pencereler(r_s, 730, 365)
        wf_pos = (sum(1 for x in wf if x > 0) / len(wf)) if wf else 0.0
        detay.append({"params": cfg, "full": met_f, "oos": met_o,
                      "alt_yil_net_pct": alt_yil, "wf_pencere_net_pct": wf,
                      "wf_pos_oran": wf_pos, "trades": kos["trades"],
                      "gozlem_sayisi": int(len(r_s)),
                      "pozisyon_gun": kos["pozisyon_gun"],
                      "maliyet_usdt": kos["maliyet_toplam"]})
        trial += 1
    med_oos = {k: float(np.median([d["oos"][k] for d in detay]))
               for k in ("cagr_pct", "maks_dusuk_pct", "sharpe", "btc_korelasyon")}
    wf_med = float(np.median([d["wf_pos_oran"] for d in detay]))
    trades_med = int(np.median([d["trades"] for d in detay]))
    alt_birlesik = {}
    for d in detay:
        for y, v in d["alt_yil_net_pct"].items():
            alt_birlesik[y] = alt_birlesik.get(y, 0.0) + v
    sinif, sebep = siniflandir_abs(med_oos, alt_birlesik, wf_med, trades_med)
    aday_id = did if sinif == "VALIDATED_FOR_SHADOW" else None
    if aday_id:
        sy.aday_kaydet(did, lambda s, p: 0)
    kayit = defter.kaydet_deney(pre, trial, {
        "oos_medyan": med_oos, "wf_pos_oran_medyan": wf_med,
        "alt_yil_birlesik": alt_birlesik, "detay": detay,
    }, sinif, aday_id=aday_id, not_=sebep)
    deneyler_out.append(kayit.sozluk())
    toplam_trial += trial
    print(f"[OK] {did}: {sinif} oos_cagr={med_oos['cagr_pct']:.2f}% "
          f"dd={med_oos['maks_dusuk_pct']:.1f}% corr={med_oos['btc_korelasyon']:.2f}")

    # ======================================================================
    #  F3 — CROSS-EXCHANGE RELATIVE VALUE (keşif; VALIDATION YASAK üst sınır)
    # ======================================================================
    did = "C2-F3-XEXCH-BTCUSDT"
    try:
        gate = vd.borsa_spot_yukle("gateio", "BTC_USDT", "1d")
        kuco = vd.borsa_spot_yukle("kucoin", "BTCUSDT", "1d")
        ortakx = vd.ortak_zaman_hizala([btc.zaman_ms, gate.zaman_ms, kuco.zaman_ms])
        ix = [(vd.zaman_indeksle(s.zaman_ms, ortakx)) for s in (btc, gate, kuco)]
        kb = np.array([btc.kapanis[ix[0][int(t)]] for t in ortakx])
        kg = np.array([gate.kapanis[ix[1][int(t)]] for t in ortakx])
        kk = np.array([kuco.kapanis[ix[2][int(t)]] for t in ortakx])
        sapma = np.maximum.reduce([np.abs(kb / kg - 1), np.abs(kb / kk - 1),
                                   np.abs(kg / kk - 1)])
        sinir = (2 * UCRET_BACAK + XEXCH_SINIR_EK) / 100.0
        ustunde = sapma > sinir
        kalicilik = float(np.mean(ustunde[1:] & ustunde[:-1])) if ustunde.sum() else 0.0
        brut_ust_sinir = float(np.mean(np.maximum(sapma - sinir, 0.0))) * PPY * 100.0
        fpx = ";".join(vd.veri_parmak_izi(s) for s in (btc, gate, kuco))
        pre = prereg_yap(
            did, "Cross-Exchange Relative Value", "ABSOLUTE_RETURN",
            "Borsalar arası fiyat farkları işlem edilebilir taşıma fırsatı "
            "barındırabilir; ancak günlük barda eşzamanlı icra modelLENEMEZ.",
            ["binance/gateio/kucoin BTCUSDT"], "1d",
            "Keşif: maksimum çiftler-arası günlük kapanış sapması, maliyet "
            "sınırının üzerindeki gün oranı ve ertesi-gün kalıcılık oranı ölçülür.",
            {"analiz": 1}, 1, "tam örnek keşif", "uygulanamaz (keşif)",
            f"cift-yon tur %{2*UCRET_BACAK:.2f} +%{XEXCH_SINIR_EK:.2f} tampon",
            "ust-sınır brüt fırsat", ["sapma_istatistik", "kalicilik"],
            ["es zamanli icra modellenemiyor => validation yasak"],
            ["yalnizca NEEDS_MORE_EVIDENCE ust siniri (kesif etiketi zorunlu)"],
            {"veri": fpx, "sinir_pct": sinir * 100,
             "etiket": "EXPLORATORY — NOT VALIDATION"})
        sonuc_x = {
            "gun_sayisi": int(len(ortakx)),
            "ortalama_sapma_pct": float(sapma.mean() * 100),
            "p95_sapma_pct": float(np.percentile(sapma, 95) * 100),
            "maks_sapma_pct": float(sapma.max() * 100),
            "sinir_uzeri_gun_orani": float(ustunde.mean()),
            "ertesi_gun_kalicilik_orani": kalicilik,
            "brut_ust_sinir_yillik_pct": brut_ust_sinir,
        }
        sinif = "NEEDS_MORE_EVIDENCE"
        sebep = ("EXPLORATORY — NOT VALIDATION: eşzamanlı icra/latency günlük "
                 "veriden dürüstçe modellenemedi; üst-sınır bileşke maliyet "
                 f"sınırı %{sinir*100:.2f}. Kalıcılık {kalicilik:.0%}.")
        kayit = defter.kaydet_deney(pre, 1, sonuc_x, sinif, aday_id=None,
                                    not_=sebep)
        deneyler_out.append(kayit.sozluk())
        toplam_trial += 1
        print(f"[OK] {did}: {sinif} (kesif) kalici={kalicilik:.0%} "
              f"sinir_uzeri={ustunde.mean():.2%}")
    except Exception as e:
        print(f"[SKIP] {did}: {e}")

    # ======================================================================
    #  F4 — VOLATILITY TARGETING (DIVERSIFIER)
    # ======================================================================
    did = "C2-F4-VOLTGT-BTCUSDT"
    n = len(btc.kapanis)
    split = int(n * (1 - OOS_PAY))
    r_bh_full = getiriler(btc.kapanis)
    r_bh_oos = getiriler(btc.kapanis[split:])
    bh_eq_full = list(np.cumprod(1.0 + r_bh_full))
    bh_eq_oos = list(np.cumprod(1.0 + r_bh_oos))
    met_bh_oos = metrik_paketi([1.0] + bh_eq_oos, [1.0] + bh_eq_oos,
                               r_bh_oos, r_bh_oos)
    plist = [{"lookback": 30, "hedef_yillik": 60},
             {"lookback": 90, "hedef_yillik": 60},
             {"lookback": 30, "hedef_yillik": 45}]
    pre = prereg_yap(
        did, "Volatility Targeting", "DIVERSIFIER",
        "Yüksek gerçekleşen volatilitede maruziyeti azaltmak pasif yönlü "
        "maruziyetin düşüş/volatilite karakterini ekonomik olarak iyileştirebilir.",
        ["BTCUSDT"], "1d",
        "w_t = min(1, hedef_vol/gerceklesen_vol(L, t-1)); maliyet |Δw| üzerindendir.",
        {"combos": plist}, len(plist),
        "son %40 kronolojik cold-start", "730g warmup + 365g pencereler",
        "%0.15 birim devir üstünden (komisyon+slip)",
        "Portfolio A=pasif BTC vs Portfolio B=kural; DD/vol/Sharpe/yakalama",
        ["oos_dd_rel", "oos_vol_rel", "sharpe_delta", "capture_farki",
         "wf_dd_iyilesme", "en_kotu_yil"],
        ["risk azalimi yok", "net expectancy negatif", "sharpe pasifin altinda"],
        ["oos_maxdd<=0.75*pasif", "oos_vol<=0.80*pasif", "sharpe>=pasif",
         "downside_capture<upside_capture", "wf_dd_iyilesme>=%50",
         "en kotu yil pasiften iyi"],
        {"benchmark": "BTC buy&hold (mandat gereği uygun)"})
    detay, trial = [], 0
    for cfg in plist:
        kos = voltgt_kosu(np.asarray(btc.kapanis, dtype="float64"),
                          cfg["lookback"], cfg["hedef_yillik"])
        kos_o = voltgt_kosu(np.asarray(btc.kapanis[split:], dtype="float64"),
                            cfg["lookback"], cfg["hedef_yillik"])
        eqn = kos["equity_net"]
        r_s = np.diff(eqn) / np.array(eqn[:-1])
        eqno = kos_o["equity_net"]
        r_so = np.diff(eqno) / np.array(eqno[:-1])
        met_f = metrik_paketi(eqn, kos["equity_gross"], r_s, r_bh_full)
        met_o = metrik_paketi(eqno, kos_o["equity_gross"], r_so, r_bh_oos)
        alt_yil = yil_alt_donerleri(np.asarray(btc.zaman_ms[:len(r_s)]), r_s)
        alt_yil_bh = yil_alt_donerleri(np.asarray(btc.zaman_ms[:len(r_bh_full)]),
                                       r_bh_full)
        # WF: pencere DD iyileşmesi
        warm, boy = 730, 365
        iyilesme = []
        bas = warm
        ko_full = np.asarray(btc.kapanis, dtype="float64")
        while bas + boy <= len(ko_full):
            ks = voltgt_kosu(ko_full[bas - warm:bas + boy],
                             cfg["lookback"], cfg["hedef_yillik"])
            eqw = ks["equity_net"][warm:]
            rw = np.diff(eqw) / np.array(eqw[:-1])
            dd_s = ol._maks_dusuk(list(eqw))
            eqb = list(np.cumprod(1.0 + r_bh_full[bas:bas + boy]))
            dd_b = ol._maks_dusuk([1.0] + eqb)
            iyilesme.append(dd_s < dd_b)
            bas += boy
        wf_oran = float(np.mean(iyilesme)) if iyilesme else 0.0
        en_kotu_s = min(alt_yil.values()) if alt_yil else 0.0
        en_kotu_b = min(alt_yil_bh.values()) if alt_yil_bh else 0.0
        detay.append({"params": cfg, "full": met_f, "oos": met_o,
                      "alt_yil_net_pct": alt_yil, "alt_yil_bh_pct": alt_yil_bh,
                      "wf_dd_iyilesme_orani": wf_oran,
                      "nakit_gun_orani": kos["nakit_gun"] / max(len(r_s), 1),
                      "turnover": kos["turnover"],
                      "gozlem_sayisi": int(len(r_s)),
                      "fee_drag_pct": met_f["net_return_pct"] -
                                      met_f["gross_return_pct"]})
        trial += 1
    med_oos = {k: float(np.median([d["oos"][k] for d in detay]))
               for k in ("cagr_pct", "maks_dusuk_pct", "sharpe", "vol_pct",
                         "upside_capture_pct", "downside_capture_pct",
                         "btc_beta", "btc_korelasyon")}
    wf_med = float(np.median([d["wf_dd_iyilestirme_orani" if False else
                               "wf_dd_iyilesme_orani"] for d in detay]))
    enks = min(min(d["alt_yil_net_pct"].values()) for d in detay)
    enkb = min(min(d["alt_yil_bh_pct"].values()) for d in detay)
    sinif, sebep = siniflandir_div(med_oos, met_bh_oos, wf_med, enks, enkb)
    # Artımlı portföy testi (en iyi konfigürasyonla)
    en_iyi = max(detay, key=lambda d: d["oos"]["sharpe"])
    kos_iyi = voltgt_kosu(np.asarray(btc.kapanis, dtype="float64"),
                          en_iyi["params"]["lookback"],
                          en_iyi["params"]["hedef_yillik"])
    eqi = kos_iyi["equity_net"]
    r_iyi = np.diff(eqi) / np.array(eqi[:-1])
    pf_a = ol.portfoy_istatistik(1.0, 0.0, r_bh_full, r_iyi, PPY)
    pf_b = ol.portfoy_istatistik(0.0, 1.0, r_bh_full, r_iyi, PPY)
    pf_mix = ol.portfoy_istatistik(0.5, 0.5, r_bh_full, r_iyi, PPY)
    aday_id = did if sinif == "VALIDATED_FOR_SHADOW" else None
    if aday_id:
        sy.aday_kaydet(did, lambda s, p: 0)
    kayit = defter.kaydet_deney(pre, trial, {
        "oos_medyan": med_oos, "pasif_oos": met_bh_oos,
        "wf_dd_iyilesme_medyan": wf_med, "detay": detay,
        "portfoy_A_pasif": pf_a, "portfoy_B_kural": pf_b,
        "portfoy_50_50": pf_mix,
    }, sinif, aday_id=aday_id, not_=sebep)
    deneyler_out.append(kayit.sozluk())
    toplam_trial += trial
    print(f"[OK] {did}: {sinif} oos_dd={med_oos['maks_dusuk_pct']:.1f}% "
          f"(pasif {met_bh_oos['maks_dusuk_pct']:.1f}%) "
          f"sharpe={med_oos['sharpe']:.2f} (pasif {met_bh_oos['sharpe']:.2f})")

    # ======================================================================
    #  POST-HOC EXPLORATORY — Campaign-1 pozitif adayların çeşitlendirme özellikleri
    # ======================================================================
    from quant.strateji.aileler import trend_takibi
    tf_don = trend_takibi.varyant("donchian_kirilim")
    p1 = {"giris": 40, "cikis": 10}
    d_full = np.asarray(tf_don.durum(btc, p1), dtype="int64")
    zb = btc.zaman_ms
    n = len(btc.kapanis)
    split = int(n * (1 - OOS_PAY))

    def tf_fn(gk, gz):
        if len(gk) < 45:
            return 0
        ixz = int(np.searchsorted(zb, gz[-1]))
        if ixz >= len(zb) or int(zb[ixz]) != int(gz[-1]):
            return 0
        return int(d_full[ixz])

    res_tf = __import__("quant.v2.arkatest", fromlist=["backtest_et"]).backtest_et(
        kapanislar=list(btc.kapanis[split:]),
        zamanlar_ms=list(btc.zaman_ms[split:]),
        sinyal_fn=tf_fn, ucret_yuzde=0.1, kayma_yuzde=0.05)
    eq_tf = res_tf.equity
    r_tf = np.diff(eq_tf) / np.array(eq_tf[:-1])
    kor_tf = float(np.corrcoef(r_tf, r_bh_oos[:len(r_tf)])[0, 1]) \
        if len(r_tf) > 10 else 0.0
    mix = ol.portfoy_istatistik(0.7, 0.3, r_bh_oos[:len(r_tf)], r_tf, PPY)
    bh_only = ol.portfoy_istatistik(1.0, 0.0, r_bh_oos[:len(r_tf)], r_tf, PPY)
    exploratory = {
        "etiket": "EXPLORATORY — NOT VALIDATION",
        "aday": "Campaign-1 TF-BTC-DON (giris=40,cikis=10) — REJECTED kalir",
        "oos_btc_korelasyon": kor_tf,
        "portfoy_70_30_bh_tf": mix,
        "portfoy_100_bh": bh_only,
        "yorum": ("Korelasyon düsükse cesitlendirici olabilir; ANCAK bu POST-HOC "
                  "analizdir, promotion saglamaz. Ilginctir diye YENI preregistered "
                  "hipotez acilabilir."),
    }
    print(f"[EXP] post-hoc TF-DON corr(BTC)={kor_tf:.2f} "
          f"70/30 Sharpe {mix['sharpe']:.2f} vs BH {bh_only['sharpe']:.2f}")

    # ---- Artımlı / portföy değerlendirmesi (şeffaf, basit ağırlıklar) ----
    portfoy_artimli: dict = {}
    if len(carry_serisi) >= 2:
        r1 = carry_serisi["BTCUSDT"]
        r2 = carry_serisi["ETHUSDT"]
        m = min(len(r1), len(r2))
        kor_cift = float(np.corrcoef(r1[:m], r2[:m])[0, 1])
        pf_carry = ol.portfoy_istatistik(0.5, 0.5, r1, r2, PPY)
        nb = min(len(r_bh_full), m)
        pf_bhp = ol.portfoy_istatistik(1.0, 0.0, r_bh_full[:nb], r1[:nb], PPY)
        pf_mix10 = ol.portfoy_istatistik(0.9, 0.1, r_bh_full[:nb], r1[:nb], PPY)
        portfoy_artimli = {
            "not": ("F1-BTC ve F1-ETH AYNI mekanizmanın iki varlığıdır; "
                    "'ekonomik olarak ayrı' çoklu-strateji portföyü sayılmaz. "
                    "Aşağıda yalnızca şeffaf çapraz-varlık kombinasyonu ve "
                    "%10 pasif-bindirme artımlı etkisi raporlanır."),
            "carryBTC_carryETH_korelasyon": kor_cift,
            "portfoy_50_50_carryBTC_ETH": pf_carry,
            "portfoy_100_pasif_BTC": pf_bhp,
            "portfoy_90pasif_10carryBTC": pf_mix10,
            "sharpe_delta_10_bindirme": pf_mix10["sharpe"] - pf_bhp["sharpe"],
            "dd_delta_10_bindirme_pct": (pf_mix10["maks_dusuk_pct"] -
                                         pf_bhp["maks_dusuk_pct"]),
        }
        print(f"[PF] carryBTC~ETH corr={kor_cift:.2f} | 50/50 Sharpe="
              f"{pf_carry['sharpe']:.2f} DD={pf_carry['maks_dusuk_pct']:.1f}% | "
              f"90/10 dSharpe={pf_mix10['sharpe']-pf_bhp['sharpe']:+.2f}")

    # ---- çıktı ------------------------------------------------------------
    ozet = defter.ozet()
    val = [d["deney_id"] for d in deneyler_out if d["sinif"] == "VALIDATED_FOR_SHADOW"]
    cikti = {
        "kampanya": 2,
        "ozet": ozet,
        "toplam_trial": toplam_trial,
        "veri_parmak_izleri": fp_set,
        "maliyet_varsayimlari": {
            "bacak_tur_pct": UCRET_BACAK, "xexch_tampon_pct": XEXCH_SINIR_EK,
            "voltgt_devir_pct": UCRET_BACAK},
        "deneyler": deneyler_out,
        "portfoy_artimli": portfoy_artimli,
        "post_hoc_exploratory": exploratory,
        "mainnet_kilitli": True,
    }
    with open("measurements/second_campaign.json", "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2, default=str)
    print(f"\nTOPLAM deney={ozet['deney_sayisi']} trial={toplam_trial} "
          f"validated={len(val)}")
    print("Sonuclar -> measurements/second_campaign.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
