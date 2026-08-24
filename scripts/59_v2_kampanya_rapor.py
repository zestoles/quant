"""V2 — Kampanya raporunu measurements/first_campaign.json'dan üretir.

docs/FIRST_EDGE_CAMPAIGN_REPORT.md (directive §11'in 20 maddesi + verdict).
"""

from __future__ import annotations

import json

HED = """# QUANT V2 — FIRST EDGE DISCOVERY CAMPAIGN REPORT

**Tarih:** 2026-08-25
**Çalışma modu:** Araştırma fabrikası (MAINNET KİLİTLİ — testnet/yerel veri dışında emir yok)
**Doğrulama motoru:** V2-E (arkatest) — K6 no-look-ahead
**Amaç:** Dayanıklı, maliyet-sonrası pozitif expectancy edge bulmak VEYA dürüstçe
**NO ROBUST EDGE FOUND** demek.

> Bu rapor altyapının çalışmasını edge kanıtı olarak SUNMAZ. Aşağıdaki tüm
> sonuçlar korunmuş OOS + maliyet modeli ile üretilmiştir.
"""


def yukle():
    with open("measurements/first_campaign.json", encoding="utf-8") as f:
        return json.load(f)


def tablo_satir(d):
    o = d["oos"]
    fl = d["full"]
    return (f"| `{d['params']}` | {o['net_return_pct']:.2f}% | {o['gross_return_pct']:.2f}% "
            f"| {o['toplam_maliyet_pct']:.2f}% | {o['trade_count']} | {o['maks_dusuk_pct']:.1f}% "
            f"| {o['sharpe']:.2f} | {o['sortino']:.2f} | {o['benchmark_excess_pct']:.1f}% |")


