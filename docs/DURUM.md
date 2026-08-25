> ## ⚠️ BU DOSYA TARİHSEL KAYITTIR (2026-08-20)
>
> Aşağıdaki "PROJE DURDURULDU / REPO KİLİDİ" kararı **aşılmıştır**: 24–26
> Ağustos 2026'da Campaign 4–8 koştu, iki motor donduruldu ve forward kanıt
> toplama başladı. Bu dosya Faz 0–3 için hâlâ iyi bir haritadır.
>
> **Güncel ve bağlayıcı durum:** [`GECERLI_DURUM.md`](GECERLI_DURUM.md)

---

# DURUM — devir dokümanı

## 🔒 PROJE DURDURULDU — 2026-08-20

**Bu proje resmen durduruldu ve bu haliyle canlıya geçmiyor.** Karar,
gerekçe, dört ailenin özeti, toplam deneme sayısı ve bağlayıcı kayıt
`docs/PROJE_KURALLARI.md` **§6.1**'dedir — bu dosya (DURUM.md) yalnızca
haritadır, bağlayıcı olan §6.1'dir. Açık kalan (kapatılmamış) kapılar için
aşağıda **§7h**.

**Bu bir başarısızlık değil bir sonuçtur:** proje hiçbir aşamada gerçek
sermaye riske girmeden, önceden sabitlenmiş eşiklerle (K9 — hiçbiri sonuç
görüldükten sonra gevşetilmedi) 1132 deneme ve üç doğrulama turuyla
(iki tam Faz 3 turu + bir kesin ön-eleme) bu sonuca ulaştı.

**REPO KİLİDİ:** Bu kayıttan sonra hiçbir yeni parametre araması, hiçbir
eşik gevşetmesi yapılmaz. Ayrıntı `PROJE_KURALLARI.md` §6.1 son paragraf.

---

**Son güncelleme:** 2026-08-20 · **PROJE DURDURULDU.** Faz 0-2 kapandı,
Faz 3 kapandı (durduruldu) — dört ailenin dördü de hem uzun hem kısa
yönüyle (ölçüldüğü kadarıyla) tükendi.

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
| `nautilus_koprusu.py` | **(Faz 1)** Kanonik parquet → NautilusTrader `Bar`. Biçim dosya bazında tespit edilir (K7); S14/S15 tuzakları burada kayıtlı |
| `arastirma/olcut.py` | **(Faz 2)** Ölçütler (Sharpe, MaxDD, tur, tek-işlem payı) **+ DENEME DEFTERİ**: jeton olmadan hiçbir deneme çalışmaz |
| `arastirma/veri_erisimi.py` | **(Faz 2)** Çalışma alanı cümlesini **koda gömer**; kapsam dışı istek `KapsamHatasi` |
| `strateji/tanim.py` | **(Faz 2)** Sözleşme: `BarSerisi`, `ParametreUzayi` (katı), `Strateji` (`durum` / `pozisyon`) |
| `strateji/gostergeler.py` | **(Faz 2)** SMA/EMA/ATR/Donchian + `kaydir()` — nedensellik köprüsü |
| `strateji/aileler/trend_takibi.py` | **(Faz 2)** Üç varyant; hepsi tek kaydırma noktasından geçer |
| `strateji/sarmalayici.py` | **(Faz 2)** NautilusTrader kabuğu; `durum` kullanır (bir bar kayması olmasın) |
| `strateji/aileler/kointegrasyon.py` | **(Faz 2)** Kayan pencere OLS hedge oranı + z-skoru rotasyonu; sızıntı riski modül dokümanında |
| `strateji/aileler/kesitsel_momentum.py` | **(Faz 2)** Göreli getiri + histerezis; pencere **gün** cinsinden (zaman diliminden bağımsız hipotez) |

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
| `08_modul_oz_testleri.py` | **171/171** — K6 kapısı; 1 dönerse ölçüm yapma |
| `09_veri_indir.py` | `data/raw/` + `manifest.json` |
| `10_indirme_kesinti_testi.py` | Kabul kriteri: öldür/yeniden başlat (15/15) |
| `11_parquet_donustur.py` | `data/processed/*.parquet` + künyeler |
| `12_capraz_dogrulama.py` | Sapma dağılımı, üç kategori |
| `13_kalite_denetimi.py` | `measurements/kalite_dokumleri/*.csv` (ham dökümler) |
| `14_maliyet_envanteri.py` | Komisyon/minimum envanteri + maliyet duvarı |
| `15_nihai_rapor.py` | `reports/00_faz0_kapanis_raporu.md` + güven haritası |
| `16_pencere_durumu.py` | 72 saatlik ölçüm penceresi durumu (tek komut) |
| `17_nautilus_katalog_yukle.py` | **(Faz 1)** Kanonik parquet → `ParquetDataCatalog` (4 spot kombinasyon) |
| `18_tk1_kurtarma_testi.py` | **(Faz 1)** TK-1 kabul testi: Cache→Memurai→AOF zinciri ani ölümde. **Yönetici hakkı ister**; yetkisizse çıkış 2 ("test edilemedi" ≠ "geçti") |
| `19_strateji_kesif.py` | **(Faz 2)** Aile keşif taraması + `reports/05_faz2_strateji_secimi.md`. Aşamalı, TK-1 uyumlu (`--sadece-rapor`) |
| `20_strateji_sozlesme_testi.py` | **(Faz 2)** **170/170** — strateji katmanı K6 kapısı: ölçütler, deneme sayacı, sızıntı, sarmalayıcı eşdeğerliği, çift/kointegrasyon |
| `21_kointegrasyon_kesif.py` | **(Faz 2)** Aile #2 keşfi + `reports/06_faz2_kointegrasyon.md` |
| `22_aile3_on_kosul.py` | **(Faz 2)** Momentum ↔ kointegrasyon örtüşmesi + `reports/07_aile3_on_kosul.md` |
| `23_kesitsel_momentum_kesif.py` | **(Faz 2)** Aile #3 keşfi (iki bölge ayrı) + `reports/08_faz2_kesitsel_momentum.md` |

