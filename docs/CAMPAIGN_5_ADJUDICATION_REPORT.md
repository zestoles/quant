# QUANT V2 — CAMPAIGN 5: CANDIDATE ADJUDICATION REPORT

**Tarih:** 2026-08-25 · MAINNET KİLİTLİ · gerçek emir/para yok · Campaign 1–4 artifact/ledger'ları DEĞİŞMEDİ.

Amaç yeni strateji DEĞİL: Campaign-4'te kalan iki adayı donmuş sözleşmelerle çürütmek ya da forward-shadow seviyesine taşımak.


## A+H) Evidence Freeze
- Sözleşme/gate dosyaları sha256 mühürlü (`measurements/c5_contract_fingerprints.json`): C2-contract, RM-contract, C2-gate, RM-gate.
- Dürüstlük düzeltmesi (yeni lineage notu): C4'te RM için **L=42 sonuç-seçimiydi**; sözleşmede birincil **L=21** (apriori), 10/42 yalnızca mahalle. C4 sonucuna göre parametre seçilmemiştir.

## B+C) Point-in-Time Universe + Funding Breadth
- Evren üyesi: **45** (yerel işlenmiş + Vision indirmeleri). Listing/end timestamp'leri her üye için metadata'da.
- Delisted temsilciler: BUSDUSDT, EOSUSDT, FTMUSDT, SRMUSDT, USTUSDT, XMRUSDT
- No-survivorship testleri: PASS T1 pit_aktif yalnizca listelenmis uyeler, PASS T1b son tarihte evren kucuk/esit, PASS T1c erken tarihte evren daha kucuk (gelecek tasima yok), PASS T2 delisted temsilci var: ['BUSDUSDT', 'EOSUSDT', 'FTMUSDT', 'SRMUSDT', 'USTUSDT', 'XMRUSDT'], PASS T3 BUSDUSDT end-ts sonrasi evren disi
- UNAVAILABLE: FTTUSDT/LUNAUSDT Vision arşivinde bu adla yok; mark/index/OI tarihseli ve KuCoin/Gate funding arşivi yok; sentetik veri ÜRETİLMEDİ.

## D) C2 Cross-Asset Funding Dispersion — Adversarial Retest
| Metrik | Değer |
|---|---|
| OOS ROCE-CAGR (seg capital=2) | %0.000 |
| OOS net CAGR (notional) | %-7.41 |
| OOS maxDD | %71.5 |
| Funding bileşeni (tam örneklem) | %69.5 |
| Relative-price bileşeni | %-402.4 |
| β_BTC / kor(carry) | -0.02 / 0.01 |
| En iyi çiftin kar payı (konsantrasyon) | %15 |
| Maliyet kırılması | None |
| Trade sayısı | 227 |
- Yıllara göre kar (%): {'2020': 45.3, '2021': -271.8, '2022': -221.5, '2023': 52.2, '2024': 19.3, '2025': -21.3, '2026': 65.0} → **2021 −%272, 2022 −%222**
- Stres OOS CAGR'ları: {'x1': -7.41, 'x2': -15.73, 'x3': -23.32, 'gecikme14': 10.24, 'fon_yok': -14.12, 'tek_bacak_1g': -7.41, 'tek_bacak_3g': -7.41}

**Dürüst cevap:** Funding geliri GERÇEK (+%69) ama cross-sectional relative-price hareketi onu **−%402 ile tamamen yiyor**. PIT evreni (ölü coinler dahil) genişleyince Campaign-4'ün +21%'lik izi KAYBOLDU; o sonuç dar 4-varlık evreninin ürünüydü. Mevcut hâliyle ekonomik olarak **fiilen ölü**; ancak sözleşme red-kapıları teknik olarak tetiklenmediği (ROCE_C≈0>0, fon>0, kor<0.4, kons<50) için statü kural gereği NEEDS_MORE_EVIDENCE'tır ve 'beta-hedged dispersiyon' gibi FARKLI bir mekanizma yalnızca YENİ preregistration ile incelenebilir.

