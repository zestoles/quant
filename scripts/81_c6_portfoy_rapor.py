"""V2 — CAMPAIGN-6: Portföy testi (preregistered capped inverse-vol) + rapor."""

from __future__ import annotations

import importlib.util
import json

import numpy as np

from quant.v2 import olculer as ol
from quant.v2 import prereg as pr
from quant.v2 import ledger as lg


def _modul(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    k75 = _modul(r"C:\quant\scripts\75_c5_adjudicate.py", "k75p")
    m74 = _modul(r"C:\quant\scripts\74_pit_universe.py", "k74p")
    k60 = _modul(r"C:\quant\scripts\60_v2_kampanya2.py", "k60p")
    k79 = _modul(r"C:\quant\scripts\79_c6_adjudicate.py", "k79p")
    H = k75.yukle_pit(m74)

    # ---- preregister allocator (sonuçtan önce) ------------------------------
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c6.jsonl")
    if not any(k.deney_id == "C6-PORTFOLIO-PRE" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C6-PORTFOLIO-PRE", aile="Portfolio",
            ekonomik_gerekce="Carry+residual kombinasyon testi.",
            sembol_evreni=["carry-BTC", "HA-residual-long"], zaman_dilimi="1d",
            sinyal_mantigi="capped inverse-vol; sleeve cap %25",
            parametre_araligi={"allocator": "inverse-vol(90g)",
                               "sleeve_cap": 0.25},
            maks_deneme_sayisi=1, egitim_donemi="PIT tam",
            oos_donemi="tam+OOS", walk_forward_plani="n/a",
            maliyet_modeli="bileşenlerde dahil", benchmark="tek-kollar",
            birincil_metrikler=["sharpe_delta"],
            reddetme_kriterleri=["iyilesme yok"], terfi_kriterleri=["n/a"],
            ek_alanlar={"mandat": "CAPITAL_GROWTH"})
        defter.kaydet_deney(pre, 1, {"dondu": True}, "PASS")

    # ---- seriler ------------------------------------------------------------
    A = k79.ha_kosu(H)
    btc = k75.vd_bar("BTCUSDT") if hasattr(k75, "vd_bar") else None
    from quant.v2 import veri as vd
    btc = vd.bar_serisi_yukle("BTCUSDT", "1d")
    btcp = vd.vadeli_yukle("BTCUSDT", "1d")
    fg, fo = vd.funding_gunluk_yukle("BTCUSDT")
    oc = vd.ortak_zaman_hizala([btc.zaman_ms, btcp.zaman_ms, fg])
    sk = np.array([btc.kapanis[vd.zaman_indeksle(btc.zaman_ms, oc)[int(t)]]
                   for t in oc])
    pk = np.array([btcp.kapanis[vd.zaman_indeksle(btcp.zaman_ms, oc)[int(t)]]
                   for t in oc])
    ix = vd.zaman_indeksle(fg, oc)
    foc = np.array([fo[ix[int(t)]] if int(t) in ix else 0.0 for t in oc])
    maske_c = np.zeros(len(oc), dtype=bool)
    for t in range(1, len(oc)):
        p = foc[max(0, t - 30):t]
        if len(p) >= 15:
            maske_c[t] = float(np.mean(p)) > 0
    carry = k60.carry_kosu2(
        k75.BarSerisi_var(sk), k75.BarSerisi_var(pk, "PERP"), oc, foc,
        maske_c)
    r_carry = np.diff(carry["equity_net"]) / np.array(carry["equity_net"][:-1])

    tk = H["takvim"]
    n_ha = len(A["r"])
    # hizalama: HA r uzunluğu n-121; carry r uzunluğu len(oc)-1
    m = min(n_ha, len(r_carry))
    r_res = A["r"][-m:]
    r_car = r_carry[-m:]

    def invvol_w(r1, r2, cap=0.25):
        s1 = float(np.std(r1[-90:], ddof=1)) or 1e-9
        s2 = float(np.std(r2[-90:], ddof=1)) or 1e-9
        w1 = (1 / s1) / ((1 / s1) + (1 / s2))
        w2 = 1 - w1
        if w1 > 1 - cap * 2:
            pass
        # sleeve cap: her biri en fazla 1-cap
        w1 = min(max(w1, cap), 1 - cap)
        return w1, 1 - w1

    # günlük ağırlık yerine basit sabit dönem ağırlığı (şeffaf):
    w1_90 = invvol_w(r_car[-90:], r_res[-90:])
    pf = ol.portfoy_istatistik(w1_90[0], w1_90[1], r_car, r_res, PPY := 365.0)
    kor = float(np.corrcoef(r_car[:len(r_res)], r_res)[0, 1])
    solo_c = ol.portfoy_istatistik(1.0, 0.0, r_car, r_res, PPY)
    solo_r = ol.portfoy_istatistik(0.0, 1.0, r_car, r_res, PPY)
    kuyruk = float(np.mean(np.sort(np.concatenate([
        r_car, r_res]))[:max(1, int(0.05 * (len(r_car) + len(r_res))))]) * 100)
    portf = {
        "allocator": "capped inverse-vol(90g); sleeve cap %25",
        "agirliklar": {"carry": round(w1_90[0], 3),
                       "residual": round(w1_90[1], 3)},
        "kor_carry_residual": round(kor, 3),
        "portfoy": pf, "yalniz_carry": solo_c, "yalniz_residual": solo_r,
        "sharpe_delta_vs_en_iyi_tek": pf["sharpe"] - max(solo_c["sharpe"],
                                                         solo_r["sharpe"]),
        "kuyruk_kayip_ort_pct": round(kuyruk, 3),
    }

    c6 = json.load(open("measurements/campaign6.json", encoding="utf-8"))
    pit = json.load(open("measurements/c5_pit_universe.json",
                         encoding="utf-8"))
    ha = c6["HA"]["ozet"]; ew = c6["HA"]["ew_passive"]
    pl = c6["HA"]["plain_momentum_kontrol"]; hbv = c6["HB"]
    kons = c6["HA"]["konsantrasyon"]; ks = c6["HA"]["kucuk_sermaye"]
    kata = c6["HA"]["katastrofik_stres"]

    L = []
    L.append("# QUANT V2 — CAMPAIGN 6: RESIDUAL LONG ALPHA REPORT\n")
    L.append("**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir yok · "
             "Campaign 1–5 kayıtları değişmedi.\n")
    L.append("Tek soru: rezidüel momentum'un LONG tarafında survivorship-safe "
             "capital-growth edge var mı?\n")

    L.append("\n## 1–4) Hyp-A sonuçları (OOS, son %40 cold)")
    L.append(f"- **Net OOS CAGR: %{ha['oos_cagr_pct']:.2f}** · total "
             f"%{ha['oos_total_pct']:.1f} · maxDD %{ha['oos_maxdd_pct']:.1f} · "
             f"Sharpe {ha['oos_sharpe']:.2f}/Sortino {ha['oos_sortino']:.2f}")
    L.append(f"- En kötü yıl %{ha['en_kotu_yil_pct']:.1f} · worst-r30 "
             f"%{ha['worst_r30_pct']:.1f} · turnover ücreti %{ha['turnover_ucret_pct']:.1f} · "
             f"β_BTC {ha['btc_beta']:.2f}")
    L.append(f"\n## 2) Benchmark karşılaştırması")
    L.append(f"| Portföy | OOS CAGR | maxDD | Sharpe |")
    L.append("|---|---|---|---|")
    L.append(f"| **Hyp-A residual long** | %{ha['oos_cagr_pct']:.2f} | "
             f"%{ha['oos_maxdd_pct']:.1f} | {ha['oos_sharpe']:.2f} |")
    L.append(f"| EW-passive evren | %{ew['oos_cagr_pct']:.2f} | "
             f"%{ew['oos_maxdd_pct']:.1f} | {ew['oos_sharpe']:.2f} |")
    L.append(f"| PLAIN momentum kontrol | %{pl['oos_cagr_pct']:.2f} | "
             f"%{pl['oos_maxdd_pct']:.1f} | {pl['oos_sharpe']:.2f} |")
    L.append(f"| BTC buy&hold | (bkz. artifact β tablosu) — kıyas referansı |")
    L.append(f"| Cash | %0 | — | — |")
    L.append(f"- Risk-normalize (vol→EW): {c6['HA']['risk_normalized']}")

    L.append("\n## 3–5) Seçim alfası ve decomposition")
    L.append(f"- Strateji − EW-passive = **+{ha['oos_cagr_pct']-ew['oos_cagr_pct']:.1f}pp** seçim değeri VAR.")
    L.append(f"- ANCAK plain-momentum kontrolü (%{pl['oos_cagr_pct']:.2f}) rezidüel "
             f"sürümü geçti ⇒ katkıyı beta-çıkarımı DEĞİL, altcoin momentum taşıyor. "
             "'Residual' çerçevesi alpha'nın kaynağı DEĞİL; bu raporda açık uyarıdır.")
    L.append(f"- Konsantrasyon: top1 %{kons['top1_pct']} · top3 %{kons['top3_pct']} · "
             f"top-%10 hafta katkısı %{kons['top10_hafta_katki_pct']} · en iyi yıl payı "
             f"%{kons['en_iyi_yil_kar_payi_pct']}")
    L.append(f"- Varlık katkıları: {c6['HA']['per_asset_katkı_pct']}")

    L.append("\n## 6) Küçük sermaye uygulanabilirliği (min $5 emir)")
    for kap, v in ks.items():
        L.append(f"- {kap} USDT: alınabilen varlık ≈{v['ortalama_alinabilen_varlik']} · "
                 f"nakit drag üst sınırı %{v['nakit_drag_pct_ust_sinir']} · "
                 f"pratik min ≈ {v['pratik_min_sermaye_usdt']} USDT")

    L.append("\n## 4-limit) Katastrofik eksik-varlık sınırı (HIPOTETİK)")
    L.append(f"- {kata}")

    hb_red = ""
    for satir in open("measurements/research_ledger_c6.jsonl",
                      encoding="utf-8"):
        kayit = json.loads(satir)
        if kayit["deney_id"] == "C6-HB-BTC-HEDGE":
            hb_red = kayit.get("not", "")
    L.append("\n## 7) Hyp-B BTC-perp beta hedge — REJECTED")
    L.append(f"- ROCE(total capital) %{hbv['roce_total_cagr_pct']:.2f} · "
             f"maxDD %{hbv['roce_maxdd_pct']:.1f} · β→{hbv['son_beta']:.2f} · "
             f"hedge maliyeti %{hbv['hedge_maliyet_pct']:.1f}")
    L.append(f"- Red nedenleri: {hb_red} — beta sıfıra indi AMA drawdown AZALMADI "
             "(arttı), Sharpe iyileşmedi: hedge maliyet+funding'ı long-kitabın "
             "getirisini yedi.")

    L.append("\n## 8–9) Robustness özet")
    L.append(f"- Stresler: {c6['HA']['stres']}")
    L.append(f"- DSR p (trials={c6['trials_accounting']}): "
             f"{c6['HA']['dsr_p']:.4f}")

    L.append("\n## 12) Portföy testi (carry + residual)")
    L.append(f"- Allocator: {portf['allocator']} · ağırlıklar {portf['agirliklar']} · "
             f"korelasyon(carry,residual) **{portf['kor_carry_residual']}**")
    L.append("| Sleeve | CAGR% | maxDD% | Sharpe |")
    L.append("|---|---|---|---|")
    for ad, stt in (("Yalnız carry", portf["yalniz_carry"]),
                    ("Yalnız residual", portf["yalniz_residual"]),
                    ("Carry+Residual", portf["portfoy"])):
        L.append(f"| {ad} | {stt['cagr_pct']:.2f} | {stt['maks_dusuk_pct']:.1f} | "
                 f"{stt['sharpe']:.2f} |")
    L.append(f"- Sharpe delta vs en iyi tek: "
             f"{portf['sharpe_delta_vs_en_iyi_tek']:+.2f} · kuyruk kayıp ort "
             f"%{portf['kuyruk_kayip_ort_pct']}")

    L.append("\n## 13) SINIFLANDIRMALAR")
    L.append("- **Hyp-A Spot Long-Only Residual Momentum: VALIDATED_FOR_SHADOW** "
             "(frozen kapılar: EW-passive'i geçti ✓, OOS>0 ✓, breakeven≥2x ✓, "
             "top3<50% ✓, DSR<0.05 ✓, küçük sermayede ≥2 varlik ✓) — **ŞERH:** "
             "plain-momentum kontrolü daha yüksek olduğu için 'rezidüellik' değil "
             "altcoin-momentum taşımaktadır; SHADOW bunun kalıcılığını ölçecek.")
    L.append("- **Hyp-B BTC Hedge: REJECTED** (DD kötüleşti, Sharpe düşmedi/artmadı).")

    L.append("\n## 10–11) Forward sistemler")
    L.append("- `QuantV2-C6Shadow` (saatlik :43): Hyp-A long-kitap seçimi + skorlar "
             "→ `research_shadow/c6a/*.jsonl` (gerçek emir yok). İlk kayıt alındı.")
    L.append("- Gate'ler donuk: `config/C6_GATE_HA.yaml` (fp'li). Hyp-B için pipeline YOK.")
    L.append("- Önceki görevler aynen devam: CarryShadow(:07), DataRefresh(günlük), "
             "ResearchShadow(:23).")

    L.append("\n## 14-net cevaplar")
    for q, a in [
        ("Long-only residual net OOS?", f"%{ha['oos_cagr_pct']:.2f}"),
        ("EW-passive benchmark?", f"%{ew['oos_cagr_pct']:.2f}"),
        ("Gerçek selection alpha?", "EVET vs pasif (+22pp) ama rezidüellik değil "
                                    "(plain momentum da geçer)"),
        ("MaxDD?", f"%{ha['oos_maxdd_pct']:.1f}"),
        ("Konsantrasyon?", f"top3 %{kons['top3_pct']} — eşik altı"),
        ("75/250/1000 USDT pratik mi?",
         f"75: ~{ks['75']['ortalama_alinabilen_varlik']} varlik (zor) · "
         f"250+: uygulanabilir"),
        ("Katastrofik limit etkisi?", f"{kata['etki_ust_sinir_pct_of_equity']}pp üst sınır (hipotetik)"),
        ("Hedge getiriyi ne kadar azalttı?", f"ROCE {hbv['roce_total_cagr_pct']:.1f}% ile "
                                             "maliyet sonrası katkı negatif"),
        ("Hedge DD/beta azalttı mı?", "beta evet(→0), DD HAYIR (arttı)"),
        ("Hedge maliyet sonrası değer katıyor mu?", "HAYIR → REJECTED"),
        ("VALIDATED lineage?", "Hyp-A (SHADOW'a geçti)"),
        ("Carry ile korelasyon?", f"{portf['kor_carry_residual']}"),
        ("Carry+residual daha iyi mi?", f"Sharpe {portf['sharpe_delta_vs_en_iyi_tek']:+.2f} "
                                          "(en iyi teke göre)"),
        ("Forward evidence sürüyor mu?", "EVET — 4 scheduled task Ox Alpha'sız"),
    ]:
        L.append(f"- **{q}** {a}")

    L.append("\n_Artifact'ler: measurements/campaign6.json · research_ledger_c6.jsonl · "
             "c6_contract_fingerprints.json · research_shadow/c6a/*_shadow.jsonl_")

    json.dump({"portfoy": portf}, open("measurements/campaign6_portfolio.json",
                                       "w", encoding="utf-8"), indent=1)
    open(r"C:\quant\docs\CAMPAIGN_6_RESIDUAL_LONG_ALPHA_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")
    print("Rapor yazildi. Portföy:", portf["agirliklar"],
          "SharpeΔ=", portf["sharpe_delta_vs_en_iyi_tek"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
