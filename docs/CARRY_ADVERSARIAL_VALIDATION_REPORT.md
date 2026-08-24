# QUANT V2 — CAMPAIGN 3: CARRY ADVERSARIAL VALIDATION REPORT

**Tarih:** 2026-08-25 · MAINNET ORDER EXECUTION **YASAK** · gerçek para yok · `testnet: true` korundu · public mainnet verisi yalnızca gözlem/SHADOW.

Campaign-2 artifact'leri historical kanıt olarak korunmuştur; hiçbir eski sonuç değiştirilmemiştir. Bu kampanya carry edge'ini ÇÜRÜTMEYE çalıştı.


## 1) Campaign-2 PnL accounting doğru muydu? — **EVET**
- Bağımsız known-answer testi (`scripts/62_carry_pnl_audit.py`, 11 test): **PASS**.
- Kanıtlanan bileşenler: spot MTM, perp MTM, **basis-değişimi**, funding nakit akışı, giriş/çıkış ücreti+kayma (CF kapalı-form), funding timestamp uygunluğu (stale yok), pozisyon-boyutu lineerliği, unrealized MTM.
- **Kritik kanıt:** pozitif funding'e rağmen perp'in spot'u sömürdüğü senaryoda motor ZARAR üretiyor (T3a) — 'yalnızca funding sayılıyor' hatası YOK.
- Audit sürecinde 3 test ilk koşuda FAIL verdi; kök-neden TESTİN kapalı-formundaki basit-toplam≈yaklaşıklığıydı (bileşik vs ×4), motor değil. Düzeltme testte yapıldı; motora dokunulmadı.

## 2) Basis MTM eksiksiz miydi? — **EVET**
Her açık gün `r_spot(t) − r_perp(t)` tam olarak işlenir (T2/T3b kapalı-form eşleşme); basis genişlemesi doğrudan NAV'a zarar olarak yansır. Ayrıca §3'te ayrık stres senaryolarıyla test edildi.

## 3) Tam sermaye gereksinimi ve gerçek sermaye CAGR (OOS)
| Model | Toplam sermaye | BTC ROCE-CAGR | BTC maxDD | ETH ROCE-CAGR | Marj kul. |
|---|---|---|---|---|---|
| A_idealize | 1.0 | 7.96% | 0.81% | 8.43% | None |
| B_ayrik | 2.0 | 3.91% | 0.40% | 4.13% | None |
| C_gercekci | 1.4 | 5.63% | 0.58% | 5.95% | 3.33 |
| D_siddetli_kesinti | 2.5 | 3.11% | 0.32% | 3.29% | None |
- İşlem notional: 2.0 (1×spot + 1×short-perp) · Gross/net carry (BTC): 21.7% / 20.2%
- **Gerçekçi model (C)**: BTC **%5.63**, ETH **%5.95** ROCE-CAGR; kaldıraçla suni güzelleştirme yok (B ve D altında bile pozitif).
- Not: C > B olması 'C daha iyi strateji' demek değil — B'deki atıl sermaye oranının muhasebe sonucudur; iki model de aynı mutlak PnL'i paylaştırır.

## 4) Maliyet kaç katına çıkınca edge ölüyor?
- Bacak-başı tur maliyeti %0.15→%0.45 (3×) tarandı: OOS CAGR hâlâ pozitif; **break-even ≥ 3.0× taban maliyet** (izgara üst sınırı).
- Yorum: carry, yön-stratejilerinin tersine işlem-yoğun DEĞİL (yılda ~11 tur); maliyet dayanıklılığı yüksek.

## 5) Funding gelirinin rejim bağımlılığı
- **BTCUSDT**: pozitif-aralık oranı %88 · en uzun negatif streak 11 gün · worst rolling-90d funding %-0.39 · **kârın top-%10 gün payı %46** (<%60 eşiği ama yüksek → 'ekstrem dönemlere kısmi bağımlılık' AÇIKÇA MEVCUT)
- **ETHUSDT**: pozitif-aralık oranı %88 · en uzun negatif streak 13 gün · worst rolling-90d funding %-1.67 · **kârın top-%10 gün payı %49** (<%60 eşiği ama yüksek → 'ekstrem dönemlere kısmi bağımlılık' AÇIKÇA MEVCUT)