### Veri

`data/raw/` 64 MB, 12.250 dosya (11.488 checksum doğrulanmış) ·
`data/processed/` 24 parquet, 1h+1d · **1m ve 5m henüz indirilmedi.**
Veri git'e girmez → **TK-3**.

---

## 5. Kurallar ve kısıtlar — içeriği burada tekrarlanmaz

| Ne | Nerede |
|---|---|
| **K1–K9** — sessiz hata kuralları | `docs/sessiz_hata_kurallari.md` |
| **S1–S21** — yaşanmış sessiz hatalar | aynı dosya, "YAŞANMIŞ SESSİZ HATALAR" |
| **TK-1..TK-5** — tasarım kısıtları | `docs/tasarim_kisitlari.md` |
| **Karar gerekçeleri** — sermaye, faz sırası, Faz 3 eşikleri, durdurma şartları | `docs/PROJE_KURALLARI.md` |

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

## 7. Faz 1 kararları — VERİLDİ (2026-08-20)

### 7.1 Framework: **NautilusTrader** (v1.231.0)

Tam karşılaştırma → `reports/04_framework_karsilastirma.md` (Freqtrade,
NautilusTrader, Hummingbot, kendi çekirdek — 9 kriter, kaynak+tarihli).

**Gerekçe:** TK-1 bu projenin en pahalı başarısızlık modu. Süreç medyan
4,32 saatte bir uyarısız ölüyor ve **tek resmi/belgeli reconciliation
sözleşmesi** NautilusTrader'da. Bu, diğer sekiz kriterin toplamından ağır
bastı: kurtarma zayıfsa geri kalan her şey (maliyet modeli, K6 uyumu,
bakım) bir gün gerçek parayla test edilirken yarı yolda bırakabilir.
Windows + Python 3.14 için hazır `cp314` wheel doğrulandı — Rust derleme
riski yok.

**Lisans: LGPL-3.0-or-later — engel yok.** Lisans metninin kendisi
(Bölüm 0) `Strategy` alt sınıflamasını *"a mode of using an interface"*
sayıp kodu **"Application"** olarak tanımlıyor; Bölüm 4, Combined Work
dağıtımında uygulamanın kendi kaynağının paylaşılmasını şart koşmuyor.
Freqtrade'in GPL-3.0'daki çözülmemiş "combined work" riskinin karşılığı
burada yok. → **TK-4**: yine de paylaşımdan önce gerçek hukuki teyit.

**Kabul edilen risk:** parquet → `Bar` wrangler dönüşümü S10/S11 sınıfı
sessiz format hatası yüzeyi açıyor. Körü körüne kabul edilmedi —
`nautilus_koprusu.py` biçimi her dosyada tespit eder (K7) ve 36 K6 testiyle
sınanır (sentetik bilinen-cevap + biçim sapması reddi + gerçek kanonik
veriyle satır satır round-trip).

### 7.2 Durum kalıcılığı: **Memurai** (Windows native Redis, v4.1.2)

NautilusTrader Cache kalıcılığı bu sürümde **yalnızca Redis** destekliyor
(araştırma raporundaki "Postgres de var" bilgisi yanlış çıktı → **S16**).
Docker+konteyner yerine Memurai seçildi — **gerekçe TK-1**: otomatik
başlatmada Docker iki katman (Desktop → container), Memurai tek katman
(Windows servisi); uyarısız kapanma sonrası daha az arıza noktası.
Lisans teyidi yapılmadı → **TK-5**.

**Varsayılan ayar TK-1'i KARŞILAMIYORDU** (→ S17 eki): AOF kapalıydı,
diskte hiç kalıcılık dosyası yoktu, servis kurtarma eylemi tanımsızdı.
İkisi de açıkça yapılandırıldı. Doğrulanan sayılar:

