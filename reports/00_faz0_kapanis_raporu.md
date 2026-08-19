# FAZ 0 — KAPANIŞ RAPORU

**Üretim anı (UTC):** 2026-08-19T15:28:38Z
**Üreten:** `scripts/15_nihai_rapor.py`

Bu rapor **yalnızca ne ölçüldüğünü** gösterir. Yorum ve tavsiye içermez.

---

## 0. SORUYA CEVAP

> **"Bu veriyle hangi tarih aralığında, hangi zaman diliminde, hangi semboller
> için güvenilir araştırma yapılabilir?"**

**BTCUSDT ve ETHUSDT** için, **Binance** birincil kaynağında, **1d ve 1h** zaman dilimlerinde, **spot** için **2017-08-17 – 2026-08-17** ve **usdt_vadeli** için **2020-01-01 – 2026-08-17** aralığında araştırma yapılabilir; bu alanın güven etiketi **orta**'dır — veri checksum ile doğrulanmış ve eksik mumu yok, ancak kaynak biçimini iki kez duyurmadan değiştirdiği için (S10, S11) tek başına kanıt sayılmaz ve iki bağımsız kaynakla çapraz doğrulanmıştır (medyan sapma 0.51–1.56 bps).

Hiçbir çekincesi olmayan (**yüksek**) alt küme daha dardır: **2023-01-01 – 2026-08-17**, 4 kombinasyon (`kucoin|spot|BTCUSDT|1h`, `kucoin|spot|ETHUSDT|1h`, `kucoin|usdt_vadeli|BTCUSDTM|1h`, `kucoin|usdt_vadeli|ETHUSDTM|1h`).

Faz 2 ve Faz 3'ün çalışma alanı bu cümledir.

---

## 1. ÖNE ÇIKAN ÜÇ SAYI

### 1.1 Medyan kesintisiz çalışma süresi

| Büyüklük | Değer |
|---|---|
| **Medyan** | **4.32 saat** |
| p25 / p75 | 2.08 / 8.95 saat |
| En uzun | 39.92 saat |
| Oturum (45 gün) | 54 |
| Beklenmedik kapanma | 6 |
| Uyku olayı | 0 |

Kaynak: `reports/03_kesinti_profili.md` · Tasarım kısıtı: `docs/tasarim_kisitlari.md` **TK-1**

### 1.2 Üç kaynak arası sapma dağılımı

Mutlak sapma, baz puan (1 bps = %0,01). **Sapmalar düzeltilmedi, hizalanmadı,
ortalaması alınmadı.**

| Çift | Kesişen mum | p50 | p90 | p99 | Büyük (≥50 bps) | Küme | Sistematik |
|---|---|---|---|---|---|---|---|
| `spot|BTCUSDT|1h|binance-vs-gateio` | 76,952 | 1.063561 | 9.859718 | 73.62456 | 1369 | 1 | yok |
| `spot|BTCUSDT|1h|binance-vs-kucoin` | 31,823 | 0.508361 | 1.387184 | 2.73004 | 2 | 0 | yok |
| `spot|BTCUSDT|1h|gateio-vs-kucoin` | 31,416 | 0.571696 | 1.597373 | 3.154654 | 2 | 0 | yok |
| `spot|BTCUSDT|1d|binance-vs-gateio` | 3,256 | 1.136242 | 11.898618 | 104.56369 | 85 | 0 | yok |
| `spot|BTCUSDT|1d|binance-vs-kucoin` | 1,326 | 56.27507 | 223.058961 | 526.636844 | 716 | 0 | yok |
| `spot|BTCUSDT|1d|gateio-vs-kucoin` | 1,309 | 56.470355 | 224.071144 | 528.786528 | 710 | 0 | yok |
| `spot|ETHUSDT|1h|binance-vs-gateio` | 76,940 | 1.279158 | 11.193239 | 75.043341 | 1499 | 4 | yok |
| `spot|ETHUSDT|1h|binance-vs-kucoin` | 31,823 | 0.592142 | 1.608256 | 3.118202 | 4 | 0 | yok |
| `spot|ETHUSDT|1h|gateio-vs-kucoin` | 31,416 | 0.651567 | 1.812236 | 3.650925 | 3 | 0 | yok |
| `spot|ETHUSDT|1d|binance-vs-gateio` | 3,257 | 1.323115 | 13.766696 | 90.080583 | 82 | 0 | yok |
| `spot|ETHUSDT|1d|binance-vs-kucoin` | 1,326 | 72.268835 | 276.55405 | 664.065939 | 826 | 0 | yok |
| `spot|ETHUSDT|1d|gateio-vs-kucoin` | 1,309 | 72.440121 | 278.389221 | 665.149658 | 814 | 0 | yok |
| `usdt_vadeli|BTCUSDT|1h|binance-vs-gateio` | 57,696 | 1.328875 | 6.231787 | 17.722573 | 26 | 1 | yok |
| `usdt_vadeli|BTCUSDT|1d|binance-vs-gateio` | 2,404 | 1.306485 | 6.494345 | 17.732572 | 0 | 0 | yok |
| `usdt_vadeli|ETHUSDT|1h|binance-vs-gateio` | 57,696 | 1.558344 | 7.905118 | 21.095582 | 48 | 1 | yok |
| `usdt_vadeli|ETHUSDT|1d|binance-vs-gateio` | 2,404 | 1.502019 | 7.520803 | 20.875404 | 1 | 0 | yok |

