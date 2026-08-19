# DURUM — devir dokümanı

**Son güncelleme:** 2026-08-19 · **Faz 0 kapandı, Faz 1 başlamadı.**

Bu dosya bir **harita**dır, ansiklopedi değil. Detay diğer dosyalarda; buradan
oraya gidilir.

---

## 1. Proje nedir, hangi yol neden kapatıldı

Uzun vadeli bir **otomatik trading araştırma sistemi** kuruluyor. Faz 0'ın amacı
para kazanmak değil, **sağlam bir temel kurmak ve ölçmek**ti: tekrarlanabilir
altyapı, doğrulanmış geçmiş veri, verinin gerçekte ne kadar temiz olduğu, işlem
maliyetleri ve bu makinenin 7/24 çalışmaya ne kadar uygun olduğu. Proje başında
**zincir üstü latency-kritik stratejiler** (MEV, arbitraj vb.) değerlendirilmiş
ve ücretsiz altyapıyla uygulanamaz bulunmuştu; bu karar Faz 0'da kendi
rakamlarımızla kayda geçirildi — public Solana RPC ucuna 6 saatlik ölçümde
gidiş-dönüş süresi **p50 85 ms, p99 1.574 ms** çıktı, yani rekabetin
milisaniyelerle ölçüldüğü bir alanda bu makineyle yarışmak mümkün değil. **Bu
yol kapalıdır ve üzerine bir şey inşa edilmeyecektir** (ayrıntı:
`reports/00_faz0_kapanis_raporu.md` §6).

---

## 2. Faz 0'ın cevabı

> **BTCUSDT ve ETHUSDT** için, **Binance** birincil kaynağında, **1h ve 1d**
> zaman dilimlerinde, **spot: 2017-08-17 → 2026-08-17**, **usdt_vadeli:
> 2020-01-01 → 2026-08-17** aralığında araştırma yapılabilir. Güven etiketi
> **orta** — veri checksum ile doğrulanmış ve eksik mumu yok, ancak kaynak
> biçimini iki kez duyurmadan değiştirdiği için (S10, S11) tek başına kanıt
> sayılmaz; iki bağımsız kaynakla **0,51–1,56 bps** medyan sapmayla çapraz
> doğrulanmıştır.
>
> Hiçbir çekincesi olmayan (**yüksek**) alt küme daha dardır:
> **2023-01-01 → 2026-08-17**, 4 kombinasyon (KuCoin 1h).

**Faz 2 ve Faz 3'ün çalışma alanı bu cümledir.**

Güven haritası (24 kombinasyon): **4 yüksek · 13 orta · 7 düşük**.
Tam tablo → `reports/00_faz0_kapanis_raporu.md` §2 ·
makinece okunabilir → `measurements/15_guven_haritasi.json`

Bilinmesi gereken üç çekince:
- **KuCoin spot 1d kapanışı bozuk** — kendi 1h verisinden türetilenle 1.326
  günün yalnızca 1'inde tutuyor (medyan sapma 56–72 bps). Gün sınırı farkı
  değil; açılış 00:00 UTC'de birebir tutuyor. **1d için KuCoin kullanılmaz.**
- **Gate.io spot 1d, 2017-10-12 öncesi geri doldurulmuş** — farklı üretim
  hattı. `geri_doldurulmus` sütunuyla işaretli, silinmedi.
- **Gate.io checksum sunmuyor** — 762 dosya doğrulanmadı; `kaynak_checksum_dogrulandi`
  sütunu `false`.

---

## 3. Üç temel sayı

| Ne | Değer | Kaynak |
|---|---|---|
| **Medyan kesintisiz çalışma** | **4,32 saat** (p75 8,95 · maks 39,92 · 45 günde 6 beklenmedik kapanma · 0 uyku olayı) | `reports/03_kesinti_profili.md` |
| **Kaynaklar arası sapma** | binance↔gateio **1,06–1,56 bps** medyan; **sistematik sabit fark hiçbir çiftte yok** | `reports/00_faz0_kapanis_raporu.md` §1.2 |
| **Maliyet duvarı** | Binance spot %0,1 taker → 1 tur/ay **%2,37/yıl**, 100 tur/ay **%90,94/yıl** · Binance vadeli %0,05 → %1,19 / %69,89 · Gate.io spot %0,2 → %4,69 / **%99,18** | `reports/00_faz0_kapanis_raporu.md` §1.3 |

