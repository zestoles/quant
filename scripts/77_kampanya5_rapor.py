"""V2 — CAMPAIGN-5 rapor üretici → docs/CAMPAIGN_5_ADJUDICATION_REPORT.md"""

from __future__ import annotations

import json


def main() -> int:
    c5 = json.load(open("measurements/campaign5.json", encoding="utf-8"))
    pit = json.load(open("measurements/c5_pit_universe.json",
                         encoding="utf-8"))
    c2 = c5["C2"]
    rm = c5["RM"]
    repl = c5["REPLICATION"]

    L = []
    L.append("# QUANT V2 — CAMPAIGN 5: CANDIDATE ADJUDICATION REPORT\n")
    L.append("**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir/para yok · "
             "Campaign 1–4 artifact/ledger'ları DEĞİŞMEDİ.\n")
    L.append("Amaç yeni strateji DEĞİL: Campaign-4'te kalan iki adayı donmuş "
             "sözleşmelerle çürütmek ya da forward-shadow seviyesine taşımak.\n")

    L.append("\n## A+H) Evidence Freeze")
    L.append("- Sözleşme/gate dosyaları sha256 mühürlü "
             "(`measurements/c5_contract_fingerprints.json`): C2-contract, "
             "RM-contract, C2-gate, RM-gate.")
    L.append("- Dürüstlük düzeltmesi (yeni lineage notu): C4'te RM için "
             "**L=42 sonuç-seçimiydi**; sözleşmede birincil **L=21** (apriori), "
             "10/42 yalnızca mahalle. C4 sonucuna göre parametre seçilmemiştir.")

    L.append("\n## B+C) Point-in-Time Universe + Funding Breadth")
    L.append(f"- Evren üyesi: **{pit['uye_sayisi']}** (yerel işlenmiş + Vision "
             "indirmeleri). Listing/end timestamp'leri her üye için metadata'da.")
    L.append(f"- Delisted temsilciler: {', '.join(pit['oluler_temsilleri'])}")
    L.append("- No-survivorship testleri: " +
             ", ".join(("PASS " if t["pass"] else "FAIL ") + t["ad"]
                       for t in pit["no_survivorship_testleri"]))
    L.append("- UNAVAILABLE: FTTUSDT/LUNAUSDT Vision arşivinde bu adla yok; "
             "mark/index/OI tarihseli ve KuCoin/Gate funding arşivi yok; "
             "sentetik veri ÜRETİLMEDİ.")

    L.append("\n## D) C2 Cross-Asset Funding Dispersion — Adversarial Retest")
    L.append(f"| Metrik | Değer |")
    L.append("|---|---|")
    for k, v in [
        ("OOS ROCE-CAGR (seg capital=2)", f"%{c2['oos_roce_cagr_seg2_pct']:.3f}"),
        ("OOS net CAGR (notional)", f"%{c2['oos_net_cagr_notional_pct']:.2f}"),
        ("OOS maxDD", f"%{c2['oos_maxdd_pct']:.1f}"),
        ("Funding bileşeni (tam örneklem)", f"%{c2['fon_vs_fiyat_pct']['fon']:.1f}"),
        ("Relative-price bileşeni", f"%{c2['fon_vs_fiyat_pct']['fiyat']:.1f}"),
        ("β_BTC / kor(carry)", f"{c2['beta_btc']:.2f} / {c2['kor_mevcut_carry']:.2f}"),
        ("En iyi çiftin kar payı (konsantrasyon)",
         f"%{c2['en_iyi_cift_kar_payi_pct']:.0f}"),
        ("Maliyet kırılması", f"{c2['breakeven_x']}"),
        ("Trade sayısı", c2["trade"]),
    ]:
        L.append(f"| {k} | {v} |")
    L.append(f"- Yıllara göre kar (%): {c2['yil_kar']} → **2021 −%272, 2022 −%222**")
    L.append(f"- Stres OOS CAGR'ları: {c2['stres_oos_cagr']}")
    L.append("\n**Dürüst cevap:** Funding geliri GERÇEK (+%69) ama cross-sectional "
             "relative-price hareketi onu **−%402 ile tamamen yiyor**. PIT evreni "
             "(ölü coinler dahil) genişleyince Campaign-4'ün +21%'lik izi KAYBOLDU; "
             "o sonuç dar 4-varlık evreninin ürünüydü. Mevcut hâliyle ekonomik olarak "
             "**fiilen ölü**; ancak sözleşme red-kapıları teknik olarak tetiklenmediği "
             "(ROCE_C≈0>0, fon>0, kor<0.4, kons<50) için statü kural gereği "
             "NEEDS_MORE_EVIDENCE'tır ve 'beta-hedged dispersiyon' gibi FARKLI bir "
             "mekanizma yalnızca YENİ preregistration ile incelenebilir.")

    L.append("\n## E) Independent Replication")
    L.append(f"- **{repl.get('sonuc')}**" +
             (f" — {repl.get('not','')}" if repl.get("not") else "") +
             (f" · hata: {repl.get('hata')}" if repl.get("hata") else ""))

    L.append("\n## F) Residual Momentum — Bias Repair")
    b = rm["birincil_L21"]
    L.append(f"| Metrik | Değer |")
    L.append("|---|---|")
    L.append(f"| OOS net CAGR (L=21 birincil) | %{b['oos_net_cagr_pct']:.2f} |")
    L.append(f"| OOS Sharpe / maxDD | {b['oos_sharpe']:.2f} / %{b['oos_maxdd_pct']:.1f} |")
    L.append(f"| Mahalle (rapor amaçlı) | {rm['mahalle']} |")
    L.append(f"| β_BTC (OOS) | {rm['beta_oos']:.2f} |")
    L.append(f"| DSR (L=21, 3 trial) p | {rm['dsr_p_L21_3trial']:.3f} |")
    kt = rm["komponentler_pct"]
    L.append(f"\n**F4 komponent ayrıştırması (tam örneklem, %katkı):** "
             f"long-kitap +{kt['long']:.0f} · short-kitap fiyat {kt['short_fiyat']:.0f} · "
             f"short funding {kt['short_fon']:.0f} · ücretler −{kt['ucret']:.0f}")
    L.append(f"**F5 stresler:** {rm['stres']}")
    L.append(f"- No-look-ahead: {rm['no_lookahead_testi']}; short taraf YALNIZCA "
             "gerçek perp+funding'i olan varlıklarda; perp'sizler short kitaptan "
             "HARİC edildi (sıfır-maliyet varsayımı yok).")
    L.append("\n**Yorum:** L=21 birincil tanımla getiri yüksek kalıyor (+%31 OOS) "
             "ve beta nötrlüğü korunuyor; ANCAK kazancın neredeyse tamamı long-kitapta, "
             "survivorship evren hâlâ kısmî (delisted'lerin spot geçmişi var ama likidite "
             "filtresi tarihsel hacimsiz), DSR p≥0.05 sınırda. **VALIDATED eşiği dolmadı "
             "→ NEEDS_MORE_EVIDENCE.** Forward-research-shadow, short-kitabın bugün BOŞ "
             "olduğunu da zaten kaydediyor (bkz. G).")

    L.append("\n## G) Research Forward Shadow (canlı)")
    L.append("- `QuantV2-ResearchShadow` saatlik görev çalışıyor; iki JSONL akışı: "
             "`research_shadow/c2/*.jsonl`, `research_shadow/rm/*.jsonl`.")
    L.append("- İlk gözlemler: C2 dispersiyonu şu an yıllık ~%1.2 (çok ince); RM "
             "short-kitabı boş (alt rezidüeller perp'siz). Historical serilerinden "
             "AYRI tutulur; formül/universe/rebalance donduruldu.")

    L.append("\n## I) NİHAİ SINIFLANDIRMALAR")
    L.append("| Aday | Statü |")
    L.append("|---|---|")
    L.append("| C2 Cross-Asset Funding Dispersion | **NEEDS_MORE_EVIDENCE** "
             "(fiilen ölü: fiyat bileşeni fonu yiyor; farklı mekanizma için yeni prereg gerekir) |")
    L.append("| Residual Momentum (bias-repaired) | **NEEDS_MORE_EVIDENCE** "
             "(forward kanıt + likidite/tarihsel-hacim filtresi bekliyor) |")
    L.append("| Independent replication | INDEPENDENT_REPLICATION_UNAVAILABLE |")

    L.append("\n---\n# GENEL SONUÇ")
    L.append("**Bu kampanyada hiçbir aday VALIDATED_FOR_SHADOW'e yükselmedi.** "
             "Adjudication'ın en değerli çıktısı, C2'nin PIT evreninde çökmesidir "
             "(Campaign-4'ün +21%'i evren-tasarım artefaktıydı) ve RM'nin yüksek "
             "getirisinin büyük ölçüde long-kitap kaynaklı olduğunun gösterilmesidir. "
             "Carry core dokunulmadan forward-shadow ile kanıt toplamaya devam ediyor. "
             "Hiçbir eşik/hypotez sonuç sonrası değiştirilmedi; mainnet kilitli.")
    L.append("\n_Artifact'ler: measurements/campaign5.json · research_ledger_c5.jsonl · "
             "c5_pit_universe.json · c5_contract_fingerprints.json · research_shadow/*_*.jsonl_")

    open(r"C:\quant\docs\CAMPAIGN_5_ADJUDICATION_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")
    print("Rapor yazildi: docs/CAMPAIGN_5_ADJUDICATION_REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