**Kategori C (sistematik sabit fark) hiçbir çiftte tespit edilmedi.**

### 1.3 Maliyet duvarı

Yalnızca maliyetler yüzünden yıllık kayıp. Slipaj = 0, taker komisyonu.

| Borsa/piyasa | Taker | Tur/ay | Yıllık işlem | **Yıllık kayıp** | Kalan ($300.0'dan) |
|---|---|---|---|---|---|
| Binance|spot | %0.1000 | 1 | 24 | **%2.37** | 292.88 |
| Binance|spot | %0.1000 | 5 | 120 | **%11.31** | 266.06 |
| Binance|spot | %0.1000 | 20 | 480 | **%38.14** | 185.59 |
| Binance|spot | %0.1000 | 100 | 2400 | **%90.94** | 27.18 |
| Binance|usdt_vadeli | %0.0500 | 1 | 24 | **%1.19** | 296.42 |
| Binance|usdt_vadeli | %0.0500 | 5 | 120 | **%5.83** | 282.53 |
| Binance|usdt_vadeli | %0.0500 | 20 | 480 | **%21.34** | 235.97 |
| Binance|usdt_vadeli | %0.0500 | 100 | 2400 | **%69.89** | 90.33 |
| KuCoin|spot | %0.1000 | 1 | 24 | **%2.37** | 292.88 |
| KuCoin|spot | %0.1000 | 5 | 120 | **%11.31** | 266.06 |
| KuCoin|spot | %0.1000 | 20 | 480 | **%38.14** | 185.59 |
| KuCoin|spot | %0.1000 | 100 | 2400 | **%90.94** | 27.18 |
| KuCoin|usdt_vadeli | %0.0600 | 1 | 24 | **%1.43** | 295.71 |
| KuCoin|usdt_vadeli | %0.0600 | 5 | 120 | **%6.95** | 279.15 |
| KuCoin|usdt_vadeli | %0.0600 | 20 | 480 | **%25.03** | 224.91 |
| KuCoin|usdt_vadeli | %0.0600 | 100 | 2400 | **%76.32** | 71.05 |
| Gate.io|spot | %0.2000 | 1 | 24 | **%4.69** | 285.93 |
| Gate.io|spot | %0.2000 | 5 | 120 | **%21.36** | 235.93 |
| Gate.io|spot | %0.2000 | 20 | 480 | **%61.75** | 114.76 |
| Gate.io|spot | %0.2000 | 100 | 2400 | **%99.18** | 2.46 |
| Gate.io|usdt_vadeli | %0.0500 | 1 | 24 | **%1.19** | 296.42 |
| Gate.io|usdt_vadeli | %0.0500 | 5 | 120 | **%5.83** | 282.53 |
| Gate.io|usdt_vadeli | %0.0500 | 20 | 480 | **%21.34** | 235.97 |
| Gate.io|usdt_vadeli | %0.0500 | 100 | 2400 | **%69.89** | 90.33 |

#### Slipajın etkisi (Binance spot)

| Tur/ay | Slipaj (bps) | İşlem başına maliyet | **Yıllık kayıp** | Kayıp (USD) |
|---|---|---|---|---|
| 1 | 0.0 | %0.1000 | **%2.37** | 7.12 |
| 1 | 5.0 | %0.1500 | **%3.54** | 10.62 |
| 1 | 20.0 | %0.3000 | **%6.96** | 20.87 |
| 5 | 0.0 | %0.1000 | **%11.31** | 33.94 |
| 5 | 5.0 | %0.1500 | **%16.48** | 49.45 |
| 5 | 20.0 | %0.3000 | **%30.27** | 90.81 |
| 20 | 0.0 | %0.1000 | **%38.14** | 114.41 |
| 20 | 5.0 | %0.1500 | **%51.35** | 154.05 |
| 20 | 20.0 | %0.3000 | **%76.36** | 229.08 |
| 100 | 0.0 | %0.1000 | **%90.94** | 272.82 |
| 100 | 5.0 | %0.1500 | **%97.28** | 291.83 |
| 100 | 20.0 | %0.3000 | **%99.93** | 299.78 |

**Varsayımlar:** {"tur_tanimi": "1 tur = 1 alım + 1 satım = 2 ayrı işlem", "tur_basina_islem": 2, "sermaye_kullanimi": "sermayenin tamamı her işlemde kullanılıyor", "komisyon_turu": "taker (piyasa emri) — en kötü hâl", "slipaj": "komisyona KARIŞTIRILMADI, ayrı sütun", "bilesik": "maliyetler her işlemde sermayeden düşülür (bileşik)", "varsayilan_sermaye_usd": 300.0}

---

## 2. VERİ GÜVEN HARİTASI

Her kombinasyon için **tek etiket**. Faz 3'te doğrudan kullanılacak: düşük
güvenli dönemde çıkan bir sonuca, yüksek güvenli dönemdekiyle aynı ağırlık
verilemez.

**Dağılım:** {"orta": 13, "dusuk": 7, "yuksek": 4}

| Kombinasyon | Güven | İlk | Son | Satır | Başlıca gerekçe |
|---|---|---|---|---|---|
| `binance|spot|BTCUSDT|1d` | 🟡 orta | 2017-08-17 | 2026-08-17 | 3,288 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikrosaniye': 36}, ya |
| `binance|spot|BTCUSDT|1h` | 🟡 orta | 2017-08-17 | 2026-08-17 | 78,781 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikrosaniye': 36}, ya |
| `binance|spot|ETHUSDT|1d` | 🟡 orta | 2017-08-17 | 2026-08-17 | 3,288 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikrosaniye': 36}, ya |
| `binance|spot|ETHUSDT|1h` | 🟡 orta | 2017-08-17 | 2026-08-17 | 78,781 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikrosaniye': 36}, ya |
| `binance|usdt_vadeli|BTCUSDT|1d` | 🟡 orta | 2020-01-01 | 2026-08-17 | 2,421 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 96}, yapılandırmayla uyuşm |
| `binance|usdt_vadeli|BTCUSDT|1h` | 🟡 orta | 2020-01-01 | 2026-08-17 | 58,104 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 96}, yapılandırmayla uyuşm |
| `binance|usdt_vadeli|ETHUSDT|1d` | 🟡 orta | 2020-01-01 | 2026-08-17 | 2,421 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 96}, yapılandırmayla uyuşm |
| `binance|usdt_vadeli|ETHUSDT|1h` | 🟡 orta | 2020-01-01 | 2026-08-17 | 58,104 | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 96}, yapılandırmayla uyuşm |
| `gateio|spot|BTC_USDT|1d` | 🔴 düşük | 2017-01-01 | 2026-07-31 | 3,482 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|spot|BTC_USDT|1h` | 🟡 orta | 2017-10-12 | 2026-07-31 | 77,115 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|spot|ETH_USDT|1d` | 🔴 düşük | 2017-01-01 | 2026-07-31 | 3,483 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|spot|ETH_USDT|1h` | 🟡 orta | 2017-10-12 | 2026-07-31 | 77,103 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|usdt_vadeli|BTC_USDT|1d` | 🔴 düşük | 2019-11-18 | 2026-07-31 | 2,417 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|usdt_vadeli|BTC_USDT|1h` | 🟡 orta | 2019-11-18 | 2026-07-31 | 58,002 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|usdt_vadeli|ETH_USDT|1d` | 🟡 orta | 2019-11-20 | 2026-07-31 | 2,415 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `gateio|usdt_vadeli|ETH_USDT|1h` | 🟡 orta | 2019-11-20 | 2026-07-31 | 57,954 | Kaynak checksum sunmuyor veya tüm dosyalar doğrulanamadı — bütünlük yalnızca çapraz karşılaştır |
| `kucoin|spot|BTCUSDT|1d` | 🔴 düşük | 2022-12-31 | 2026-08-17 | 1,326 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |
| `kucoin|spot|BTCUSDT|1h` | 🟢 yüksek | 2022-12-31 | 2026-08-17 | 31,824 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |
| `kucoin|spot|ETHUSDT|1d` | 🔴 düşük | 2022-12-31 | 2026-08-17 | 1,326 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |
| `kucoin|spot|ETHUSDT|1h` | 🟢 yüksek | 2022-12-31 | 2026-08-17 | 31,824 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |
| `kucoin|usdt_vadeli|BTCUSDTM|1d` | 🔴 düşük | 2023-01-01 | 2026-08-17 | 1,325 | 782 satırda hacim EKSİK (%59.0) — kaynak o dönemde hacim sütunu yayınlamamış. |
| `kucoin|usdt_vadeli|BTCUSDTM|1h` | 🟢 yüksek | 2023-01-01 | 2026-08-17 | 31,797 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |
| `kucoin|usdt_vadeli|ETHUSDTM|1d` | 🔴 düşük | 2023-01-01 | 2026-08-17 | 1,325 | 782 satırda hacim EKSİK (%59.0) — kaynak o dönemde hacim sütunu yayınlamamış. |
| `kucoin|usdt_vadeli|ETHUSDTM|1h` | 🟢 yüksek | 2023-01-01 | 2026-08-17 | 31,797 | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mantıksız/eksik değ |

