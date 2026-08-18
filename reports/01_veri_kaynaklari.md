# ADIM 2 — TOPLU GEÇMİŞ VERİ ARŞİVİ ARAŞTIRMASI

**Üretim anı (UTC):** 2026-08-17T23:26:52Z
**Üreten:** `scripts/05_veri_kaynagi_arastirmasi.py`
**Ham bulgular:** `measurements/05_veri_kaynaklari_ham.json`
**Semboller:** BTCUSDT, ETHUSDT · **Zaman dilimleri:** 1m, 5m, 1h, 1d

Bu rapor belgeye değil, uçların **fiilen ne döndürdüğüne** dayanır. Her satır canlı
bir HTTP isteğiyle doğrulanmıştır. Hiçbir kaynak seçilmemiştir — seçim kullanıcıya aittir.

---

## 1. ÖZET

| Kaynak | Veri türü | Toplu birim | Spot ilk | Vadeli ilk | 4 ZD tam mı | Checksum |
|---|---|---|---|---|---|---|
| **Binance Vision** | hazır mum | aylık (+ günlük tamamlayıcı) | 2017-08 | 2020-01 | evet | var (SHA256) — doğrulandı |
| **KuCoin** | hazır mum | yalnızca günlük — aylık toplu dosya YOK | 2022-12-31 | 2023-01-01 | evet | var (MD5) — doğrulandı |
| **Gate.io** | hazır mum + ham işlem | aylık | 201701 | 201911 | **hayır** | yok |
| **Bybit** | ham işlem | günlük (erken spot dosyaları aylık) | BTCUSDT-2022-11.csv.gz | BTCUSDT2020-03-25.csv.gz | mum yok | yok |
| **OKX** | ham işlem | günlük | 2021-09-01 | — | mum yok | yok |

Hazır mum yayınlayan üç kaynak var: **Binance, KuCoin, Gate.io**. Bybit ve OKX
yalnızca ham işlem (tick) yayınlıyor; bunlardan mum üretmek kendi toplama
varsayımlarımızı veriye sokar.

### Kaynak kararı (2026-08-18, kullanıcı)

| Kaynak | Rol | Kapsam |
|---|---|---|
| **Binance Vision** | **birincil** — araştırma bunun üstünde yürür | spot + USDT vadeli, dört zaman dilimi, tam geçmiş |
| **KuCoin** | denetçi | dört zaman dilimi, kesişen dönemde çapraz doğrulama |
| **Gate.io** | denetçi | **yalnızca 1h ve 1d**, 2017'den. 1m/5m boşluğu bilerek kabul edildi; denetçi rolünde bu zaman dilimlerine ihtiyaç yok. Checksum sunmaması çapraz karşılaştırmayla telafi edilir. |
| **Bybit** | 🔖 ertelendi | Faz 4 dolum/kayma modellemesi için tick kaynağı |
| **OKX** | 🔖 ertelendi | Faz 4 dolum/kayma modellemesi için tick kaynağı |

Karar `config/config.yaml` → `veri.kaynaklar` ve `veri.ertelenen_kaynaklar`
altında makinece okunabilir biçimde kayıtlıdır.

### Beklenen davranış — hata değildir

`kapanış[n] == açılış[n+1]` eşleşme oranı üç kaynakta da **%38–47** civarındadır.
Bu bir bozukluk **değildir**: gerçek borsa mumlarında bir mumun açılışı, önceki
mumun kapanışına eşit olmak zorunda değildir (mum sınırında işlem olmayabilir ya
da borsa açılışı aralıktaki ilk işlem fiyatı olarak tanımlar). Veri kalite
denetiminde bu oran **bozukluk olarak işaretlenmeyecektir**.

---

## 2. BINANCE VISION

- **Taban:** <https://data.binance.vision/>
- **Veri türü:** hazır mum (kline) · **Zaman birimi:** milisaniye
- **Başlık satırı:** YOK
- **Checksum:** var (SHA256) — doğrulandı — örnek dosya indirilip özet **fiilen hesaplandı ve karşılaştırıldı**

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| spot | BTCUSDT | 1m | 108 | 2017-08 | 2026-07 | yok |
| spot | BTCUSDT | 5m | 108 | 2017-08 | 2026-07 | yok |
| spot | BTCUSDT | 1h | 108 | 2017-08 | 2026-07 | yok |
| spot | BTCUSDT | 1d | 108 | 2017-08 | 2026-07 | yok |
| spot | ETHUSDT | 1m | 108 | 2017-08 | 2026-07 | yok |
| spot | ETHUSDT | 5m | 108 | 2017-08 | 2026-07 | yok |
| spot | ETHUSDT | 1h | 108 | 2017-08 | 2026-07 | yok |
| spot | ETHUSDT | 1d | 108 | 2017-08 | 2026-07 | yok |
| usdt_vadeli | BTCUSDT | 1m | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | BTCUSDT | 5m | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | BTCUSDT | 1h | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | BTCUSDT | 1d | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | ETHUSDT | 1m | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | ETHUSDT | 5m | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | ETHUSDT | 1h | 79 | 2020-01 | 2026-07 | yok |
| usdt_vadeli | ETHUSDT | 1d | 79 | 2020-01 | 2026-07 | yok |

