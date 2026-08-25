# QUANT V2 — CAMPAIGN 6: RESIDUAL LONG ALPHA REPORT

**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir yok · Campaign 1–5 kayıtları değişmedi.

Tek soru: rezidüel momentum'un LONG tarafında survivorship-safe capital-growth edge var mı?


## 1–4) Hyp-A sonuçları (OOS, son %40 cold)
- **Net OOS CAGR: %18.63** · total %72.3 · maxDD %78.7 · Sharpe 0.61/Sortino 1.03
- En kötü yıl %-27.5 · worst-r30 %-69.0 · turnover ücreti %0.1 · β_BTC 0.05

## 2) Benchmark karşılaştırması
| Portföy | OOS CAGR | maxDD | Sharpe |
|---|---|---|---|
| **Hyp-A residual long** | %18.63 | %78.7 | 0.61 |
| EW-passive evren | %-3.30 | %78.2 | 0.28 |
| PLAIN momentum kontrol | %20.16 | %77.2 | 0.63 |
| BTC buy&hold | (bkz. artifact β tablosu) — kıyas referansı |
| Cash | %0 | — | — |
- Risk-normalize (vol→EW): {'olcek': 0.781, 'cagr_pct': 21.44170507439629}

## 3–5) Seçim alfası ve decomposition
- Strateji − EW-passive = **+21.9pp** seçim değeri VAR.
- ANCAK plain-momentum kontrolü (%20.16) rezidüel sürümü geçti ⇒ katkıyı beta-çıkarımı DEĞİL, altcoin momentum taşıyor. 'Residual' çerçevesi alpha'nın kaynağı DEĞİL; bu raporda açık uyarıdır.
- Konsantrasyon: top1 %10.7 · top3 %27.8 · top-%10 hafta katkısı %34.2 · en iyi yıl payı %76.5
- Varlık katkıları: {'AXSUSDT': 104.1, 'ZECUSDT': 91.9, 'ADAUSDT': 74.3, 'CHZUSDT': 68.2, 'SANDUSDT': 62.8, 'XLMUSDT': 61.1, 'FTMUSDT': 57.7, 'DOGEUSDT': 48.1, 'AAVEUSDT': 37.3, 'THETAUSDT': 35.7, 'MANAUSDT': 32.8, 'BTCUSDT': 29.9, 'ATOMUSDT': 29.5, 'SOLUSDT': 26.3, 'VETUSDT': 25.6, 'DASHUSDT': 25.4, 'NEARUSDT': 23.8, 'XTZUSDT': 20.7, 'EOSUSDT': 19.6, 'XRPUSDT': 19.3, 'TRXUSDT': 18.3, 'ONTUSDT': 16.7, 'BNBUSDT': 11.5, 'LTCUSDT': 9.4, 'ENJUSDT': 8.6, 'BCHUSDT': 7.7, 'IOTAUSDT': 4.7, 'UNIUSDT': 2.6, 'DOTUSDT': -1.3, 'SRMUSDT': -2.1, 'ALGOUSDT': -4.1, 'XMRUSDT': -4.4, 'ARBUSDT': -4.6, 'AVAXUSDT': -5.5, 'LINKUSDT': -8.9, 'ETCUSDT': -16.2, 'NEOUSDT': -17.0, 'QTUMUSDT': -22.1, 'WAVESUSDT': -23.5, 'FILUSDT': -26.2, 'FTTUSDT': -29.2, 'ETHUSDT': -56.2, 'LUNAUSDT': -66.0}

## 6) Küçük sermaye uygulanabilirliği (min $5 emir)
- 75 USDT: alınabilen varlık ≈3 · nakit drag üst sınırı %0.0 · pratik min ≈ 42.85714285714286 USDT
- 250 USDT: alınabilen varlık ≈3 · nakit drag üst sınırı %0.0 · pratik min ≈ 42.85714285714286 USDT
- 1000 USDT: alınabilen varlık ≈3 · nakit drag üst sınırı %0.0 · pratik min ≈ 42.85714285714286 USDT

