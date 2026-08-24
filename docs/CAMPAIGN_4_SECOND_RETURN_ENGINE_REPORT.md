# QUANT V2 — CAMPAIGN 4: SECOND RETURN ENGINE REPORT

**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir/para yok · `testnet: true` korundu.

Campaign 1–3 artifact'leri ve sınıflandırmaları DEĞİŞMEDİ. Carry forward-shadow saatlik göreviyle devam ediyor.


## A) Carry Forward Gate — DONDUURULDU
- `config/CARRY_FORWARD_GATE.yaml` · fingerprint `64ad44912483eea9…` (measurements/gate_fingerprint.txt ile mühürlü; değişirse evaluator reddeder).
- Kapsanan eşikler: min olay=90, min gün=30, net-PnL>0, yıllık ROCE≥%2, kalibrasyon ≤max(3pp,%50 tahmin), maliyet sapması ≤1.5×, serbest marj ≥%15-C, marj kullanımı ≤3.75×, uzlaşma toleransı %0.01/olay, basis sert limiti %2, forward DD ≤%3(C), stale >26h pencereyi sıfırlar.
- Mevcut değerlendirme: **INSUFFICIENT_EVIDENCE** (kapsam: {'gun': 2, 'olay': 7, 'max_bosluk_saat': 0}). Threshold'lar forward sonuç görülmeden donduruldu; PASS otomatik LIVE yetkisi DEĞİLDİR.

## B) Derivatives Veri Genişletmesi
- Kaynak: **data.binance.vision** (resmî Binance arşivi) USDT-M aylık fundingRate.
- Backfill: SOLUSDT 71 ay, XRPUSDT 79 ay (listing→2026-08) — her dosya için URL+sha256+UTC provenance (`funding_arsiv_ext/_provenance.json`).
- Mark/index tarihsel serisi, OI geçmişi, KuCoin/Gate funding arşivi: **UNAVAILABLE** (sentetik/imputed üretim YAPILMADI).
- Sonuç: Campaign-3 breadth darboğazı (162g) giderildi → SOL/XRP artık tam tarihî test edilebilir (bu kampanyada preregistered konfigle çalıştı: bkz. C2).

## C1 — Same-Asset Cross-Exchange Funding Differential
- Sonuç: **NEEDS_MORE_EVIDENCE** — ortak kapsam 8 gün (çok kısa), ortalama günlük fark 0.9 bps vs günlük eşdeğer maliyet sınırı 13.7 bps.
- Bybit/KuCoin/OKX uzun funding tarihi + top-of-book: UNAVAILABLE ⇒ sahte kesinlik üretilmedi; muhafazakâr sınır raporlandı.

## C2 — Cross-Asset Funding Dispersion (preregistered evren: BTC/ETH/SOL/XRP)
- Sonuç: **NEEDS_MORE_EVIDENCE** · OOS net CAGR %21.38 · Sharpe 0.63 · maxDD %57.3 · β_BTC 0.02 · **mevcut carry korelasyonu -0.01**
- Ayrıştırma: funding geliri %80.7 vs göreli-fiyat PnL %317.7 — funding gelirini relative-price hareketinin yiyip yemediği burada görünür.
- Maliyet kırılması: **2.89× taban** · parametre mahallesi: [(7, 153.0), (14, 1.6)] · en kötü takvim yılı %-5.3 · trade=196 · marj kullanımı 1.0× (kaldıraç yok)

## D1 — Market-Beta-Neutral Residual Momentum
- Sonuç: **NEEDS_MORE_EVIDENCE** · best L=42 OOS CAGR %113.4 · β_tam 0.03 · DSR(3 trial) p=0.000
- Maliyet kırılması: >=3× · en kötü yıl %32.7 · İHTİYAT: Campaign-1 ile aynı ön-kayıtlı evren (delisted YOK ⇒ survivorship riski), short maliyeti 4 sembolde gerçek funding diğerlerinde %7.3/yıl sabit varsayım; yüksek getiri büyük olasılıkla altcoin rezidüellerinin tarihsel patlamasından — tek başına promotion kanıtı SAYILMAZ.
- Campaign-1 naive momentum REJECTED kalır; bu deney materially different (beta-çıkarımı + rezidüel sıralama + capped L/S) ancak VERİ kısıtları yüzünden VALIDATED eşiğine ulaşmadı.

## D2 — Funding Settlement Event Effect
- Sonuç: **REJECTED** · olay=7274 · basis değişimi 0.24 bp (t=6.92) · post pencere getiri %0.0076 ≪ tur maliyeti %0.3 → ekonomik olarak kullanılamaz. Sabit pre/post pencereler; offset mining yok. 1m/5m veri yok (INSUFFICIENT granülerite notu).