Aylık arşiv `2026-07` ile bitiyor; sonrası günlük dosyalarla tamamlanıyor
(3287 günlük dosya, son:
`BTCUSDT-1m-2026-08-16.zip`).

### Biçim

```
1704067200000,42283.58000000,42554.57000000,42261.02000000,42475.23000000,1271.68108000,1704070799999,53957248.97378900,47134,682.57581000,28957416.81964500,0
```

Sütun sırası: `acilis_ms, ACILIS, YUKSEK, DUSUK, KAPANIS, hacim, kapanis_ms, kote_hacim, islem_sayisi, alici_taban, alici_kote, yoksay`

Doğrulama: `{"satir_sayisi": 744, "ters_kronolojik": false, "acilis_aralik_disi": 0, "kapanis_aralik_disi": 0, "kapanis_n_esittir_acilis_n1": "352/743 (47.4%)", "ters_hipotez_esitligi": "0/743 (0.0%)", "hipotez_tutarli": true}`

---

## 3. KUCOIN

- **Taban:** <https://historical-data.kucoin.com/>
- **Veri türü:** hazır mum (kline) · **yalnızca günlük — aylık toplu dosya YOK**
- **Zaman birimi:** saniye · **Başlık satırı:** var
- **Checksum:** var (MD5) — doğrulandı

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| spot | BTCUSDT | 1m | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | BTCUSDT | 5m | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | BTCUSDT | 1h | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | BTCUSDT | 1d | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | ETHUSDT | 1m | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | ETHUSDT | 5m | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | ETHUSDT | 1h | 1325 | 2022-12-31 | 2026-08-16 | yok |
| spot | ETHUSDT | 1d | 1325 | 2022-12-31 | 2026-08-16 | yok |

Boşluk örneklemesi: 60 gün rastgele
seçildi (tohum sabit), **0 eksik** bulundu.

### Biçim — İKİ TUZAK

```
time,open,close,high,low,volume,turnover || 1705356000,42715.00000000000000000000,42623.40000000000000000000,42808.30000000000000000000,42348.50000000000000000000,125.47429465000000000000,5341727.79558469300000000000
```

1. Sütun sırası `time, ACILIS, KAPANIS, YUKSEK, DUSUK, hacim, ciro` — **açılış ve kapanış, yüksek/düşükten ÖNCE gelir.**
2. Satırlar **ters kronolojik** sıradadır (`ters_kronolojik=True`).

Doğrulama: `{"satir_sayisi": 24, "ters_kronolojik": true, "acilis_aralik_disi": 0, "kapanis_aralik_disi": 0, "kapanis_n_esittir_acilis_n1": "1/23 (4.3%)", "ters_hipotez_esitligi": "0/23 (0.0%)", "hipotez_tutarli": true}`

### Vadeli mum

`data/futures/daily/klines/` dizini mevcut. Denenen sembol adlarının dönüş kodları:
`{'XBTUSDTM': 404, 'BTCUSDTM': 200, 'BTCUSDT': 404, 'ETHUSDTM': 200}` — çalışan sembol(ler):
**BTCUSDTM, ETHUSDTM**
(spot tarafındaki `BTCUSDT` adlandırması vadelide çalışmıyor, sonuna `M` ekleniyor).

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| usdt_vadeli | BTCUSDTM | 1m | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | BTCUSDTM | 5m | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | BTCUSDTM | 1h | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | BTCUSDTM | 1d | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | ETHUSDTM | 1m | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | ETHUSDTM | 5m | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | ETHUSDTM | 1h | 1324 | 2023-01-01 | 2026-08-16 | yok |
| usdt_vadeli | ETHUSDTM | 1d | 1324 | 2023-01-01 | 2026-08-16 | yok |

---

## 4. GATE.IO

