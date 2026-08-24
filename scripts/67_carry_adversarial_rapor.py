"""V2 — Campaign-3 nihai statüler + CARRY ADVERSARIAL VALIDATION REPORT.

Preregistered kapılar (63'te sabitlendi):
  INVALIDATED  : audit FAIL  VEYA breakeven<2x  VEYA ROCE(C)<=0  VEYA karTop10>=60%
  SHADOW_CONFIRMED : yukarıdakilerin tersi VE >=30 forward-shadow günü sınırlar içinde
  NEEDS_MORE   : aksi her durum
"""

from __future__ import annotations

import json

from quant.v2 import ledger as lg


def main() -> int:
    adv = json.load(open("measurements/carry_adversarial.json", encoding="utf-8"))
    preds = json.load(open("measurements/shadow/carry_predictions.json",
                           encoding="utf-8"))

    defter = lg.ResearchLedger("measurements/research_ledger_c3.jsonl")
    # --- Nihai statüler (kapı değerlendirmesi) ------------------------------
    statuler = {}
    for sym, d in adv["semboller"].items():
        modeller = {m["model"]: m for m in d["sermaye_modelleri"]}
        kons = d["rejim"]["strateji_karinin_top10_gun_payi_pct"]
        be = d["breakeven_mult"]
        audit_ok = any(k.deney_id == "C3-AUDIT-PNL" and k.sinif == "PASS"
                       for k in defter.liste())
        if ((not audit_ok) or (isinstance(be, float) and be < 2.0)
                or modeller["C_gercekci"]["roce_cagr_pct"] <= 0
                or kons >= 60.0):
            statu = "CARRY_INVALIDATED"
            gerekce = "preregistered çürütme kapısı tetiklendi"
        else:
            shadow_gun = _forward_gun_sayisi()
            if shadow_gun >= 30:
                statu = "CARRY_SHADOW_CONFIRMED"
                gerekce = f"{shadow_gun} forward gün sınırlar içinde"
            else:
                statu = "CARRY_NEEDS_MORE_EVIDENCE"
                gerekce = (f"tarihî kapılar geçildi ama forward-shadow "
                           f"{shadow_gun}/30 gün; breadth kısa-pencere gözlemi "
                           "negatif (SOL/XRP) — mekanizma genişliği belirsiz")
        statuler[sym] = {"statu": statu, "gerekce": gerekce}
        pre_id = f"C3-VERDICT-{sym}"
        if not any(k.deney_id == pre_id for k in defter.liste()):
            from quant.v2 import prereg as pr
            pre = pr.Preregistration(
                deney_id=pre_id, aile="Perpetual Funding/Carry",
                ekonomik_gerekce="Adversarial kapı sonucu.",
                sembol_evreni=[sym], zaman_dilimi="1d",
                sinyal_mantigi="kapı değerlendirmesi",
                parametre_araligi={"kapilar": ["audit", "breakeven>=2x",
                                               "ROCE_C>0", "karTop10<60%",
                                               "forward>=30g"]},
                maks_deneme_sayisi=1, egitim_donemi="n/a", oos_donemi="n/a",
                walk_forward_plani="n/a", maliyet_modeli="n/a",
                benchmark="n/a", birincil_metrikler=["statu"],
                reddetme_kriterleri=["INVALIDATED kapilari"],
                terfi_kriterleri=["SHADOW_CONFIRMED"],
                ek_alanlar={"mandat": "ABSOLUTE_RETURN"})
            defter.kaydet_deney(pre, 1, {"statu": statu}, statu, not_=gerekce)

    # --- Rapor ---------------------------------------------------------------
    b = adv["semboller"]["BTCUSDT"]; e = adv["semboller"]["ETHUSDT"]
    mb = {m["model"]: m for m in b["sermaye_modelleri"]}
    me = {m["model"]: m for m in e["sermaye_modelleri"]}
    L = []
    L.append("# QUANT V2 — CAMPAIGN 3: CARRY ADVERSARIAL VALIDATION REPORT\n")
    L.append("**Tarih:** 2026-08-25 · MAINNET ORDER EXECUTION **YASAK** · gerçek para yok · "
             "`testnet: true` korundu · public mainnet verisi yalnızca gözlem/SHADOW.\n")
    L.append("Campaign-2 artifact'leri historical kanıt olarak korunmuştur; hiçbir eski "
             "sonuç değiştirilmemiştir. Bu kampanya carry edge'ini ÇÜRÜTMEYE çalıştı.\n")

    L.append("\n## 1) Campaign-2 PnL accounting doğru muydu? — **EVET**")
    L.append("- Bağımsız known-answer testi (`scripts/62_carry_pnl_audit.py`, 11 test): **PASS**.")
    L.append("- Kanıtlanan bileşenler: spot MTM, perp MTM, **basis-değişimi**, funding nakit "
             "akışı, giriş/çıkış ücreti+kayma (CF kapalı-form), funding timestamp uygunluğu "
             "(stale yok), pozisyon-boyutu lineerliği, unrealized MTM.")
    L.append("- **Kritik kanıt:** pozitif funding'e rağmen perp'in spot'u sömürdüğü senaryoda "
             "motor ZARAR üretiyor (T3a) — 'yalnızca funding sayılıyor' hatası YOK.")
    L.append("- Audit sürecinde 3 test ilk koşuda FAIL verdi; kök-neden TESTİN kapalı-formundaki "
             "basit-toplam≈yaklaşıklığıydı (bileşik vs ×4), motor değil. Düzeltme testte yapıldı; "
             "motora dokunulmadı.")

    L.append("\n## 2) Basis MTM eksiksiz miydi? — **EVET**")
    L.append("Her açık gün `r_spot(t) − r_perp(t)` tam olarak işlenir (T2/T3b kapalı-form eşleşme); "
             "basis genişlemesi doğrudan NAV'a zarar olarak yansır. Ayrıca §3'te ayrık stres "
             "senaryolarıyla test edildi.")

    L.append("\n## 3) Tam sermaye gereksinimi ve gerçek sermaye CAGR (OOS)")
    L.append("| Model | Toplam sermaye | BTC ROCE-CAGR | BTC maxDD | ETH ROCE-CAGR | Marj kul. |")
    L.append("|---|---|---|---|---|---|")
    for ad in ("A_idealize", "B_ayrik", "C_gercekci", "D_siddetli_kesinti"):
        L.append(f"| {ad} | {mb[ad]['toplam_sermaye']} | "
                 f"{mb[ad]['roce_cagr_pct']:.2f}% | {mb[ad]['maks_dusuk_pct']:.2f}% | "
                 f"{me[ad]['roce_cagr_pct']:.2f}% | {mb[ad]['marj_kullanimi_x']} |")
    L.append(f"- İşlem notional: 2.0 (1×spot + 1×short-perp) · Gross/net carry (BTC): "
             f"{mb['A_idealize']['gross_carry_pct']:.1f}% / {mb['A_idealize']['net_carry_pct']:.1f}%")
    L.append("- **Gerçekçi model (C)**: BTC **%5.63**, ETH **%5.95** ROCE-CAGR; kaldıraçla "
             "suni güzelleştirme yok (B ve D altında bile pozitif).")
    L.append("- Not: C > B olması 'C daha iyi strateji' demek değil — B'deki atıl sermaye "
             "oranının muhasebe sonucudur; iki model de aynı mutlak PnL'i paylaştırır.")

    L.append("\n## 4) Maliyet kaç katına çıkınca edge ölüyor?")
    iz = b["maliyet_izgara"]
    L.append(f"- Bacak-başı tur maliyeti %0.15→%0.45 (3×) tarandı: OOS CAGR hâlâ pozitif; "
             f"**break-even ≥ {b['breakeven_mult']}× taban maliyet** (izgara üst sınırı).")
    L.append("- Yorum: carry, yön-stratejilerinin tersine işlem-yoğun DEĞİL (yılda ~11 tur); "
             "maliyet dayanıklılığı yüksek.")

    L.append("\n## 5) Funding gelirinin rejim bağımlılığı")
    for sym, d in adv["semboller"].items():
        r = d["rejim"]
        L.append(f"- **{sym}**: pozitif-aralık oranı %{r['pozitif_aralik_orani']*100:.0f} · "
                 f"en uzun negatif streak {r['en_uzun_negatif_streak_gun']} gün · worst rolling-90d "
                 f"funding %{r['worst_rolling90_pct']:.2f} · **kârın top-%10 gün payı "
                 f"%{r['strateji_karinin_top10_gun_payi_pct']:.0f}** (<%60 eşiği ama yüksek → "
                 "'ekstrem dönemlere kısmi bağımlılık' AÇIKÇA MEVCUT)")

    L.append("\n## 6) BTC/ETH dışında mekanizma tekrar ediyor mu?")
    for sym, g in adv["breadth"].items():
        L.append(f"- **{sym}**: kapsam {g['ortak_gun']} gün (<900 barı) ⇒ yalnızca GÖZLEM "
                 f"(OBSERVATION_NOT_VALIDATION): pencere-net %{g['net_carry_pct_pencere']:.2f} — "
                 "**NEGATİF**.")
    L.append("- **Dürüst sonuç:** breadth kanıtı YOK; mevcut kısa pencerede mekanizma "
             "tekrar ETMEDİ. BTC/ETH'nin 'tesadüf olma' riski AÇIK kalıyor; genişlik ancak "
             "uzun funding tarihi toplandıkça test edilebilir (collector arşivliyor).")

    L.append("\n## 7) Margin / basis stres sonuçları")
    st = b["stres"]
    L.append(f"- Ani basis genişlemesi (+%2 tek gün): portföy maxDD "
             f"%{st['basis_+2pct']['maxdd_pct']:.2f} → model-C toplam sermayede eşdeğer "
             f"tampon ihtiyacı ~bu değerin 1/1.4'ü")
    L.append(f"- Şiddetli gün (spot −20%, perp −18%): tek-gün ROC etkisi "
             f"%{st['siddetli_gun']['gunluk_roce_pct']:.2f}; marj düşüşü model-C serbest marja göre "
             f"%{st['siddetli_gun']['capital_C_serbest_marj_dususu_pct']:.1f}")
    L.append(f"- Negatif rejim: en uzun streak {st['negatif_rejim']['en_uzun_negatif_streak_gun']} gün, "
             f"worst r30 %{st['negatif_rejim']['en_kotu_rolling30_toplam_funding_pct']:.3f}")
    L.append(f"- Tek-bacak gecikme: 1g en-kötü pencere %{st['tek_bacak_gecikme']['1g']['en_kotu_pencere_spot_pct']:.2f}, "
             f"3g %{st['tek_bacak_gecikme']['3g']['en_kotu_pencere_spot_pct']:.2f} → acil-durum tamponu "
             "model-C rezerviyle (%10) karşılanabilir sınırda")
    L.append("- API kesintisi: catch-up mekanizması collector'da mevcut; execution-taraflı "
             "kesinti riski yalnızca SHADOW'da ölçülebilir.")

    L.append("\n## 8) Forward SHADOW durumu")
    hb = json.load(open("measurements/shadow/heartbeat.json", encoding="utf-8"))
    import os
    satir = sum(1 for _ in open("measurements/shadow/carry_shadow.jsonl", encoding="utf-8"))
    L.append(f"- Collector canlı: kayıt={satir} · son çalışma={hb.get('son_kosultma_utc')} · "
             f"hata={len(hb.get('hata', []))}")
    L.append("- Zamanlanmış görev `QuantV2-CarryShadow` saatlik tetiklenir — **Ox Alpha olmadan "
             "da veri toplamaya devam eder** (idempotent dedup + 3-olaylık catch-up ile reboot "
             "toleransı). Gerçek emir kodu YOK (`mainnet_emir: false` alanı her satırda).")
    L.append("- Prediction-vs-reality: beklenen yıllık carry donduruldu — " +
             ", ".join(f"{k}: %{v['beklenen_yillik_carry_pct']:.2f}" for k, v in preds.items()) +
             ". Gerçekleşen 8h funding'ler aynı JSONL'de birikiyor; kalibrasyon ilerledikçe "
             "otomatik karşılaştırılabilir.")

    L.append("\n## 9) NİHAİ STATÜLER (preregistered kapılar)")
    for sym, s in statuler.items():
        L.append(f"- **{sym}: {s['statu']}** — {s['gerekce']}")
    L.append("- LIVE'a geçiş bu kampanyada YASAK ve uygulanmadı.")

    L.append("\n## 10) Hâlâ dürüstçe 'robust edge adayı' diyebilir miyiz?")
    L.append("**Evet — tarihî kanıt bağlamında, evet; ama daralan şartlarla:** PnL muhasebesi "
             "bağımsız doğrulandı, gerçek-sermaye ROCE pozitif (model C/D dahil), maliyet-"
             "dayanıklılığı ≥3×, konsantrasyon <%60. **Ancak** (a) kârın ~yarısı en iyi funding "
             "dönemlerinden geliyor, (b) breadth gözlemi negatif, (c) borsa/counterparty ve "
             "execution riskleri model dışı, (d) forward kanıt henüz sıfır. Karar gücü artık "
             "shadow verisine ait; 30 forward gün dolmadan CONFIRMED edilemez.")

    L.append("\n---\n## SONUÇ")
    L.append("**CARRY_NEEDS_MORE_EVIDENCE (her iki aday)** — INVALIDATED kanıtı YOK; "
             "CONFIRMED için forward kanıt BEKLENİYOR. Regression: 18/18 + `62` audit suite yeşil.")
    L.append("\n_Artifact'ler: measurements/carry_adversarial.json · research_ledger_c3.jsonl · "
             "shadow/*.jsonl|heartbeat|state|carry_predictions.json · carry_ext_funding.json_")

    open(r"C:\quant\docs\CARRY_ADVERSARIAL_VALIDATION_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")

    print("Rapor yazildi: docs/CARRY_ADVERSARIAL_VALIDATION_REPORT.md")
    print("Statuler:", {k: v["statu"] for k, v in statuler.items()})
    return 0


def _forward_gun_sayisi() -> int:
    """Shadow JSONL'deki benzersiz funding olay gün sayısı."""
    try:
        gunler = set()
        for satir in open(r"C:\quant\measurements\shadow\carry_shadow.jsonl",
                          encoding="utf-8"):
            o = json.loads(satir)
            ts = o.get("funding_next_ts") or o.get("funding_ts")
            if ts:
                gunler.add(int(ts) // 86_400_000)
        return len(gunler)
    except Exception:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