## E) Sınıflandırma Özeti (trial-adjusted)
| Aday | Statü | OOS CAGR | maxDD | β_BTC | kor(carry) | maliyet kır. | en kötü yıl | trial |
|---|---|---|---|---|---|---|---|---|
| C2 Dispersion | NEEDS_MORE_EVIDENCE | %21.4 | %57.3 | 0.02 | -0.01 | 2.89× | %-5 | 2 |
| D1 Residual Mom | NEEDS_MORE_EVIDENCE | %113.4 | %25.7 | 0.03 | — | >=3× | %33 | 3 |
| D2 Settlement | REJECTED | — | — | — | — | — | — | 2 |
| C1 XExch Diff | NEEDS_MORE_EVIDENCE | — | — | — | — | — | — | 1 |

## F) Portfolio Testi — **ATLANDI (koşul sağlanmadı)**
Carry'den farklı hiçbir aday VALIDATED_FOR_SHADOW olmadı; zayıf adaylarla 'portföy gösterisi' yapılmadı (directive §F koşulu). C2'nin carry-korelasyonu −0.01 olması ÜMİT VERİCİdir ve Campaign-5'te ayrı preregistered doğrulamaya değer; ancak bugün ikinci edge olarak ilan EDİLEMEZ.

## G) Ox Alpha'sız Süreklilik
- `QuantV2-CarryShadow` (saatlik :07): public mainnet'ten spot/perp bid-ask, mark/index, funding, basis, simüle sermaye/maliyet kaydı — gerçek emir kodu yok.
- `QuantV2-DataRefresh` (günlük 00:17): funding arşiv güncelleme + gate yeniden-değerlendirme + heartbeat watchdog (>26h sessizlikte shadow görevini tetikler) + panel anlık görüntüsü.
- Güvenlik: bu rutinler YENİ hipotez araştırması BAŞLATMAZ; yalnızca donmuş soy hatların veri/durum bakımı. Yeni araştırma yalnızca preregistered campaign dosyasıyla başlar.

---
# SONUÇLAR (raporun istediği sorular)
1. **Carry forward gate donduruldu mu?** EVET — fingerprint'li YAML + mühürlü fp dosyası
2. **BTC/ETH dışı gerçek funding history genişletilebildi mi?** EVET — resmî Vision arşivinden SOL 71ay / XRP 79ay (provenance'lı); KuCoin/Gate/OI: UNAVAILABLE
3. **Same-asset cross-exchange differential edge var mı?** KANITLANAMADI (veri<180g, top-of-book yok) → NEEDS_MORE_EVIDENCE
4. **Cross-asset funding dispersion edge var mı?** PROMISING ama kanıt yetersiz: OOS +21.4%, carry-kor −0.01 → NEEDS_MORE_EVIDENCE
5. **Residual momentum edge var mı?** SAĞLAM DEĞİL: yüksek OOS ama survivorship+short-maliyet ihtiyatlarıyla NEEDS_MORE_EVIDENCE
6. **Funding settlement event edge var mı?** YOK — maliyetin çok altında → REJECTED
7. **Existing carry'den gerçekten farklı kaç edge bulundu?** 0 VALIDATED; 1 güçlü aday (C2, kor −0.01) doğrulama bekliyor
8. **Hangileri VALIDATED_FOR_SHADOW?** HİÇBİRİ (bu kampanyada)
9. **Carry + yeni edge portfolio sonucu nedir?** Uygulanmadı — koşulsuz; sahte portföy gösterisi yapılmadı
10. **Ox Alpha olmadan hangi sistemler çalışacak?** CarryShadow (saatlik) + DataRefresh/watchdog (günlük) — iki Task Scheduler görevi

## GENEL SONUÇ
**Bu kampanyada yeni VALIDATED_FOR_SHADOW üretilmedi.** En değerli bulgu, cross-asset funding dispersion'ın mevcut carry ile neredeyse sıfır koreasyonlu pozitif bir OOS izi bırakmasıdır (C2); bunun tek başına doğrulaması için uzun ve korunmuş forward/evre-dışı kanıt gerekir. Hiçbir sonuç güzelleştirilmedi; tüm eşikler sonuçtan önce donduruldu.

_Artifact'ler: measurements/campaign4.json · research_ledger_c4.jsonl · carry_gate_status.json · gate_fingerprint.txt · funding_backfill_son.json · shadow/panel_snapshot.json · config/CARRY_FORWARD_GATE.yaml_
