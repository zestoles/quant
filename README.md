> **English readers:** see **[README_EN.md](README_EN.md)** — an honest
> summary of what this repository is (a research record of ~1,200 mostly
> failed experiments, plus two backtest bugs that manufactured fake profit).
> **This is not a profitable trading bot. Do not run it with real money.**

> ## ⚠️ BU DOSYA TARİHSEL KAYITTIR (Faz 0)
>
> Aşağıdaki metin Faz 0 dönemini anlatır ve **artık güncel değildir**.
> Özellikle "bu depoda trading mantığı yoktur ve olmayacaktır" cümlesi
> geçersizdir: `src/quant/strateji/`, `faz5/`, `faz6/` ve emir adaptörü
> mevcuttur.
>
> **Güncel ve bağlayıcı durum:** [`docs/GECERLI_DURUM.md`](docs/GECERLI_DURUM.md)

---

# quant-faz0

Otomatik trading **araştırma** sistemi.

> **Nereden başlamalı:** [`docs/DURUM.md`](docs/DURUM.md) — devir
> dokümanı. Projenin nerede olduğunu, hangi veriyle ne yapılabileceğini
> ve hangi dosyaların hangi sırayla okunacağını tek sayfada anlatır.

## ⚠️ VERİ YENİDEN DAĞITILMAZ

Adım 2 araştırması, kullanılan beş veri arşivinin **hiçbirinin** arşivin yanında
açık bir lisans veya kullanım şartı yayınlamadığını tespit etti
([reports/01_veri_kaynaklari.md](reports/01_veri_kaynaklari.md) §7). Hiçbir
kaynağın kullanım şartlarını karşıladığımız **doğrulanmış değildir**.

Bu yüzden kural:

> **İndirilen piyasa verisi yeniden dağıtılmaz.** Yalnızca bu makinede yerel
> araştırma için kullanılır. Proje ileride paylaşılırsa **yalnızca kod paylaşılır,
> veri paylaşılmaz.**

Bu, `.gitignore` ile teknik olarak da uygulanır: `data/raw/` ve `data/processed/`
git'e hiçbir zaman girmez. Kural `config/config.yaml` içinde
`veri.yeniden_dagitim.izin: false` olarak da kayıtlıdır.

`LICENSES.md` yalnızca **yazılım bağımlılıklarının** lisanslarını listeler; veri
lisanslarını kapsamaz çünkü yayınlanmış bir veri lisansı yoktur.

---

## Bu proje ne DEĞİL

Bu depoda trading mantığı **yoktur ve olmayacaktır**. Sinyal, strateji, gösterge,
emir gönderme, portföy yönetimi bu fazın kapsamı dışındadır. Hiçbir işlem yapılmaz,
hiçbir borsa hesabına bağlanılmaz, hiçbir API anahtarı istenmez veya saklanmaz.

Kullanılan tüm veri kaynakları **herkese açık ve kimlik doğrulaması gerektirmeyen**
uçlardır.

## Bu proje ne

Faz 0'ın tek amacı **sağlam bir temel kurmak ve ölçmek**:

1. Tekrarlanabilir bir proje iskeleti (yapılandırma, loglama, kaynak künyesi)
2. Uzun geçmişli, doğrulanmış piyasa verisi (toplu arşivlerden, parquet olarak)
3. Verinin gerçekte ne kadar temiz olduğunun dürüst bir denetimi
4. İşlem maliyetleri ve borsa kısıtlarının envanteri
5. Bu makinenin 7/24 çalışmaya ne kadar uygun olduğunun 72 saatlik ölçümü
6. Kapatılmış bir yolun (zincir üstü latency-kritik) kendi rakamlarımızla arşive alınması

Çıktı **rakamlardır**, tavsiye değil. Yorumu kullanıcı yapar.

---

## Hızlı başlangıç

```bash
git clone <depo> C:\quant
cd C:\quant
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe scripts\00_temel_dogrula.py
```

Son komut 5/5 kontrolü `GEÇTİ` olarak raporlamalıdır. Etmiyorsa devam etme.

Ortamı **birebir** yeniden kurmak için (geçişli bağımlılıklar dâhil):

