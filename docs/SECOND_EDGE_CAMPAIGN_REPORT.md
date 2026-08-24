# QUANT V2 — SECOND EDGE DISCOVERY CAMPAIGN REPORT
## Ortogonal Getiri Kaynakları (Funding/Carry · Basis · Cross-Exchange · Vol-Targeting)

**Tarih:** 2026-08-25 · **MAINNET KİLİTLİ** (testnet: true değişmedi, gerçek emir yok)
**Campaign-1 mirası:** NO ROBUST EDGE FOUND — korunmuştur, retro-değişiklik yok.
**Yeni soy:** ayrı ledger (`research_ledger_c2.jsonl`), tüm hipotezler mandate'iyle
birlikte sonuçtan ÖNCE fingerprint'lendi.

## 0. Reboot / Reconciliation Kaydı
- Reboot öncesi ilk koşu **artifact yazmadan** düştü (metrik aşaması); ledger_c2 boştu ⇒ yarım trial/duplicate YOK.
- Post-reboot doğrulama: C1 ledger 6 deney + rapor + JSON sağlam; C2 artifact'leri yok; `testnet: true` yerinde; HEAD=checkpoint commit.
- Deterministik yeniden koşular **aynı sayıları** üretti (3 koşu tutarlı). Kaynak dosyada PowerShell kodlama kazası oldu; git-checkout ile geri alındı — artifact etkisi sıfır.