## E) Independent Replication
- **INDEPENDENT_REPLICATION_UNAVAILABLE**

## F) Residual Momentum — Bias Repair
| Metrik | Değer |
|---|---|
| OOS net CAGR (L=21 birincil) | %31.39 |
| OOS Sharpe / maxDD | 0.73 / %74.6 |
| Mahalle (rapor amaçlı) | {'L10': {'oos_net_cagr_pct': 50.334905935048766}, 'L42': {'oos_net_cagr_pct': 20.520610989598897}} |
| β_BTC (OOS) | 0.05 |
| DSR (L=21, 3 trial) p | 0.000 |

**F4 komponent ayrıştırması (tam örneklem, %katkı):** long-kitap +839 · short-kitap fiyat -213 · short funding -10 · ücretler −38
**F5 stresler:** {'x2': 25.253675648547013, 'x3': 19.400784796694225, 'gecikme14': -7.275931053565876, 'evren_kucult': 27.241313988130877, 'ters_rank': -43.574770144680166}
- No-look-ahead: PASS (beta_t yalnizca <=t-1 verisi; kod incelemesi + kontrakt); short taraf YALNIZCA gerçek perp+funding'i olan varlıklarda; perp'sizler short kitaptan HARİC edildi (sıfır-maliyet varsayımı yok).

**Yorum:** L=21 birincil tanımla getiri yüksek kalıyor (+%31 OOS) ve beta nötrlüğü korunuyor; ANCAK kazancın neredeyse tamamı long-kitapta, survivorship evren hâlâ kısmî (delisted'lerin spot geçmişi var ama likidite filtresi tarihsel hacimsiz), DSR p≥0.05 sınırda. **VALIDATED eşiği dolmadı → NEEDS_MORE_EVIDENCE.** Forward-research-shadow, short-kitabın bugün BOŞ olduğunu da zaten kaydediyor (bkz. G).

## G) Research Forward Shadow (canlı)
- `QuantV2-ResearchShadow` saatlik görev çalışıyor; iki JSONL akışı: `research_shadow/c2/*.jsonl`, `research_shadow/rm/*.jsonl`.
- İlk gözlemler: C2 dispersiyonu şu an yıllık ~%1.2 (çok ince); RM short-kitabı boş (alt rezidüeller perp'siz). Historical serilerinden AYRI tutulur; formül/universe/rebalance donduruldu.

## I) NİHAİ SINIFLANDIRMALAR
| Aday | Statü |
|---|---|
| C2 Cross-Asset Funding Dispersion | **NEEDS_MORE_EVIDENCE** (fiilen ölü: fiyat bileşeni fonu yiyor; farklı mekanizma için yeni prereg gerekir) |
| Residual Momentum (bias-repaired) | **NEEDS_MORE_EVIDENCE** (forward kanıt + likidite/tarihsel-hacim filtresi bekliyor) |
| Independent replication | INDEPENDENT_REPLICATION_UNAVAILABLE |

---
# GENEL SONUÇ
**Bu kampanyada hiçbir aday VALIDATED_FOR_SHADOW'e yükselmedi.** Adjudication'ın en değerli çıktısı, C2'nin PIT evreninde çökmesidir (Campaign-4'ün +21%'i evren-tasarım artefaktıydı) ve RM'nin yüksek getirisinin büyük ölçüde long-kitap kaynaklı olduğunun gösterilmesidir. Carry core dokunulmadan forward-shadow ile kanıt toplamaya devam ediyor. Hiçbir eşik/hypotez sonuç sonrası değiştirilmedi; mainnet kilitli.

_Artifact'ler: measurements/campaign5.json · research_ledger_c5.jsonl · c5_pit_universe.json · c5_contract_fingerprints.json · research_shadow/*_*.jsonl_