| Ne | Sonuç |
|---|---|
| Ani ölümde (sert `Stop-Process -Force`) veri | **Birebir sağ çıktı** (AOF `everysec`) |
| Otomatik kurtarma süresi | **5,6 sn** ilk çökmede · **10,7 sn** aynı gün ikinci çökmede |
| Rutin kapı koruması | `08_..._oz_testleri.py` → `kalicilik_yapilandirmasi` 6/6 |
| **Ani ölüm kabul testi** | **`18_tk1_kurtarma_testi.py` → 9/9 GEÇTİ** (2026-08-20T08:26Z, yönetici oturumda) |

**Kabul testi 9/9 geçti** — Cache→Memurai→AOF zinciri ani ölümden sağ çıktı,
emir kimliği/miktarı/yönü birebir geri yüklendi
(`measurements/18_tk1_kurtarma_testi.json`).

> **Dikkat — kurtarma süresi sabit değil, artıyor.** İki ölçüm arasındaki
> fark (5,6 → 10,7 sn) tesadüf değil: `sc.exe failure` yapılandırması
> `restart/5000 → restart/10000 → restart/30000` ve `reset= 86400`. Yani
> **aynı gün içindeki** her çökmede gecikme büyüyor ve **üçüncüden
> sonrası için tanımlı eylem yok** — dördüncü bir süreç çökmesi servisi
> ölü bırakır (sayaç ancak 24 saat çökmesiz geçtikten sonra sıfırlanır).
> Makine yeniden başlatmaları bu sayacı etkilemez (`StartType: Automatic`
> ayrı yoldur), ama süreç düzeyinde tekrarlayan bir çökme senaryosu
> **Faz 5 öncesi yeniden ele alınmalıdır.** Şimdilik kapsam dışı, ama
> bilinerek bırakıldı.

### 7.3 Veri entegrasyonu

4 spot kombinasyon `ParquetDataCatalog`'a yüklendi (BTCUSDT/ETHUSDT ×
1h/1d) — §2'deki çalışma alanı cümlesiyle **sınırlı**. `usdt_vadeli`
bilerek dışarıda: `CryptoPerpetual` tanımı (margin/funding) bu iş
paketinin kapsamında değil, K6 testi de yalnızca spot içeriyor.

### 7.4 Kapsam sınırı — dürüstlük kaydı

Kanıtlanan, durumun **kalıcılığıdır**. NautilusTrader'ın borsa tarafıyla
yaptığı **mutabakat** (yerel durum ↔ borsadaki gerçek emir/pozisyon)
kanıtlanmadı — canlı borsa bağlantısı gerektirir, **Faz 5/6 kapsamındadır**.
Burada kanıtlanan, mutabakatın üzerine kurulacağı zeminin (yeniden
başlangıçta yerel durumun var olması) sağlam olduğu.

---

## 7b. Faz 2 — aile #1 (trend takibi) ELENDİ · 2026-08-20

**Sonuç: al-tut'u geçemedi. 204 deneme. Faz 3'e önerilen bölge yok.**

Rapor: `reports/05_faz2_strateji_secimi.md` ·
deneme defteri: `measurements/19_kesif_journal.jsonl`

| Veri | AL-TUT Sharpe | En iyi strateji noktası | Fark |
|---|---|---|---|
| BTCUSDT\|1d | 0,788 | 0,784 | **−0,004** |
| BTCUSDT\|1h | 0,779 | 0,658 | **−0,121** |
| ETHUSDT\|1d | 0,675 | 0,672 | **−0,003** |
| ETHUSDT\|1h | 0,677 | 0,585 | **−0,092** |

Üç varyant (MA kesişimi · Donchian kırılımı · MA+ATR stop). Ham Sharpe'lar
pozitifti (~0,67) ve tablolar umut verici görünüyordu — ama aynı dönemde
BTC 14 kat yükselmişti. Maksimum düşüş de azalmıyor (%83,2, al-tut ile
aynı), oysa trend takibinin asıl iddiası budur.

**Genel ders → `docs/sessiz_hata_kurallari.md` K8:** bir sonuç, "hiçbir şey
yapmama" ile yan yana konmadan yorumlanmaz.

**Kapsam:** "trend takibi işe yaramaz" DEĞİL. Ölçülen: bu aile, **yalnızca
uzun** tarafıyla, spot üzerinde, al-tut'a göre bir şey katmadı. Kısa taraf
ölçülmedi ve şimdi açılmıyor (gerekçe: `docs/PROJE_KURALLARI.md` §3.1).

**Devredilen sayı:** Faz 3'ün PBO/DSR hesabı için **204 deneme** —
sayacın atlanamaz olduğu üç saldırı senaryosuyla kanıtlı
(`scripts/20_strateji_sozlesme_testi.py`).

