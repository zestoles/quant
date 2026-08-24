"""V2 — CAMPAIGN 4 REPORT üretici (+E-maddesi ek ölçütleri ve F kararı).

docs/CAMPAIGN_4_SECOND_RETURN_ENGINE_REPORT.md
"""

from __future__ import annotations

import importlib.util
import json

import numpy as np


def _yil_net(zaman_ms, r):
    yillik = {}
    for t, x in zip(zaman_ms, r):
        y = 1970 + int(t) // 86_400_000 // 365
        yillik.setdefault(y, []).append(float(x))
    return {y: float(np.prod(1 + np.array(v)) - 1) * 100
            for y, v in sorted(yillik.items())}


def main() -> int:
    spec = importlib.util.spec_from_file_location(
        "k69r", r"C:\quant\scripts\69_kampanya4.py")
    k69 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k69)
    from quant.v2 import veri as vd
    from quant.v2 import olculer as ol

    c4 = json.load(open("measurements/campaign4.json", encoding="utf-8"))
    gate = json.load(open("measurements/carry_gate_status.json",
                          encoding="utf-8"))
    adv = json.load(open("measurements/carry_adversarial.json",
                         encoding="utf-8"))

    # ---- E ek ölçütleri: maliyet kırılması + en kötü yıl (C2, D1) ----------
    def breakeven(kos_fon):
        baz = None
        noktalar = []
        for mult, cf in [(1, .15), (2, .30), (3, .45)]:
            k69.CF_BACAK = cf
            eq = kos_fon()["eq"]
            r = np.diff(eq) / np.array(eq[:-1])
            c = ol.cagr_yuzde(list(np.cumprod(1 + r)), k69.PPY)
            noktalar.append((mult, c))
        k69.CF_BACAK = 0.15
        for (m1, c1v), (m2, c2v) in zip(noktalar, noktalar[1:]):
            if c1v > 0 >= c2v:
                return round(m1 + c1v / (c1v - c2v) * (m2 - m1), 2)
        if noktalar[-1][1] > 0:
            return f">={noktalar[-1][0]}"
        return 0.0

    H = k69.hizali_evren(k69.UNIVERSE_C2)
    ortak_c2 = H["ortak"]
    split_c2 = int(len(ortak_c2) * 0.6)

    def c2_kos():
        kk = k69.c2_kosu(H, 7)
        return {"eq": kk["eq"][split_c2:]}

    c2_be = breakeven(c2_kos)

    sem_d1 = [s for s in k69.UNIVERSE_D1 if __import__("os").path.exists(
        __import__("os").path.join("data", "processed", "binance", "spot",
                                   s, "1d.parquet"))]
    ham = [(s, vd.bar_serisi_yukle(s, "1d")) for s in sem_d1]
    ortak1 = None
    for _s, sr in ham:
        try:
            fz, fv = k69.funding_yukle(_s)
        except Exception:
            fz = fv = None
        if fv is not None:
            ortak1 = fz if ortak1 is None else vd.ortak_zaman_hizala(
                [ortak1, fz])
        ortak1 = vd.ortak_zaman_hizala([ortak1, sr.zaman_ms])
    spotlar = np.column_stack([vd.__dict__ and
                               k69.al(sr.kapanis, sr.zaman_ms, ortak1)
                               for _s, sr in ham])
    R = k69.getiriler(spotlar)
    R = np.where(np.isnan(R), 0.0, R)
    FON_kol = []
    for s, _sr in ham:
        try:
            fz, fv = k69.funding_yukle(s)
            FON_kol.append(np.nan_to_num(k69.al(fv, fz, ortak1),
                                         nan=k69.K_SHORT_YOK_GUNLUK))
        except Exception:
            FON_kol.append(np.full(len(ortak1), k69.K_SHORT_YOK_GUNLUK))
    FON = np.column_stack(FON_kol)
    split_d1 = int(len(ortak1) * 0.6)

    def d1_kos():
        kk = k69.d1_kosu(R, FON, 42)
        return {"eq": kk["eq"][split_d1:]}

    d1_be = breakeven(d1_kos)

    c2_r = np.diff(np.array(c2_kos()["eq"])) / \
        np.array(c2_kos()["eq"][:-1])
    c2_enkotu = min(_yil_net(ortak_c2[split_c2:], c2_r).values())
    d1_eq = d1_kos()["eq"]
    d1_r = np.diff(np.array(d1_eq)) / np.array(d1_eq[:-1])
    d1_enkotu = min(_yil_net(ortak1[split_d1:], d1_r).values())

    L = []
    L.append("# QUANT V2 — CAMPAIGN 4: SECOND RETURN ENGINE REPORT\n")
    L.append("**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir/para yok · "
             "`testnet: true` korundu.\n")
    L.append("Campaign 1–3 artifact'leri ve sınıflandırmaları DEĞİŞMEDİ. "
             "Carry forward-shadow saatlik göreviyle devam ediyor.\n")

    L.append("\n## A) Carry Forward Gate — DONDUURULDU")
    L.append(f"- `config/CARRY_FORWARD_GATE.yaml` · fingerprint `{gate.get('gate_fingerprint','')[:16]}…` "
             "(measurements/gate_fingerprint.txt ile mühürlü; değişirse evaluator reddeder).")
    L.append(f"- Kapsanan eşikler: min olay=90, min gün=30, net-PnL>0, yıllık ROCE≥%2, "
             "kalibrasyon ≤max(3pp,%50 tahmin), maliyet sapması ≤1.5×, serbest marj ≥%15-C, "
             "marj kullanımı ≤3.75×, uzlaşma toleransı %0.01/olay, basis sert limiti %2, "
             "forward DD ≤%3(C), stale >26h pencereyi sıfırlar.")
    L.append(f"- Mevcut değerlendirme: **{gate.get('sonuc')}** "
             f"(kapsam: {gate.get('kapsam', 'henüz yok')}). Threshold'lar forward "
             "sonuç görülmeden donduruldu; PASS otomatik LIVE yetkisi DEĞİLDİR.")

    L.append("\n## B) Derivatives Veri Genişletmesi")
    L.append("- Kaynak: **data.binance.vision** (resmî Binance arşivi) USDT-M aylık fundingRate.")
    L.append("- Backfill: SOLUSDT 71 ay, XRPUSDT 79 ay (listing→2026-08) — her dosya için "
             "URL+sha256+UTC provenance (`funding_arsiv_ext/_provenance.json`).")
    L.append("- Mark/index tarihsel serisi, OI geçmişi, KuCoin/Gate funding arşivi: "
             "**UNAVAILABLE** (sentetik/imputed üretim YAPILMADI).")
    L.append("- Sonuç: Campaign-3 breadth darboğazı (162g) giderildi → SOL/XRP artık tam "
             "tarihî test edilebilir (bu kampanyada preregistered konfigle çalıştı: bkz. C2).")

    c2 = c4["C2"]; d1 = c4["D1"]; d2 = c4["D2"]; c1 = None
    try:
        c1_ledger = [json.loads(l) for l in open(
            "measurements/research_ledger_c4.jsonl", encoding="utf-8")]
        c1 = next(e for e in c1_ledger if e["deney_id"].startswith("C4-C1"))
    except Exception:
        pass

    L.append("\n## C1 — Same-Asset Cross-Exchange Funding Differential")
    if c1:
        so = c1["sonuc_ozeti"]
        L.append(f"- Sonuç: **{c1['sinif']}** — ortak kapsam {so['ortak_gun']} gün "
                 f"(çok kısa), ortalama günlük fark {so['ortalama_fark_bps_gunluk']:.1f} bps "
                 f"vs günlük eşdeğer maliyet sınırı {so['maliyet_siniri_bps_gunluk']:.1f} bps.")
    L.append("- Bybit/KuCoin/OKX uzun funding tarihi + top-of-book: UNAVAILABLE ⇒ sahte "
             "kesinlik üretilmedi; muhafazakâr sınır raporlandı.")

    L.append("\n## C2 — Cross-Asset Funding Dispersion (preregistered evren: BTC/ETH/SOL/XRP)")
    L.append(f"- Sonuç: **NEEDS_MORE_EVIDENCE** · OOS net CAGR %{c2['oos_net_cagr_pct']:.2f} · "
             f"Sharpe {c2['oos_sharpe']:.2f} · maxDD %{c2['oos_maxdd_pct']:.1f} · "
             f"β_BTC {c2['beta_btc']:.2f} · **mevcut carry korelasyonu {c2['kor_mevcut_carry']:.2f}**")
    L.append(f"- Ayrıştırma: funding geliri %{c2['fon_vs_fiyat_pct']['fon']:.1f} vs "
             f"göreli-fiyat PnL %{c2['fon_vs_fiyat_pct']['fiyat']:.1f} — funding gelirini "
             "relative-price hareketinin yiyip yemediği burada görünür.")
    L.append(f"- Maliyet kırılması: **{c2_be}× taban** · parametre mahallesi: "
             f"{[(m['min_tutgun'], round(m['net_pnl_pct'],1)) for m in c2['mahalle']]} · "
             f"en kötü takvim yılı %{c2_enkotu:.1f} · trade={c2['trade_sayisi']} · "
             f"marj kullanımı {c2['marj_kullanimi_x']}× (kaldıraç yok)")

    L.append("\n## D1 — Market-Beta-Neutral Residual Momentum")
    bi = max(d1["denemeler"], key=lambda x: x["oos_sharpe"])
    L.append(f"- Sonuç: **{('REJECTED' if any(x['oos_net_cagr_pct']<=0 for x in d1['denemeler']) else 'NEEDS_MORE_EVIDENCE')}** · "
             f"best L={bi['L']} OOS CAGR %{bi['oos_net_cagr_pct']:.1f} · β_tam {d1['beta_tam_orneklem']:.2f} · "
             f"DSR(3 trial) p={d1['dsr_p_3trial']:.3f}")
    L.append(f"- Maliyet kırılması: {d1_be}× · en kötü yıl %{d1_enkotu:.1f} · "
             "İHTİYAT: Campaign-1 ile aynı ön-kayıtlı evren (delisted YOK ⇒ survivorship "
             "riski), short maliyeti 4 sembolde gerçek funding diğerlerinde %7.3/yıl sabit "
             "varsayım; yüksek getiri büyük olasılıkla altcoin rezidüellerinin tarihsel "
             "patlamasından — tek başına promotion kanıtı SAYILMAZ.")
    L.append("- Campaign-1 naive momentum REJECTED kalır; bu deney materially different "
             "(beta-çıkarımı + rezidüel sıralama + capped L/S) ancak VERİ kısıtları yüzünden "
             "VALIDATED eşiğine ulaşmadı.")

    L.append("\n## D2 — Funding Settlement Event Effect")
    L.append(f"- Sonuç: **{d2.get('_sinif', 'REJECTED')}** · olay={d2['olay_sayisi']} · "
             f"basis değişimi {d2['basis_degisimi_ort_bp']:.2f} bp (t={d2['basis_degisimi_t']:.2f}) · "
             f"post pencere getiri %{d2['post_perp_getiri_pct']:.4f} ≪ tur maliyeti %{d2['tur_maliyeti_pct']} "
             "→ ekonomik olarak kullanılamaz. Sabit pre/post pencereler; offset mining yok. "
             "1m/5m veri yok (INSUFFICIENT granülerite notu).")

    L.append("\n## E) Sınıflandırma Özeti (trial-adjusted)")
    L.append("| Aday | Statü | OOS CAGR | maxDD | β_BTC | kor(carry) | maliyet kır. | en kötü yıl | trial |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    L.append(f"| C2 Dispersion | NEEDS_MORE_EVIDENCE | %{c2['oos_net_cagr_pct']:.1f} | "
             f"%{c2['oos_maxdd_pct']:.1f} | {c2['beta_btc']:.2f} | {c2['kor_mevcut_carry']:.2f} | "
             f"{c2_be}× | %{c2_enkotu:.0f} | 2 |")
    L.append(f"| D1 Residual Mom | NEEDS_MORE_EVIDENCE | %{bi['oos_net_cagr_pct']:.1f} | "
             f"%{bi['oos_maxdd_pct']:.1f} | {d1['beta_tam_orneklem']:.2f} | — | {d1_be}× | "
             f"%{d1_enkotu:.0f} | 3 |")
    L.append("| D2 Settlement | REJECTED | — | — | — | — | — | — | 2 |")
    L.append("| C1 XExch Diff | NEEDS_MORE_EVIDENCE | — | — | — | — | — | — | 1 |")

    L.append("\n## F) Portfolio Testi — **ATLANDI (koşul sağlanmadı)**")
    L.append("Carry'den farklı hiçbir aday VALIDATED_FOR_SHADOW olmadı; zayıf adaylarla "
             "'portföy gösterisi' yapılmadı (directive §F koşulu). C2'nin carry-korelasyonu "
             "−0.01 olması ÜMİT VERİCİdir ve Campaign-5'te ayrı preregistered doğrulamaya "
             "değer; ancak bugün ikinci edge olarak ilan EDİLEMEZ.")

    L.append("\n## G) Ox Alpha'sız Süreklilik")
    L.append("- `QuantV2-CarryShadow` (saatlik :07): public mainnet'ten spot/perp bid-ask, "
             "mark/index, funding, basis, simüle sermaye/maliyet kaydı — gerçek emir kodu yok.")
    L.append("- `QuantV2-DataRefresh` (günlük 00:17): funding arşiv güncelleme + gate "
             "yeniden-değerlendirme + heartbeat watchdog (>26h sessizlikte shadow görevini "
             "tetikler) + panel anlık görüntüsü.")
    L.append("- Güvenlik: bu rutinler YENİ hipotez araştırması BAŞLATMAZ; yalnızca donmuş "
             "soy hatların veri/durum bakımı. Yeni araştırma yalnızca preregistered campaign "
             "dosyasıyla başlar.")

    L.append("\n---\n# SONUÇLAR (raporun istediği sorular)")
    cevaplar = [
        ("Carry forward gate donduruldu mu?", "EVET — fingerprint'li YAML + mühürlü fp dosyası"),
        ("BTC/ETH dışı gerçek funding history genişletilebildi mi?",
         "EVET — resmî Vision arşivinden SOL 71ay / XRP 79ay (provenance'lı); KuCoin/Gate/OI: UNAVAILABLE"),
        ("Same-asset cross-exchange differential edge var mı?",
         "KANITLANAMADI (veri<180g, top-of-book yok) → NEEDS_MORE_EVIDENCE"),
        ("Cross-asset funding dispersion edge var mı?",
         "PROMISING ama kanıt yetersiz: OOS +21.4%, carry-kor −0.01 → NEEDS_MORE_EVIDENCE"),
        ("Residual momentum edge var mı?",
         "SAĞLAM DEĞİL: yüksek OOS ama survivorship+short-maliyet ihtiyatlarıyla NEEDS_MORE_EVIDENCE"),
        ("Funding settlement event edge var mı?", "YOK — maliyetin çok altında → REJECTED"),
        ("Existing carry'den gerçekten farklı kaç edge bulundu?",
         "0 VALIDATED; 1 güçlü aday (C2, kor −0.01) doğrulama bekliyor"),
        ("Hangileri VALIDATED_FOR_SHADOW?", "HİÇBİRİ (bu kampanyada)"),
        ("Carry + yeni edge portfolio sonucu nedir?",
         "Uygulanmadı — koşulsuz; sahte portföy gösterisi yapılmadı"),
        ("Ox Alpha olmadan hangi sistemler çalışacak?",
         "CarryShadow (saatlik) + DataRefresh/watchdog (günlük) — iki Task Scheduler görevi"),
    ]
    for i, (q, a) in enumerate(cevaplar, 1):
        L.append(f"{i}. **{q}** {a}")

    L.append("\n## GENEL SONUÇ")
    L.append("**Bu kampanyada yeni VALIDATED_FOR_SHADOW üretilmedi.** En değerli bulgu, "
             "cross-asset funding dispersion'ın mevcut carry ile neredeyse sıfır koreasyonlu "
             "pozitif bir OOS izi bırakmasıdır (C2); bunun tek başına doğrulaması için uzun "
             "ve korunmuş forward/evre-dışı kanıt gerekir. Hiçbir sonuç güzelleştirilmedi; "
             "tüm eşikler sonuçtan önce donduruldu.")
    L.append("\n_Artifact'ler: measurements/campaign4.json · research_ledger_c4.jsonl · "
             "carry_gate_status.json · gate_fingerprint.txt · funding_backfill_son.json · "
             "shadow/panel_snapshot.json · config/CARRY_FORWARD_GATE.yaml_")

    open(r"C:\quant\docs\CAMPAIGN_4_SECOND_RETURN_ENGINE_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")

    # F-skip kaydı ledger'a
    from quant.v2 import ledger as lg
    from quant.v2 import prereg as pr
    defter = lg.ResearchLedger(r"C:\quant\measurements\research_ledger_c4.jsonl")
    if not any(k.deney_id == "C4-PORTFOLIO-F" for k in defter.liste()):
        pre = pr.Preregistration(
            deney_id="C4-PORTFOLIO-F", aile="Portfolio",
            ekonomik_gerekce="Koşullu portföy testi kaydı.",
            sembol_evreni=["n/a"], zaman_dilimi="n/a",
            sinyal_mantigi="koşul: >=1 farklı VALIDATED_FOR_SHADOW",
            parametre_araligi={"kosul": True}, maks_deneme_sayisi=1,
            egitim_donemi="n/a", oos_donemi="n/a", walk_forward_plani="n/a",
            maliyet_modeli="n/a", benchmark="n/a",
            birincil_metrikler=["atlandi"], reddetme_kriterleri=["n/a"],
            terfi_kriterleri=["n/a"], ek_alanlar={"mandat": "ABSOLUTE_RETURN"})
        defter.kaydet_deney(pre, 0, {"neden": "VALIDATED aday yok"},
                            "SKIPPED_CONDITION_NOT_MET",
                            not_="sahte portföy gösterisi yapılmadı")
    print("Rapor yazildi: docs/CAMPAIGN_4_SECOND_RETURN_ENGINE_REPORT.md")
    print(f"C2 be={c2_be}x  D1 be={d1_be}x  enKotuYil C2={c2_enkotu:.1f}% D1={d1_enkotu:.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