Medyan çalışma süresi bir istatistik değil, **bağlayıcı tasarım kısıtıdır** →
`docs/tasarim_kisitlari.md` **TK-1**.

---

## 4. Kurulu altyapının haritası

### Kütüphane — `src/quant/`

| Modül | Ne yapar |
|---|---|
| `config.py` | `config/config.yaml`'ı okur, yolları çözer. **Kodda sabit parametre yok.** |
| `logging_setup.py` | UTC zaman damgalı, seviyeli, dönen dosyaya yazan loglama |
| `provenance.py` | Kaynak künyesi: her çıktının yanına `.meta.json` + atomik yazma |
| `kayit.py` | Append-only JSONL, her satırda `fsync` — öldürülmeye dayanıklı |
| `dogrulama.py` | Bilinen cevaplı öz-test çatısı (K6) + `yuzdelik()` |
| `sonda.py` | Ağ sondaları: DNS, TCP (adres ailesi açık), HTTP; hız sınırı yönetimi |
| `windows_olaylari.py` | Windows olay günlüğü + genel PowerShell köprüsü |
| `indirici.py` | Manifest + journal + `.part` + mutabakat; eş zamanlı, kesintiye dayanıklı |
| `is_listesi.py` | Kaynak başına URL deseni ve tarih aralığı — tek yerde |
| `okuyucu.py` | Üç kaynağı **kanonik şemaya** çevirir; biçim dosya bazında tespit edilir |
| `saglik.py` | Otomatik kapılar: kapsam, ölçek/hassasiyet sıçraması, geri doldurma |
| `guven.py` | Güven etiketi üretimi (yüksek/orta/düşük) |

### Scriptler — `scripts/` (numara sırasıyla)

| Script | Üretir |
|---|---|
| `00_temel_dogrula.py` | Altyapının çalıştığını **fiilen** test eder (5/5) |
| `01_lisans_listesi.py` | `LICENSES.md` |
| `02_parquet_turu_testi.py` | Parquet uyumluluk kapısı (9/9) |
| `05_veri_kaynagi_arastirmasi.py` | `reports/01_veri_kaynaklari.md` |
| `06_boyut_tahmini.py` | `reports/02_boyut_tahmini.md` |
| `03_dayaniklilik_sondasi.py` | 72 saatlik ölçüm → `measurements/03_*` |
| `04_solana_arsiv_sondasi.py` | Solana arşiv kaydı (tamamlandı, kapandı) |
| `07_kesinti_adli_analiz.py` | `reports/03_kesinti_profili.md` |
| `08_modul_oz_testleri.py` | **129/129** — K6 kapısı; 1 dönerse ölçüm yapma |
| `09_veri_indir.py` | `data/raw/` + `manifest.json` |
| `10_indirme_kesinti_testi.py` | Kabul kriteri: öldür/yeniden başlat (15/15) |
| `11_parquet_donustur.py` | `data/processed/*.parquet` + künyeler |
| `12_capraz_dogrulama.py` | Sapma dağılımı, üç kategori |
| `13_kalite_denetimi.py` | `measurements/kalite_dokumleri/*.csv` (ham dökümler) |
| `14_maliyet_envanteri.py` | Komisyon/minimum envanteri + maliyet duvarı |
| `15_nihai_rapor.py` | `reports/00_faz0_kapanis_raporu.md` + güven haritası |

### Veri

`data/raw/` 64 MB, 12.250 dosya (11.488 checksum doğrulanmış) ·
`data/processed/` 24 parquet, 1h+1d · **1m ve 5m henüz indirilmedi.**
Veri git'e girmez → **TK-3**.

---

## 5. Kurallar ve kısıtlar — içeriği burada tekrarlanmaz

| Ne | Nerede |
|---|---|
| **K1–K7** — sessiz hata kuralları | `docs/sessiz_hata_kurallari.md` |
| **S1–S12** — yaşanmış sessiz hatalar | aynı dosya, "YAŞANMIŞ SESSİZ HATALAR" |
| **TK-1..TK-3** — tasarım kısıtları | `docs/tasarim_kisitlari.md` |

