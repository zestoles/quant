"""V2 — CARRY ADVERSARIAL VALIDATION (Campaign-3).

Amaç edge'i BÜYÜTMEK değil; gerçek sermaye/execution koşullarında çürütmek.
Preregistered: sermaye modelleri A-D, stres seti, maliyet ızgarası, breadth
kuralı ve sınıflandırma kapıları ÖNCE fingerprint'lenir (ledger_c3).
Campaign-2 artifact'lerine dokunulmaz.
"""

from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

from quant.strateji.tanim import BarSerisi
from quant.v2 import veri as vd
from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg

PPY = 365.0
OOS_PAY = 0.4

_spec = importlib.util.spec_from_file_location(
    "kam60", r"C:\quant\scripts\60_v2_kampanya2.py")
kam60 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kam60)

# ---- PREREGISTERED (sonuçlardan önce sabit) -------------------------------
SERMAYE_MODELLERI = {                       # toplam bağlı sermaye (spot notional=1)
    "A_idealize": 1.00,        # Campaign-2 varsayımı (cross-margin 1x/1x)
    "B_ayrik": 2.00,           # her bacak tam fonlu, kaldıraç yok
    "C_gercekci": 1.40,        # spot 1.0 + perp marj 0.30 (IMR%10 x3 tampon) + rezerv 0.10
    "D_siddetli_kesinti": 2.50,
}
PERP_MARJ_C = 0.30
STRESLER = ["basis_genisleme_+%2_gunluk", "siddetli_hareket_spot-20/perp-18",
            "uzun_negatif_funding_r90", "en_uzun_negatif_streak",
            "tek_bacak_gecikme_1g", "tek_bacak_gecikme_3g"]
MALIYET_IZGARASI = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.45]  # bacak başı tur %
KONSANTRASYON_ESIK = 60.0     # % — top10% funding payı üst sınırı
BREAKEVEN_MIN_MULT = 2.0      # taban maliyetin kaç katı dayanmalı
KAPSAM_MIN_GUN = 900          # breadth uygunluk barı (prereg)


def getiriler(k):
    r = np.zeros(len(k))
    r[1:] = k[1:] / k[:-1] - 1.0
    return r


def hizali_uret(spot, perp, fon_gun, fon_oran):
    ortak = vd.ortak_zaman_hizala([spot.zaman_ms, perp.zaman_ms, fon_gun])
    isx = vd.zaman_indeksle(spot.zaman_ms, ortak)
    ipx = vd.zaman_indeksle(perp.zaman_ms, ortak)
    ifx = vd.zaman_indeksle(fon_gun, ortak)
    sk = np.array([spot.kapanis[isx[int(t)]] for t in ortak])
    pk = np.array([perp.kapanis[ipx[int(t)]] for t in ortak])
    fo = np.array([fon_oran[ifx[int(t)]] if int(t) in ifx else 0.0 for t in ortak])
    n = len(ortak)
    split = int(n * (1 - OOS_PAY))
    return ortak, sk, pk, fo, split