- **Taban:** <https://download.gatedata.org/>
- **Veri türü:** hazır mum (candlesticks) + ham işlem (deals) · **Zaman birimi:** saniye
- **Checksum:** yok — denenen uzantılar ve dönen kodlar: `{'.md5': 404, '.sha256': 404, '.CHECKSUM': 404}`

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| spot | BTC_USDT | 1m | 79 | 201710 | 202405 | **1**: 202404 |
| spot | BTC_USDT | 5m | 79 | 201710 | 202405 | **1**: 202404 |
| spot | BTC_USDT | 1h | 106 | 201710 | 202607 | yok |
| spot | BTC_USDT | 1d | 115 | 201701 | 202607 | yok |
| spot | ETH_USDT | 1m | 79 | 201710 | 202405 | **1**: 202404 |
| spot | ETH_USDT | 5m | 79 | 201710 | 202405 | **1**: 202404 |
| spot | ETH_USDT | 1h | 106 | 201710 | 202607 | yok |
| spot | ETH_USDT | 1d | 115 | 201701 | 202607 | yok |
| futures_usdt | BTC_USDT | 1m | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | BTC_USDT | 5m | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | BTC_USDT | 1h | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | BTC_USDT | 1d | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | ETH_USDT | 1m | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | ETH_USDT | 5m | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | ETH_USDT | 1h | 80 | 201911 | 202607 | **1**: 201912 |
| futures_usdt | ETH_USDT | 1d | 80 | 201911 | 202607 | **1**: 201912 |

**Spot 1m ve 5m mumları `202405` ayında kesiliyor**, 1h ve 1d devam ediyor.
Vadeli tarafta dört zaman dilimi de sürüyor. Spot ham işlem (`deals`) verisi hâlâ
yayınlanıyor (2026-07 dosyası: HTTP 200,
39170643 bayt), yani spot 1m gerekiyorsa işlemlerden
yeniden üretilmesi gerekir.

### Biçim — TUZAK

```
1704067200,155.9576628968,42472.0,42554.9,42262.8,42285.5
```

Sütun sırası: `unix_saniye, TABAN_HACIM, KAPANIS, YUKSEK, DUSUK, ACILIS` — **kapanış açılıştan ÖNCE gelir.**

Canlı API teyidi (`/api/v4/spot/candlesticks`): `['1787000400', '5948537.73069830', '64383.3', '64436.6', '64294.8', '64396', '92.40613500', 'true']`

Doğrulama: `{"satir_sayisi": 744, "ters_kronolojik": false, "acilis_aralik_disi": 0, "kapanis_aralik_disi": 0, "kapanis_n_esittir_acilis_n1": "287/743 (38.6%)", "ters_hipotez_esitligi": "0/743 (0.0%)", "hipotez_tutarli": true}`

> Not: CSV'nin hacim sütunu **taban** (BTC) hacmidir; API'nin ikinci alanı ise **kote**
> (USDT) hacmidir. Aynı konumdaki alanlar aynı şeyi göstermiyor.

---

## 5. BYBIT — 🔖 FAZ 4 İÇİN İŞARETLENDİ

> **DURUM: Faz 0'da İNDİRİLMİYOR.**
> Bybit, **Faz 4 dolum/kayma (fill/slippage) modellemesi için tick kaynağı**
> olarak işaretlenmiştir. Hazır mum yayınlamadığı için Faz 0'ın mum tabanlı
> çapraz doğrulamasında kullanılamaz, ancak emir dolumunun gerçekte hangi
> fiyattan olacağını modellemek işlem seviyesinde veri gerektirir — o iş bu
> arşive dönecektir.
> Yapılandırmadaki karşılığı: `veri.ertelenen_kaynaklar[bybit]`

- **Taban:** <https://public.bybit.com/>
- **Veri türü:** **HAM İŞLEM (tick) — hazır mum YOK**
- **Checksum:** yok

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| usdt_vadeli | BTCUSDT | - | 2336 | BTCUSDT2020-03-25.csv.gz | BTCUSDT2026-08-16.csv.gz | yok |
| usdt_vadeli | ETHUSDT | - | 2126 | ETHUSDT2020-10-21.csv.gz | ETHUSDT2026-08-16.csv.gz | yok |
| spot | BTCUSDT | - | 1421 | BTCUSDT-2022-11.csv.gz | BTCUSDT_2026-08-16.csv.gz | yok |
| spot | ETHUSDT | - | 1421 | ETHUSDT-2022-11.csv.gz | ETHUSDT_2026-08-16.csv.gz | yok |

Örnek spot başlık: `id,timestamp,price,volume,side,rpi`
Örnek satır: `1,1786752001558,63039.3,0.001,buy,0`
Tek günde satır sayısı: **113,938**

> İşlemlerden mum üretilmesi gerekir; bu, kendi toplama varsayımlarımızı (mum sınırı, boş aralıkta ne yapılacağı, fiyat/hacim yuvarlaması) veriye sokar. Hazır mum yayınlayan kaynaklarla birebir karşılaştırılamaz.

- MT4 klines: kline_for_metatrader4/ dizini mevcut, yıl klasörleri zip döndürmedi

---

## 6. OKX — 🔖 FAZ 4 İÇİN İŞARETLENDİ