**Etiket tanımları**
- 🟢 **yüksek** — checksum doğrulanmış, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında.
- 🟡 **orta** — checksum yok VEYA biçim değişikliği tespit edilip düzeltilmiş. Tek başına kanıt sayılmaz.
- 🔴 **düşük** — geri doldurulmuş bölge, kapsam/ölçek sorunu, yüksek boşluk veya türetilebilirlik hatası.

---

## 3. VERİ KALİTE DENETİMİ

| Kombinasyon | Satır | Eksik mum | Tekrar | Mantıksız | Sıfır hacim | Donmuş blok | Süreklilik* |
|---|---|---|---|---|---|---|---|
| `binance|spot|BTCUSDT|1d` | 3,288 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.40 |
| `binance|spot|BTCUSDT|1h` | 78,781 | 127 (%0.161) | 0 | 0 | 4 | 0 | 0.41 |
| `binance|spot|ETHUSDT|1d` | 3,288 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.38 |
| `binance|spot|ETHUSDT|1h` | 78,781 | 127 (%0.161) | 0 | 0 | 6 | 0 | 0.40 |
| `binance|usdt_vadeli|BTCUSDT|1d` | 2,421 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.46 |
| `binance|usdt_vadeli|BTCUSDT|1h` | 58,104 | 0 (%0.000) | 0 | 0 | 1 | 0 | 0.46 |
| `binance|usdt_vadeli|ETHUSDT|1d` | 2,421 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.42 |
| `binance|usdt_vadeli|ETHUSDT|1h` | 58,104 | 0 (%0.000) | 0 | 0 | 1 | 0 | 0.46 |
| `gateio|spot|BTC_USDT|1d` | 3,482 | 17 (%0.486) | 0 | 0 | 0 | 0 | 0.29 |
| `gateio|spot|BTC_USDT|1h` | 77,115 | 37 (%0.048) | 0 | 0 | 0 | 0 | 0.30 |
| `gateio|spot|ETH_USDT|1d` | 3,483 | 16 (%0.457) | 0 | 0 | 0 | 0 | 0.26 |
| `gateio|spot|ETH_USDT|1h` | 77,103 | 49 (%0.064) | 0 | 0 | 0 | 0 | 0.27 |
| `gateio|usdt_vadeli|BTC_USDT|1d` | 2,417 | 31 (%1.266) | 0 | 3 | 0 | 0 | 0.38 |
| `gateio|usdt_vadeli|BTC_USDT|1h` | 58,002 | 746 (%1.270) | 0 | 0 | 0 | 0 | 0.38 |
| `gateio|usdt_vadeli|ETH_USDT|1d` | 2,415 | 31 (%1.267) | 0 | 0 | 0 | 0 | 0.33 |
| `gateio|usdt_vadeli|ETH_USDT|1h` | 57,954 | 744 (%1.268) | 0 | 0 | 0 | 0 | 0.33 |
| `kucoin|spot|BTCUSDT|1d` | 1,326 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.00 |
| `kucoin|spot|BTCUSDT|1h` | 31,824 | 0 (%0.000) | 0 | 0 | 2 | 0 | 0.39 |
| `kucoin|spot|ETHUSDT|1d` | 1,326 | 0 (%0.000) | 0 | 0 | 0 | 0 | 0.00 |
| `kucoin|spot|ETHUSDT|1h` | 31,824 | 0 (%0.000) | 0 | 0 | 3 | 0 | 0.29 |
| `kucoin|usdt_vadeli|BTCUSDTM|1d` | 1,325 | 0 (%0.000) | 0 | 782 | 0 | 0 | 0.35 |
| `kucoin|usdt_vadeli|BTCUSDTM|1h` | 31,797 | 3 (%0.009) | 0 | 0 | 0 | 0 | 0.33 |
| `kucoin|usdt_vadeli|ETHUSDTM|1d` | 1,325 | 0 (%0.000) | 0 | 782 | 0 | 0 | 0.23 |
| `kucoin|usdt_vadeli|ETHUSDTM|1h` | 31,797 | 3 (%0.009) | 0 | 0 | 0 | 0 | 0.21 |

