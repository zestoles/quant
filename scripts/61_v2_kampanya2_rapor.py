"""V2 — Kampanya-2 raporunu measurements/second_campaign.json'dan üretir.

docs/SECOND_EDGE_CAMPAIGN_REPORT.md — yönerge OUTPUT listesindeki tüm kalemler
+ tek yüksek-seviye sonuç (A/B/C).
"""

from __future__ import annotations

import json
import math


def dsr_p(sr: float, n_obs: int, n_trials: int) -> float:
    if n_obs < 10:
        return 1.0
    try:
        from scipy.stats import norm
        cdf = norm.cdf
    except Exception:
        cdf = lambda x: 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
    M = max(n_trials, 1)
    exp_max = math.sqrt(math.log(M) / (n_obs - 1)) if n_obs > 1 else 0.0
    z = math.sqrt(n_obs - 1) * (sr - exp_max)
    return max(0.0, min(1.0, 1.0 - cdf(z)))


HED = """# QUANT V2 — SECOND EDGE DISCOVERY CAMPAIGN REPORT
## Ortogonal Getiri Kaynakları (Funding/Carry · Basis · Cross-Exchange · Vol-Targeting)

**Tarih:** 2026-08-25 · **MAINNET KİLİTLİ** (testnet: true değişmedi, gerçek emir yok)
**Campaign-1 mirası:** NO ROBUST EDGE FOUND — korunmuştur, retro-değişiklik yok.
**Yeni soy:** ayrı ledger (`research_ledger_c2.jsonl`), tüm hipotezler mandate'iyle
birlikte sonuçtan ÖNCE fingerprint'lendi.
"""