> **DURUM: Faz 0'da İNDİRİLMİYOR.**
> OKX de **Faz 4 dolum/kayma modellemesi için tick kaynağı** olarak
> işaretlenmiştir; Bybit ile aynı gerekçe geçerlidir. İki bağımsız tick
> kaynağının olması, dolum varsayımlarının tek bir borsanın mikroyapısına
> bağlı kalmamasını sağlar.
> Yapılandırmadaki karşılığı: `veri.ertelenen_kaynaklar[okx]`

- **Taban:** <https://static.okx.com/cdn/okex/traderecords/>
- **Veri türü:** **HAM İŞLEM (tick) — hazır mum YOK**
- **Checksum:** yok — CHECKSUM/md5 nesnesi bulunamadı

| Piyasa | Sembol | ZD | Dosya | İlk | Son | Ara eksik |
|---|---|---|---|---|---|---|
| spot | BTC-USDT | trades | - | 2021-09-01 | 2026-08-17 | yok |

`aggtrades` dizini de var; denenen günlerin dönüş kodları: `{'2024-01-02': 200, '2026-08-01': 404, '2026-08-15': 404}`

---

## 7. KULLANIM ŞARTLARI VE LİSANS

Her arşiv ucunun kök sayfası doğrudan çekilip şu anahtar kelimeler arandı:
`licence`, `license`, `terms`, `disclaimer`, `copyright`, `redistribute`,
`commercial`, `warranty`, `liability`, `as-is`, `attribution`.

| Kaynak | HTTP | Bulunan anahtar kelimeler | Not |
|---|---|---|---|
| Binance Vision | 200 | **hiçbiri** | `github.com/binance/binance-public-data` deposu MIT lisanslı; bu lisans **indirme scriptlerini** kapsar, verinin kendisini değil. |
| KuCoin | 200 | **hiçbiri** | Kök sayfa yalnızca dizin listeleyicisi. |
| Bybit | 200 | **hiçbiri** | Kök sayfa yalnızca dizin listeleyicisi. |
| Gate.io | 200 | **hiçbiri** | Veri sunumu 2021 tarihli duyuruyla açıklanmış; duyuru sayfası otomatik erişime **HTTP 403** döndürdü. |
| OKX | 200 | **hiçbiri** | CDN yolu; kök listeleme sayfası yok. |

**Tespit:** İncelenen beş kaynağın hiçbiri arşivin yanında açık bir veri lisansı veya
kullanım şartı yayınlamıyor. Bu durumda ilgili borsanın **genel kullanım şartları**
geçerlidir. Bu belgeler JavaScript ile üretildiği için otomatik olarak çekilemedi ve
bu raporda alıntılanmamıştır — dolayısıyla **bu rapor hiçbir kaynağın kullanım
şartlarını karşıladığını tespit etmiş değildir.**

Kaynak adresleri (erişim tarihi **2026-08-17**):

- <https://github.com/binance/binance-public-data>
- <https://data.binance.vision/>
- <https://historical-data.kucoin.com/>
- <https://public.bybit.com/>
- <https://download.gatedata.org/>
- <https://static.okx.com/cdn/okex/traderecords/>
- <https://www.gate.io/announcements/article/21688> (HTTP 403)

---

## 8. YÖNTEM

- Tüm sorgular **kimlik doğrulaması gerektirmeyen** genel uçlara yapıldı; hiçbir API
  anahtarı kullanılmadı.
- Büyük dosya indirilmedi; yalnızca listeleme, `HEAD` ve biçim doğrulaması için tek
  tek küçük dosyalar çekildi.
- Tarih sınırları, dizin listesine güvenmek yerine `HEAD` istekleriyle **ikili arama**
  yapılarak bulundu.
- Sütun sırası **iki bağımsız sınavla** test edildi:
  1. açılış ve kapanış `[düşük, yüksek]` aralığında mı,
  2. `kapanış[n] == açılış[n+1]` eşleşme oranı, ters hipotezle karşılaştırıldı.

  Yalnızca 1. sınav açılış/kapanış yer değiştirmesini **yakalayamaz** — ikisi de aralığın
  içindedir. Ayırt eden 2. sınavdır.

### Araştırma sırasında yakalanan kendi hatam

İlk denemede KuCoin arşivi S3 `NextContinuationToken` ile sayfalandı; token beklendiği
gibi dönmediği için listeleme **ilk 1000 nesnede sessizce kesildi** ve arşiv
"Mayıs 2024'te durmuş" gibi göründü. Doğrudan `HEAD` kontrolü 2026 tarihli dosyaların
var olduğunu gösterince hata yakalandı. Sayfalama `start-after` ile değiştirildi ve
tarih sınırları ayrıca ikili aramayla teyit edildi.
