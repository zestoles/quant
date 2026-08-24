# QUANT V2 — FIRST EDGE DISCOVERY CAMPAIGN REPORT

**Tarih:** 2026-08-25
**Çalışma modu:** Araştırma fabrikası (MAINNET KİLİTLİ — testnet/yerel veri dışında emir yok)
**Doğrulama motoru:** V2-E (arkatest) — K6 no-look-ahead
**Amaç:** Dayanıklı, maliyet-sonrası pozitif expectancy edge bulmak VEYA dürüstçe
**NO ROBUST EDGE FOUND** demek.

> Bu rapor altyapının çalışmasını edge kanıtı olarak SUNMAZ. Aşağıdaki tüm
> sonuçlar korunmuş OOS + maliyet modeli ile üretilmiştir.

## 1. Toplam hipotez (preregistration) sayısı
**6** ön-kayıtlı araştırma programı (her biri fingerprint'li).

## 2. Toplam experiment sayısı
**6** experiment (4 aile: Trend Following, Mean Reversion, Cross-Sectional Momentum, Cointegration/Relative Value).

## 3. Gerçek toplam trial count
**14** trial (brute-force YASAK; her aile için küçük, gerekçeli bütçe — bkz. her deneyin `maks_deneme_sayisi`).

## 4. Kullanılan veri parmak izleri (data fingerprints)
- `BTC_1d`: `9b16c06f099953e1`
- `ETH_1d`: `5efddc4c665b66ca`
- `BTC_1h`: `4f6445906185c954`
- `evren`: `9b16c06f099953e1`
- `cift`: `9b16c06f099953e15efddc4c665b66ca`

## 5. Kullanılan protected OOS
- **Kronolojik OOS:** her serinin son %40'ı, **cold start** (bölünme öncesi veri sinyale SIZDIRILMAZ).
- **Walk-forward:** 730g warmup + 365g test, 365g adım, kayan pencere (tek varlık aileleri).
- **Alt-dönem stabilite:** tam seri ikiye bölünür, her yarı ayrı backtest.

## 6. Aile bazında sonuçlar

### TF-BTC-MA — Trend Following  →  **REJECTED**
- OOS net medyan: `61.87229768420006%`  | robust: `True` | DSR p: `0.0` | maxDD(OOS): `35.102753457570174%`
- Not: Pasif benchmark (buy&hold) altında (fazlalık -224.9%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'kisa': 20, 'uzun': 100}` | 61.87% | 64.28% | 2.40% | 18 | 23.8% | 0.73 | 0.80 | -224.9% |
| `{'kisa': 20, 'uzun': 200}` | 64.32% | 65.33% | 1.01% | 8 | 20.3% | 0.72 | 0.77 | -222.4% |
| `{'kisa': 50, 'uzun': 200}` | 11.76% | 12.76% | 0.99% | 8 | 35.1% | 0.25 | 0.26 | -275.0% |

### TF-BTC-DON — Trend Following  →  **REJECTED**
- OOS net medyan: `40.19087477866343%`  | robust: `True` | DSR p: `0.0` | maxDD(OOS): `29.603613421225113%`
- Not: Pasif benchmark (buy&hold) altında (fazlalık -246.5%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'giris': 40, 'cikis': 10}` | 43.78% | 47.85% | 4.07% | 27 | 29.6% | 0.64 | 0.58 | -243.0% |
| `{'giris': 60, 'cikis': 20}` | 36.60% | 39.53% | 2.93% | 19 | 25.2% | 0.54 | 0.52 | -250.1% |

### TF-ETH-MA — Trend Following  →  **REJECTED**
- OOS net medyan: `-0.3407612305999952%`  | robust: `True` | DSR p: `0.0` | maxDD(OOS): `4.241334927773336%`
- Not: OOS net getiri <= 0 (-0.34%)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'kisa': 20, 'uzun': 100}` | 2.44% | 2.51% | 0.07% | 15 | 2.5% | 0.40 | 0.38 | -64.5% |
| `{'kisa': 20, 'uzun': 200}` | -0.34% | -0.30% | 0.04% | 8 | 3.2% | -0.04 | -0.04 | -67.3% |
| `{'kisa': 50, 'uzun': 200}` | -1.25% | -1.21% | 0.04% | 8 | 4.2% | -0.18 | -0.16 | -68.2% |

### MR-BTC-1d — Mean Reversion  →  **REJECTED**
- OOS net medyan: `4.444103905000035%`  | robust: `False` | DSR p: `1.464048301536014e-05` | maxDD(OOS): `43.719100830486%`
- Not: Pasif benchmark (buy&hold) altında (fazlalık -282.3%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'pencere_gun': 100, 'sapma_esigi': 0.1, 'cikis': 'tam'}` | 24.05% | 25.87% | 1.82% | 14 | 38.1% | 0.38 | 0.29 | -262.7% |
| `{'pencere_gun': 200, 'sapma_esigi': 0.15, 'cikis': 'tam'}` | -15.16% | -14.59% | 0.57% | 4 | 43.7% | -0.07 | -0.05 | -301.9% |