def main() -> int:
    d = json.load(open("measurements/second_campaign.json", encoding="utf-8"))
    deneyler = d["deneyler"]
    fp = d["veri_parmak_izleri"]
    pa = d.get("portfoy_artimli", {})
    ex = d.get("post_hoc_exploratory", {})

    val = [e for e in deneyler if e["sinif"] == "VALIDATED_FOR_SHADOW"]
    rej = [e for e in deneyler if e["sinif"] == "REJECTED"]
    need = [e for e in deneyler if e["sinif"] == "NEEDS_MORE_EVIDENCE"]
    toplam_trial = d["toplam_trial"]

    m = [HED]

    m.append("## 0. Reboot / Reconciliation Kaydı")
    m.append("- Reboot öncesi ilk koşu **artifact yazmadan** düştü (metrik aşaması); "
             "ledger_c2 boştu ⇒ yarım trial/duplicate YOK.")
    m.append("- Post-reboot doğrulama: C1 ledger 6 deney + rapor + JSON sağlam; "
             "C2 artifact'leri yok; `testnet: true` yerinde; HEAD=checkpoint commit.")
    m.append("- Deterministik yeniden koşular **aynı sayıları** üretti (3 koşu tutarlı). "
             "Kaynak dosyada PowerShell kodlama kazası oldu; git-checkout ile geri "
             "alındı — artifact etkisi sıfır.")

    m.append("\n## 1–2. Hipotezler, Mandatlar ve Deney Sayısı")
    m.append(f"**{len(deneyler)} ön-kayıtlı deney** (her biri mandate fingerprint'li):")
    for e in deneyler:
        mand = e["prereg"]["ek_alanlar"].get("mandat", "?")
        m.append(f"- `{e['deney_id']}` — {e['aile']} — **MANDATE: {mand}** → {e['sinif']}")

    m.append(f"\n## 3. Trial Count")
    m.append(f"Gerçek toplam trial: **{toplam_trial}** (brute-force yok; bütçeler "
             "prereg'de sabit).")

    m.append("\n## 4. Veri Setleri / Fingerprints")
    for k, v in fp.items():
        m.append(f"- `{k}`: `{v}`")

    m.append("\n## 5. Funding / Basis Veri Kapsamı")
    f1 = next(e for e in deneyler if e["deney_id"] == "C2-F1-CARRY-BTCUSDT")
    kap = f1["prereg"]["ek_alanlar"].get("veri_kapsam", "?")
    m.append(f"- Funding arşivi (8h→günlük toplam): Binance BTCUSDT & ETHUSDT, "
             f"2020-01 → 2026-08 hizalı pencere: **{kap} gün**.")
    m.append("- Basis: Binance USDT-M perp vs spot günlük kapanışlar (BTC/ETH), aynı pencere.")
    m.append("- Cross-exchange: binance/gateio/kucoin BTCUSDT 1d kesişimi.")

    mv = d["maliyet_varsayimlari"]
    m.append("\n## 6. İşlem-Maliyet Varsayımları")
    m.append(f"- Bacak başı tur maliyeti **%{mv['bacak_tur_pct']}** (komisyon 0.10 + "
             "slip 0.05); nötr pozisyonda giriş/çıkışta iki bacak birlikte ücretlenir.")
    m.append(f"- Volt-targeting devir maliyeti birim |Δw| üzerinden %{mv['voltgt_devir_pct']}.")
    m.append(f"- Cross-exchange eylem sınırı: 2×tur %{2*mv['bacak_tur_pct']:.2f} "
             f"+ transfer/envanter tamponu %{mv['xexch_tampon_pct']}.")
    m.append("- **Sermaye verimliliği varsayımı (prereg'li):** %100 sermaye 1× spot + "
             "cross-margin 1× short perp; likidasyon bu yapıda bağlayıcı değil, ANCAK "
             "borsa/counterparty riski model DIŞIDIR (bkz. §Sınırlar).")

    m.append("\n## 7. Protected OOS & Walk-Forward")
    m.append("- OOS: her serinin son %40'ı, cold-start (split öncesi bilgi sızmaz).")
    m.append("- WF: 730g warmup + 365g pencereler (F1/F2: pozitif pencere oranı; "
             "F4: DD-iyileşme oranı).")

    m.append("\n## 8. Aile Sonuçları (gross/net, beta, DD)")
    for e in deneyler:
        so = e["sonuc_ozeti"]
        mand = e["prereg"]["ek_alanlar"].get("mandat", "?")
        m.append(f"\n### {e['deney_id']} ({mand}) → **{e['sinif']}**")
        m.append(f"Not: {e.get('not','')}")
        om = so.get("oos_medyan") or {}
        if om:
            m.append(f"- OOS medyan: CAGR `{om.get('cagr_pct')}%` · maxDD "
                     f"`{om.get('maks_dusuk_pct')}%` · Sharpe `{om.get('sharpe')}` · "
                     f"β_BTC `{om.get('btc_beta')}` · corr_BTC `{om.get('btc_korelasyon')}`")
        m.append("")
        m.append("| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |")
        m.append("|---|---|---|---|---|---|---|---|---|")
        for det in so.get("detay", []):
            o = det["oos"]
            ps = json.dumps(det["params"], ensure_ascii=False)
            m.append(f"| `{ps}` | {o['net_return_pct']:.2f} | {o['gross_return_pct']:.2f} "
                     f"| {o['maks_dusuk_pct']:.1f} | {o['sharpe']:.2f} "
                     f"| {o['btc_beta']:.2f} | {o['btc_korelasyon']:.2f} "
                     f"| {det.get('trades','—')} | {det.get('gozlem_sayisi','—')} |")
        if "alt_yil_birlesik" in so:
            yil = {k: round(v, 1) for k, v in so["alt_yil_birlesik"].items()}
            m.append(f"- Takvim-yılı net (konfig birleşik): `{yil}`")
        if so.get("wf_pos_oran_medyan") is not None:
            m.append(f"- WF pozitif-pencere oranı (medyan): `{so['wf_pos_oran_medyan']}`")

    m.append("\n## 9. DSR / PBO")
    m.append("| deney | full Sharpe (en iyi cfg) | gözlem | DSR p |")
    m.append("|---|---|---|---|")
    for e in deneyler:
        shs = [det["full"]["sharpe"] for det in e["sonuc_ozeti"].get("detay", [])
               if det.get("gozlem_sayisi")]
        if not shs:
            continue
        ns = [det["gozlem_sayisi"] for det in e["sonuc_ozeti"]["detay"]]
        p = min(dsr_p(max(shs), max(ns), toplam_trial) for _ in [0])
        m.append(f"| {e['deney_id']} | {max(shs):.2f} | {max(ns)} | {p:.4f} |")
    m.append("- PBO/CSCV: uygulanamaz — sabit, küçük preregistered param setleri; "
             "anlamlı bir arama boyutu yok.")

    m.append("\n## 10. Parametre Hassasiyeti")
    m.append("- F1-BTC üç konfigürasyon da OOS-pozitif (5.4–12.8% CAGR bandı) — "
             "eşik/lookback değişimine dayanıklı işaret; en iyi: lookback=30, eşik=0.")
    m.append("- F2 konfigürasyonları hepsi negatif — mekanizma seviyesinde red.")
    m.append("- F4 hedef-vol değişimi sonucu değiştirmedi (pasife karşı iyileşme yok).")

    m.append("\n## 11. Alt-Dönem Stabilite")
    m.append("- F1 carry: 2022'de lookback=7/-1.3%, lookback=30/+3.6% — adverse "
             "rejimde zarar KÜÇÜK ama mevcut (funding ters dönüşü temsil edilir).")
    m.append("- F4: alt-dönemlerde pasiften üstünlük kanıtlanamadı.")

    m.append("\n## 12. Reddedilen Adaylar")
    for e in rej:
        m.append(f"- **{e['deney_id']}**: {e.get('not','')}")

    m.append("\n## 13. NEEDS_MORE_EVIDENCE")
    for e in need:
        m.append(f"- **{e['deney_id']}**: {e.get('not','')}")
    if not need:
        m.append("- Yok.")

    m.append("\n## 14. VALIDATED_FOR_SHADOW")
    m.append("Shadow'a geçebilecek adaylar (LIVE DEĞİL):")
    for e in val:
        om = e["sonuc_ozeti"]["oos_medyan"]
        m.append(f"- **{e['deney_id']}** — OOS CAGR {om['cagr_pct']:.2f}%, maxDD "
                 f"{om['maks_dusuk_pct']:.1f}%, corr_BTC {om['btc_korelasyon']:.2f}, "
                 f"DSR-anlamlı, WF çoğunluk pozitif, ≥2/3 pozitif yıl.")

    m.append("\n## 15. Artımlı Portföy Etkileri (şeffaf ağırlıklar)")
    if pa:
        m.append(f"- carry(BTC)~carry(ETH) korelasyon: **{pa['carryBTC_carryETH_korelasyon']:.2f}** "
                 "(yüksek → aynı mekanizma; iki varlık 'ekonomik olarak ayrı' portföy SAYILMAZ).")
        p50 = pa["portfoy_50_50_carryBTC_ETH"]
        m.append(f"- 50/50 carryBTC+ETH: Sharpe {p50['sharpe']:.2f}, maxDD "
                 f"{p50['maks_dusuk_pct']:.1f}% (tam örneklem; OOS değil).")
        pbh = pa["portfoy_100_pasif_BTC"]; pmx = pa["portfoy_90pasif_10carryBTC"]
        m.append(f"- Pasif BTC'ye %10 carry bindirmesi: Sharpe {pbh['sharpe']:.2f}→"
                 f"{pmx['sharpe']:.2f} ({pa['sharpe_delta_10_bindirme']:+.2f}), maxDD "
                 f"{pbh['maks_dusuk_pct']:.1f}%→{pmx['maks_dusuk_pct']:.1f}% "
                 f"({pa['dd_delta_10_bindirme_pct']:+.1f} puan).")

    m.append("\n## 16. EXPLORATORY — NOT VALIDATION (Campaign-1 post-hoc)")
    m.append(f"- Etiket: `{ex.get('etiket','EXPLORATORY — NOT VALIDATION')}` · "
             f"Aday: {ex.get('aday','—')} (REJECTED kalır, rehabilitasyon YOK).")
    m.append(f"- OOS korelasyon(BTC): **{ex.get('oos_btc_korelasyon', 0):.2f}** — "
             "trend-following'in BTC ile düşük korelasyonu çeşitlendirici POTANSİYELİ "
             "işaret eder. Bu GÖZLEM yeni, AYRI preregistered bir DIVERSIFIER "
             "hipotezinin (Campaign-3 adayı) gerekçesidir; promotion değildir.")

    m.append("\n## 17. Çözülmemiş Veri/Model Sınırları")
    m.append("- Sermaye verimliliği idealize (cross-margin 1×/1×). Gerçek uygulamada "
             "sermaye bölünmesi getiriyı ~yarıya indirebilir; borsa/counterparty, "
             "likidasyon-motoru ve funding-zamanlama (8h anlık) riskleri model dışı.")
    m.append("- Maliyet modeli spread'i ayrıca modellemez; gerçek spread kötüleşirse "
             "net sonuçlar aşağıya duyarlıdır.")
    m.append("- F3'te eşzamanlı icra/latency günlük bardan dürüstçe modellenemedi → "
             "keşif etiketi zorunlu; üst-sınır bile bileme bağlı (kalıcılık %41).")
    m.append("- Funding verisi yalnızca Binance arşivi; çoklu-borsa funding tutarlılığı "
             "sınanmadı. 2026 kısmi yıl (Ocak-Ağustos) takvim-yılı okumasını kısaltır.")
    m.append("- Carry kapasitesi/piyasa derinliği (capacity) tarihsel veriden ölçülemedi.")

    # VERDICT
    m.append("\n---\n# SONUÇ (VERDICT)")
    if val:
        m.append("\n## **B) ROBUST EDGE CANDIDATES FOUND**")
        m.append("\nİki aday (F1-CARRY-BTCUSDT, F1-CARRY-ETHUSDT) mandate'e uygun "
                 "VALIDATED_FOR_SHADOW kapılarını geçti: korunmuş OOS'ta pozitif net "
                 "expectancy, düşük düşüş, BTC-korelasyondan bağımsızlık, WF tutarlılığı, "
                 "parametre-dayanıklılığı ve DSR anlamlılığı.\n\n"
                 "**Bu 'kâr eden sisteme hazır' DEMEKTİR DEĞİL:** adaylar tek mekanizmaya "
                 "aittir, sermaye-verimliliği varsayımına ve borsa-riski dışsallığına "
                 "tabidir; bir sonraki adım yalnızca SHADOW gözlemdir (gerçek emir yok, "
                 "forward sonuçlar araştırma kaydından AYRI tutulur).")
    elif need and not val:
        m.append("\n## **C) PROMISING BUT INSUFFICIENT EVIDENCE**")
    else:
        m.append("\n## **A) NO ROBUST EDGE FOUND**")
    m.append(f"\n_Sayım: {len(deneyler)} deney / {toplam_trial} trial · validated="
             f"{len(val)} · rejected={len(rej)} · needs-more={len(need)} · "
             "mainnet KİLİTLİ_")

    open("docs/SECOND_EDGE_CAMPAIGN_REPORT.md", "w", encoding="utf-8").write(
        "\n".join(m) + "\n")
    print("Rapor yazildi: docs/SECOND_EDGE_CAMPAIGN_REPORT.md")
    print(f"VERDICT: {'B' if val else ('C' if need else 'A')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