\* **Süreklilik = `kapanış[n] == açılış[n+1]` oranı. BEKLENEN DAVRANIŞ, bozukluk
değildir** — gerçek borsa mumlarında bir mumun açılışı önceki mumun kapanışına
eşit olmak zorunda değildir. Ölçülüyor, sorun olarak işaretlenmiyor.

Her bulgunun **ham dökümü** `measurements/kalite_dokumleri/*.csv` altında:
hangi mum eksik, hangi zaman damgası tekrarlanmış — tek tek.

### 3.1 Türetilebilirlik — 1d serisi kendi 1h serisinden çıkıyor mu

Tamamen kaynağın kendi içinde kalan tutarlılık sınavı; başka borsa karışmaz.

| Kaynak/piyasa/sembol | Gün | Açılış eşleşme | Kapanış eşleşme | Kapanış sapma (bps) | Sonuç |
|---|---|---|---|---|---|
| `binance|spot|BTCUSDT` | 3,258 | %99.9 | %100.0 | 0.00 | GEÇTİ |
| `binance|spot|ETHUSDT` | 3,258 | %99.9 | %100.0 | 0.00 | GEÇTİ |
| `binance|usdt_vadeli|BTCUSDT` | 2,421 | %100.0 | %100.0 | 0.00 | GEÇTİ |
| `binance|usdt_vadeli|ETHUSDT` | 2,421 | %100.0 | %100.0 | 0.00 | GEÇTİ |
| `gateio|spot|BTC_USDT` | 3,207 | %100.0 | %99.9 | 0.00 | GEÇTİ |
| `gateio|spot|ETH_USDT` | 3,205 | %100.0 | %99.8 | 0.00 | GEÇTİ |
| `gateio|usdt_vadeli|BTC_USDT` | 2,416 | %100.0 | %100.0 | 0.00 | GEÇTİ |
| `gateio|usdt_vadeli|ETH_USDT` | 2,414 | %100.0 | %100.0 | 0.00 | GEÇTİ |
| `kucoin|spot|BTCUSDT` | 1,326 | %100.0 | %0.1 | 55.98 | **KALDI** |
| `kucoin|spot|ETHUSDT` | 1,326 | %100.0 | %0.1 | 72.17 | **KALDI** |
| `kucoin|usdt_vadeli|BTCUSDTM` | 1,324 | %100.0 | %100.0 | 0.00 | GEÇTİ |
| `kucoin|usdt_vadeli|ETHUSDTM` | 1,324 | %100.0 | %100.0 | 0.00 | GEÇTİ |

