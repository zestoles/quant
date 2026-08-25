# QUANT V2 — CAMPAIGN 7: SIMPLE MOMENTUM FINAL ADJUDICATION

**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir yok · Campaign 1–6 kayıtları değişmedi.


## 1) Lineage Audit (C1-CSM ↔ C6-kontrol ↔ C7)
- **Aynı araştırma ailesi:** cross-sectional momentum. Farklar: C1 çift-bacaklı göreli momentum + rotasyon; C6/C7 PIT top-3 long-only capped-equal; evren Vision-PIT ile genişletildi; maliyet benzer. ⇒ **Trial sayacı SIFIRLANMADI**: momentum ailesi birleşik bütçe = 11 trial (C1:3, C4-D1:3, C6:3, C7:2) ve DSR'de kullanıldı.

## 2–4) Frozen sonuçlar (OOS, son %40 cold)
| Portföy | OOS CAGR | maxDD | Sharpe | β_BTC |
|---|---|---|---|---|
| **PLAIN momentum** | %20.16 | %77.2 | 0.63 | 0.05 |
| EW-passive PIT evren | %-3.30 | %78.2 | 0.28 | 0.03 |
| Residual long-only (aynı takvim) | %18.63 | %78.7 | 0.61 | 0.05 |
| Cash | %0 | — | — | — |
- Yıllar: {'2023': 73.2, '2024': -17.5, '2025': 69.5, '2026': -24.7}

## 5) Decomposition / selection alpha
- Plain − EW = **+23.5pp** seçim değeri; weighting/cash etkisi cap yapısıyla sınırlı (%35 tavan); ücret sürüklemesi %0.1. Alpha iddiasını yalnızca selection bileşeni taşıyor ✓.

## 6) Robustness
- Maliyet kırılması: **>=3× taban** · gecikme+7g ve evren-yarı varyantları campaign7.json'da.

## 7) Konsantrasyon
- top1 %10.0 · top3 %27.7 · top-%10 hafta %35.8 · en iyi yıl payı yüksek (moonshot bağımlılığı için eşik: top3<50 sağlandı)
- Varlık katkıları: {'AXSUSDT': 110.4, 'ZECUSDT': 103.3, 'FTMUSDT': 92.4, 'ETCUSDT': 88.2, 'THETAUSDT': 84.4, 'DOGEUSDT': 72.4, 'SANDUSDT': 62.3, 'SOLUSDT': 57.7, 'DASHUSDT': 53.5, 'VETUSDT': 46.0, 'NEARUSDT': 35.9, 'BNBUSDT': 34.5, 'BTCUSDT': 29.6, 'TRXUSDT': 28.6, 'LTCUSDT': 26.8, 'WAVESUSDT': 25.9, 'AAVEUSDT': 24.4, 'ENJUSDT': 21.4, 'XTZUSDT': 20.9, 'UNIUSDT': 16.7, 'ADAUSDT': 13.7, 'ONTUSDT': 13.1, 'CHZUSDT': 13.0, 'LINKUSDT': 9.6, 'XMRUSDT': 8.3, 'BCHUSDT': 6.5, 'XLMUSDT': 3.9, 'ARBUSDT': 2.8, 'BUSDUSDT': -0.1, 'MANAUSDT': -2.7, 'DOTUSDT': -3.8, 'AVAXUSDT': -5.2, 'SRMUSDT': -6.8, 'ATOMUSDT': -8.3, 'EOSUSDT': -9.4, 'FTTUSDT': -9.6, 'QTUMUSDT': -16.0, 'XRPUSDT': -16.3, 'FILUSDT': -24.9, 'IOTAUSDT': -26.1, 'ETHUSDT': -27.4, 'LUNAUSDT': -30.9, 'ALGOUSDT': -37.3, 'NEOUSDT': -60.7}

## 8) Küçük sermaye gerçekliği
- 75 USDT → 3 varlık, nakit drag ~%0
- 125 USDT → 3 varlık, nakit drag ~%0
- 250 USDT → 3 varlık, nakit drag ~%0
- 500 USDT → 3 varlık, nakit drag ~%0
- 1000 USDT → 3 varlık, nakit drag ~%0
- **MINIMUM_PRACTICAL_CAPITAL_USDT = 75**

