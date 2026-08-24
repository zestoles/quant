"""V2 — İLK EDGE KEŞİF KAMPANYASI (autonomous research factory).

Dört aileyle sınırlı, ön-kayıtlı (preregistered), brute-force'SIZ bir kampanya:
  1. Trend Following      (trend_takibi: ma_kesisim, donchian)
  2. Mean Reversion       (ortalama_donus)
  3. Cross-Sectional Mom  (evren portföyü)
  4. Cointegration/RelVal (koint_rotasyon: BTC-ETH)

Her program ÖNCE preregistration ile sabitlenir (fingerprint), ardından
walk-forward OOS + maliyet-sonrası metrikler + robustness (alt-dönem,
parametre mahallesi, DSR) çalıştırılır, sınıflandırılır ve araştırma
defterine (ledger) yazılır. Amaç edge bulmak DEĞİL; varsa sağlam edge'i
dürüstçe ölçmek, yoksa NO ROBUST EDGE FOUND demektir.

MAINNET KİLİTLİ: testnet/yerel veri dışında emir yok.
"""

from __future__ import annotations

import json
import os
import numpy as np

from quant.strateji.aileler import trend_takibi, ortalama_donus, kointegrasyon
from quant.strateji.tanim import BarSerisi, CiftSerisi
from quant.v2 import arkatest as ak
from quant.v2 import veri as vd
from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg
from quant.v2 import sinyal as sy

UCRET = 0.1          # % taker komisyon (Binance spot)
KAYMA = 0.05         # % deterministik kayma varsayımı
PPY = {"1d": 365.0, "1h": 365.0 * 24.0}
OOS_PAY = 0.4        # korunmuş OOS = son %40


# ---------------------------------------------------------------------------
#  Yardımcılar
# ---------------------------------------------------------------------------

def dilim_seri(seri: BarSerisi, bas: int, son: int) -> BarSerisi:
    return BarSerisi(
        sembol=seri.sembol, zaman_dilimi=seri.zaman_dilimi,
        zaman_ms=seri.zaman_ms[bas:son], acilis=seri.acilis[bas:son],
        yuksek=seri.yuksek[bas:son], dusuk=seri.dusuk[bas:son],
        kapanis=seri.kapanis[bas:son], hacim=seri.hacim[bas:son],
    )


def durum_fn_prep(seri: BarSerisi, strat, params: dict, min_look: int):
    """Precompute causal durum array; map each backtest bar via timestamp."""
    d = np.asarray(strat.durum(seri, params), dtype="int64")
    z = seri.zaman_ms

    def fn(gecmis_k, gecmis_z):
        if len(gecmis_k) < 2:
            return 0
        last = gecmis_z[-1]
        idx = int(np.searchsorted(z, last))
        if idx >= len(z) or int(z[idx]) != int(last):
            return 0
        if idx < min_look:
            return 0
        return int(d[idx])

    return fn


def min_look_of(params: dict) -> int:
    degerler = [int(v) for v in params.values() if isinstance(v, (int, float))]
    return max(degerler) + 5 if degerler else 30


def tek_varlik_kosu(seri: BarSerisi, strat, params: dict, ucret=UCRET, kayma=KAYMA):
    fn = durum_fn_prep(seri, strat, params, min_look_of(params))
    net = ak.backtest_et(kapanislar=list(seri.kapanis),
                         zamanlar_ms=list(seri.zaman_ms),
                         sinyal_fn=fn, ucret_yuzde=ucret, kayma_yuzde=kayma)
    gro = ak.backtest_et(kapanislar=list(seri.kapanis),
                         zamanlar_ms=list(seri.zaman_ms),
                         sinyal_fn=fn, ucret_yuzde=0.0, kayma_yuzde=0.0)
    return net, gro


# ---------------------------------------------------------------------------
#  Cross-Sectional Momentum (evren portföyü)
# ---------------------------------------------------------------------------