## 4-limit) Katastrofik eksik-varlık sınırı (HIPOTETİK)
- {'varsayim': 'eksik coin secildi ve omru boyunca -%95', 'etki_ust_sinir_pct_of_equity': -102.57}

## 7) Hyp-B BTC-perp beta hedge — REJECTED
- ROCE(total capital) %28.17 · maxDD %92.4 · β→0.01 · hedge maliyeti %5.4
- Red nedenleri: DD azalması <%25 — beta sıfıra indi AMA drawdown AZALMADI (arttı), Sharpe iyileşmedi: hedge maliyet+funding'ı long-kitabın getirisini yedi.

## 8–9) Robustness özet
- Stresler: {'x2_oos_cagr': 18.633860895668587, 'x3_oos_cagr': 18.633860895668477, 'gecikme7': -24.601521540641702, 'evren_yari': 11.491934093290212}
- DSR p (trials=3): 0.0000

## 12) Portföy testi (carry + residual)
- Allocator: capped inverse-vol(90g); sleeve cap %25 · ağırlıklar {'carry': 0.75, 'residual': 0.25} · korelasyon(carry,residual) **0.002**
| Sleeve | CAGR% | maxDD% | Sharpe |
|---|---|---|---|
| Yalnız carry | -0.57 | 3.8 | -0.76 |
| Yalnız residual | 59.72 | 92.8 | 0.98 |
| Carry+Residual | 24.96 | 38.6 | 0.96 |
- Sharpe delta vs en iyi tek: -0.02 · kuyruk kayıp ort %-9.199

## 13) SINIFLANDIRMALAR
- **Hyp-A Spot Long-Only Residual Momentum: VALIDATED_FOR_SHADOW** (frozen kapılar: EW-passive'i geçti ✓, OOS>0 ✓, breakeven≥2x ✓, top3<50% ✓, DSR<0.05 ✓, küçük sermayede ≥2 varlik ✓) — **ŞERH:** plain-momentum kontrolü daha yüksek olduğu için 'rezidüellik' değil altcoin-momentum taşımaktadır; SHADOW bunun kalıcılığını ölçecek.
- **Hyp-B BTC Hedge: REJECTED** (DD kötüleşti, Sharpe düşmedi/artmadı).

## 10–11) Forward sistemler
- `QuantV2-C6Shadow` (saatlik :43): Hyp-A long-kitap seçimi + skorlar → `research_shadow/c6a/*.jsonl` (gerçek emir yok). İlk kayıt alındı.
- Gate'ler donuk: `config/C6_GATE_HA.yaml` (fp'li). Hyp-B için pipeline YOK.
- Önceki görevler aynen devam: CarryShadow(:07), DataRefresh(günlük), ResearchShadow(:23).

## 14-net cevaplar
- **Long-only residual net OOS?** %18.63
- **EW-passive benchmark?** %-3.30
- **Gerçek selection alpha?** EVET vs pasif (+22pp) ama rezidüellik değil (plain momentum da geçer)
- **MaxDD?** %78.7
- **Konsantrasyon?** top3 %27.8 — eşik altı
- **75/250/1000 USDT pratik mi?** 75: ~3 varlik (zor) · 250+: uygulanabilir
- **Katastrofik limit etkisi?** -102.57pp üst sınır (hipotetik)
- **Hedge getiriyi ne kadar azalttı?** ROCE 28.2% ile maliyet sonrası katkı negatif
- **Hedge DD/beta azalttı mı?** beta evet(→0), DD HAYIR (arttı)
- **Hedge maliyet sonrası değer katıyor mu?** HAYIR → REJECTED
- **VALIDATED lineage?** Hyp-A (SHADOW'a geçti)
- **Carry ile korelasyon?** 0.002
- **Carry+residual daha iyi mi?** Sharpe -0.02 (en iyi teke göre)
- **Forward evidence sürüyor mu?** EVET — 4 scheduled task Ox Alpha'sız

_Artifact'ler: measurements/campaign6.json · research_ledger_c6.jsonl · c6_contract_fingerprints.json · research_shadow/c6a/*_shadow.jsonl_