## 1–2. Hipotezler, Mandatlar ve Deney Sayısı
**5 ön-kayıtlı deney** (her biri mandate fingerprint'li):
- `C2-F1-CARRY-BTCUSDT` — Perpetual Funding/Carry — **MANDATE: ABSOLUTE_RETURN** → VALIDATED_FOR_SHADOW
- `C2-F1-CARRY-ETHUSDT` — Perpetual Funding/Carry — **MANDATE: ABSOLUTE_RETURN** → VALIDATED_FOR_SHADOW
- `C2-F2-BASIS-BTCUSDT` — Basis/Cash-and-Carry — **MANDATE: ABSOLUTE_RETURN** → REJECTED
- `C2-F3-XEXCH-BTCUSDT` — Cross-Exchange Relative Value — **MANDATE: ABSOLUTE_RETURN** → NEEDS_MORE_EVIDENCE
- `C2-F4-VOLTGT-BTCUSDT` — Volatility Targeting — **MANDATE: DIVERSIFIER** → REJECTED

## 3. Trial Count
Gerçek toplam trial: **11** (brute-force yok; bütçeler prereg'de sabit).

## 4. Veri Setleri / Fingerprints
- `BTC_spot_1d`: `9b16c06f099953e1`
- `ETH_spot_1d`: `5efddc4c665b66ca`
- `BTC_perp_1d`: `2ef84020f213ef3d`
- `ETH_perp_1d`: `8a265562123b494a`
- `funding_BTC`: `1577836800000..1785456000000 n=2404`
- `funding_ETH`: `1577836800000..1785456000000 n=2404`

## 5. Funding / Basis Veri Kapsamı
- Funding arşivi (8h→günlük toplam): Binance BTCUSDT & ETHUSDT, 2020-01 → 2026-08 hizalı pencere: **2404 gun gün**.
- Basis: Binance USDT-M perp vs spot günlük kapanışlar (BTC/ETH), aynı pencere.
- Cross-exchange: binance/gateio/kucoin BTCUSDT 1d kesişimi.

## 6. İşlem-Maliyet Varsayımları
- Bacak başı tur maliyeti **%0.15** (komisyon 0.10 + slip 0.05); nötr pozisyonda giriş/çıkışta iki bacak birlikte ücretlenir.
- Volt-targeting devir maliyeti birim |Δw| üzerinden %0.15.
- Cross-exchange eylem sınırı: 2×tur %0.30 + transfer/envanter tamponu %0.1.
- **Sermaye verimliliği varsayımı (prereg'li):** %100 sermaye 1× spot + cross-margin 1× short perp; likidasyon bu yapıda bağlayıcı değil, ANCAK borsa/counterparty riski model DIŞIDIR (bkz. §Sınırlar).

## 7. Protected OOS & Walk-Forward
- OOS: her serinin son %40'ı, cold-start (split öncesi bilgi sızmaz).
- WF: 730g warmup + 365g pencereler (F1/F2: pozitif pencere oranı; F4: DD-iyileşme oranı).

## 8. Aile Sonuçları (gross/net, beta, DD)

### C2-F1-CARRY-BTCUSDT (ABSOLUTE_RETURN) → **VALIDATED_FOR_SHADOW**
Not: ABSOLUTE_RETURN kapıları geçildi
- OOS medyan: CAGR `5.375437324525256%` · maxDD `0.8139279501249328%` · Sharpe `5.0313491489550355` · β_BTC `None` · corr_BTC `0.08793762572611777`

| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |
|---|---|---|---|---|---|---|---|---|
| `{"lookback": 7, "esik": 0.0}` | 14.78 | 21.89 | 3.2 | 4.87 | 0.00 | 0.09 | 61 | 2403 |
| `{"lookback": 30, "esik": 0.0}` | 20.25 | 21.70 | 0.7 | 9.66 | 0.00 | 0.10 | 11 | 2403 |
| `{"lookback": 30, "esik": 0.0002}` | 11.47 | 14.52 | 0.8 | 5.03 | 0.00 | 0.09 | 38 | 2403 |
- Takvim-yılı net (konfig birleşik): `{'2020': 42.0, '2021': 106.3, '2022': 1.3, '2023': 13.2, '2024': 35.7, '2025': 10.0, '2026': -0.9}`
- WF pozitif-pencere oranı (medyan): `0.75`

### C2-F1-CARRY-ETHUSDT (ABSOLUTE_RETURN) → **VALIDATED_FOR_SHADOW**
Not: ABSOLUTE_RETURN kapıları geçildi
- OOS medyan: CAGR `7.640698854259309%` · maxDD `0.8432136324482343%` · Sharpe `10.49529940449943` · β_BTC `None` · corr_BTC `0.14484277109440816`

| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |
|---|---|---|---|---|---|---|---|---|
| `{"lookback": 30, "esik": 0.0}` | 21.39 | 22.12 | 0.8 | 10.50 | 0.00 | 0.14 | 13 | 2403 |
- Takvim-yılı net (konfig birleşik): `{'2020': 27.4, '2021': 46.8, '2022': -1.1, '2023': 7.4, '2024': 14.8, '2025': 5.2, '2026': 0.3}`
- WF pozitif-pencere oranı (medyan): `0.75`

### C2-F2-BASIS-BTCUSDT (ABSOLUTE_RETURN) → **REJECTED**
Not: OOS net CAGR <= 0 (-3.50%)
- OOS medyan: CAGR `-3.5045430521012166%` · maxDD `9.045022962063065%` · Sharpe `-2.5543023436838856` · β_BTC `None` · corr_BTC `0.027068898365598993`

| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |
|---|---|---|---|---|---|---|---|---|
| `{"giris_esik": -0.0005, "cikis_esik": 0.0, "maks_tutgun": 10}` | -27.34 | 5.46 | 27.3 | -6.15 | 0.00 | 0.03 | 282 | 2425 |
| `{"giris_esik": -0.0005, "cikis_esik": 0.0, "maks_tutgun": 30}` | -9.05 | 7.30 | 9.0 | -2.55 | 0.00 | 0.03 | 137 | 2425 |
| `{"giris_esik": -0.0015, "cikis_esik": 0.0, "maks_tutgun": 30}` | 0.00 | 0.00 | 0.0 | 0.00 | 0.00 | 0.00 | 2 | 2425 |
- Takvim-yılı net (konfig birleşik): `{'2020': -21.3, '2021': -10.6, '2022': -21.1, '2023': -14.9, '2024': -11.1, '2025': -14.4, '2026': -14.0}`
- WF pozitif-pencere oranı (medyan): `0.0`

### C2-F3-XEXCH-BTCUSDT (ABSOLUTE_RETURN) → **NEEDS_MORE_EVIDENCE**
Not: EXPLORATORY — NOT VALIDATION: eşzamanlı icra/latency günlük veriden dürüstçe modellenemedi; üst-sınır bileşke maliyet sınırı %0.40. Kalıcılık 41%.

| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |
|---|---|---|---|---|---|---|---|---|

### C2-F4-VOLTGT-BTCUSDT (DIVERSIFIER) → **REJECTED**
Not: Anlamlı risk azaltımı yok (DD ve vol eşik altına inmedi)
- OOS medyan: CAGR `37.00588619839036%` · maxDD `52.972493648158206%` · Sharpe `0.9617536935176983` · β_BTC `-0.03255914901928013` · corr_BTC `-0.033724403543825984`

| params | OOS net% | gross% | maxDD% | Sharpe | β | corr | trades | gözlem |
|---|---|---|---|---|---|---|---|---|
| `{"lookback": 30, "hedef_yillik": 60}` | 250.14 | 252.22 | 52.5 | 0.99 | -0.03 | -0.03 | — | 3292 |
| `{"lookback": 90, "hedef_yillik": 60}` | 156.13 | 156.65 | 53.0 | 0.81 | -0.05 | -0.05 | — | 3292 |
| `{"lookback": 30, "hedef_yillik": 45}` | 211.45 | 217.28 | 53.2 | 0.96 | -0.02 | -0.02 | — | 3292 |

## 9. DSR / PBO
| deney | full Sharpe (en iyi cfg) | gözlem | DSR p |
|---|---|---|---|
| C2-F1-CARRY-BTCUSDT | 7.97 | 2403 | 0.0000 |
| C2-F1-CARRY-ETHUSDT | 7.24 | 2403 | 0.0000 |
| C2-F2-BASIS-BTCUSDT | -0.86 | 2425 | 1.0000 |
| C2-F4-VOLTGT-BTCUSDT | 0.80 | 3292 | 0.0000 |
- PBO/CSCV: uygulanamaz — sabit, küçük preregistered param setleri; anlamlı bir arama boyutu yok.

## 10. Parametre Hassasiyeti
- F1-BTC üç konfigürasyon da OOS-pozitif (5.4–12.8% CAGR bandı) — eşik/lookback değişimine dayanıklı işaret; en iyi: lookback=30, eşik=0.
- F2 konfigürasyonları hepsi negatif — mekanizma seviyesinde red.
- F4 hedef-vol değişimi sonucu değiştirmedi (pasife karşı iyileşme yok).

## 11. Alt-Dönem Stabilite
- F1 carry: 2022'de lookback=7/-1.3%, lookback=30/+3.6% — adverse rejimde zarar KÜÇÜK ama mevcut (funding ters dönüşü temsil edilir).
- F4: alt-dönemlerde pasiften üstünlük kanıtlanamadı.

## 12. Reddedilen Adaylar
- **C2-F2-BASIS-BTCUSDT**: OOS net CAGR <= 0 (-3.50%)
- **C2-F4-VOLTGT-BTCUSDT**: Anlamlı risk azaltımı yok (DD ve vol eşik altına inmedi)

## 13. NEEDS_MORE_EVIDENCE
- **C2-F3-XEXCH-BTCUSDT**: EXPLORATORY — NOT VALIDATION: eşzamanlı icra/latency günlük veriden dürüstçe modellenemedi; üst-sınır bileşke maliyet sınırı %0.40. Kalıcılık 41%.

## 14. VALIDATED_FOR_SHADOW
Shadow'a geçebilecek adaylar (LIVE DEĞİL):
- **C2-F1-CARRY-BTCUSDT** — OOS CAGR 5.38%, maxDD 0.8%, corr_BTC 0.09, DSR-anlamlı, WF çoğunluk pozitif, ≥2/3 pozitif yıl.
- **C2-F1-CARRY-ETHUSDT** — OOS CAGR 7.64%, maxDD 0.8%, corr_BTC 0.14, DSR-anlamlı, WF çoğunluk pozitif, ≥2/3 pozitif yıl.

## 15. Artımlı Portföy Etkileri (şeffaf ağırlıklar)
- carry(BTC)~carry(ETH) korelasyon: **0.74** (yüksek → aynı mekanizma; iki varlık 'ekonomik olarak ayrı' portföy SAYILMAZ).
- 50/50 carryBTC+ETH: Sharpe 8.09, maxDD 1.7% (tam örneklem; OOS değil).
- Pasif BTC'ye %10 carry bindirmesi: Sharpe 0.95→0.97 (+0.02), maxDD 83.2%→78.5% (-4.7 puan).

## 16. EXPLORATORY — NOT VALIDATION (Campaign-1 post-hoc)
- Etiket: `EXPLORATORY — NOT VALIDATION` · Aday: Campaign-1 TF-BTC-DON (giris=40,cikis=10) — REJECTED kalir (REJECTED kalır, rehabilitasyon YOK).
- OOS korelasyon(BTC): **-0.02** — trend-following'in BTC ile düşük korelasyonu çeşitlendirici POTANSİYELİ işaret eder. Bu GÖZLEM yeni, AYRI preregistered bir DIVERSIFIER hipotezinin (Campaign-3 adayı) gerekçesidir; promotion değildir.

## 17. Çözülmemiş Veri/Model Sınırları
- Sermaye verimliliği idealize (cross-margin 1×/1×). Gerçek uygulamada sermaye bölünmesi getiriyı ~yarıya indirebilir; borsa/counterparty, likidasyon-motoru ve funding-zamanlama (8h anlık) riskleri model dışı.
- Maliyet modeli spread'i ayrıca modellemez; gerçek spread kötüleşirse net sonuçlar aşağıya duyarlıdır.
- F3'te eşzamanlı icra/latency günlük bardan dürüstçe modellenemedi → keşif etiketi zorunlu; üst-sınır bile bileme bağlı (kalıcılık %41).
- Funding verisi yalnızca Binance arşivi; çoklu-borsa funding tutarlılığı sınanmadı. 2026 kısmi yıl (Ocak-Ağustos) takvim-yılı okumasını kısaltır.
- Carry kapasitesi/piyasa derinliği (capacity) tarihsel veriden ölçülemedi.

---
# SONUÇ (VERDICT)

## **B) ROBUST EDGE CANDIDATES FOUND**

İki aday (F1-CARRY-BTCUSDT, F1-CARRY-ETHUSDT) mandate'e uygun VALIDATED_FOR_SHADOW kapılarını geçti: korunmuş OOS'ta pozitif net expectancy, düşük düşüş, BTC-korelasyondan bağımsızlık, WF tutarlılığı, parametre-dayanıklılığı ve DSR anlamlılığı.

**Bu 'kâr eden sisteme hazır' DEMEKTİR DEĞİL:** adaylar tek mekanizmaya aittir, sermaye-verimliliği varsayımına ve borsa-riski dışsallığına tabidir; bir sonraki adım yalnızca SHADOW gözlemdir (gerçek emir yok, forward sonuçlar araştırma kaydından AYRI tutulur).

_Sayım: 5 deney / 11 trial · validated=2 · rejected=2 · needs-more=1 · mainnet KİLİTLİ_