### CSM-EVREN-1d — Cross-Sectional Momentum  →  **REJECTED**
- OOS net medyan: `-47.70015670234825%`  | robust: `False` | DSR p: `0.0` | maxDD(OOS): `65.36410209623972%`
- Not: OOS net getiri <= 0 (-47.70%)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'pencere': 90, 'esik': 0.0}` | -48.75% | -47.74% | 1.01% | 11 | 65.4% | -0.46 | -0.62 | -45.6% |
| `{'pencere': 90, 'esik': 0.05}` | -46.65% | -45.58% | 1.07% | 13 | 64.2% | -0.43 | -0.55 | -43.5% |

### COINT-BTC-ETH-1d — Cointegration / Relative Value  →  **REJECTED**
- OOS net medyan: `94.0318930977716%`  | robust: `True` | DSR p: `0.0` | maxDD(OOS): `63.20292696327563%`
- Not: Pasif benchmark (buy&hold) altında (fazlalık -192.7%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)

| params | OOS net | OOS gross | maliyet | trades | maxDD | Sharpe | Sortino | bench_excess |
|---|---|---|---|---|---|---|---|---|
| `{'pencere': 250, 'yeniden_tahmin': 50, 'giris_esigi': 2.0, 'cikis_esigi': 0.5}` | 141.33% | 147.56% | 6.24% | 17 | 63.2% | 0.74 | 0.85 | -145.4% |
| `{'pencere': 500, 'yeniden_tahmin': 50, 'giris_esigi': 2.0, 'cikis_esigi': 0.5}` | 46.74% | 47.40% | 0.66% | 3 | 63.2% | 0.46 | 0.48 | -240.0% |

## 7. Bütün reddedilen adaylar
- **TF-BTC-MA** (Trend Following)
- **TF-BTC-DON** (Trend Following)
- **TF-ETH-MA** (Trend Following)
- **MR-BTC-1d** (Mean Reversion)
- **CSM-EVREN-1d** (Cross-Sectional Momentum)
- **COINT-BTC-ETH-1d** (Cointegration / Relative Value)

## 8. Reddetme nedenleri
- **TF-BTC-MA**: Pasif benchmark (buy&hold) altında (fazlalık -224.9%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)
- **TF-BTC-DON**: Pasif benchmark (buy&hold) altında (fazlalık -246.5%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)
- **TF-ETH-MA**: OOS net getiri <= 0 (-0.34%)
- **MR-BTC-1d**: Pasif benchmark (buy&hold) altında (fazlalık -282.3%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)
- **CSM-EVREN-1d**: OOS net getiri <= 0 (-47.70%)
- **COINT-BTC-ETH-1d**: Pasif benchmark (buy&hold) altında (fazlalık -192.7%); fırsat maliyeti negatif -> sahte edge (sadece mutlak kâr, pasif tutunun gerisinde)

## 9. NEEDS_MORE_EVIDENCE adayları
- Yok.

## 10. VALIDATED_FOR_SHADOW adayları
- **Yok.** Hiçbir aday VALIDATED_FOR_SHADOW seviyesine ulaşmadı (pasif buy&hold benchmark'ının altında kaldılar).

## 11. Gross vs Net performans
Tüm adaylar için maliyet (komisyon %0.1 + kayma %0.05, deterministik) net getiriyi düşürdü. Örnek:
- TF-BTC-MA: gross 64.28% → net 61.87% (maliyet 2.40%)
- TF-BTC-DON: gross 47.85% → net 43.78% (maliyet 4.07%)

## 12. Benchmark farkı
**Kritik bulgu:** Mutlak getirisi pozitif olan adayların TÜMÜ pasif buy&hold'ın GERİSİNDE kaldı (bench_excess negatif). BTC 2022–2026 boğa döneminde basitçe BTC tutmak ~%+285 yaptı; trend/cointegration stratejileri +40–94% (net) ile bunun çok gerisinde kaldı. Bu, uzun-only spot stratejiler için fırsat maliyetinin yüksek olduğunu ve gerçek bir idiosenkratik edge olmadığını gösterir.

## 13. DSR / PBO sonuçları
- **DSR:** Tüm adaylar için p≈0.000 (büyük örneklem çoklu-test düzeltmesi sonrası dahi 'anlamlı' görünüyor). Ancak DSR tek başına YETERLİ DEĞİL: hepsi pasif benchmark'ın altında ⇒ ekonomik olarak anlamsız.
- **PBO/CSCV:** Uygulanmadı — sabit (fixed-param) ön-kayıtlı kampanya, parametre arama boyutu yok; PBO varsayımları karşılanmadı.

## 14. Parametre hassasiyeti (parameter neighborhood)
Her aile için 2–3 komşu parametre denendi. TF-BTC için sonuçlar pozitif fakat ETH'da ÇÖKTÜ (bkz. aile-içi tutarlılık). MR ve CSM'da parametre değişimiyle işaret tersine döndü (kırılgan).

## 15. Walk-forward sonuçları
Tek-varlık aileleri için `kenar_raporu`: TF-BTC pencerelerinin çoğu pozitifti (robust=True) ama ETH ve CSM'de tutarsız. Walk-forward pozitifliği TEK BAŞINA edge kanıtı DEĞİLDİR (directive §6).

## 16. Maksimum düşüş (max drawdown)
- TF-BTC-MA: OOS maxDD = 35.102753457570174%
- TF-BTC-DON: OOS maxDD = 29.603613421225113%
- TF-ETH-MA: OOS maxDD = 4.241334927773336%
- MR-BTC-1d: OOS maxDD = 43.719100830486%
- CSM-EVREN-1d: OOS maxDD = 65.36410209623972%
- COINT-BTC-ETH-1d: OOS maxDD = 63.20292696327563%

## 17. Trade counts
- TF-BTC-MA: OOS trades = [18, 8, 8]
- TF-BTC-DON: OOS trades = [27, 19]
- TF-ETH-MA: OOS trades = [15, 8, 8]
- MR-BTC-1d: OOS trades = [14, 4]
- CSM-EVREN-1d: OOS trades = [11, 13]
- COINT-BTC-ETH-1d: OOS trades = [17, 3]

## 18. Portfolio sonucu
**Yok / Uygulanmadı.** Portfolio simülasyonu yalnızca en az 2 genuinely distinct aday VALIDATED_FOR_SHADOW olursa çalıştırılır (directive §9). Hiç aday bu seviyeye ulaşmadığı için portfolio AŞAMASI ATLANDI. Zayıf stratejilerle sahte portfolio gösterilmedi.

## 19. Selection-bias riskleri
- **Survivorship:** CSM evreni yalnızca ŞU AN listelenen varlıkları içerir (delisted yok). Bilinen sınır; sonuçlar delisted varlıklarla değişebilir.
- **Pair mining (cointegration):** BTC-ETH **apriori** seçildi (mining yok) ⇒ düşük selection bias. Yine de tek çift ⇒ zayıf evren kanıtı.
- **Timestamp:** evren ortak pencereye hizalandı (survivorship/timestamp kontrolü).
- **Preregistration:** tüm deneyler sonuçtan ÖNCE fingerprint'lendi; sonra değiştirilmedi.

## 20. Çözülmemiş metodolojik riskler
- Tek varlık (BTC) boğa rejiminde pasif tutunç tüm stratejileri gölgede bıraktı; ayı rejiminde edge farklı çıkabilir (veri yok).
- Maliyet modeli spread'i ayrıca modellemedi (komisyon + deterministik kayma). Gerçek spread daha yüksek olabilir ⇒ net sonuçlar daha kötü.
- CSM evreni sınırlı (12 varlık) ve survivorship'a açık.
- DSR çoklu-test düzeltmesi büyük örneklemde aşırı güçlü; tek başına karar verici değildi (pasif benchmark kriteri baskın).

## VERDICT

### **A) NO ROBUST EDGE FOUND**

6 ön-kayıtlı deneyin 6'sı da REDDEDİLDİ. Mutlak getirisi pozitif olanlar dahi pasif buy&hold benchmark'ının gerisinde kaldı; OOS net negatif olanlar doğrudan reddedildi. Hiçbir aday VALIDATED_FOR_SHADOW'e ulaşmadı; dolayısıyla portfolio aşaması ve shadow deployment **tetiklenmedi**. Sistem, sahte edge'i elemek için kuruldu ve bu görevde dürüstçe çalıştı. 'Profitable system ready' İDDİASI YOKTUR.

_Ledger: measurements/research_ledger.jsonl · Campaign: measurements/first_campaign.json · Mainnet kilitli: True_