Bir modül yazmadan önce `sessiz_hata_kurallari.md` okunur. **K6 zorunludur:**
kendi aracına güvenmeden onunla ölçüm yapma. **K7:** bir kaynağı bir kez
doğrulamak, tüm geçmişini doğrulamak değildir.

---

## 6. Açık kalan kararlar ve neden açık oldukları

| Karar | Neden açık |
|---|---|
| **Sondanın otomatik başlatılması** | Kullanıcı, sebebi bilinmeyen bir sorunun (beklenmedik kapanmalar) üstünü örtmemek için erteledi. **72 saatlik pencere dolunca Windows zamanlanmış görevine geçilecek** — gerekçe TK-1: kalıcı sistem de bu makinede otomatik ayağa kalkmak zorunda. Bu bir ölçüm kolaylığı değil, tasarım gereksinimi. |
| **Beklenmedik kapanmaların kök nedeni** | İşletim sistemi günlüklerinden çıkarılamıyor. `BugcheckCode=0` + çökme dökümü yok + batarya yok → ani güç kaybı en tutarlı açıklama ama **kanıtlanmadı**. Harici güç kaydedici gerekir. |
| **1m / 5m verisi** | İndirilmedi. Karar: araştırma 1h/1d üzerinde yürüyecek, 1m **Faz 4 arşivi**. İhtiyaç doğduğunda `09_veri_indir.py --zaman-dilimi 1m 5m`. |
| **Bybit / OKX** | 🔖 **Faz 4 dolum/kayma modellemesi için tick kaynağı** olarak işaretlendi. Yalnızca ham işlem yayınlıyorlar; mum üretmek kendi toplama varsayımlarımızı veriye sokar. |
| **Veri lisansı** | Beş kaynağın **hiçbiri** arşivin yanında lisans/kullanım şartı yayınlamıyor. Hiçbirinin şartlarını karşıladığımız doğrulanmadı → **veri yeniden dağıtılmaz** (TK-3). Faz 1'de netleşecek. |

---

## 7. Faz 1'de verilecek kararlar

1. **Framework seçimi** — backtest/araştırma altyapısı. Seçim, TK-1 (süreç her
   an ölebilir) ve mevcut kanonik parquet şemasıyla uyumlu olmalı. Adayların
   K6 disiplinine izin verip vermediği (deterministik, test edilebilir) belirleyici.
2. **Lisans sonucu** — projenin kendi lisansı ve veri kullanımının hukuki
   çerçevesi. Faz 0 tespiti: veri yeniden dağıtılamaz, yalnızca kod paylaşılır.

Faz 1'e girerken elde olan: çalışma alanı cümlesi (§2), güven haritası, üç
temel sayı (§3), ve K1–K7 + TK-1..TK-3 disiplini.

---

## 8. Bir sonraki oturumun okuma sırası

1. **`docs/DURUM.md`** — bu dosya (harita)
2. **`reports/00_faz0_kapanis_raporu.md`** — Faz 0'ın tüm sayıları, güven haritası
3. **`docs/sessiz_hata_kurallari.md`** — K1–K7 ve S1–S12; yeni kod yazmadan önce
4. **`docs/tasarim_kisitlari.md`** — TK-1..TK-3; bileşen tasarlamadan önce
5. **`config/config.yaml`** — tek parametre kaynağı, kaynak kararı burada
6. *(gerekirse)* `reports/01_veri_kaynaklari.md` — kaynakların biçim tuzakları
7. *(gerekirse)* `reports/03_kesinti_profili.md` — makine davranışı ayrıntısı

### İlk çalıştırılacak komut

```bash
.venv\Scripts\python.exe scripts\08_modul_oz_testleri.py
```

**129/129 dönmezse hiçbir ölçüme güvenme.** Çıkış kodu 1 ise önce o modül
onarılır (K6).

### Sonda durumu

72 saatlik ölçüm penceresi: `2026-08-17T19:27:06Z → 2026-08-20T19:27:06Z`.
Sonda oturum kapanışlarında ölüyor; her oturumda elle başlatılıyor:

```bash
.venv\Scripts\python.exe scripts\03_dayaniklilik_sondasi.py
```

Pencerenin dolup dolmadığını tek komutla görmek için:

```bash
.venv\Scripts\python.exe scripts\16_pencere_durumu.py
```
