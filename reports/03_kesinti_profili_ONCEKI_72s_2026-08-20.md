# ADIM 6 — KESİNTİ PROFİLİ VE BEKLENMEDİK KAPANMA ANALİZİ

**Üretim anı (UTC):** 2026-08-20T19:51:00Z
**Üreten:** `scripts/07_kesinti_adli_analiz.py`
**Ham veri:** `measurements/07_kesinti_adli_analiz.json`

> **BU RAPOR HİÇBİR AYARI DEĞİŞTİRMEZ.** Yalnızca tespit ve olası sebepler
> içerir; düzeltme önerisi içermez.

## ÖLÇÜM KOŞULU

Ölçüm boyunca bilgisayar normal şekilde kullanılmaya devam edilmiştir. Ölçüm için hiçbir davranış değişikliği yapılmamıştır: uyku ayarları değiştirilmemiş, uygulamalar kapatılmamış, ağ kullanımı kısıtlanmamıştır. Görülen gecikme, jitter, kesinti ve uyku olayları bu gerçek kullanım koşulunun sonucudur.

---

## 1. KESİNTİ PROFİLİ — ÖLÇÜM PENCERESİ

Pencere: `2026-08-17T19:27:06Z` → `2026-08-20T19:27:06Z`
Şu ana kadar geçen: **72.0 saat**

| Büyüklük | Değer |
|---|---|
| **Ölçülemeyen toplam süre** | **32.9 saat (%45.69)** |
| Ölçülemeyen pencere sayısı | 3 |
| Sonda oturumu sayısı | 4 |
| Ağ kesintisi (sonda çalışırken) | 9 adet |
| Ağ kesintisi toplam süre | 2641.7 saniye |
| Ağ kesintisi süreleri | [27.7, 30.4, 30.4, 30.4, 30.5, 32.0, 60.1, 60.1, 2340.1] saniye |

### 1.1 Kesinti nedeniyle ÖLÇÜLEMEYEN pencereler

Bu pencerelerde sonda çalışmıyordu; o aralıkta ağ durumu hakkında **hiçbir veri
yoktur**. Boşluk gizlenmemiştir — bulgunun kendisidir.

| Başlangıç (UTC) | Bitiş (UTC) | Süre (saat) | Tür |
|---|---|---|---|
| `2026-08-18T03:44:06Z` | `2026-08-18T22:08:09Z` | 18.40 | sonda_calismiyordu |
| `2026-08-18T22:26:39Z` | `2026-08-19T10:25:55Z` | 11.99 | sonda_calismiyordu |
| `2026-08-19T12:42:55Z` | `2026-08-19T15:13:18Z` | 2.51 | sonda_calismiyordu |

### 1.2 Ağ kesintileri (sonda çalışırken tespit edilen)

| Başlangıç (UTC) | Bitiş (UTC) | Süre (sn) |
|---|---|---|
| `2026-08-17T21:09:06Z` | `2026-08-17T21:09:36Z` | 30.4 |
| `2026-08-17T21:14:36Z` | `2026-08-17T21:15:08Z` | 32.0 |
| `2026-08-19T10:59:25Z` | `2026-08-19T10:59:55Z` | 30.4 |
| `2026-08-19T17:55:48Z` | `2026-08-19T17:56:48Z` | 60.1 |
| `2026-08-19T22:39:48Z` | `2026-08-19T22:40:48Z` | 60.1 |
| `2026-08-20T01:55:48Z` | `2026-08-20T01:56:18Z` | 30.4 |
| `2026-08-20T02:38:20Z` | `2026-08-20T02:38:48Z` | 27.7 |
| `2026-08-20T05:55:48Z` | `2026-08-20T05:56:18Z` | 30.5 |
| `2026-08-20T15:07:48Z` | `2026-08-20T15:46:48Z` | 2340.1 |

**Önemli ayrım:** iki tablo farklı şeyleri ölçer. 1.2 "makine açıktı, internet
gitti" demektir. 1.1 ise "makine kapalıydı ya da sonda çalışmıyordu, ne
olduğunu bilmiyoruz" demektir. **İkisi toplanamaz.**

---

## 2. MAKİNENİN ÇALIŞMA SÜRESİ DAĞILIMI (45 GÜN)

Ölçüm penceresinden bağımsız, makinenin **geçmiş davranışı**. Sistemin çökme
anında nasıl davranacağını tasarlarken temel girdi budur.

| Büyüklük | Değer |
|---|---|
| Oturum sayısı | 53 |
| Temiz kapanış | 45 |
| **Beklenmedik kapanış** | **7** |
| Uyku/uyanma olayı | 0 |

### Kesintisiz çalışma süresi (saat)