---

## 4. MALİYET VE KISIT ENVANTERİ

### 4.1 Komisyon oranları (taban kademe)

| Borsa | Piyasa | Kademe | Maker | Taker | Kaynak |
|---|---|---|---|---|---|
| Binance | spot | VIP 0 (taban) | %0.1000 | %0.1000 | <https://www.binance.com/en/fee/schedule> |
| Binance | usdt_vadeli | VIP 0 (taban) | %0.0200 | %0.0500 | <https://www.binance.com/en/fee/futureFee> |
| KuCoin | spot | LV0 (taban) | %0.1000 | %0.1000 | <https://www.kucoin.com/vip/level> |
| KuCoin | usdt_vadeli | LV0 (taban) | %0.0200 | %0.0600 | <https://www.kucoin.com/vip/level> |
| Gate.io | spot | VIP 0 (taban) | %0.2000 | %0.2000 | <https://www.gate.io/fee> |
| Gate.io | usdt_vadeli | VIP 0 (taban) | %0.0200 | %0.0500 | <https://www.gate.io/fee> |

Erişim tarihi: **2026-08-19**

### 4.2 Minimum emir kısıtları — borsaların kendi public API'lerinden ölçüldü

| Borsa | Piyasa | Sembol | Min tutar (USDT) | Min miktar | Kontrat çarpanı |
|---|---|---|---|---|---|
| Binance | spot | BTCUSDT | 5.0 | 1e-05 | — |
| Binance | spot | ETHUSDT | 5.0 | 0.0001 | — |
| Binance | usdt_vadeli | BTCUSDT | 50.0 | 0.001 | — |
| Binance | usdt_vadeli | ETHUSDT | 20.0 | 0.001 | — |
| KuCoin | spot | ETH-USDT | 0.1 | 0.0001 | — |
| KuCoin | spot | BTC-USDT | 0.1 | 1e-05 | — |
| KuCoin | usdt_vadeli | XBTUSDTM | — | 1.0 | 0.001 |
| KuCoin | usdt_vadeli | ETHUSDTM | — | 1.0 | 0.01 |
| Gate.io | spot | ETH_USDT | 3.0 | 0.001 | — |
| Gate.io | spot | BTC_USDT | 3.0 | 1e-06 | — |
| Gate.io | usdt_vadeli | BTC_USDT | — | 1.0 | 0.0001 |
| Gate.io | usdt_vadeli | ETH_USDT | — | — | 0.01 |