## 6) BTC/ETH dışında mekanizma tekrar ediyor mu?
- **SOLUSDT**: kapsam 162 gün (<900 barı) ⇒ yalnızca GÖZLEM (OBSERVATION_NOT_VALIDATION): pencere-net %-0.68 — **NEGATİF**.
- **XRPUSDT**: kapsam 162 gün (<900 barı) ⇒ yalnızca GÖZLEM (OBSERVATION_NOT_VALIDATION): pencere-net %-1.26 — **NEGATİF**.
- **Dürüst sonuç:** breadth kanıtı YOK; mevcut kısa pencerede mekanizma tekrar ETMEDİ. BTC/ETH'nin 'tesadüf olma' riski AÇIK kalıyor; genişlik ancak uzun funding tarihi toplandıkça test edilebilir (collector arşivliyor).

## 7) Margin / basis stres sonuçları
- Ani basis genişlemesi (+%2 tek gün): portföy maxDD %2.02 → model-C toplam sermayede eşdeğer tampon ihtiyacı ~bu değerin 1/1.4'ü
- Şiddetli gün (spot −20%, perp −18%): tek-gün ROC etkisi %-2.02; marj düşüşü model-C serbest marja göre %1.4
- Negatif rejim: en uzun streak 11 gün, worst r30 %-0.291
- Tek-bacak gecikme: 1g en-kötü pencere %-14.02, 3g %-21.22 → acil-durum tamponu model-C rezerviyle (%10) karşılanabilir sınırda
- API kesintisi: catch-up mekanizması collector'da mevcut; execution-taraflı kesinti riski yalnızca SHADOW'da ölçülebilir.

## 8) Forward SHADOW durumu
- Collector canlı: kayıt=8 · son çalışma=2026-08-24T23:06:46.209093+00:00 · hata=0
- Zamanlanmış görev `QuantV2-CarryShadow` saatlik tetiklenir — **Ox Alpha olmadan da veri toplamaya devam eder** (idempotent dedup + 3-olaylık catch-up ile reboot toleransı). Gerçek emir kodu YOK (`mainnet_emir: false` alanı her satırda).
- Prediction-vs-reality: beklenen yıllık carry donduruldu — BTCUSDT: %7.25, ETHUSDT: %7.64. Gerçekleşen 8h funding'ler aynı JSONL'de birikiyor; kalibrasyon ilerledikçe otomatik karşılaştırılabilir.

## 9) NİHAİ STATÜLER (preregistered kapılar)
- **BTCUSDT: CARRY_NEEDS_MORE_EVIDENCE** — tarihî kapılar geçildi ama forward-shadow 2/30 gün; breadth kısa-pencere gözlemi negatif (SOL/XRP) — mekanizma genişliği belirsiz
- **ETHUSDT: CARRY_NEEDS_MORE_EVIDENCE** — tarihî kapılar geçildi ama forward-shadow 2/30 gün; breadth kısa-pencere gözlemi negatif (SOL/XRP) — mekanizma genişliği belirsiz
- LIVE'a geçiş bu kampanyada YASAK ve uygulanmadı.

## 10) Hâlâ dürüstçe 'robust edge adayı' diyebilir miyiz?
**Evet — tarihî kanıt bağlamında, evet; ama daralan şartlarla:** PnL muhasebesi bağımsız doğrulandı, gerçek-sermaye ROCE pozitif (model C/D dahil), maliyet-dayanıklılığı ≥3×, konsantrasyon <%60. **Ancak** (a) kârın ~yarısı en iyi funding dönemlerinden geliyor, (b) breadth gözlemi negatif, (c) borsa/counterparty ve execution riskleri model dışı, (d) forward kanıt henüz sıfır. Karar gücü artık shadow verisine ait; 30 forward gün dolmadan CONFIRMED edilemez.

---
## SONUÇ
**CARRY_NEEDS_MORE_EVIDENCE (her iki aday)** — INVALIDATED kanıtı YOK; CONFIRMED için forward kanıt BEKLENİYOR. Regression: 18/18 + `62` audit suite yeşil.

_Artifact'ler: measurements/carry_adversarial.json · research_ledger_c3.jsonl · shadow/*.jsonl|heartbeat|state|carry_predictions.json · carry_ext_funding.json_
