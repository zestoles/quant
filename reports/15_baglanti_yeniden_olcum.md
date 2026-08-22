# BAĞLANTI YENİDEN ÖLÇÜMÜ — KISITLI ÖRNEKLEMLİ ÖN GÖZLEM

**Üretim anı (UTC):** 2026-08-21
**Kapsam:** Kullanıcının interneti 30→900 Mbps yükseltildi (fiber geçişi gibi
görünüyor). Bu, TK-2'nin (ağ kesintileri) ve genel gecikme/jitter profilinin
yeni bağlantıda nasıl göründüğünü ölçmek için açıldı.

> ## ⚠️ BU BİR ÖN GÖZLEMDİR, NİHAİ/KESİN ÖLÇÜM DEĞİLDİR
>
> Planlanan pencere 48 saatti (2026-08-20T19:51:30Z → 2026-08-22T19:51:30Z).
> Kullanıcı talimatıyla **~10,7 saat sonra durduruldu** ("asıl işe odaklan").
> Aşağıdaki sayılar bu kısaltılmış örneklemden. Örneklem küçüldükçe özellikle
> **nadir olayların sayımı (ağ kesintisi sayısı gibi)** güvenilirliğini
> kaybeder — bunu her bölümde ayrıca belirttim. Bu, TK-2'yi kalıcı olarak
> değiştirmek için yeterli kanıt DEĞİLDİR; bir işaret fişeğidir.

---

## Metodoloji — DEĞİŞMEDİ

Sonda hedefleri, sıklığı (dns/tcp_baglanti: 30sn · tcp_avrupa_dc: 60sn ·
http_tam_yigin: 300sn), ölçüm yöntemi (TCP connect, HTTP tam yığın) eski
72 saatlik ölçümle **birebir aynı** — karşılaştırılabilirlik için bilerek
değiştirilmedi. Tek fark: pencere süresi (48 saat hedeflendi, kullanıcı
kararıyla ~10,7 saatte durduruldu) ve elbette bağlantı hızı (30→900 Mbps).

- **Eski ölçüm:** 2026-08-17T19:27:06Z → 2026-08-20T19:27:06Z (72 saat,
  tamamlandı) — 29.281 kayıt. Arşiv:
  `measurements/03_dayaniklilik_sondalar.onceki_1787255490.jsonl`,
  rapor: `reports/03_kesinti_profili_ONCEKI_72s_2026-08-20.md`.
  **Not:** bu pencere muhtemelen bağlantı yükseltmesinin BİR KISMINI
  kapsıyor (yükseltme tam ne zaman oldu net değil) — temiz bir "yalnızca
  30 Mbps" baseline olmayabilir, ama TK-2'nin şu an referans verdiği
  ölçüm budur.
- **Yeni ölçüm:** 2026-08-20T19:51:30Z → 2026-08-21T06:31:01Z (~10,7 saat,
  kullanıcı kararıyla erken durduruldu) — 7.979 kayıt.

---

## Gecikme — katman bazında (p50/p95/p99, ms)

| Katman | | n | başarısız | p50 | p95 | p99 | jitter (p95−p50) |
|---|---|---|---|---|---|---|---|
| **tcp_baglanti** (anycast: 1.1.1.1, 8.8.8.8) | ESKİ | 9.188 | 204/9.392 (%2,2) | 46,02 | 62,11 | 236,82 | 16,09 |
| | **YENİ** | 2.560 | **0/2.560 (%0)** | **45,90** | **51,75** | **57,22** | **5,85** |
| **tcp_avrupa_dc** (Helsinki/Gravelines referans) | ESKİ | 7.706 | 1.690/9.396 (%18,0) | 80,65 | 110,86 | 197,22 | 30,20 |
| | **YENİ** | 2.550 | **10/2.560 (%0,4)** | 78,44 | 109,16 | 125,10 | 30,72 |
| **dns** | ESKİ | 9.202 | 190/9.392 (%2,0) | 0,36 | 300,70 | 336,32 | 300,34 |
| | **YENİ** | 2.560 | **0/2.560 (%0)** | 0,31 | **10,99** | **31,06** | **10,68** |
| **http_tam_yigin** (tüm TLS+istek+yanıt) | ESKİ | 925 | 17/942 (%1,8) | 276,65 | 373,71 | 502,29 | 97,05 |
| | **YENİ** | 254 | 2/256 (%0,8) | **105,99** | 362,46 | 374,62 | 256,47 |

---

## Ağ kesintisi (tüm hedefler AYNI ANDA düşer — TK-2'nin ölçtüğü olay)