def csm_portfoy(M: np.ndarray, pencere: int, esik: float, reb: int,
                ucret=UCRET, kayma=KAYMA, k_en_iyi=3):
    n, m = M.shape
    R = np.zeros((n, m))
    R[1:] = M[1:] / M[:-1] - 1.0
    w = np.zeros(m)
    equity_net = [1.0]
    equity_gross = [1.0]
    trades = 0
    ucret_toplam = 0.0
    for t in range(1, n):
        if t >= pencere and (t % reb == 0):
            mom = M[t - 1] / M[t - pencere] - 1.0
            if esik > 0:
                mask = mom > esik
            else:
                order = np.argsort(mom)[::-1]
                mask = np.zeros(m, dtype=bool)
                cnt = 0
                for j in order:
                    if mom[j] > 0 and cnt < k_en_iyi:
                        mask[j] = True
                        cnt += 1
            w_yeni = np.where(mask, 1.0 / max(np.sum(mask), 1), 0.0) if mask.any() else np.zeros(m)
            turnover = float(np.sum(np.abs(w_yeni - w)))
            if turnover > 0:
                cf = turnover * (ucret + kayma) / 100.0
                ucret_toplam += equity_net[-1] * cf
                equity_net[-1] *= (1.0 - cf)
                trades += 1
            w = w_yeni
        r = float(np.sum(w * R[t]))
        equity_net.append(equity_net[-1] * (1.0 + r))
        equity_gross.append(equity_gross[-1] * (1.0 + r))
    return equity_net, equity_gross, trades, ucret_toplam


# ---------------------------------------------------------------------------
#  Cointegration / Relative Value (iki bacaklı)
# ---------------------------------------------------------------------------

def koint_ikili(cift: CiftSerisi, params: dict, ucret=UCRET, kayma=KAYMA):
    da, db = kointegrasyon.varyant("koint_rotasyon").durum(cift, params)
    da = np.asarray(da, dtype="int64")
    db = np.asarray(db, dtype="int64")
    n = len(cift)
    Ra = np.zeros(n)
    Rb = np.zeros(n)
    Ra[1:] = cift.a.kapanis[1:] / cift.a.kapanis[:-1] - 1.0
    Rb[1:] = cift.b.kapanis[1:] / cift.b.kapanis[:-1] - 1.0
    pos = 0
    equity_net = [1.0]
    equity_gross = [1.0]
    trades = 0
    ucret_toplam = 0.0
    for t in range(1, n):
        hedef = 1 if da[t - 1] else (2 if db[t - 1] else 0)
        if hedef != pos:
            if hedef != 0 or pos != 0:
                cf = (ucret + kayma) / 100.0
                ucret_toplam += equity_net[-1] * cf
                equity_net[-1] *= (1.0 - cf)
                trades += 1
            pos = hedef
        r = Ra[t] if pos == 1 else (Rb[t] if pos == 2 else 0.0)
        equity_net.append(equity_net[-1] * (1.0 + r))
        equity_gross.append(equity_gross[-1] * (1.0 + r))
    return equity_net, equity_gross, trades, ucret_toplam


# ---------------------------------------------------------------------------
#  Metrik & sınıflandırma
# ---------------------------------------------------------------------------

def dsr_p_deger(sr: float, n_obs: int, n_trials: int) -> float:
    import math
    try:
        from scipy.stats import norm
        cdf = norm.cdf
    except Exception:
        from math import erf, sqrt
        cdf = lambda x: 0.5 * (1.0 + erf(x / sqrt(2.0)))
    if n_obs < 10:
        return 1.0
    M = max(n_trials, 1)
    exp_max = math.sqrt(math.log(M) / (n_obs - 1)) if n_obs > 1 else 0.0
    z = math.sqrt(n_obs - 1) * (sr - exp_max)
    return max(0.0, min(1.0, 1.0 - cdf(z)))


def siniflandir(oos_net_pct: float, robust: bool, dd: float,
                dsr_p: float, trades: int, gross_net_fark: float,
                bench_excess_pct: float) -> tuple[str, str]:
    if oos_net_pct <= 0:
        return "REJECTED", f"OOS net getiri <= 0 ({oos_net_pct:.2f}%)"
    if bench_excess_pct <= 0:
        return "REJECTED", (
            f"Pasif benchmark (buy&hold) altında (fazlalık {bench_excess_pct:.1f}%); "
            "fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutun"
            "un gerisinde)")
    if gross_net_fark > 0 and oos_net_pct <= 0:
        return "REJECTED", "Yalnızca gross kârlı; maliyet sonrası edge yok"
    if not robust:
        return "NEEDS_MORE_EVIDENCE", "Walk-forward robust kenar yok (tutarsız OOS)"
    if dd > 60.0:
        return "NEEDS_MORE_EVIDENCE", f"Maksimum düşüş çok yüksek ({dd:.1f}%)"
    if dsr_p >= 0.05:
        return "NEEDS_MORE_EVIDENCE", f"DSR anlamsız (p={dsr_p:.3f}) — çoklu test düzeltmesi"
    if trades < 10:
        return "NEEDS_MORE_EVIDENCE", f"Örneklem yetersiz (trade={trades})"
    return "VALIDATED_FOR_SHADOW", "OOS+, robust, DSR anlamlı, düşüş kontrollü, yeterli örneklem"