```bash
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

---

## Klasör düzeni

| Klasör | İçerik | Git'te? |
|---|---|---|
| `config/` | `config.yaml` — **tek** parametre kaynağı | ✅ |
| `src/quant/` | Ortak kütüphane: yapılandırma, loglama, künye, kayıt | ✅ |
| `scripts/` | Çalıştırılabilir adımlar (numaralı, sırayla) | ✅ |
| `data/raw/` | Borsalardan indirilen ham arşivler (zip/csv). **Dönüşümden sonra silinmez** — parquet bozulursa yeniden türetmek için saklanır. | ❌ (GB) |
| `data/processed/` | Doğrulanmış, parquet'e çevrilmiş veri | ❌ (GB) |
| `measurements/` | Ölçümlerin **ham** çıktıları (JSONL/JSON/CSV) | ✅ |
| `reports/` | İnsan okuyacak markdown raporlar + grafikler | ✅ |
| `logs/` | Çalıştırma logları, dönen dosyalar | ❌ |
| `notes/` | Araştırma notları, kaynak dökümleri | ✅ |

`data/` ve `logs/` git'e girmez; boyutları büyüktür ve yeniden üretilebilirler.
Tekrarlanabilirliği git değil, **manifest + künye dosyaları** sağlar (aşağıya bak).

---

## İki temel mekanizma

### 1. Kaynak künyesi (`<dosya>.meta.json`)

Üretilen **her** çıktı dosyasının yanına bir `.meta.json` yazılır. İçinde:

- dosyayı üreten script ve tam komut satırı
- git commit'i ve çalışma ağacının temiz olup olmadığı
- **kullanılan yapılandırmanın tam kopyası**
- üretim anı (UTC)
- Python sürümü, platform, paket sürümleri
- girdi dosyalarının sha256'ları
- çıktı dosyasının sha256'sı ve boyutu

Yani hiçbir çıktı dosyası "nereden geldiği belirsiz" olamaz. Aylar sonra bir
sayıya bakıp "bu hangi ayarlarla üretilmişti?" diye sorman gerekmez.

Uygulama: [`src/quant/provenance.py`](src/quant/provenance.py)

### 2. Öldürülmeye dayanıklı ölçüm kaydı

Ölçümler append-only JSONL'e yazılır ve **her satırdan sonra `os.fsync`** çağrılır.
Satır işletim sistemi tamponunda değil, fiilen disktedir. Süreç bir sonraki anda
öldürülse bile yazılmış hiçbir satır kaybolmaz. Yeniden başlatıldığında dosya
silinmez; sonuna eklenir ve her satır kendi `oturum_id`sini taşır, böylece
kesintinin tam olarak nerede olduğu sonradan görülür.

Bu davranış iddia değil, **test edilmiştir**: `scripts/00_temel_dogrula.py`
gerçek bir alt süreci `kill` ile öldürür ve dosyanın bütünlüğünü doğrular.

Uygulama: [`src/quant/kayit.py`](src/quant/kayit.py)

---

## Yapılandırma

Kodun içinde sabit parametre değeri **yoktur**. Değiştirmek istediğin her şey
`config/config.yaml` içindedir: borsa listesi, semboller, zaman dilimleri,
ölçüm aralıkları, kalite eşikleri, maliyet senaryoları.

Başka bir yapılandırma dosyası kullanmak için:

```bash
set QUANT_CONFIG=C:\quant\config\deneme.yaml
```

Tüm zaman damgaları **UTC**'dir. Yerel saat hiçbir yerde kullanılmaz.

---

## Scriptler

Numara sırasıyla çalıştırılır.

| Script | Ne yapar | Durum |
|---|---|---|
| `00_temel_dogrula.py` | Altyapının çalıştığını fiilen test eder | ✅ hazır |
| `01_lisans_listesi.py` | `LICENSES.md` üretir | ✅ hazır |
| `05_veri_kaynagi_arastirmasi.py` | Toplu veri arşivi araştırması → `reports/01_veri_kaynaklari.md` | ✅ hazır |
| `02_parquet_turu_testi.py` | Parquet uyumluluk kapısı (9/9) | ✅ hazır |
| `06_boyut_tahmini.py` | İndirme boyutu tahmini → `reports/02_boyut_tahmini.md` | ✅ hazır |
| *(Adım 3)* | Arşiv indirme + parquet dönüşümü + çapraz doğrulama | ⏳ |
| *(Adım 4)* | Veri kalite denetimi → `reports/02_data_quality.md` | ⏳ |
| *(Adım 5)* | Maliyet envanteri + maliyet duvarı → `reports/03_cost_inventory.md` | ⏳ |
| `03_dayaniklilik_sondasi.py` | 72 saatlik dayanıklılık ölçümü | 🔄 çalışıyor |
| `04_solana_arsiv_sondasi.py` | 6 saatlik Solana arşiv kaydı | ✅ tamamlandı |
| *(Adım 8)* | Nihai rapor → `reports/00_final_report.md` | ⏳ |

---

## Lisanslar

Tüm bağımlılıkların lisansları [`LICENSES.md`](LICENSES.md) dosyasında listelidir;
`scripts/01_lisans_listesi.py` ile yeniden üretilir.
