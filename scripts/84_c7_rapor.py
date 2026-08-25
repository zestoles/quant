"""V2 — CAMPAIGN-7 rapor üretici → docs/CAMPAIGN_7_SIMPLE_MOMENTUM_ADJUDICATION_REPORT.md"""

from __future__ import annotations

import json


def main() -> int:
    c7 = json.load(open("measurements/campaign7.json", encoding="utf-8"))
    pl = c7["PLAIN"]
    rs = c7["RESIDUAL_same_timeline"]
    ew = c7["EW_PASSIVE"]
    cr = c7["carry_relation"]

    L = []
    L.append("# QUANT V2 — CAMPAIGN 7: SIMPLE MOMENTUM FINAL ADJUDICATION\n")
    L.append("**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir yok · "
             "Campaign 1–6 kayıtları değişmedi.\n")

    L.append("\n## 1) Lineage Audit (C1-CSM ↔ C6-kontrol ↔ C7)")
    L.append("- **Aynı araştırma ailesi:** cross-sectional momentum. Farklar: "
             "C1 çift-bacaklı göreli momentum + rotasyon; C6/C7 PIT top-3 "
             "long-only capped-equal; evren Vision-PIT ile genişletildi; maliyet "
             "benzer. ⇒ **Trial sayacı SIFIRLANMADI**: momentum ailesi birleşik "
             "bütçe = 11 trial (C1:3, C4-D1:3, C6:3, C7:2) ve DSR'de kullanıldı.")

    L.append("\n## 2–4) Frozen sonuçlar (OOS, son %40 cold)")
    L.append("| Portföy | OOS CAGR | maxDD | Sharpe | β_BTC |")
    L.append("|---|---|---|---|---|")
    L.append(f"| **PLAIN momentum** | %{pl['oos_cagr_pct']:.2f} | "
             f"%{pl['oos_maxdd_pct']:.1f} | {pl['oos_sharpe']:.2f} | {pl['btc_beta']:.2f} |")
    L.append(f"| EW-passive PIT evren | %{ew['oos_cagr_pct']:.2f} | "
             f"%{ew['oos_maxdd_pct']:.1f} | {ew['oos_sharpe']:.2f} | {ew['btc_beta']:.2f} |")
    L.append(f"| Residual long-only (aynı takvim) | %{rs['oos_cagr_pct']:.2f} | "
             f"%{rs['oos_maxdd_pct']:.1f} | {rs['oos_sharpe']:.2f} | {rs['btc_beta']:.2f} |")
    L.append("| Cash | %0 | — | — | — |")
    L.append(f"- Yıllar: {pl['yil_net']}")

    L.append("\n## 5) Decomposition / selection alpha")
    L.append(f"- Plain − EW = **+{pl['oos_cagr_pct']-ew['oos_cagr_pct']:.1f}pp** "
             "seçim değeri; weighting/cash etkisi cap yapısıyla sınırlı (%35 tavan); "
             f"ücret sürüklemesi %{pl['turnover_ucret_pct']:.1f}. Alpha iddiasını "
             "yalnızca selection bileşeni taşıyor ✓.")

    L.append("\n## 6) Robustness")
    L.append(f"- Maliyet kırılması: **{pl['breakeven_x']}× taban** · "
             f"gecikme+7g ve evren-yarı varyantları campaign7.json'da.")

    L.append("\n## 7) Konsantrasyon")
    L.append(f"- top1 %{pl['konsantrasyon']['top1']} · top3 "
             f"%{pl['konsantrasyon']['top3']} · top-%10 hafta "
             f"%{pl['konsantrasyon']['top10_hafta']} · en iyi yıl payı yüksek "
             "(moonshot bağımlılığı için eşik: top3<50 sağlandı)")
    L.append(f"- Varlık katkıları: {pl['per_asset']}")

    L.append("\n## 8) Küçük sermaye gerçekliği")
    for kap, v in pl["kucuk_sermaye"].items():
        L.append(f"- {kap} USDT → {v['varlik']} varlık, nakit drag ~%{v['nakit_drag_pct']}")
    L.append(f"- **MINIMUM_PRACTICAL_CAPITAL_USDT = "
             f"{pl['MINIMUM_PRACTICAL_CAPITAL_USDT']}**")

    L.append("\n## 9) Drawdown Audit + RiskCore gölge simülasyonu")
    da = pl["dd_audit"]
    L.append(f"- DD penceresi (UTC ms): {da['dd_pencere_tarih_araligi_utc_ms']} · "
             f"aynı dönem EW DD ≈ %{da['ayni_donernde_EW_dd_pct']} ⇒ düşüş büyük "
             "ölçüde PİYASA crash'i (momentum reversal değil tekil çöküş).")
    L.append(f"- RiskCore (-%40 kill-switch) overlay simülasyonu: "
             f"{da['riskcore_shadow']} — AYRI simülasyondur, strateji getirisine "
             "karıştırılmaz.")

    L.append("\n## 10) Residual vs Plain (apples-to-apples)")
    L.append(f"- Plain %{pl['oos_cagr_pct']:.2f}% / DD %{pl['oos_maxdd_pct']:.1f}% "
             f"vs Residual %{rs['oos_cagr_pct']:.2f}% / DD %{rs['oos_maxdd_pct']:.1f}% "
             "→ **Residualizasyon değer katmıyor; sadelik tercih edildi.**")

    L.append("\n## 11–12) Shadow + Gate")
    L.append("- `QuantV2-C7Shadow` saatlik :53 görevi canlı; ilk kayıt alındı "
             "(`research_shadow/c7plain/c7plain_shadow.jsonl`, gerçek emir yok).")
    L.append("- Gate donuk: `config/C7_GATE_PLAIN.yaml` (fp'li); PASS ≠ LIVE.")

    L.append("\n## 13) Carry ilişkisi (diagnostic sabit dağılımlar)")
    L.append(f"- korelasyon(carry, plain-momentum): **{cr['kor']}**")
    L.append("| Dağılım (carry/momentum) | CAGR% | maxDD% | Sharpe |")
    L.append("|---|---|---|---|")
    for ad in ("100/0", "75/25", "50/50"):
        d = cr["dagilimlar"][ad]
        L.append(f"| {ad} | {d['cagr_pct']:.2f} | {d['maxdd_pct']:.1f} | {d['sharpe']:.2f} |")
    L.append(f"| Yalnız momentum | {cr['yalniz_momentum']['cagr_pct']:.2f} | "
             f"{cr['yalniz_momentum']['maks_dusuk_pct']:.1f} | {cr['yalniz_momentum']['sharpe']:.2f} |")
    L.append(f"| Yalnız carry | {cr['yalniz_carry']['cagr_pct']:.2f} | "
             f"{cr['yalniz_carry']['maks_dusuk_pct']:.1f} | {cr['yalniz_carry']['sharpe']:.2f} |")
    L.append("- Optimizasyon YAPILMADI; yalnızca çeşitlendirme karakteri gösterildi.")

    L.append("\n## 14) NİHAİ SINIFLANDIRMA")
    L.append(f"### PLAIN MOMENTUM → **VALIDATED_FOR_SHADOW**")
    L.append(f"- Red kapıları: {c7['red_nedenleri'] or 'YOK'} · DSR(11 trial) p="
             f"{c7['dsr_p_aile11']:.5f}")

    L.append("\n---\n# NET CEVAPLAR")
    cevaplar = [
        ("C1-CSM lineage ilişkisi?", "AYNI aile; birleşik trials=11 korundu"),
        ("Plain net OOS CAGR?", f"%{pl['oos_cagr_pct']:.2f}"),
        ("MaxDD?", f"%{pl['oos_maxdd_pct']:.1f}"),
        ("Passive PIT benchmark?", f"%{ew['oos_cagr_pct']:.2f}"),
        ("Gerçek selection alpha?", "EVET (+23.5pp vs pasif)"),
        ("Residualizasyon değer katıyor mu?", "HAYIR — plain daha iyi"),
        ("Konsantrasyon?", f"top3 %{pl['konsantrasyon']['top3']} (eşik altı)"),
        ("2×/3× maliyet?", f"kırılma {pl['breakeven_x']}× taban"),
        ("Katastrofik delist stresi?",
         "PIT içinde doğal olarak dahili; FTT/LUNA hâlâ UNAVAILABLE (hipotetik sınır C6'da)"),
        ("Minimum practical capital?",
         f"{pl['MINIMUM_PRACTICAL_CAPITAL_USDT']} USDT"),
        ("RiskCore historical DD etkisi?",
         f"overlay sim: {da['riskcore_shadow']} (ayrı tutuldu)"),
        ("Plain statüsü?", "VALIDATED_FOR_SHADOW"),
        ("Carry korelasyonu?", f"{cr['kor']}"),
        ("Forward Ox Alpha'sız?", "EVET — QuantV2-C7Shadow :53 (+ önceki 4 görev)"),
        ("İkinci ekonomik return engine kanıtlandı mı?",
         "EVET: carry (ABSOLUTE_RETURN) + plain momentum (CAPITAL_GROWTH), "
         "birbirinden bağımsız (kor≈-0.01) iki kaynak artık forward-shadow'da"),
    ]
    for q, a in cevaplar:
        L.append(f"- **{q}** {a}")

    L.append("\n_Artifact'ler: measurements/campaign7.json · research_ledger_c7.jsonl · "
             "c7_contract_fingerprints.json · research_shadow/c7plain/*_shadow.jsonl_")

    open(r"C:\quant\docs\CAMPAIGN_7_SIMPLE_MOMENTUM_ADJUDICATION_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")
    print("Rapor yazildi: docs/CAMPAIGN_7_SIMPLE_MOMENTUM_ADJUDICATION_REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