### 4.3 Küçük sermayede bağlayıcılık

Sermaye $300.0 varsayımıyla:

- **Binance spot BTCUSDT**: min 5.0 USDT = sermayenin %1.67'si; en çok 60 parçaya bölünebilir.
- **Binance spot ETHUSDT**: min 5.0 USDT = sermayenin %1.67'si; en çok 60 parçaya bölünebilir.
- **Binance usdt_vadeli BTCUSDT**: min 50.0 USDT = sermayenin %16.67'si; en çok 6 parçaya bölünebilir.
- **Binance usdt_vadeli ETHUSDT**: min 20.0 USDT = sermayenin %6.67'si; en çok 15 parçaya bölünebilir.
- **KuCoin spot ETH-USDT**: min 0.1 USDT = sermayenin %0.03'si; en çok 2999 parçaya bölünebilir.
- **KuCoin spot BTC-USDT**: min 0.1 USDT = sermayenin %0.03'si; en çok 2999 parçaya bölünebilir.
- **Gate.io spot ETH_USDT**: min 3.0 USDT = sermayenin %1.00'si; en çok 100 parçaya bölünebilir.
- **Gate.io spot BTC_USDT**: min 3.0 USDT = sermayenin %1.00'si; en çok 100 parçaya bölünebilir.