---

## 7c. Faz 2 — aile #2 (kointegrasyon rotasyonu) ELENDİ · 2026-08-20

**Sonuç: eşit ağırlıklı al-tut'u geçemedi. 102 deneme. Önerilen bölge yok.**

Rapor: `reports/06_faz2_kointegrasyon.md` ·
defter: `measurements/21_koint_journal.jsonl`

| Veri | Kıyas Sharpe (EA al-tut) | En iyi strateji | Fazla |
|---|---|---|---|
| BTCUSDT~ETHUSDT\|1d | 0,733 | — | en iyi nokta **−0,053** |
| BTCUSDT~ETHUSDT\|1h | 0,727 | — | (51 noktanın **0**'ı geçti) |

**Yapısal not:** klasik çift ticareti bir bacağı açığa satar; spotta
mümkün değil. Uygulanan **(A) göreli değer rotasyonu** — göreli ucuz bacağı
tut. Bu **piyasa nötr değildir**, bu yüzden kıyas "sıfır getiri" değil
eşit ağırlıklı al-tut (K8, kullanıcı onaylı, **baştan** sabitlendi).

**Bu turda düzeltilen iki şey:**
1. Sıralama ölçütü ve sıklaştırma merkezi baştan fazla Sharpe'a göre
   (aile #1'de rapor aşamasında eklenmişti).
2. **Metrik tuzağı:** rotasyonda "tur" gerçek etkinliği ölçmüyor —
   `cikis_esigi=0` ile strateji bir kez girip nakde dönmüyor (tur=1) ama
   yüzlerce bacak değişimi yapıyor. Maliyet doğru hesaplanıyordu ama
   maliyet duvarı bayrağı hiç tetiklenmiyordu. Ölçüt **aylık işleme**
   çevrildi; K6'ya tuzağı yakalayan test eklendi.

**Yeni sessiz hata:** **S18** — BTCUSDT ve ETHUSDT 1h serileri aynı
uzunlukta (78.781) ve aynı uç tarihlerdeydi ama 43 barın damgası 11 ms
kaymıştı. Eşit uzunluk hizalılık kanıtı değildir; `CiftSerisi.hizala()`
artık yuvarlayıp kesişim alıyor ve kaybı künyeye yazıyor.

**(B) gerçek uzun/kısa çift ticareti** vadeli veri gerektirir (veri hazır,
katalogda değil) — istenirse **ayrı bir Faz 1 genişletme kararı**; bu turda
açılmadı.

---

---

## 7d. Faz 3 — ilk tur: aday REDDEDİLDİ · 2026-08-20

Aile #3 (`esik=0,05 · pencere_gun=7`) **Adım 3'te (CPCV) durdu**: 1d
kombinasyonunda p25 = −0,0017, eşik >0'ın altında. Adım 0-2 geçti, 4-10
koşulmadı. Ayrıntı: `docs/PROJE_KURALLARI.md` §3.3 · geçme kartı:
`reports/09_faz3_dogrulama.md`.

Bu tur iki kalıcı çıktı bıraktı: **§4.1** (ekonomik geçerlilik kısıtı —
genel, ileriye dönük) ve **K9** (eşiğe yakınlık gevşetme gerekçesi
değildir).

> **Gelecek notu — bu turun sonucunu DEĞİŞTİRMEZ.** Veri seti zamanla
> büyüyor (her gün yeni bar ekleniyor). İleride sermaye büyüyüp Faz 3 daha
> uzun bir tarih aralığıyla tekrar koşulursa, bu aday **yeni bir veri
> setiyle yeniden değerlendirilebilir**. Bu, bugünkü kararı geri almak
> değil, **yeni kanıtla yeni bir tur açmak**tır — ve ancak veri gerçekten
> uzadığında, aynı protokolle baştan koşularak yapılır.

---

## 7e. S19 — aile #1'in elenmesi geçersiz · 2026-08-20

Aile #4 taranırken **S19** bulundu: `olcut.maliyet_uygula()` pozisyonu
getiriye çarpmıyordu; tek varlık yolunda ölçülen şey **al-tut eksi
maliyet**ti. Fazla Sharpe yapısal olarak her zaman ≤ 0 çıkıyordu.

**Etkilenen:** aile #1 (trend takibi) ve aile #4. **Etkilenmeyen:** aile
#2, #3 ve Faz 3 hattı (`maliyet_uygula_cift` doğru hesaplıyor).

| Aile | S19 öncesi | S19 sonrası |
|---|---|---|
| #1 | "elendi" | **yeniden aday** — 1/58 nokta geçti, en kötü +0,033 |
| #4 | en iyi −0,003 | **elendi**, en iyi −0,425 |

Ayrıntı: `docs/PROJE_KURALLARI.md` §3.4 · `sessiz_hata_kurallari.md` S19.

**Yoğun sıklaştırma yapıldı (236 yeni deneme, defter 468):** darlık kısmen
ızgara artefaktıymış (1 → 11 nokta), **ama plato yok** — yüzey ezici
çoğunlukla negatif, pozitifler dağınık adacıklar, en iyi noktanın 4
komşusundan 2'si negatif. Aday **Faz 3'e gönderilmedi, bekletildi**.
Ayrıntı: `PROJE_KURALLARI.md` §3.4.1.

**DÖRT AİLE DE TÜKENDİ** — #2, #3, #4 elendi/reddedildi; #1 aday ama
plato göstermiyor. Yol haritası Bölüm G'nin devreye girip girmediği
kullanıcıyla değerlendirilecek.

---

## 7f. Faz 3 — ikinci tur: aile #1 aday REDDEDİLDİ · 2026-08-20

Kullanıcı kararı: aile #1'in adayı (`ma_kesisim, kisa=12, uzun=70`, +0,094),
plato zayıf olduğu bilinerek (§7e, §3.4.1) yine de Faz 3'e gönderildi.
**Adım 1'de (örneklem/tek işlem payı) durdu**: 1d'de hem ≥100 işlem eşiği
hem tek-işlem-payı-<%25 eşiği ikisi de kaldı (BTCUSDT 60 işlem/%43,4 pay,
ETHUSDT 54 işlem/%48,6 pay) — az sayıda turda tek bir büyük ralli baskın
çıkıyor. 1h'de sorun yok. Adım 0-1 koşuldu, 2-10 koşulmadı. Ayrıntı:
`docs/PROJE_KURALLARI.md` §3.5 · geçme kartı: `reports/11_faz3_dogrulama_aile1.md`
· script: `scripts/28_faz3_dogrulama_aile1.py` (aile #3'ün ÇİFT scriptinin
TEKLİ VARLIK karşılığı, yeni yazıldı).

**DÖRT AİLE DE TÜKENDİ, İKİ TAM FAZ 3 TURU DA KALDI.** Yol haritası
durdurma şartı (`PROJE_KURALLARI.md` §6, madde 1: "Faz 3'ten iki tam tur
sonunda hiçbir strateji eşikleri geçemezse") **teknik olarak gerçekleşti**.
Bu otomatik bir kapanış değil — kullanıcıyla değerlendirilecek. Bekleyen iki
seçenek (§7e'den taşınan): kapsamı vadeli veri + kısa tarafla genişletmek,
veya durdurma şartını resmen işletmek.

**Metodolojik not:** bu turda yazılan script, aile #3'ün scriptinin
kapılamadığı bir eşiği (§4 eşik 3, tek işlem payı) fiilen kapıladı —
ayrıntı ve gerekçe `PROJE_KURALLARI.md` §3.5.

**Bağlantısız not (Faz 5'te hatırlanacak):** internet bağlantısı bu tur
sırasında 30'dan 900 Mbps'e yükseltildi (fiber geçişi gibi görünüyor).
TK-2'yi (ağ kesintileri) etkileyebilir, TK-1'i (medyan 4,32 saat kesintisiz
çalışma — donanım/güç kaynaklı) etkilemez. Şimdi bir işlem yapılmadı.

---

## 7g. Kısıtlı kapsam genişletmesi — aile #1 kısa taraf (vadeli) ELENDİ · 2026-08-20

Faz 3'ün iki tam turu da kaldıktan sonra (§7f), resmi durdurmadan önce
kullanıcı kararıyla **dar ve tek seferlik** bir genişletme açıldı: aile
#1'in kısa tarafı, yalnızca zaten indirilmiş/doğrulanmış vadeli veride,
uzun tarafın mevcut ızgarasıyla (yeni arama yok). Ayrıntı ve gerekçe:
`docs/PROJE_KURALLARI.md` §3.6 · rapor: `reports/12_aile1_kisa_taraf.md`.

**Sonuç: ELENDİ.** Aday (`ma_kesisim_kisa, kisa=12, uzun=70`) dört
kombinasyonun tamamında negatif Sharpe (kıyas=0 getiri, kullanıcı onaylı
— K8 gereği önceden sabitlendi). Izgaradaki 109 geçerli noktanın **0'ı**
dört kombinasyonda birden pozitif — darlık değil, ızgara genelinde
sistematik kayıp. Faz 3'e gönderilmedi. **Funding maliyeti dahil
edilmedi** (bu NautilusTrader sürümünde `CryptoPerpetual`'da funding alanı
yok) — sonucu iyimser yönde etkiler, dürüstlük kaydı olarak raporlandı.

**Yeni altyapı (mini Faz 1, §3.6 kapsamında):** `nautilus_koprusu.enstruman_vadeli()`
(`CryptoPerpetual`, K6: 55/55 nautilus_koprusu grubu), `veri_erisimi.VADELI_CALISMA_ALANI`
(kısıtlı izin listesi — genel `CALISMA_ALANI` DEĞİŞMEDİ), `trend_takibi.MA_KESISIM_KISA`
(ters yön, aynı köprü). K6: `08_modul_oz_testleri.py` 190/190,
`20_strateji_sozlesme_testi.py` 225/225 (yeni `trend_takibi_kisa` grubu, 11/11 —
S19 dersinin sıfır olmayan getiriyle sınandığı yer).

**Bu turda bulunan yeni sessiz hata → S20** (`docs/sessiz_hata_kurallari.md`):
canlı borsa parametresi (tickSize) geçmiş arşiv verisine sessizce
uygulanmaya çalışıldı, K6 round-trip testi ölçüme sızmadan yakaladı.

**AİLE #1 ARTIK HEM UZUN HEM KISA YÖNÜYLE TEST EDİLDİ VE TÜKENDİ.** Dört
ailenin dördü de (uzun/kısa dahil tüm ölçülen yönleriyle) tükendi. Bölüm G
değerlendirmesi (`PROJE_KURALLARI.md` §6) artık bu daha sağlam zeminde
kullanıcıyla yapılacak.

---

## 7h. Rafta kalan açık kapılar — KAPATILMADI, ayrı bir karar gerektirir

Bu proje durduruldu (§6.1), ama aşağıdakiler **elenmedi** — hiç açılmadı.
Kapanış kararının bir parçası değiller; ileride biri bunlardan birini
açmak isterse bu **yeni, ayrı bir karar** olarak `PROJE_KURALLARI.md`'ye
(yeni bir alt bölüm olarak, §6.1 değiştirilmeden) kaydedilir.

| Açık kapı | Neden kapatılmadı (elenmedi) | Ne gerektirir |
|---|---|---|
| **Funding harvesting** (vadeli funding oranı hasadı) | Faz 2 kararıyla rafta bırakıldı (`PROJE_KURALLARI.md` §3: "sermaye eşiği ~5.000 $ geçilene kadar değerlendirmeye alınmaz"). Hiç test edilmedi. | Sermaye eşiği + funding veri kaynağının indirilip doğrulanması (bu iş paketinde bilerek yapılmadı, §7g) |
| **Geniş sembol evreni** (BTC/ETH dışı) — **DURUM: 2026-08-20'de açıldı, bkz. §7i** | Faz 0 yalnızca BTC/ETH'i yüksek/orta güvenle doğruladı; kapsam hiç genişletilmedi. Dört ailenin sonucu yalnızca bu iki sembol için geçerli. | Yeni bir Faz 0 benzeri veri doğrulama turu (kaynak, checksum, kalite denetimi) |
| **Zaman ufku genişletmesi** | Veri seti her gün büyüyor (`docs/PROJE_KURALLARI.md` §3.3'teki "gelecek notu" — aile #3'ün CPCV sonucu için zaten kayıtlı bir örnek). Faz 3 daha uzun bir tarih aralığıyla tekrar koşulmadı. | Sermaye/zaman büyüdükçe, **aynı protokolle baştan** — bugünkü kararı geri almak değil, yeni kanıtla yeni bir tur |

**Bunların hiçbiri "muhtemelen işe yarar" anlamına gelmez** — yalnızca
"bu proje kapsamında ölçülmedi" anlamına gelir. Açılmaları için gerekçe,
kapsam ve eşikler yeniden, sonuç görülmeden (K9) baştan yazılmalıdır.

---

## 7i. Geniş sembol evreni — kesitsel momentum GENİŞ EVREN keşif turu: PLATO DAR, Faz 3'e GÖNDERİLMEDİ · 2026-08-21

`docs/PROJE_KURALLARI.md` §3.7'de (kullanıcı, 2026-08-21) §7h'deki "geniş
sembol evreni" kapısı resmen açıldı — gerekçe: kesitsel momentum ailesi
(#3) 2 sembole sıkıştırılmıştı, literatürdeki (geniş evren, göreli
sıralama) tasarımına aykırıydı.

**Veri (Aşama A):** 43 sembol (Binance spot, 1h+1d) — 35 bugünün en
likit çifti + 8 tarihsel önemli delist edilmiş sembol (hayatta kalma
yanlılığını azaltmak için, tam ortadan kaldırmadan — dürüstlük kaydı
`reports/13_genis_evren_veri.md`). Gerçek point-in-time piyasa değeri
sıralaması ücretsiz kaynaktan elde edilemedi (yedek plana geçildi, önceden
onaylı). Güven haritası: 8 yüksek · 84 orta · 19 düşük.

**Bu turda S21 bulundu** (`docs/sessiz_hata_kurallari.md`): sembol
listesi genişledi ama iş üretimi "hepsi 2017'den beri var" varsayımını üç
boyutta (sembol alt sınırı, sembol üst sınırı/delisting, piyasa) taşıdı —
üçü de düzeltildi. Üçüncüsünü (piyasa boyutu) kullanıcı/koordinatör
buldu, ben ilk ikisini bulmuştum — kayda geçirildi.

**Aşama B (keşif, 24 nokta — n_tut∈{3,5,10} × denge_gün∈{7,30} ×
pencere_gün∈{30,60,90,180}):** kıyas (K8, baştan sabit) evrenin eşit
ağırlıklı al-tut'u. **9/24 nokta (%37,5) kıyası geçti** — %70 eşiğinin
altında, plato GENİŞ DEĞİL. Desen ilginç ama önceden sabitlenen kuralı
değiştirmiyor: haftalık dengeleme (denge_gün=7) noktalarının çoğu pozitif,
aylık dengeleme (denge_gün=30) neredeyse tamamı negatif — momentumun
aylık ölçekte çözülüyor olması ekonomik olarak makul ama bu, ızgarayı
daraltıp yalnızca haftalık alt kümeyi yeniden değerlendirme gerekçesi
DEĞİL (K9: sonucu görüp ızgarayı daraltmak eşik gevşetmenin bir biçimidir).

**Sonuç: Faz 3'e GÖNDERİLMEDİ** (aile #1'in §3.4.1'deki ön-eleme
disipliniyle aynı mantık — dar plato, pahalı tura değmez).
Rapor: `reports/14_kesitsel_momentum_genis.md` · deneme defteri:
`measurements/31_kesitsel_momentum_genis_journal.jsonl` (24 deneme).

**Beş yöntemin durumu:** dört orijinal aile (hem uzun hem kısa) + bu geniş
evren kesitsel momentum varyantı — **beşi de tükendi.** Ayrıntı ve
`docs/PROJE_KURALLARI.md` §6.1'in bu ışıkta yeniden değerlendirilmesi
kullanıcıya bırakılır.

---

## 7j. Bağlantı yeniden ölçümü — ÖN GÖZLEM (48s planlandı, ~10,7s'de erken durduruldu) · 2026-08-21

Kullanıcının interneti 30→900 Mbps yükseltilmesi sonrası TK-2'nin (ağ
kesintileri) yeniden ölçümü açılmıştı (§7f'nin notu). 48 saatlik pencere
planlandı ama kullanıcı kararıyla ~10,7 saat sonra durduruldu ("asıl işe
odaklan") — sonda süreci kapatıldı, bir daha başlatılmadı. Tam rapor:
`reports/15_baglanti_yeniden_olcum.md` · TK-2 güncellemesi:
`docs/tasarim_kisitlari.md`.

**Bu bir ÖN GÖZLEMDİR, nihai ölçüm değildir** — örneklem küçük, özellikle
nadir olay sayımı (ağ kesintisi: 0 gözlendi, ama beklenen ~1,3, istatistiksel
olarak belirleyici değil) güvenilir değil.

**Bulgular (yön belirgin, büyüklük ön gözlem düzeyinde):**
- Gecikme medyanı değişmedi (fiziksel mesafe hipotezi doğrulandı)
- Kuyruk gecikmesi ve başarısızlık oranı belirgin iyileşti (tcp_avrupa_dc
  başarısızlık %18,0→%0,4; dns p95 300,70ms→10,99ms) — eski bağlantıda
  düşük bant genişliği kaynaklı tıkanma/paket kaybı olduğunu düşündürüyor
- Ağ kesintisi (tüm hedefler aynı anda düşer): 0/10,7 saat (eski: 9/72 saat)

**TK-2'nin bağlayıcı sonucu DEĞİŞMEDİ** — ek olarak not düşüldü, eski ölçüm
silinmedi. Zincir-üstü arbitraj sorusu bu turda YENİDEN AÇILMADI.

---

## 7k. Faz 5 izleme döngüsü — KÂĞIT TİCARET açıldı · 2026-08-22

`docs/PROJE_KURALLARI.md` §3.8'de (kullanıcı, 2026-08-22) proje kapanışta
beklerken **gerçek para girmeden** altyapıyı canlı tutan bir gölge/izleme
döngüsü resmen açıldı. Repo kilidi (§6.1) aşılmadı: parametre araması yok,
izlenen noktalar mevcut ızgaralardan önceden sabitlendi (K9 eşikleri de
sonuç görülmeden yazıldı — 90 gün minimum tur, K8 al-tut tabanı, gerçek
para için dört ön koşul).

| Ne | Nerede |
|---|---|
| Sanal portföy motoru (atomik durum + su izi, TK-1 toleranslı) | `src/quant/faz5/motor.py` |
| Yakalama çalıştırıcısı (idempotent; daemon değil) | `scripts/33_faz5_dongusu.py` |
| K6 öz-testleri | `scripts/34_faz5_oz_testleri.py` (**27/27**) |
| Tek komutluk durum raporu (K8 kıyaslı) | `scripts/35_faz5_durumu.py` |
| Portföy tanımları ve eşikler | `config/config.yaml` `faz5:` |
| Olaylar / durumlar | `measurements/faz5/olaylar.jsonl`, `measurements/faz5/portfoy/*.json` |

İlk yakalama turu koşuldu (17 günlük bar, 5 portföy, idempotentlik gerçek
veride doğrulandı). Veri tazeliği döngünün kendisi sağlamaz: `09_veri_indir.py`
+ `11_parquet_donustur.py` elle veya zamanlanmış görevle çalıştırılmalıdır;
`35_faz5_durumu.py` eskilik uyarısını verir.

### 7k ek — 2026-08-22 oturumunun çıktıları (otonom çalışma)

**Otomasyon (TK-1):** sonda zombi durumundaydı — pid dosyasındaki numara
PID yeniden kullanımıyla **OpenCode.exe**'ye aitti; kör kill felaket olurdu
(yeni ders adayı: PID dosyası görüntü-adı doğrulaması olmadan kullanılmaz,
`39_sonda_bakici.py`'de koda dönüştü). Temiz yeni 48s penceresi açıldı
(2026-08-22T18:24Z → 24 Ağustos 18:24Z). Zamanlanmış görevler kuruldu:
`Quant-Sonda-Bekcisi` (saatlik) ve `Quant-Faz5-Bakim` (6 saatlik;
indir→dönüştür→döngü→rapor→panel zinciri `36_gunluk_bakim.py`).
Görevler yalnızca kullanıcı oturumda iken koşar (yetkisiz kayıt).

**Veri hattı bulguları:** FTTUSDT spot aylık arşivinin 2022-12..2023-08
dokuz ayı Binance Vision'dan KALDIRILMIŞ (kalıcı 404) → sembol-başına
"belgelenmiş boşluk" mekanizması eklendi. `09` çıkış kodu artık yalnızca
güncel iş listesindeki başarısızlıkları sayar (197 emekli kalıntı ayrılır).
`11` koşulsuz atlama yerine artımlı tazelik denetimi yapar.

**A — tam geçmiş simülasyonu (`37`, sabit noktalar):** motor bağımsız
doğrulandı (`olcut.maliyet_uygula` ile aynı sonucu veriyor: 28,3x ≈ 28,5x).
1h'de stratejiler al-tut'u komisyon yüzünden ezici biçimde kaybeder.
**1d'de ma_kesisim(10/50) al-tut'u geçmişte yener** (BTC 29,7x vs 17x,
Sharpe +0,217) — AMA Faz 3 kapıları bugün de geçilemiyor: ~40 blok (<100)
ve kazancın %37–44'ü TEK ralliden. Karar DEĞİŞMEZ; kanıt kayda geçti.

**B — §3.9 funding harvesting turu:** ölçüm (`40`) tamamlandı; E1 GEÇTİ
(medyan 365g %8,68/%8,61), E3 GEÇTİ (≤0,16/ay), **E2 KALDI**
(en kötü 90g −0,69% / −1,20%) → önceden sabitlenen kurala göre
**AİLE KAPANIR.** Eşiğe yakınlık gevşetme gerekçesi değildir (K9).
Altı ailenin altısı da artık kapanmıştır.

**D — panel:** `38_faz5_panel.py` tek sayfalık HTML üretir
(`reports/faz5_panel.html`); bakım zincirine eklendi.

---

## 8. Bir sonraki oturumun okuma sırası

**PROJE DURDURULDU (2026-08-20).** Bir sonraki oturum önce bunu okumalı:

0. **`docs/PROJE_KURALLARI.md` §6.1** — resmi kapanış kararı, bağlayıcı
   kayıt. Bu okunmadan hiçbir yeni iş paketi açılmaz.
1. **`docs/DURUM.md`** — bu dosya (harita); en üstteki 🔒 kapanış notu ve §7h
   (açık kapılar)
2. **`reports/00_faz0_kapanis_raporu.md`** — Faz 0'ın tüm sayıları, güven haritası
3. **`docs/sessiz_hata_kurallari.md`** — K1–K9 ve S1–S21; yeni kod yazmadan önce
4. **`docs/tasarim_kisitlari.md`** — TK-1..TK-5; bileşen tasarlamadan önce
5. **`config/config.yaml`** — tek parametre kaynağı, kaynak kararı burada
6. *(gerekirse)* `reports/01_veri_kaynaklari.md` — kaynakların biçim tuzakları
7. *(gerekirse)* `reports/03_kesinti_profili.md` — makine davranışı ayrıntısı

### İlk çalıştırılacak komut

```bash
.venv\Scripts\python.exe scripts\08_modul_oz_testleri.py
```

**171/171 dönmezse hiçbir ölçüme güvenme.** Çıkış kodu 1 ise önce o modül
onarılır (K6). *(129 → 165: Faz 1 wrangler testleri · 165 → 171: kalıcılık
yapılandırma değişmezleri.)*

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