def maske_funding(fon_oran_full, ortak_idx_fo, gun_sayisi, lookback=30, esik=0.0):
    """Ortak eksende trailing ortalama funding > esik (yalnızca geçmiş)."""
    deger = np.array([fon_oran_full[i] if i is not None else 0.0
                      for i in ortak_idx_fo])
    n = len(deger)
    maske = np.zeros(n, dtype=bool)
    for t in range(1, n):
        p = deger[max(0, t - lookback):t]
        if len(p) >= max(3, lookback // 2):
            maske[t] = float(np.mean(p)) > esik
    return maske


def carry_kosu_sk(sk, pk, fo, maske, ucret_bacak=0.15):
    n = len(sk)
    rs, rp = getiriler(sk), getiriler(pk)
    eq_n, eq_g = [1.0], [1.0]
    trades, maliyet, acik = 0, 0.0, False
    katki = []
    cf = 2 * ucret_bacak / 100.0
    for t in range(1, n):
        a = bool(maske[t])
        if a != acik:
            maliyet += eq_n[-1] * cf
            eq_n[-1] *= (1 - cf)
            trades += 1
        if a:
            brut = rs[t] - rp[t] + fo[t]
            katki.append(fo[t])
        else:
            brut = 0.0
        eq_n.append(eq_n[-1] * (1 + brut))
        eq_g.append(eq_g[-1] * (1 + brut))
        acik = a
    r = np.diff(eq_n) / np.array(eq_n[:-1])
    return {"eq": eq_n, "eq_g": eq_g, "r": r, "trades": trades,
            "maliyet": maliyet, "katki": np.array(katki)}


def roce_paketi(kosu, model_ad):
    """Toplam bağlı sermaye üzerinden getiri: mutlak PnL (notional NAV farkı)
    sermayeye bölünerek bileştirilir — sabit ölçek 'büyüleme' hilesi YOK."""
    kap = SERMAYE_MODELLERI[model_ad]
    eq = np.asarray(kosu["eq"], dtype="float64")
    pnl = np.diff(eq)                       # birim-notional mutlak PnL
    roce_idx = [1.0]
    for x in pnl:
        roce_idx.append(roce_idx[-1] * (1.0 + x / kap))
    r = np.diff(roce_idx) / np.array(roce_idx[:-1])
    sh, _so = ol.sharpe_sortino(r, PPY)
    return {
        "model": model_ad, "toplam_sermaye": kap, "islem_notional": 2.0,
        "roce_net_pct": (roce_idx[-1] - 1.0) * 100.0,
        "roce_cagr_pct": ol.cagr_yuzde(roce_idx, PPY),
        "maks_dusuk_pct": ol._maks_dusuk(roce_idx),
        "sharpe": sh,
        "marj_kullanimi_x": round(1.0 / PERP_MARJ_C, 2)
        if model_ad.startswith("C") else None,
        "gross_carry_pct": (kosu["eq_g"][-1] / kosu["eq_g"][0] - 1) * 100.0,
        "net_carry_pct": (kosu["eq"][-1] / kosu["eq"][0] - 1) * 100.0,
    }


def main() -> int:
    _lf = "measurements/research_ledger_c3.jsonl"
    if os.path.exists(_lf):
        os.remove(_lf)
    defter = lg.ResearchLedger(_lf)
    cikti = {"prereg": {
        "sermaye_modelleri": SERMAYE_MODELLERI, "stresler": STRESLER,
        "maliyet_izgara_bacak_tur_pct": MALIYET_IZGARASI,
        "konsantrasyon_esik_pct": KONSANTRASYON_ESIK,
        "breakeven_min_mult": BREAKEVEN_MIN_MULT,
        "breadth_kapsam_min_gun": KAPSAM_MIN_GUN,
        "breadth_kural": ("yerel islenmis vadeli evrenden spot+vadeli+funding "
                          "ortak kapsam>=%d gun; secim sonuclar gormeden" %
                          KAPSAM_MIN_GUN)}}

    # ---- AUDIT kaydı -------------------------------------------------------
    import subprocess, sys as _sys
    audit = subprocess.run([_sys.executable,
                            r"C:\quant\scripts\62_carry_pnl_audit.py"],
                           capture_output=True, text=True)
    audit_pass = audit.returncode == 0
    pre = pr.Preregistration(
        deney_id="C3-AUDIT-PNL", aile="Perpetual Funding/Carry",
        ekonomik_gerekce="PnL muhasebesinin bilesen bilesen dogrulanmasi.",
        sembol_evreni=["sentetik"], zaman_dilimi="1d",
        sinyal_mantigi="known-answer testleri (kapali form)",
        parametre_araligi={"test": 11}, maks_deneme_sayisi=11,
        egitim_donemi="yok", oos_donemi="yok", walk_forward_plani="yok",
        maliyet_modeli="kapali form CF", benchmark="kapali form",
        birincil_metrikler=["pass_orani"],
        reddetme_kriterleri=["herhangi bir FAIL"],
        terfi_kriterleri=["tum PASS"],
        ek_alanlar={"mandat": "ABSOLUTE_RETURN",
                    "not": "hata bulunursa C2 artifact korunur, yeni lineage"})
    defter.kaydet_deney(pre, 11,
                        {"pass": audit_pass,
                         "cikti": audit.stdout.strip().splitlines()[-1]},
                        "PASS" if audit_pass else "FAIL",
                        not_="62_carry_pnl_audit.py known-answer")
    print(f"[OK] C3-AUDIT-PNL: {'PASS' if audit_pass else 'FAIL'}")

    # ---- SEMAYE + STRES + ISKENCE (BTC & ETH en iyi konfig) ----------------
    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    eth = vd.bar_serisi_yukle("ETHUSDT", "1d")
    btcp = vd.vadeli_yukle("BTCUSDT", "1d")
    ethp = vd.vadeli_yukle("ETHUSDT", "1d")
    fb_g, fb_o = vd.funding_gunluk_yukle("BTCUSDT")
    fe_g, fe_o = vd.funding_gunluk_yukle("ETHUSDT")

    ext = {}
    if os.path.exists("measurements/carry_ext_funding.json"):
        ham = json.load(open("measurements/carry_ext_funding.json"))
        for sym, rows in ham.items():
            z = np.array([r["t"] // 86_400_000 * 86_400_000 for r in rows],
                         dtype="int64")
            v = np.array([r["r"] for r in rows])
            siparis = np.argsort(z)
            gz = np.unique(z[siparis])
            toplam = np.array([v[siparis][z[siparis] == g].sum() for g in gz])
            ext[sym] = (gz, toplam)

    ozet_sym = {}
    for sym, spot, perp, fg, fo in (
            ("BTCUSDT", btc, btcp, fb_g, fb_o),
            ("ETHUSDT", eth, ethp, fe_g, fe_o)):
        ortak, sk, pk, foa, split = hizali_uret(spot, perp, fg, fo)
        ifo = vd.zaman_indeksle(fg, ortak)
        maske = maske_funding(foa, [ifo.get(int(t)) for t in ortak], len(ortak))
        maske_o = maske[split:]
        ort_o = ortak[split:]
        fo_o = foa[split:]

        # Sermaye modelleri (OOS)
        kosu_o = carry_kosu_sk(sk[split:], pk[split:], fo_o, maske_o)
        modeller = [roce_paketi(kosu_o, m) for m in SERMAYE_MODELLERI]

        # Maliyet işkencesi (OOS, model-A yüzdesi) + break-even
        izgara = []
        for ub in MALIYET_IZGARASI:
            k = carry_kosu_sk(sk[split:], pk[split:], fo_o, maske_o, ucret_bacak=ub)
            izgara.append({"bacak_tur_pct": ub,
                           "net_cagr_pct": ol.cagr_yuzde(k["eq"], PPY)})
        be_mult = None
        baz = next(x["bacak_tur_pct"] for x in izgara
                   if abs(x["bacak_tur_pct"] - 0.15) < 1e-9)
        for a, b in zip(izgara, izgara[1:]):
            if a["net_cagr_pct"] > 0 >= b["net_cagr_pct"]:
                oran = a["net_cagr_pct"] / (a["net_cagr_pct"] -
                                            b["net_cagr_pct"])
                be_mult = (a["bacak_tur_pct"] +
                           oran * (b["bacak_tur_pct"] -
                                   a["bacak_tur_pct"])) / baz
                break
        if be_mult is None and izgara[-1]["net_cagr_pct"] > 0:
            # Izgara sonunda hâlâ pozitif → alt-sınır olarak son noktayı ver
            be_mult = round(MALIYET_IZGARASI[-1] / baz, 2)

        # STRESLER
        stres = {}
        # S1: basis +2% tek gün (short perp aleyhine) OOS içinde en kötü gün
        k1 = carry_kosu_sk(sk[split:], pk[split:] * np.where(
            np.arange(len(pk[split:])) == len(pk[split:]) // 2, 1.02, 1.0),
            fo_o, maske_o)
        dd1 = ol._maks_dusuk(k1["eq"])
        stres["basis_+2pct"] = {"maxdd_pct": dd1,
                                "tampon_gerekli_capital_C_pct":
                                    max(dd1 / 100.0 / SERMAYE_MODELLERI["C_gercekci"] * 100, dd1)}
        # S2: siddetli gün spot −20%, perp −18%
        idx = len(sk[split:]) // 2
        sk2 = sk[split:].copy(); pk2 = pk[split:].copy()
        sk2[idx] *= 0.80; pk2[idx] *= 0.82
        k2 = carry_kosu_sk(sk2, pk2, fo_o, maske_o)
        gun_getiri = k2["r"][idx - 1] if idx >= 1 else 0.0
        stres["siddetli_gun"] = {"gunluk_roce_pct": gun_getiri * 100,
                                 "capital_C_serbest_marj_dususu_pct":
                                     -gun_getiri / SERMAYE_MODELLERI["C_gercekci"] * 100}
        # S3/S4: negatif funding rejimleri
        enuzun = cur = 0
        for i in (vd.zaman_indeksle(fg, ortak)[int(t)] for t in ortak):
            x = foa[i] < 0 if i is not None else False
            cur = cur + 1 if x else 0
            enuzun = max(enuzun, cur)
        neg = fo_o < 0
        r30 = np.convolve(fo_o, np.ones(30), "valid")
        r90 = np.convolve(fo_o, np.ones(90), "valid") if len(fo_o) >= 90 else np.array([np.nan])
        stres["negatif_rejim"] = {
            "en_uzun_negatif_streak_gun": int(enuzun),
            "en_kotu_rolling30_toplam_funding_pct": float(r30.min() * 100),
            "en_kotu_rolling90_toplam_funding_pct": float(np.nanmin(r90) * 100)}
        # S5/S6: tek bacak gecikmesi (acikken spot bacağını X gün tek taşıma)
        rs_o = getiriler(sk[split:])
        gecikme = {}
        for d in (1, 3):
            kaydir = np.concatenate([np.zeros(d), rs_o[:len(rs_o)-d]])
            enkotu = float(np.min(np.convolve(kaydir, np.ones(d), "valid")) * 100)
            gecikme[f"{d}g"] = {"en_kotu_pencere_spot_pct": enkotu}
        stres["tek_bacak_gecikme"] = gecikme

        # Rejim analizi (tam örneklem)
        fs = foa
        katki = carry_kosu_sk(sk, pk, foa, maske)["katki"]
        sirali = np.sort(fs[fs > 0])[::-1] if (fs > 0).any() else np.array([])
        top10_pay = float(sirali[:max(1, len(sirali)//10)].sum() /
                          max(sirali.sum(), 1e-12) * 100) if sirali.size else 0.0
        kat_sirali = np.sort(katki[katki > 0])[::-1] if (katki > 0).any() else np.array([])
        kar_top10 = float(kat_sirali[:max(1, len(kat_sirali)//10)].sum() /
                          max(kat_sirali.sum(), 1e-12) * 100) if kat_sirali.size else 0.0
        rejim = {
            "ortalama_gunluk_funding_pct": float(np.mean(fs)*100),
            "medyan_gunluk_funding_pct": float(np.median(fs)*100),
            "pozitif_aralik_orani": float((fs > 0).mean()),
            "en_uzun_negatif_streak_gun": int(enuzun),
            "worst_rolling30_pct": float(np.convolve(fs, np.ones(30), "valid").min()*100),
            "worst_rolling90_pct": float(np.min(np.convolve(fs, np.ones(90), "valid"))*100),
            "top10_funding_gelir_payi_pct": top10_pay,
            "strateji_karinin_top10_gun_payi_pct": kar_top10}

        ozet_sym[sym] = {"sermaye_modelleri": modeller,
                         "maliyet_izgara": izgara, "breakeven_mult": be_mult,
                         "stres": stres, "rejim": rejim}
        print(f"[OK] {sym}: modeller={[round(m['roce_cagr_pct'],2) for m in modeller]} "
              f"breakeven={be_mult} kons={top10_pay:.0f}%")

        # Ledger: CAPITAL + COSTTORTURE + REGIME
        did = f"C3-CAPITAL-{sym}"
        pre = pr.Preregistration(
            deney_id=did, aile="Perpetual Funding/Carry",
            ekonomik_gerekce="Gerçek toplam bağlı sermaye üzerinden getiri.",
            sembol_evreni=[sym], zaman_dilimi="1d",
            sinyal_mantigi="C2 konfig (lookback30, esik0) — retune YOK",
            parametre_araligi={"modeller": list(SERMAYE_MODELLERI)},
            maks_deneme_sayisi=len(SERMAYE_MODELLERI),
            egitim_donemi="tam", oos_donemi="son %40 cold",
            walk_forward_plani="uygulanmaz (muhasabe varyantı)",
            maliyet_modeli="bacak tur %0.15", benchmark="model-A ROCE",
            birincil_metrikler=["roce_cagr", "roce_maxdd", "marj_kullanimi"],
            reddetme_kriterleri=["ROCE_C<=0"],
            terfi_kriterleri=["ROCE_C>0", "breakeven>=2x"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN",
                        "prereg_kaynak": "bu dosya sabitleri"})
        sinif = "REJECTED" if modeller[2]["roce_cagr_pct"] <= 0 else "NEEDS_MORE_EVIDENCE"
        defter.kaydet_deney(pre, len(modeller), {"modeller": modeller},
                            sinif, not_=f"ROCE(C)={modeller[2]['roce_cagr_pct']:.2f}%")

        did = f"C3-COSTTORTURE-{sym}"
        pre = pr.Preregistration(
            deney_id=did, aile="Perpetual Funding/Carry",
            ekonomik_gerekce="Edge'in hangi maliyet seviyesinde öldüğü.",
            sembol_evreni=[sym], zaman_dilimi="1d",
            sinyal_mantigi="C2 konfig — retune YOK",
            parametre_araligi={"izgara": MALIYET_IZGARASI},
            maks_deneme_sayisi=len(MALIYET_IZGARASI),
            egitim_donemi="tam", oos_donemi="son %40 cold",
            walk_forward_plani="uygulanmaz", maliyet_modeli="izgara",
            benchmark="taban %0.15", birincil_metrikler=["break_even_mult"],
            reddetme_kriterleri=[f"breakeven<{BREAKEVEN_MIN_MULT}x"],
            terfi_kriterleri=[f"breakeven>={BREAKEVEN_MIN_MULT}x"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN"})
        tort_sinif = ("REJECTED" if isinstance(be_mult, float) and
                      be_mult < BREAKEVEN_MIN_MULT else "NEEDS_MORE_EVIDENCE")
        defter.kaydet_deney(pre, len(MALIYET_IZGARASI),
                            {"izgara": izgara, "breakeven_mult": be_mult},
                            tort_sinif, not_=f"breakeven={be_mult}")

        did = f"C3-REGIME-{sym}"
        pre = pr.Preregistration(
            deney_id=did, aile="Perpetual Funding/Carry",
            ekonomik_gerekce="Funding gelirinin rejim bağımlılığı.",
            sembol_evreni=[sym], zaman_dilimi="1d",
            sinyal_mantigi="dagilim/streak/konsantrasyon analizi",
            parametre_araligi={"analiz": 1}, maks_deneme_sayisi=1,
            egitim_donemi="tam", oos_donemi="tam (tanimsal)",
            walk_forward_plani="uygulanmaz", maliyet_modeli="n/a",
            benchmark="n/a", birincil_metrikler=["top10_pay"],
            reddetme_kriterleri=[f"kar_top10>={KONSANTRASYON_ESIK}%"],
            terfi_kriterleri=[f"kar_top10<{KONSANTRASYON_ESIK}%"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN"})
    reg_sinif = ("REJECTED" if kar_top10 >= KONSANTRASYON_ESIK
                 else "NEEDS_MORE_EVIDENCE")
    defter.kaydet_deney(pre, 1, rejim, reg_sinif,
                        not_=f"kârın top%10 gün payı={kar_top10:.0f}%")

    # ---- BREADTH (kısa-pencere GÖZLEM — bar altında) ------------------------
    breadth = {}
    sol = vd.bar_serisi_yukle("SOLUSDT", "1d")
    solp = vd.vadeli_yukle("SOLUSDT", "1d")
    xrpp = vd.vadeli_yukle("XRPUSDT", "1d")
    xrp = vd.bar_serisi_yukle("XRPUSDT", "1d")
    for sym, spot, perp in (("SOLUSDT", sol, solp), ("XRPUSDT", xrp, xrpp)):
        if sym not in ext:
            continue
        fgx, fox = ext[sym]
        ortak, sk, pk, foa, split = hizali_uret(spot, perp, fgx, fox)
        kapsam = len(ortak)
        uygun = kapsam >= KAPSAM_MIN_GUN
        ifo = {int(t): i for i, t in enumerate(fgx)}
        maske = maske_funding(
            np.array([foa[i] for i in range(len(foa))]),
            [None]*len(ortak), len(ortak)) if False else None
        # basit maske: trailing mean>0 (foa zaten ortak eksende)
        deger = foa.copy()
        maske = np.zeros(len(ortak), dtype=bool)
        for t in range(1, len(ortak)):
            p = deger[max(0, t-30):t]
            if len(p) >= 15:
                maske[t] = float(np.mean(p)) > 0
        k = carry_kosu_sk(sk, pk, foa, maske)
        breadth[sym] = {
            "etiket": "OBSERVATION_NOT_VALIDATION",
            "ortak_gun": kapsam, "uygunluk_barini_gecti": uygun,
            "net_carry_pct_pencere": (k["eq"][-1]/k["eq"][0]-1)*100.0,
            "pozisyon_gun": int(maske[1:].sum()),
            "trades": k["trades"]}
        pre = pr.Preregistration(
            deney_id=f"C3-BREADTH-{sym}", aile="Perpetual Funding/Carry",
            ekonomik_gerekce="Mekanizma BTC/ETH dışında tekrar ediyor mu?",
            sembol_evreni=[sym], zaman_dilimi="1d",
            sinyal_mantigi="C2 konfig (30,0) — retune YOK",
            parametre_araligi={"config": 1}, maks_deneme_sayisi=1,
            egitim_donemi="yok", oos_donemi="mevcut pencere (kısa)",
            walk_forward_plani="uygulanamaz (kapsam)",
            maliyet_modeli="%0.15 bacak", benchmark="n/a",
            birincil_metrikler=["net_carry_pencere"],
            reddetme_kriterleri=[f"kapsam<{KAPSAM_MIN_GUN} => validation yasak"],
            terfi_kriterleri=["yalnizca gozlem etiketi"],
            ek_alanlar={"mandat": "ABSOLUTE_RETURN",
                        "funding_kaynak": "binance public api (gozlem)"})
        defter.kaydet_deney(pre, 1, breadth[sym], "NEEDS_MORE_EVIDENCE",
                            not_=("kapsam %d gun < %d barı; gozlem" %
                                  (kapsam, KAPSAM_MIN_GUN)))
        print(f"[OK] BREADTH {sym}: kapsam={kapsam}g net={breadth[sym]['net_carry_pct_pencere']:.2f}%")

    cikti["semboller"] = ozet_sym
    cikti["breadth"] = breadth
    cikti["ozet"] = defter.ozet()
    json.dump(cikti, open("measurements/carry_adversarial.json", "w",
                          encoding="utf-8"), ensure_ascii=False, indent=2,
              default=str)
    print("\ncikti -> measurements/carry_adversarial.json")
    print(f"deney={defter.ozet()['deney_sayisi']} trial={defter.toplam_trial()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