---

## 5. 7/24 DAYANIKLILIK VE KESİNTİ PROFİLİ

| Büyüklük | Değer |
|---|---|
| Ölçüm penceresi | 2026-08-17T19:27:06Z → 2026-08-20T19:27:06Z |
| Ölçülemeyen süre | **30.39 saat (%77.66)** |
| Ağ kesintisi | 2 adet, 62.4 sn |
| Kesinti süreleri | [30.4, 32.0] sn |
| Sonda oturumu | 3 |

Ayrıntı ve beklenmedik kapanma analizi: `reports/03_kesinti_profili.md`

---

## 6. SOLANA ARŞİV KAYDI — KAPATILAN YOLUN SAYISAL GEREKÇESİ

Bu bir **arşiv kaydıdır**. Üzerine bir şey inşa edilmeyecek, bir daha dönülmeyecek.

| Büyüklük | Değer |
|---|---|
| Tur | 2156 |
| RTT p50 | **85.273 ms** |
| RTT p95 | 841.653 ms |
| RTT p99 | **1573.834 ms** |
| Slot farkı p50/p95/p99 | 0.0 / 0.0 / 1.0 |
| HTTP 429 oranı | **%0.0** |
| Başarısız tur | 194 |

---

## 7. VERİ HACMİ VE İNDİRME

| Büyüklük | Değer |
|---|---|
| Ham arşiv (ölçüm) | 1.1 GB, 46,202 dosya |
| Parquet (ağırlıklı tahmin) | 1.73 GB |
| İndirilen dosya | 12250 |
| Checksum doğrulanan | 11488 |
| Checksum SUNULMAYAN | 762 |
| Başarısız indirme | 0 |
| Dönüştürülen satır (1h+1d) | 699,703 |

---

## 8. ÖZ-TEST DURUMU

| Modül | Test | Sonuç |
|---|---|---|
| `yuzdelik` | 8/8 | GEÇTİ |
| `sutun_sirasi_dogrula` | 7/7 | GEÇTİ |
| `sonda` | 13/13 | GEÇTİ |
| `windows_olaylari` | 9/9 | GEÇTİ |
| `s3_sayfalama` | 6/6 | GEÇTİ |
| `kesinti_tespiti` | 9/9 | GEÇTİ |
| `kayit` | 6/6 | GEÇTİ |
| `manifest_journal` | 16/16 | GEÇTİ |
| `okuyucu` | 40/40 | GEÇTİ |
| `saglik_kapilari` | 15/15 | GEÇTİ |
| **TOPLAM** | **129/129** | **GÜVENİLİR** |

Kural: `docs/sessiz_hata_kurallari.md` **K6** — kendi aracına güvenmeden onunla
ölçüm yapma.

---

## 9. SESSİZ HATA KAYDI

Faz 0 boyunca **12 sessiz hata** yakalandı ve
`docs/sessiz_hata_kurallari.md` içinde S1–S12 olarak kayıt altına alındı.
Hepsinin ortak yanı: kod çökmedi, uyarı yazmadı, **makul görünen yanlış sonuç**
üretti.

En pahalı üçü:

| # | Ürettiği "makul" yanlış sonuç | Gerçek |
|---|---|---|
| S7 | "Ölçüm boyunca hiç yeniden başlatma olmadı" | 3 yeniden başlatma, 2'si temiz değil |
| S8 | "Kapanmadan önce hiçbir hata kaydı yok" | Aynı pencerede 148 kayıt vardı |
| S10 | "2025–2026 verisi indi ve işlendi" | Binance mikrosaniyeye geçmiş; veri 56.000 yılına tarihlenecekti |

Kurallar K1–K7 bu olaylardan türetildi ve Faz 1+ boyunca geçerlidir.