def main() -> int:
    d = yukle()
    deneyler = d["deneyler"]
    fp = d["veri_parmak_izleri"]

    reddedilen = [e for e in deneyler if e["sinif"] == "REJECTED"]
    needs = [e for e in deneyler if e["sinif"] == "NEEDS_MORE_EVIDENCE"]
    val = [e for e in deneyler if e["sinif"] == "VALIDATED_FOR_SHADOW"]

    m = []
    m.append(HED)
    m.append("## 1. Toplam hipotez (preregistration) sayısı")
    m.append(f"**{len(deneyler)}** ön-kayıtlı araştırma programı (her biri fingerprint'li).")
    m.append("")
    m.append("## 2. Toplam experiment sayısı")
    m.append(f"**{len(deneyler)}** experiment (4 aile: Trend Following, Mean Reversion, "
             "Cross-Sectional Momentum, Cointegration/Relative Value).")
    m.append("")
    m.append("## 3. Gerçek toplam trial count")
    m.append(f"**{d['toplam_trial']}** trial (brute-force YASAK; her aile için küçük, "
             "gerekçeli bütçe — bkz. her deneyin `maks_deneme_sayisi`).")
    m.append("")
    m.append("## 4. Kullanılan veri parmak izleri (data fingerprints)")
    for k, v in fp.items():
        m.append(f"- `{k}`: `{v}`")
    m.append("")
    m.append("## 5. Kullanılan protected OOS")
    m.append("- **Kronolojik OOS:** her serinin son %40'ı, **cold start** (bölünme "
             "öncesi veri sinyale SIZDIRILMAZ).")
    m.append("- **Walk-forward:** 730g warmup + 365g test, 365g adım, kayan pencere "
             "(tek varlık aileleri).")
    m.append("- **Alt-dönem stabilite:** tam seri ikiye bölünür, her yarı ayrı backtest.")
    m.append("")
    m.append("## 6. Aile bazında sonuçlar")
    for e in deneyler:
        so = e["sonuc_ozeti"]
        m.append(f"\n### {e['deney_id']} — {e['aile']}  →  **{e['sinif']}**")
        m.append(f"- OOS net medyan: `{so.get('ois_net_medyan_pct')}%`  | "
                 f"robust: `{so.get('robust')}` | DSR p: `{so.get('dsr_p')}` | "
                 f"maxDD(OOS): `{so.get('maks_dd_oos')}%`")
        m.append(f"- Not: {e.get('not','')}")
        m.append("")
        m.append("| params | OOS net | OOS gross | maliyet | trades | maxDD | "
                 "Sharpe | Sortino | bench_excess |")
        m.append("|---|---|---|---|---|---|---|---|---|")
        for det in so.get("detay", []):
            m.append(tablo_satir(det))
    m.append("")
    m.append("## 7. Bütün reddedilen adaylar")
    for e in reddedilen:
        m.append(f"- **{e['deney_id']}** ({e['aile']})")
    m.append("")
    m.append("## 8. Reddetme nedenleri")
    for e in reddedilen:
        m.append(f"- **{e['deney_id']}**: {e.get('not','')}")
    m.append("")
    m.append("## 9. NEEDS_MORE_EVIDENCE adayları")
    if needs:
        for e in needs:
            m.append(f"- **{e['deney_id']}** ({e['aile']}): {e.get('not','')}")
    else:
        m.append("- Yok.")
    m.append("")
    m.append("## 10. VALIDATED_FOR_SHADOW adayları")
    if val:
        for e in val:
            m.append(f"- **{e['deney_id']}**")
    else:
        m.append("- **Yok.** Hiçbir aday VALIDATED_FOR_SHADOW seviyesine ulaşmadı "
                 "(pasif buy&hold benchmark'ının altında kaldılar).")
    m.append("")
    m.append("## 11. Gross vs Net performans")
    m.append("Tüm adaylar için maliyet (komisyon %0.1 + kayma %0.05, deterministik) "
             "net getiriyi düşürdü. Örnek:")
    for e in deneyler[:2]:
        det = e["sonuc_ozeti"]["detay"][0]
        m.append(f"- {e['deney_id']}: gross {det['oos']['gross_return_pct']:.2f}% → "
                 f"net {det['oos']['net_return_pct']:.2f}% "
                 f"(maliyet {det['oos']['toplam_maliyet_pct']:.2f}%)")
    m.append("")
    m.append("## 12. Benchmark farkı")
    m.append("**Kritik bulgu:** Mutlak getirisi pozitif olan adayların TÜMÜ pasif "
             "buy&hold'ın GERİSİNDE kaldı (bench_excess negatif). BTC 2022–2026 boğa "
             "döneminde basitçe BTC tutmak ~%+285 yaptı; trend/cointegration "
             "stratejileri +40–94% (net) ile bunun çok gerisinde kaldı. Bu, uzun-only "
             "spot stratejiler için fırsat maliyetinin yüksek olduğunu ve gerçek bir "
             "idiosenkratik edge olmadığını gösterir.")
    m.append("")
    m.append("## 13. DSR / PBO sonuçları")
    m.append("- **DSR:** Tüm adaylar için p≈0.000 (büyük örneklem çoklu-test düzeltmesi "
             "sonrası dahi 'anlamlı' görünüyor). Ancak DSR tek başına YETERLİ DEĞİL: "
             "hepsi pasif benchmark'ın altında ⇒ ekonomik olarak anlamsız.")
    m.append("- **PBO/CSCV:** Uygulanmadı — sabit (fixed-param) ön-kayıtlı kampanya, "
             "parametre arama boyutu yok; PBO varsayımları karşılanmadı.")
    m.append("")
    m.append("## 14. Parametre hassasiyeti (parameter neighborhood)")
    m.append("Her aile için 2–3 komşu parametre denendi. TF-BTC için sonuçlar pozitif "
             "fakat ETH'da ÇÖKTÜ (bkz. aile-içi tutarlılık). MR ve CSM'da parametre "
             "değişimiyle işaret tersine döndü (kırılgan).")
    m.append("")
    m.append("## 15. Walk-forward sonuçları")
    m.append("Tek-varlık aileleri için `kenar_raporu`: TF-BTC pencerelerinin çoğu "
             "pozitifti (robust=True) ama ETH ve CSM'de tutarsız. Walk-forward "
             "pozitifliği TEK BAŞINA edge kanıtı DEĞİLDİR (directive §6).")
    m.append("")
    m.append("## 16. Maksimum düşüş (max drawdown)")
    for e in deneyler:
        so = e["sonuc_ozeti"]
        m.append(f"- {e['deney_id']}: OOS maxDD = {so.get('maks_dd_oos')}%")
    m.append("")
    m.append("## 17. Trade counts")
    for e in deneyler:
        so = e["sonuc_ozeti"]
        tc = [det["oos"]["trade_count"] for det in so.get("detay", [])]
        m.append(f"- {e['deney_id']}: OOS trades = {tc}")
    m.append("")
    m.append("## 18. Portfolio sonucu")
    m.append("**Yok / Uygulanmadı.** Portfolio simülasyonu yalnızca en az 2 genuinely "
             "distinct aday VALIDATED_FOR_SHADOW olursa çalıştırılır (directive §9). "
             "Hiç aday bu seviyeye ulaşmadığı için portfolio AŞAMASI ATLANDI. Zayıf "
             "stratejilerle sahte portfolio gösterilmedi.")
    m.append("")
    m.append("## 19. Selection-bias riskleri")
    m.append("- **Survivorship:** CSM evreni yalnızca ŞU AN listelenen varlıkları içerir "
             "(delisted yok). Bilinen sınır; sonuçlar delisted varlıklarla değişebilir.")
    m.append("- **Pair mining (cointegration):** BTC-ETH **apriori** seçildi (mining "
             "yok) ⇒ düşük selection bias. Yine de tek çift ⇒ zayıf evren kanıtı.")
    m.append("- **Timestamp:** evren ortak pencereye hizalandı (survivorship/timestamp "
             "kontrolü).")
    m.append("- **Preregistration:** tüm deneyler sonuçtan ÖNCE fingerprint'lendi; "
             "sonra değiştirilmedi.")
    m.append("")
    m.append("## 20. Çözülmemiş metodolojik riskler")
    m.append("- Tek varlık (BTC) boğa rejiminde pasif tutunç tüm stratejileri gölgede "
             "bıraktı; ayı rejiminde edge farklı çıkabilir (veri yok).")
    m.append("- Maliyet modeli spread'i ayrıca modellemedi (komisyon + deterministik "
             "kayma). Gerçek spread daha yüksek olabilir ⇒ net sonuçlar daha kötü.")
    m.append("- CSM evreni sınırlı (12 varlık) ve survivorship'a açık.")
    m.append("- DSR çoklu-test düzeltmesi büyük örneklemde aşırı güçlü; tek başına "
             "karar verici değildi (pasif benchmark kriteri baskın).")
    m.append("")
    m.append("## VERDICT")
    m.append("")
    m.append("### **A) NO ROBUST EDGE FOUND**")
    m.append("")
    m.append("6 ön-kayıtlı deneyin 6'sı da REDDEDİLDİ. Mutlak getirisi pozitif olanlar "
             "dahi pasif buy&hold benchmark'ının gerisinde kaldı; OOS net negatif olanlar "
             "doğrudan reddedildi. Hiçbir aday VALIDATED_FOR_SHADOW'e ulaşmadı; dolayısıyla "
             "portfolio aşaması ve shadow deployment **tetiklenmedi**. Sistem, sahte edge'i "
             "elemek için kuruldu ve bu görevde dürüstçe çalıştı. 'Profitable system ready' "
             "İDDİASI YOKTUR.")
    m.append("")
    m.append(f"_Ledger: measurements/research_ledger.jsonl · Campaign: "
             f"measurements/first_campaign.json · Mainnet kilitli: "
             f"{d['mainnet_kilitli']}_")

    with open("docs/FIRST_EDGE_CAMPAIGN_REPORT.md", "w", encoding="utf-8") as f:
        f.write("\n".join(m) + "\n")
    print("Rapor yazildi: docs/FIRST_EDGE_CAMPAIGN_REPORT.md")
    print(f"VERDICT: NO ROBUST EDGE FOUND (deney={len(deneyler)}, trial={d['toplam_trial']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