| min | p25 | **medyan** | p75 | maks | ortalama |
|---|---|---|---|---|---|
| 0.01 | 2.59 | **4.74** | 10.08 | 39.92 | 7.55 |

**En uzun kesintisiz çalışma: 39.92 saat.**

Uyku/uyanma olayı sayısı **0** — makine uyku moduna
hiç girmiyor, bunun yerine kapatılıyor.

---

## 3. BEKLENMEDİK KAPANMALAR — KERNEL-POWER 41

Son 30 günde **6** adet.

| Zaman (UTC) | BugcheckCode | SleepInProgress | Güç düğmesi | WHEABootErrorCount | İmza |
|---|---|---|---|---|---|
| `2026-08-19T12:53:43Z` | 0 | 0 | hayir | 0 | ani_guc_kaybi |
| `2026-08-18T21:41:02Z` | 0 | 0 | evet | 0 | askida_kalan_kapanma |
| `2026-08-18T14:05:11Z` | 0 | 0 | hayir | 0 | belirsiz |
| `2026-08-17T12:50:16Z` | 0 | 0 | hayir | 0 | ani_guc_kaybi |
| `2026-08-09T15:38:44Z` | 0 | 0 | hayir | 0 | ani_guc_kaybi |
| `2026-07-31T09:00:53Z` | 0 | 0 | hayir | 0 | askida_kalan_kapanma |

### 3.1 `BugcheckCode = 0` ne anlama geliyor

`BugcheckCode`, sistemin bir **bugcheck** (mavi ekran) ile durup durmadığını
söyler. Sıfır olması, çekirdeğin çökme kaydı üretmediği anlamına gelir.

**Dışarıda bıraktığı ihtimaller:** sürücü çökmesi, çekirdek paniği ve bunlara
bağlı mavi ekranlar — hepsi sıfırdan farklı bir kod bırakırdı.

**Açık bıraktığı ihtimaller:**
- Elektrik kesintisi ya da güç kaynağının koruma devresine girmesi
- Donanım seviyesinde reset (reset düğmesi, kararsız güç hattı)
- Güç düğmesinin basılı tutularak zorla kapatılması
- Kapanma sürecinin askıda kalması ve ardından gücün zorla kesilmesi

Destekleyen ikinci kanıt: **çökme dökümü yok** — `C:\Windows\Minidump` içinde
0 dosya, `MEMORY.DMP` yok.
Çekirdek çökseydi döküm yazmaya çalışırdı; dökümün hiç olmaması sistemin
**yazma fırsatı bulamadan** durduğuna işaret eder.

### 3.2 Batarya olmaması ne anlama geliyor

`Win32_Battery` sorgusu **hiç batarya bulmadı** →
bu bir **masaüstü**, dizüstü değil.

Makinenin şebeke elektriğiyle arasında hiçbir tampon yok. Dizüstünde kısa bir
elektrik dalgalanması bataryayla soğurulurdu; burada doğrudan kapanmaya dönüşür.

`BugcheckCode = 0` + döküm yok + batarya yok üçlüsü, **ani güç kaybını** en
tutarlı açıklama haline getirir — ancak tek başına **kanıtlamaz**.

### 3.3 İmza sınıflandırması

Her olay, kendisinden önceki 12 saatte kapatma isteği (`User32 1074`) ve temiz
kapanış (`Kernel-General 13`) kaydı olup olmadığına göre sınıflandırıldı:

- **`ani_guc_kaybi`** — hiç kapatma isteği yok; sistem uyarısız durdu.
- **`askida_kalan_kapanma`** — kapatma istendi ama temiz kapanış kaydı yok;
  kapanma başladı, tamamlanamadı.

- `2026-07-16T19:36:48Z` → **ani_guc_kaybi** — hiç kapatma isteği yok; sistem uyarısız durdu (elektrik kesintisi, güç kaynağı, donanım reset)
- `2026-07-31T09:00:53Z` → **askida_kalan_kapanma** — kapatma istendi (1074) ama temiz kapanış kaydı (13) yok; kapanma tamamlanamadı
- `2026-08-09T15:38:44Z` → **ani_guc_kaybi** — hiç kapatma isteği yok; sistem uyarısız durdu (elektrik kesintisi, güç kaynağı, donanım reset)
- `2026-08-17T12:50:16Z` → **ani_guc_kaybi** — hiç kapatma isteği yok; sistem uyarısız durdu (elektrik kesintisi, güç kaynağı, donanım reset)
- `2026-08-18T14:05:11Z` → **belirsiz**
- `2026-08-18T21:41:02Z` → **askida_kalan_kapanma** — kapatma istendi (1074) ama temiz kapanış kaydı (13) yok; kapanma tamamlanamadı
- `2026-08-19T12:53:43Z` → **ani_guc_kaybi** — hiç kapatma isteği yok; sistem uyarısız durdu (elektrik kesintisi, güç kaynağı, donanım reset)