# ---------------------------------------------------------------------------
#  Ana kampanya
# ---------------------------------------------------------------------------

def main() -> int:
    _lf = "measurements/research_ledger.jsonl"
    if os.path.exists(_lf):
        os.remove(_lf)
    defter = lg.ResearchLedger()
    sonuclar = []
    toplam_trial = 0

    # --- TREND FOLLOWING (BTC 1d) ---
    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    fp_btc = vd.veri_parmak_izi(btc)
    tf_ma = trend_takibi.varyant("ma_kesisim")
    tf_don = trend_takibi.varyant("donchian_kirilim")

    tf_deneyler = [
        ("TF-BTC-MA", "Trend Following", btc, tf_ma,
         [{"kisa": 20, "uzun": 100}, {"kisa": 20, "uzun": 200}, {"kisa": 50, "uzun": 200}],
         "BTCUSDT", "1d"),
        ("TF-BTC-DON", "Trend Following", btc, tf_don,
         [{"giris": 40, "cikis": 10}, {"giris": 60, "cikis": 20}],
         "BTCUSDT", "1d"),
    ]
    eth = vd.bar_serisi_yukle("ETHUSDT", "1d")
    tf_deneyler.append(
        ("TF-ETH-MA", "Trend Following", eth, tf_ma,
         [{"kisa": 20, "uzun": 100}, {"kisa": 20, "uzun": 200}, {"kisa": 50, "uzun": 200}],
         "ETHUSDT", "1d"))

    for did, aile, seri, strat, plist, sembol, tf in tf_deneyler:
        pre = pr.Preregistration(
            deney_id=did, aile=aile,
            ekonomik_gerekce="Uzun vadeli fiyat trendi momentumu; kırılım/MA kesişimiyle yakalanır.",
            sembol_evreni=[sembol], zaman_dilimi=tf,
            sinyal_mantigi="MA kesişimi / Donchian kanal kırılımı (uzun-only, spot).",
            parametre_araligi={"param_combos": plist},
            maks_deneme_sayisi=len(plist),
            egitim_donemi="2017-2026 (tam geçmiş, fixed-param)",
            oos_donemi="son %40 kronolojik (cold start)",
            walk_forward_plani="730g warmup + 365g test, 365g adim, kayan pencere",
            maliyet_modeli=f"komisyon {UCRET}% + kayma {KAYMA}% (deterministik)",
            benchmark=f"{sembol} buy&hold",
            birincil_metrikler=["oos_net_return_pct", "robust_kenar", "sharpe", "max_dd", "dsr"],
            reddetme_kriterleri=["oos_net<=0", "yalnizca gross karli", "dd>60%", "dsr_p>=0.05"],
            terfi_kriterleri=["oos_net>0", "robust_kenar", "dd<=60%", "dsr_p<0.05", "trade>=10"],
            ek_alanlar={"veri_parmak_izi": vd.veri_parmak_izi(seri)},
        )
        oos_net_list = []
        robust_all = []
        trial = 0
        detay = []
        for p in plist:
            net, gro = tek_varlik_kosu(seri, strat, p)
            split = int(len(seri) * (1 - OOS_PAY))
            seri_oos = dilim_seri(seri, split, len(seri))
            net_o, gro_o = tek_varlik_kosu(seri_oos, strat, p)
            bh_full = seri.kapanis[-1] / seri.kapanis[0] - 1.0
            bh_oos = seri_oos.kapanis[-1] / seri_oos.kapanis[0] - 1.0
            met_full = ol.kampanya_metrikleri(
                equity_net=net.equity, equity_gross=gro.equity,
                baslangic=net.baslangic_usdt, ucret_toplam=net.ucret_toplam,
                trade_count=net.islem_sayisi, periods_per_year=PPY[tf],
                benchmark_return=bh_full, kayma_yuzde=KAYMA)
            met_oos = ol.kampanya_metrikleri(
                equity_net=net_o.equity, equity_gross=gro_o.equity,
                baslangic=net_o.baslangic_usdt, ucret_toplam=net_o.ucret_toplam,
                trade_count=net_o.islem_sayisi, periods_per_year=PPY[tf],
                benchmark_return=bh_oos, kayma_yuzde=KAYMA)
            # walk-forward
            wf = ak.yuruyen_pencere(
                kapanislar=list(seri.kapanis), zamanlar_ms=list(seri.zaman_ms),
                sinyal_fn=durum_fn_prep(seri, strat, p, min_look_of(p)),
                egitim_boyu=730, test_boyu=365, adim=365,
                ucret_yuzde=UCRET, kayma_yuzde=KAYMA)
            kr = ak.kenar_raporu(wf)
            robust_all.append(kr["robust_kenar"])
            oos_net_list.append(met_oos["net_return_pct"])
            dsr_p = dsr_p_deger(met_full["sharpe"], len(net.equity), 16)
            detay.append({"params": p, "full": met_full, "oos": met_oos,
                          "wf": kr, "dsr_p": dsr_p})
            trial += 1
        oos_net_med = float(np.median(oos_net_list))
        robust = bool(np.all(robust_all)) and any(robust_all)
        # DSR en iyi full sharpe üzerinden
        dsr_p = min(d["dsr_p"] for d in detay)
        dd = max(d["oos"]["maks_dusuk_pct"] for d in detay)
        trades = max(d["oos"]["trade_count"] for d in detay)
        gross_net = max(d["oos"]["gross_return_pct"] - d["oos"]["net_return_pct"] for d in detay)
        bench_excess_med = float(np.median([d["oos"]["benchmark_excess_pct"] for d in detay])); sinif, sebep = siniflandir(oos_net_med, robust, dd, dsr_p, trades, gross_net, bench_excess_med)
        aday_id = None
        kayit = defter.kaydet_deney(pre, trial, {
            "ois_net_medyan_pct": oos_net_med, "robust": robust,
            "dsr_p": dsr_p, "maks_dd_oos": dd, "detay": detay,
        }, sinif, aday_id=aday_id, not_=sebep)
        sonuclar.append(kayit.sozluk())
        toplam_trial += trial
        print(f"[OK] {did}: sinif={sinif} oos_net_medyan={oos_net_med:.2f}% dsr_p={dsr_p:.3f}")

    # --- MEAN REVERSION (BTC 1d ve 1h) ---
    mr = ortalama_donus.varyant("ortalama_donus")
    mr_deneyler = [
        ("MR-BTC-1d", "Mean Reversion", btc, "BTCUSDT", "1d",
         [{"pencere_gun": 100, "sapma_esigi": 0.10, "cikis": "tam"},
          {"pencere_gun": 200, "sapma_esigi": 0.15, "cikis": "tam"}]),
    ]
    btc1h = vd.bar_serisi_yukle("BTCUSDT", "1h")
    mr_deneyler_1h_fp = vd.veri_parmak_izi(btc1h)

    for did, aile, seri, sembol, tf, plist in mr_deneyler:
        pre = pr.Preregistration(
            deney_id=did, aile=aile,
            ekonomik_gerekce="Fiyat uzun ortalamanın altına saparak aşırı satılır; ortalamaya dönüş beklenir.",
            sembol_evreni=[sembol], zaman_dilimi=tf,
            sinyal_mantigi="Referans ortalamadan sapma esigiyle uzun giriş, tam/kismi çıkış.",
            parametre_araligi={"param_combos": plist},
            maks_deneme_sayisi=len(plist),
            egitim_donemi="2017-2026 (fixed-param)",
            oos_donemi="son %40 kronolojik (cold start)",
            walk_forward_plani="730g warmup + 365g test, 365g adim",
            maliyet_modeli=f"komisyon {UCRET}% + kayma {KAYMA}%",
            benchmark=f"{sembol} buy&hold",
            birincil_metrikler=["oos_net_return_pct", "turnover", "robust_kenar"],
            reddetme_kriterleri=["oos_net<=0", "maliyet sonrasi edge kaybi", "asiri turnover"],
            terfi_kriterleri=["oos_net>0", "robust_kenar", "turnover makul"],
            ek_alanlar={"veri_parmak_izi": vd.veri_parmak_izi(seri)},
        )
        oos_net_list, robust_all, detay = [], [], []
        trial = 0
        for p in plist:
            net, gro = tek_varlik_kosu(seri, mr, p)
            split = int(len(seri) * (1 - OOS_PAY))
            seri_oos = dilim_seri(seri, split, len(seri))
            net_o, gro_o = tek_varlik_kosu(seri_oos, mr, p)
            bh_oos = seri_oos.kapanis[-1] / seri_oos.kapanis[0] - 1.0
            bh_full = seri.kapanis[-1] / seri.kapanis[0] - 1.0
            met_full = ol.kampanya_metrikleri(
                equity_net=net.equity, equity_gross=gro.equity,
                baslangic=net.baslangic_usdt, ucret_toplam=net.ucret_toplam,
                trade_count=net.islem_sayisi, periods_per_year=PPY[tf],
                benchmark_return=bh_full, kayma_yuzde=KAYMA)
            met_oos = ol.kampanya_metrikleri(
                equity_net=net_o.equity, equity_gross=gro_o.equity,
                baslangic=net_o.baslangic_usdt, ucret_toplam=net_o.ucret_toplam,
                trade_count=net_o.islem_sayisi, periods_per_year=PPY[tf],
                benchmark_return=bh_oos, kayma_yuzde=KAYMA)
            wf = ak.yuruyen_pencere(
                kapanislar=list(seri.kapanis), zamanlar_ms=list(seri.zaman_ms),
                sinyal_fn=durum_fn_prep(seri, mr, p, min_look_of(p)),
                egitim_boyu=730, test_boyu=365, adim=365,
                ucret_yuzde=UCRET, kayma_yuzde=KAYMA)
            kr = ak.kenar_raporu(wf)
            robust_all.append(kr["robust_kenar"])
            oos_net_list.append(met_oos["net_return_pct"])
            dsr_p = dsr_p_deger(met_full["sharpe"], len(net.equity), 16)
            detay.append({"params": p, "full": met_full, "oos": met_oos,
                          "wf": kr, "dsr_p": dsr_p})
            trial += 1
        oos_net_med = float(np.median(oos_net_list))
        robust = bool(np.all(robust_all)) and any(robust_all)
        dsr_p = min(d["dsr_p"] for d in detay)
        dd = max(d["oos"]["maks_dusuk_pct"] for d in detay)
        trades = max(d["oos"]["trade_count"] for d in detay)
        # turnover check: mean turnover across trials
        turn = float(np.mean([d["oos"]["turnover_oran"] for d in detay]))
        gross_net = max(d["oos"]["gross_return_pct"] - d["oos"]["net_return_pct"] for d in detay)
        bench_excess_med = float(np.median([d["oos"]["benchmark_excess_pct"] for d in detay])); sinif, sebep = siniflandir(oos_net_med, robust, dd, dsr_p, trades, gross_net, bench_excess_med)
        if sinif == "VALIDATED_FOR_SHADOW":
            sinif = "NEEDS_MORE_EVIDENCE"
            sebep += " (MR: ek turnover/stability kanıtı gerek)"
        aday_id = None
        kayit = defter.kaydet_deney(pre, trial, {
            "ois_net_medyan_pct": oos_net_med, "robust": robust,
            "dsr_p": dsr_p, "maks_dd_oos": dd, "turnover": turn, "detay": detay,
        }, sinif, aday_id=aday_id, not_=sebep)
        sonuclar.append(kayit.sozluk())
        toplam_trial += trial
        print(f"[OK] {did}: sinif={sinif} oos_net_medyan={oos_net_med:.2f}% turnover={turn:.2f}")

    # --- CROSS-SECTIONAL MOMENTUM (evren) ---
    aday_evren = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "AAVEUSDT", "ADAUSDT",
                  "ALGOUSDT", "ARBUSDT", "ATOMUSDT", "AVAXUSDT", "AXSUSDT",
                  "BCHUSDT", "CHZUSDT"]
    mevcut = [s for s in aday_evren if os.path.exists(
        os.path.join("data", "processed", "binance", "spot", s, "1d.parquet"))]
    M, Z, _semboller = vd.evren_matris(mevcut, "1d")
    fp_evren = vd.veri_parmak_izi(btc)
    csm_plist = [{"pencere": 90, "esik": 0.0}, {"pencere": 90, "esik": 0.05}]
    pre = pr.Preregistration(
        deney_id="CSM-EVREN-1d", aile="Cross-Sectional Momentum",
        ekonomik_gerekce="Varlıklar arası göreceli momentum; geçmişte en çok yükseleni tutarak sübvansif getiri.",
        sembol_evreni=mevcut, zaman_dilimi="1d",
        sinyal_mantigi="Pencere içi göreceli getiriye göre evreni sırala; en yüksek momentumlu k kadarını eşit ağırlıkla tut (uzun-only).",
        parametre_araligi={"param_combos": csm_plist},
        maks_deneme_sayisi=len(csm_plist),
        egitim_donemi="2017-2026 (fixed-param, no selection)",
        oos_donemi="son %40 kronolojik (cold start)",
        walk_forward_plani="kronolojik OOS + alt-dönem stabilite",
        maliyet_modeli=f"komisyon {UCRET}% + kayma {KAYMA}% (turnover üstünden)",
        benchmark="BTC buy&hold ve evren eşit-ağırlık buy&hold",
        birincil_metrikler=["oos_net_return_pct", "benchmark_excess", "robust_kenar"],
        reddetme_kriterleri=["oos_net<=0", "benchmark_alti", "survivorship_bias"],
        terfi_kriterleri=["oos_net>0", "benchmark_excess>0", "robust"],
        ek_alanlar={"evren": mevcut, "veri_parmak_izi": fp_evren,
                    "survivorship_note": "Yalnizca su an listelenen varliklar; delisted yok (bilinen sinir)"},
    )
    oos_net_list, detay = [], []
    trial = 0
    n = M.shape[0]
    split = int(n * (1 - OOS_PAY))
    for cfg in csm_plist:
        en, eg, tr, ut = csm_portfoy(M, cfg["pencere"], cfg["esik"], reb=30)
        en_o, eg_o, tr_o, ut_o = csm_portfoy(M[split:], cfg["pencere"], cfg["esik"], reb=30)
        # benchmark: BTC buy&hold ve evren EW buy&hold
        bt = M[:, 0]
        bh_full = bt[-1] / bt[0] - 1.0
        bh_oos = bt[split:] [-1] / bt[split:] [0] - 1.0
        ew_full = float(np.prod(1.0 + (M[1:] / M[:-1] - 1.0).mean(axis=1)) - 1.0)
        met_full = ol.kampanya_metrikleri(
            equity_net=en, equity_gross=eg, baslangic=1.0, ucret_toplam=ut,
            trade_count=tr, periods_per_year=PPY["1d"], benchmark_return=bh_full,
            kayma_yuzde=KAYMA)
        met_oos = ol.kampanya_metrikleri(
            equity_net=en_o, equity_gross=eg_o, baslangic=1.0, ucret_toplam=ut_o,
            trade_count=tr_o, periods_per_year=PPY["1d"], benchmark_return=bh_oos,
            kayma_yuzde=KAYMA)
        # alt-dönem stabilite: ilk/yarı vs ikinci yarı (full)
        y = n // 2
        en_a, _, tra, _ = csm_portfoy(M[:y], cfg["pencere"], cfg["esik"], reb=30)
        en_b, _, trb, _ = csm_portfoy(M[y:], cfg["pencere"], cfg["esik"], reb=30)
        alt_bolum = {"ilk_yari_net_pct": (en_a[-1] - 1) * 100,
                     "ikinci_yari_net_pct": (en_b[-1] - 1) * 100}
        robust = (met_oos["net_return_pct"] > 0) and (alt_bolum["ilk_yari_net_pct"] > 0
                                                      or alt_bolum["ikinci_yari_net_pct"] > 0)
        oos_net_list.append(met_oos["net_return_pct"])
        dsr_p = dsr_p_deger(met_full["sharpe"], len(en), 16)
        detay.append({"params": cfg, "full": met_full, "oos": met_oos,
                      "alt_bolum": alt_bolum, "dsr_p": dsr_p, "robust": robust})
        trial += 1
    oos_net_med = float(np.median(oos_net_list))
    robust = all(d["robust"] for d in detay)
    dsr_p = min(d["dsr_p"] for d in detay)
    dd = max(d["oos"]["maks_dusuk_pct"] for d in detay)
    trades = max(d["oos"]["trade_count"] for d in detay)
    gross_net = max(d["oos"]["gross_return_pct"] - d["oos"]["net_return_pct"] for d in detay)
    bench_excess_med = float(np.median([d["oos"]["benchmark_excess_pct"] for d in detay])); sinif, sebep = siniflandir(oos_net_med, robust, dd, dsr_p, trades, gross_net, bench_excess_med)
    aday_id = None
    kayit = defter.kaydet_deney(pre, trial, {
        "ois_net_medyan_pct": oos_net_med, "robust": robust, "dsr_p": dsr_p,
        "maks_dd_oos": dd, "detay": detay,
    }, sinif, aday_id=aday_id, not_=sebep)
    sonuclar.append(kayit.sozluk())
    toplam_trial += trial
    print(f"[OK] CSM-EVREN-1d: sinif={sinif} oos_net_medyan={oos_net_med:.2f}% dsr_p={dsr_p:.3f}")

    # --- COINTEGRATION / RELATIVE VALUE (BTC-ETH) ---
    eth_s = vd.bar_serisi_yukle("ETHUSDT", "1d")
    cift = CiftSerisi.hizala(btc, eth_s)
    fp_cift = vd.veri_parmak_izi(btc) + vd.veri_parmak_izi(eth_s)
    koint_plist = [
        {"pencere": 250, "yeniden_tahmin": 50, "giris_esigi": 2.0, "cikis_esigi": 0.5},
        {"pencere": 500, "yeniden_tahmin": 50, "giris_esigi": 2.0, "cikis_esigi": 0.5},
    ]
    pre = pr.Preregistration(
        deney_id="COINT-BTC-ETH-1d", aile="Cointegration / Relative Value",
        ekonomik_gerekce="BTC-ETH fiyatları uzun dönemde ortak bir trends'e bağlı; spread z-skoru aşırı sapmalarda düzelir.",
        sembol_evreni=["BTCUSDT", "ETHUSDT"], zaman_dilimi="1d",
        sinyal_mantigi="Kayan pencere OLS hedge oranıyla spread z-skoru; ucuz bacağa gir, pahalıya çık (göreli değer rotasyonu, uzun-only).",
        parametre_araligi={"param_combos": koint_plist},
        maks_deneme_sayisi=len(koint_plist),
        egitim_donemi="2017-2026 (fixed-param)",
        oos_donemi="son %40 kronolojik (cold start)",
        walk_forward_plani="kronolojik OOS + alt-dönem stabilite + yapısal kırılma notu",
        maliyet_modeli=f"komisyon {UCRET}% + kayma {KAYMA}%",
        benchmark="BTC buy&hold",
        birincil_metrikler=["oos_net_return_pct", "robust_kenar", "max_dd"],
        reddetme_kriterleri=["oos_net<=0", "selection_bias", "yapısal_kirilma"],
        terfi_kriterleri=["oos_net>0", "robust", "dd kontrollü"],
        ek_alanlar={"veri_parmak_izi": fp_cift,
                    "selection_note": "BTC-ETH apriori secildi (mining yok) -> dusuk selection bias"},
    )
    oos_net_list, detay = [], []
    trial = 0
    n = len(cift)
    split = int(n * (1 - OOS_PAY))
    cift_oos = CiftSerisi.hizala(dilim_seri(btc, split, n), dilim_seri(eth_s, split, n))
    for cfg in koint_plist:
        en, eg, tr, ut = koint_ikili(cift, cfg)
        en_o, eg_o, tr_o, ut_o = koint_ikili(cift_oos, cfg)
        bh_full = btc.kapanis[-1] / btc.kapanis[0] - 1.0
        bh_oos = btc.kapanis[split:] [-1] / btc.kapanis[split:] [0] - 1.0
        met_full = ol.kampanya_metrikleri(
            equity_net=en, equity_gross=eg, baslangic=1.0, ucret_toplam=ut,
            trade_count=tr, periods_per_year=PPY["1d"], benchmark_return=bh_full,
            kayma_yuzde=KAYMA)
        met_oos = ol.kampanya_metrikleri(
            equity_net=en_o, equity_gross=eg_o, baslangic=1.0, ucret_toplam=ut_o,
            trade_count=tr_o, periods_per_year=PPY["1d"], benchmark_return=bh_oos,
            kayma_yuzde=KAYMA)
        y = n // 2
        cift_a = CiftSerisi.hizala(dilim_seri(btc, 0, y), dilim_seri(eth_s, 0, y))
        cift_b = CiftSerisi.hizala(dilim_seri(btc, y, n), dilim_seri(eth_s, y, n))
        en_a, _, tra, _ = koint_ikili(cift_a, cfg)
        en_b, _, trb, _ = koint_ikili(cift_b, cfg)
        alt_bolum = {"ilk_yari_net_pct": (en_a[-1] - 1) * 100,
                     "ikinci_yari_net_pct": (en_b[-1] - 1) * 100}
        robust = (met_oos["net_return_pct"] > 0) and (alt_bolum["ilk_yari_net_pct"] > 0
                                                      or alt_bolum["ikinci_yari_net_pct"] > 0)
        oos_net_list.append(met_oos["net_return_pct"])
        dsr_p = dsr_p_deger(met_full["sharpe"], len(en), 16)
        detay.append({"params": cfg, "full": met_full, "oos": met_oos,
                      "alt_bolum": alt_bolum, "dsr_p": dsr_p, "robust": robust})
        trial += 1
    oos_net_med = float(np.median(oos_net_list))
    robust = all(d["robust"] for d in detay)
    dsr_p = min(d["dsr_p"] for d in detay)
    dd = max(d["oos"]["maks_dusuk_pct"] for d in detay)
    trades = max(d["oos"]["trade_count"] for d in detay)
    gross_net = max(d["oos"]["gross_return_pct"] - d["oos"]["net_return_pct"] for d in detay)
    bench_excess_med = float(np.median([d["oos"]["benchmark_excess_pct"] for d in detay])); sinif, sebep = siniflandir(oos_net_med, robust, dd, dsr_p, trades, gross_net, bench_excess_med)
    aday_id = None
    kayit = defter.kaydet_deney(pre, trial, {
        "ois_net_medyan_pct": oos_net_med, "robust": robust, "dsr_p": dsr_p,
        "maks_dd_oos": dd, "detay": detay,
    }, sinif, aday_id=aday_id, not_=sebep)
    sonuclar.append(kayit.sozluk())
    toplam_trial += trial
    print(f"[OK] COINT-BTC-ETH-1d: sinif={sinif} oos_net_medyan={oos_net_med:.2f}% dsr_p={dsr_p:.3f}")

    # --- Aile-içi tutarlılık kontrolü (directive §7) ---
    # Bir ailede bir deney VALIDATED ama başka bir deney OOS<=0 ise edge
    # varlık/rejim üzerinde çöküyordur -> robust DEĞİL, NEEDS_MORE'a düşür.
    by_aile: dict[str, list[dict]] = {}
    for r in sonuclar:
        by_aile.setdefault(r["aile"], []).append(r)
    for aile, rs in by_aile.items():
        if any(r["sinif"] == "VALIDATED_FOR_SHADOW" for r in rs):
            if any(r["sonuc_ozeti"].get("ois_net_medyan_pct", 1) <= 0 for r in rs):
                for r in rs:
                    if r["sinif"] == "VALIDATED_FOR_SHADOW":
                        r["sinif"] = "NEEDS_MORE_EVIDENCE"
                        r["not"] = (r.get("not", "") +
                                    "; AILE-ICI COPKUS: baska bir sembol OOS<=0 "
                                    "-> edge varlik/rejim uzerinde robust degil")
    # Defteri güncel hâliyle yeniden yaz (tutarlı sınıflandırma)
    with open(defter.yol, "w", encoding="utf-8") as f:
        for r in sonuclar:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")

    # --- Çıktı ---
    cikti = {
        "ozet": defter.ozet(),
        "toplam_trial": toplam_trial,
        "veri_parmak_izleri": {"BTC_1d": fp_btc, "ETH_1d": vd.veri_parmak_izi(eth),
                               "BTC_1h": mr_deneyler_1h_fp,
                               "evren": fp_evren, "cift": fp_cift},
        "deneyler": sonuclar,
        "mainnet_kilitli": True,
    }
    with open("measurements/first_campaign.json", "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=2, default=str)
    print(f"\nTOPLAM deney={defter.ozet()['deney_sayisi']} trial={toplam_trial}")
    print("Sonuclar -> measurements/first_campaign.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