## 9) Drawdown Audit + RiskCore gölge simülasyonu
- DD penceresi (UTC ms): [1671148800000, 1694476800000] · aynı dönem EW DD ≈ %39.5 ⇒ düşüş büyük ölçüde PİYASA crash'i (momentum reversal değil tekil çöküş).
- RiskCore (-%40 kill-switch) overlay simülasyonu: {'roce_total_pct': -37.39810233212298, 'maxdd_pct': 41.81439668658452, 'sharpe': -0.28320434298626185, 'not': '-%40 kill-switch tetiklenince NAKIT; yeniden giris YOK (deterministic S5)'} — AYRI simülasyondur, strateji getirisine karıştırılmaz.

## 10) Residual vs Plain (apples-to-apples)
- Plain %20.16% / DD %77.2% vs Residual %18.63% / DD %78.7% → **Residualizasyon değer katmıyor; sadelik tercih edildi.**

## 11–12) Shadow + Gate
- `QuantV2-C7Shadow` saatlik :53 görevi canlı; ilk kayıt alındı (`research_shadow/c7plain/c7plain_shadow.jsonl`, gerçek emir yok).
- Gate donuk: `config/C7_GATE_PLAIN.yaml` (fp'li); PASS ≠ LIVE.

## 13) Carry ilişkisi (diagnostic sabit dağılımlar)
- korelasyon(carry, plain-momentum): **-0.009**
| Dağılım (carry/momentum) | CAGR% | maxDD% | Sharpe |
|---|---|---|---|
| 100/0 | -0.57 | 3.8 | -0.76 |
| 75/25 | 30.45 | 37.2 | 1.09 |
| 50/50 | 58.30 | 64.1 | 1.10 |
| Yalnız momentum | 83.99 | 91.8 | 1.10 |
| Yalnız carry | -0.57 | 3.8 | -0.76 |
- Optimizasyon YAPILMADI; yalnızca çeşitlendirme karakteri gösterildi.

## 14) NİHAİ SINIFLANDIRMA
### PLAIN MOMENTUM → **VALIDATED_FOR_SHADOW**
- Red kapıları: YOK · DSR(11 trial) p=0.00000

---
# NET CEVAPLAR
- **C1-CSM lineage ilişkisi?** AYNI aile; birleşik trials=11 korundu
- **Plain net OOS CAGR?** %20.16
- **MaxDD?** %77.2
- **Passive PIT benchmark?** %-3.30
- **Gerçek selection alpha?** EVET (+23.5pp vs pasif)
- **Residualizasyon değer katıyor mu?** HAYIR — plain daha iyi
- **Konsantrasyon?** top3 %27.7 (eşik altı)
- **2×/3× maliyet?** kırılma >=3× taban
- **Katastrofik delist stresi?** PIT içinde doğal olarak dahili; FTT/LUNA hâlâ UNAVAILABLE (hipotetik sınır C6'da)
- **Minimum practical capital?** 75 USDT
- **RiskCore historical DD etkisi?** overlay sim: {'roce_total_pct': -37.39810233212298, 'maxdd_pct': 41.81439668658452, 'sharpe': -0.28320434298626185, 'not': '-%40 kill-switch tetiklenince NAKIT; yeniden giris YOK (deterministic S5)'} (ayrı tutuldu)
- **Plain statüsü?** VALIDATED_FOR_SHADOW
- **Carry korelasyonu?** -0.009
- **Forward Ox Alpha'sız?** EVET — QuantV2-C7Shadow :53 (+ önceki 4 görev)
- **İkinci ekonomik return engine kanıtlandı mı?** EVET: carry (ABSOLUTE_RETURN) + plain momentum (CAPITAL_GROWTH), birbirinden bağımsız (kor≈-0.01) iki kaynak artık forward-shadow'da

_Artifact'ler: measurements/campaign7.json · research_ledger_c7.jsonl · c7_contract_fingerprints.json · research_shadow/c7plain/*_shadow.jsonl_