---

## 4. İNCELENEN DİĞER OLASI SEBEPLER

| Olası sebep | Bulgu | Değerlendirme |
|---|---|---|
| **Donanım hatası** | WHEA-Logger: **0** kayıt | Kayit yok. Ancak ani guc kaybinda WHEA yazma firsati bulamaz; bu bulgu donanim sorununu DISLAMAZ. |
| **Termal / işlemci güç** | Kernel-Processor-Power: **288** kayıt | Kayit var |
| **Uyku / hazırda bekletme** | Uyku olayı (42/107): **0** | Makine hiç uyumuyor; uyku yapılandırması bu kapanmaların sebebi olamaz. |
| **Hızlı Başlatma** | `HiberbootEnabled = 1` | **ETKIN.** Windows kapanisi tam kapanis degil, kismi hazirda bekletmedir; tum surucülerin dusuk guc durumuna basariyla gecmesini gerektirir. Bu, `askida_kalan_kapanma` imzasiyla dogrudan iliskilidir. |
| **Sürücü güç geçişi** | 2026-06-25'te `BugcheckCode = 159` (0x9F) | `DRIVER_POWER_STATE_FAILURE` — bir sürücünün güç durumu geçişini tamamlayamaması. Ölçüm penceresinin dışında ama **aynı makinede aynı sınıf sorunun** daha önce gerçekleştiğini gösterir. |
| **Windows güncellemesi** | 2026-08-18 20:38'de mağaza güncellemesi `0x80073D02` ile başarısız | 21:40'taki askıda kalan kapanmadan ~1 saat önce. **Zamansal yakınlık var, nedensellik gösterilmedi.** |
| **Hipervizör** | Hyper-V etkin | `powercfg /a`, Hybrid Sleep'in hipervizör tarafından engellendiğini gösteriyor. Güç geçişlerine ek katman ekler. |

### `powercfg /a` çıktısı

```
The following sleep states are available on this system:
    Standby (S3)
    Hibernate
    Fast Startup

The following sleep states are not available on this system:
    Standby (S1)
	The system firmware does not support this standby state.

    Standby (S2)
	The system firmware does not support this standby state.

    Standby (S0 Low Power Idle)
	The system firmware does not support this standby state.

    Hybrid Sleep
	The hypervisor does not support this standby state.
```

---

## 5. NE TESPİT EDİLDİ, NE EDİLEMEDİ

**Tespit edilenler**

- Makine 7/24 çalışan bir sunucu değil; günlük kullanılıp gece kapatılan bir
  masaüstü. Medyan kesintisiz çalışma **4.74 saat**, en uzun
  **39.92 saat**.
- 45 günde **7 beklenmedik kapanma**.
- Beklenmedik kapanmaların hiçbiri mavi ekran değil (`BugcheckCode = 0`, döküm yok).
- İki farklı imza var: ani güç kaybı ve askıda kalan kapanma.
- Hızlı Başlatma etkin; aynı makinede daha önce bir `DRIVER_POWER_STATE_FAILURE`.

**Tespit EDİLEMEYENLER**

- Ani güç kaybının kaynağı (şebeke, güç kaynağı, kablo) — işletim sistemi
  günlüklerinden **çıkarılamaz**; harici bir güç kaydedici gerekir.
- Askıda kalan kapanmalarda hangi sürücünün/servisin takıldığı — kapanma izleme
  gerekir, mevcut günlükler yetmez.
- Güncelleme hatası ile kapanma arasında nedensel bağ.

---

## 6. YÖNTEM NOTU — SESSİZ HATA

Bu raporun ilk sürümünde beş Kernel-Power 41 olayının **beşinde de** "çevrede
0 kritik/hata/uyarı kaydı" çıkmıştı. Bu, *"kapanmadan önce hiçbir yazılım
hatası yok"* gibi son derece makul bir bulguydu ve doğrudan yanlış bir sonuca
götürecekti.

Gerçek sebep: `Get-WinEvent -FilterHashtable`, `StartTime`/`EndTime` değerinin
`DateTimeKind` alanını yok sayıp duvar saatini **yerel** kabul ediyor. UTC
verildiği için pencere 3 saat kaymıştı. Düzeltildikten sonra aynı pencerelerde
**148 kayıt** bulundu.

Bu olay `docs/sessiz_hata_kurallari.md` içinde **S8** olarak kayıtlıdır.
Yakalanma yöntemi **K1**: *sıfır sonuç, sorgu doğrulanmadan yorumlanmaz.*