| | Sayı | Toplam süre | Pencere | Oran |
|---|---|---|---|---|
| ESKİ | 9 | 2.641,7 sn (~44 dk) | 72,0 saat | ~0,125/saat |
| **YENİ** | **0** | 0 sn | 10,7 saat | — |

**Örneklem uyarısı:** eski orandan (0,125/saat) 10,7 saatlik bir pencerede
**beklenen kesinti sayısı ~1,3**'tür. Sıfır görmek, oranın gerçekten
düştüğünü kanıtlamaz — küçük örneklemde şansla da sıfır çıkabilirdi. Yön
doğru (0 < beklenen 1,3) ama istatistiksel olarak **belirleyici değil**.

Bu pencerede yalnızca **tek bir hedefe özgü** iki kısa blip görüldü
(`ovh-gra-fr`, 23:27:40Z→23:28:31Z ~51sn ve 23:38:40Z→23:39:35Z ~55sn) —
diğer tüm hedefler o sırada erişilebilir kaldığından bunlar TK-2'nin
tanımladığı "ağ kesintisi" (tüm hedefler aynı anda düşer) sayılmıyor,
ayrı ve daha hafif bir olay sınıfı (`hedef_surekli_erisilemiyor`).

---

## Ön kayıtlı hipotezin sınanması

> *"Bandwidth arttı ama gecikme fiziksel mesafeden geliyor, ciddi düşüş
> beklenmiyor; kesintiler ise azalmış olabilir."*

**Kısmen doğrulandı, kısmen daha nüanslı çıktı:**

1. **"Gecikme fiziksel mesafeden geliyor, medyan değişmiyor" — DOĞRULANDI.**
   `tcp_baglanti` p50: 46,02→45,90ms (fark yok). `tcp_avrupa_dc` p50:
   80,65→78,44ms (fark yok, ölçüm gürültüsü içinde). Bant genişliği
   artışı TCP connect gecikmesini değiştirmedi — beklendiği gibi, bu
   gecikme ışık hızı + yönlendirme mesafesinden geliyor, bant genişliğinden
   değil.

2. **"Kesintiler azalmış olabilir" — YÖN DOĞRU ama örneklem küçük
   (yukarıdaki uyarı).** Asıl çarpıcı fark kesinti sayısında değil,
   **başarısızlık oranında ve kuyruk gecikmesinde**: `tcp_avrupa_dc`
   başarısızlık oranı %18,0→%0,4 (45 kat azalma), `dns` p95 300,70ms→
   10,99ms (27 kat azalma), `tcp_baglanti` p99 236,82ms→57,22ms (4 kat
   azalma). **Eski bağlantı düşük bant genişliğinde tıkanma/paket kaybı
   yaşıyordu; yeni bağlantı bunu büyük ölçüde ortadan kaldırdı** — bu,
   hipotezin öngörmediği ama tutarlı ve daha güçlü bir bulgu.

3. **http_tam_yigin p50'sinin düşmesi (276,65→105,99ms) beklenmedikti**
   ama açıklanabilir: bu katman TLS handshake + tam istek/yanıt içerir,
   yalnızca TCP connect değil — bant genişliği burada gerçekten devreye
   girer (yanıt gövdesinin indirilme süresi). n=254 (eski n=925'e göre
   küçük) — bu sayıya diğerlerinden daha az güvenilmeli.

---

## TK-2 için öneri

Eski TK-2 metni **silinmedi**, üstüne bu ön gözlem eklendi
(`docs/tasarim_kisitlari.md`). Öneri: **TK-2'nin bağlayıcı sonucu
(ağ üzerinden yapılan her iş onlarca saniyelik kesintileri normal kabul
eder) AYNEN KALSIN** — 10,7 saatlik bir pencere bunu değiştirecek kadar
güçlü bir kanıt değil, ve mühendislik pratiği olarak "kesintiyi normal
kabul et" zaten ucuz bir sigortadır (yanlış çıksa bile bedeli düşük).
Ama sayısal referans (30,4/32,0 sn) yanına bu yeni gözlem NOT olarak
eklendi ki okuyucu tam resmi görsün.

**Tam 48 saatlik ölçüm yapılmadı — istenirse ileride ayrı bir turda
tamamlanabilir** (aynı metodoloji, sonda script'i durum dosyasından
kaldığı yerden devam edebilir tasarımda değil bu sefer — `--yeniden-basla`
ile yeni bir pencere açmak gerekir, çünkü bu pencere kullanıcı kararıyla
kapatıldı).
