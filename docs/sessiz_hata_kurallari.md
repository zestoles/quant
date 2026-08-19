# SESSİZ HATA KURALLARI

> **Bu projenin en büyük tehdidi çöken kod değil, çalışıyormuş gibi görünüp
> makul ama yanlış cevap üreten koddur.**
>
> Çöken kod kendini ihbar eder. Sessiz hata etmez: sayıyı üretir, sayı makul
> görünür, rapora girer, karara etki eder. Faz 3'te bir doğrulama testi sessizce
> yanlış çalışırsa, işe yaramayan bir stratejiye "geçti" damgası basar.

Bu dosya **yaşayan bir kontrol listesidir**. Her yeni modül yazılmadan önce
okunur, her yeni sessiz hata bulunduğunda buraya eklenir.

---

## KURALLAR

### K1 — Boş/sıfır sonuç asla "sorun yok" değildir

Bir sorgu sıfır satır döndürdüğünde iki ihtimal vardır: gerçekten sonuç yoktur,
ya da **sorgu bozuktur**. İkisi aynı görünür. Bu yüzden:

- Sıfır sonuç, önce **sorgunun kendisi doğrulanmadan** yorumlanmaz.
- Doğrulama yöntemi: aynı sorguyu **sonuç döndürmesi kesin olan** bir girdiyle
  çalıştır. Sonuç yine sıfırsa sorgu bozuktur.
- Alt katman (kabuk, alt süreç, API) boş çıktı verdiğinde bu **hata** olarak
  ele alınır; "veri yok" olarak değil. Betikler hiç sonuç yokken bile açık bir
  işaret yazmalıdır (ör. `'[]'`).

### K2 — Zaman dilimi varsayımı asla yapılmaz

Her API'nin hangi zaman dilimini beklediği ve hangisini döndürdüğü **tek tek
test edilir**. "UTC verdim, UTC anlar" varsayımı yasaktır.

- Girdi tarafı: API'ye verilen zamanın nasıl yorumlandığı sınanır.
- Çıktı tarafı: dönen zamanın hangi dilimde olduğu sınanır.
- Birim de aynı sınıfa girer: saniye mi, milisaniye mi, nanosaniye mi —
  **dtype'tan/belgeden okunur, varsayılmaz.**

### K3 — Sıralama ve seçim davranışı tesadüfe bırakılmaz

Bir listeden "ilkini al" yazıldığında, o listenin sırasını neyin belirlediği
açıkça bilinmelidir. Alfabetik sıralama, sözlük ekleme sırası, API'nin dönüş
sırası — hiçbiri niyet beyanı değildir.

- Seçim kriteri **açıkça** kodlanır ve yapılandırmaya konur.
- Hangi seçeneğin seçildiği **kayda geçirilir**, böylece sonradan denetlenebilir.

### K4 — Sayfalama ilerlemiyorsa hata fırlatılır

Sayfalı API'lerde her turda ilerlemenin gerçekleştiği doğrulanır. İlerleme yoksa:

- **Sessizce kabul edilmez** (eksik veri) ve **sonsuza kadar denenmez** (döngü).
- `RuntimeError` fırlatılır. Eksik veriyle devam etmektense durmak yeğdir.
- Farklı sayfalama parametreleri (`continuation-token`, `start-after`, `marker`)
  aynı sunucuda **farklı davranabilir**; kullanılan parametrenin o kovada
  çalıştığı test edilmeden güvenilmez.

### K5 — Metin kodlaması açıkça belirtilir

Alt süreç çıktısı, dosya okuma/yazma ve ağ yanıtlarında kodlama **her zaman**
açıkça verilir. Platform varsayılanına güvenilmez.

- Alt süreç çıktısı bayt olarak alınır, kodlama bilinçli seçilerek çözülür.
- Çözme hatası yutulmaz; en azından `errors="replace"` ile çözülüp **durum
  bildirilir**.

### K6 — Her ölçüm modülü, bilinen cevaplı bir girdiyle önce kendisi test edilir

**En önemli kural. Faz 3'te zorunludur, şimdiden alışkanlık haline getirilir.**

Bir modülle ölçüm yapmadan önce, o modülün **cevabı önceden bilinen** bir girdi
üzerinde doğru cevabı verdiği gösterilir.

- Test girdisi, ölçülecek olgunun **bilinen** bir örneğidir (elle hesaplanmış,
  bağımsız kaynaktan doğrulanmış ya da sentetik olarak üretilmiş).
- Test, modülün **kendi kodunu** kullanır — ayrı bir "test uygulaması" değil.
- Test geçmeden modül ölçüm için kullanılmaz.
- Testin kendisi de çıktı üretir ve `measurements/` altına yazılır.

> **Kendi aracına güvenmeden onunla ölçüm yapma.**

**Test eskirse gevşetilmez.** Bir test kalıyorsa iki ihtimal vardır: kod
bozuktur, ya da davranış bilerek değişmiştir. İkincisi ise test yeni davranışa
göre yeniden yazılır ve **neden değiştiği gerekçesiyle** kaydedilir. "Test
kaldı, testi değiştireyim" refleksi yasaktır; hangi tarafın yanlış olduğu
araştırılmadan test değiştirilmez.


### K7 — Dış kaynakların biçimi zamanla değişir ve bu duyurulmaz

**Bir kaynağı bir kez doğrulamak, o kaynağın tüm geçmişini doğrulamak
değildir.** Aynı borsanın, aynı sembolün, aynı zaman diliminin arşivi, farklı
dönemlerde farklı biçimde olabilir.

- Biçim varsayımları yapılandırmada **"beklenen"** olarak tutulur, **"dayatma"**
  olarak değil.
- Her dosyada biçim **fiilen tespit edilir**: başlık satırı var mı, zaman
  damgasının birimi ne, sütun sırası tutuyor mu, satırlar hangi yönde sıralı.
- Beklenenle uyuşmazlık **kaydedilir** — log'a uyarı, künyeye alan. Sessizce
  düzeltilip geçilmez; düzeltildiği de yazılır.
- Doğrulama örneği **rastgele bir dosya** değil, **dönem dönem** seçilir:
  en eski, orta ve en yeni. Tek bir dosyadan çıkarılan biçim, arşivin
  tamamı için delil sayılmaz.

Bu kural S10 ve S11'den sonra kondu: Binance zaman damgası birimini 2025-01'de
milisaniyeden mikrosaniyeye çevirmiş, vadeli arşivlerine 2022-01'de CSV başlığı
eklemişti. Adım 2'deki biçim doğrulaması **2024-01** dosyasıyla yapılmış ve
doğru sonuç vermişti — ama o dosya, arşivin geri kalanını temsil etmiyordu.

---

## YAŞANMIŞ SESSİZ HATALAR

Her kayıt: *ne oldu · neden fark edilmesi zordu · nasıl yakalandı · hangi kural.*

### S1 — `git status --porcelain` çıktısında ilk dosya adından harf yenmesi

**Ne oldu.** Künye üreticisi `git status --porcelain` çıktısına `.strip()`
uyguluyordu. Porcelain biçimi durum kodunu ilk iki sütunda taşır ve bunlar
boşluk olabilir (`" M dosya"`). `strip()` ilk satırın baştaki boşluğunu silince
`s[3:]` dilimi dosya adından bir harf yiyordu: `measurements/x` → `easurements/x`.

**Neden zordu.** Yalnızca **ilk satırı** etkiliyordu. Listedeki diğer tüm dosya
adları doğruydu, dolayısıyla çıktı genel olarak sağlam görünüyordu.

**Nasıl yakalandı.** Künye JSON'u gözle okunurken tek bir bozuk yol fark edildi.

**Kural.** K3 — kırpma/dilimleme davranışı biçime göre açıkça seçilmeli.

---

### S2 — `pip-licenses` kendini listelemiyor

**Ne oldu.** `requirements.txt`'te 8 doğrudan bağımlılık varken rapor 7 tanesini
gösteriyordu; `pip-licenses` kendisini varsayılan olarak hariç tutuyor.

**Neden zordu.** 7 sayısı da makul; kimse "8 olmalıydı" diye saymıyor.

**Nasıl yakalandı.** `requirements.txt` ile üretilen listenin kümesi
karşılaştırıldı ve fark açıkça hesaplandı.

**Kural.** K1 — eksik kayıt sessizce kabul edilmez; beklenen ile fiili
karşılaştırılır.

---

### S3 — pandas 3.x zaman damgası birimini yükseltmiyor

**Ne oldu.** Parquet turu testi `datetime64[ns]` varsayıyordu; pandas 3.x
`unit="ms"` ile üretilen sütunu `datetime64[ms, UTC]` olarak bırakıyor. Test,
ham değeri `10^6`'ya bölerek tutarlılık kontrolü yapınca **kaldı**.

**Neden zordu.** Hata parquet'te değil, **testin varsayımındaydı**. Yani
"parquet bozuk" diye yanlış sonuca varmak çok kolaydı.

**Nasıl yakalandı.** Kalan kontrolün detayı okundu; `dtype` alanı `[ms, UTC]`
gösteriyordu. Test birim-farkında hale getirildi ve ayrıca gerçek ns
hassasiyetli bir sütun eklendi.

**Kural.** K2 — birim varsayılmaz, `dtype`'tan okunur.

---

### S4 — KuCoin S3 listelemesi sessizce ilk 1000 nesnede kesiliyor

**Ne oldu.** Sayfalama `NextContinuationToken` ile yapılıyordu; KuCoin kovası bu
alanı döndürmüyor. Listeleme ilk 1000 nesnede sessizce durdu ve arşiv
**"Mayıs 2024'te durmuş"** gibi göründü.

**Neden zordu.** 500 dosya, kesintisiz tarih aralığı, tutarlı görünen bir sonuç.
"Bu borsa arşivi güncellemeyi bırakmış" tamamen makul bir bulgu.

**Nasıl yakalandı.** Rapora yazmadan önce doğrudan `HEAD` ile 2026 tarihli bir
dosya soruldu — **200 döndü**. Gerçek kapsam 2026-08-16'ya kadardı.

**Kural.** K1 + K4.

---

### S5 — Boşluk taramasında yanlış zaman dilimi adı

**Ne oldu.** KuCoin boşluk taraması `1min` adıyla sorgu attı; doğru ad `1m`.
60 günün 60'ı da "eksik" çıktı.

**Neden zordu.** "Bu arşivde çok boşluk var" da makul bir bulgudur.

**Nasıl yakalandı.** %100 eksik oranı gerçekçi bulunmadı; dizin listesi
kontrol edildi.

**Kural.** K1 — uç sonuç (hepsi eksik / hiçbiri eksik) önce sorgu hatası
varsayılır.

---

### S6 — IPv6 adresi alfabetik sıralamayla seçiliyordu

**Ne oldu.** `tcp_baglan()` çözülen adresleri `sorted()` ile sıralayıp
**ilkine** bağlanıyordu. Hetzner'in IPv6'sı (`2a01:...`) IPv4'ünden (`78.46...`)
alfabetik olarak önce geldiği için hep IPv6 seçildi; bu makinede IPv6
yönlendirmesi yok. Üç Hetzner hedefinin **%99,8'i** "erişilemez" kaydedildi.
OVH'de IPv4 (`141.95...`) önce geldiği için aynı hata orada görünmedi.

**Neden zordu.** Hedeflerin bir kısmı çalışıyordu, bir kısmı çalışmıyordu — bu,
"o veri merkezleri bizi engelliyor" diye tamamen makul bir hikâye üretiyordu.
Ön testte üçü de çalışmıştı, çünkü ön test `gethostbyname()` (yalnızca IPv4)
kullanıyordu.

**Nasıl yakalandı.** Hata kodu okundu: `WinError 10051` = *ağ erişilemez*,
engellenme değil. Ve hata **ilk sondadan itibaren** vardı, oysa engellenme
zamanla oluşur.

**Kural.** K3 — hangi ailenin seçildiği yapılandırmada açık, kayıtta görünür.

---

### S7 — PowerShell çıktısı kodlama hatası → "hiç olay yok"

**Ne oldu.** Olay günlüğü okuyucusu alt süreç çıktısını `encoding="utf-8"` ile
alıyordu. PowerShell sistem ANSI kod sayfasında yazıyor; Türkçe olay metinleri
çözülemeyip okuma iş parçacığını çökertti. Fonksiyon `hata=None, olaylar=[]`
döndürdü.

**Neden zordu.** **Bu, listenin en tehlikelisi.** Fonksiyon hata bildirmedi,
çökmedi, boş liste döndürdü. Nihai rapor **"ölçüm boyunca hiç yeniden başlatma
olmadı"** diyecekti — gerçekte 3 yeniden başlatma vardı, 2'si temiz değil.

**Nasıl yakalandı.** Makinenin gerçekten yeniden başladığı bağımsız olarak
biliniyordu (sonda ölmüştü). "Sıfır olay" bu bilgiyle çelişti.

**Kural.** K5 + K1. Ayrıca: boş çıktı artık **hata** sayılıyor.

---

### S8 — `Get-WinEvent` zaman penceresini yerel saat sanıyor

**Ne oldu.** `Get-WinEvent -FilterHashtable`, `StartTime`/`EndTime` değerinin
`DateTimeKind` alanını **yok sayar** ve duvar saatini **yerel** kabul eder. UTC
verilince pencere 3 saat kaydı (makine UTC+3) ve sorgu **sessizce boş döndü**.
Beş kapanma penceresinin beşinde de "0 kritik/hata/uyarı kaydı" çıktı.

**Neden zordu.** "Kapanmadan önce hiçbir hata kaydı yok" son derece makul bir
adli bulgudur ve doğrudan yanlış bir sonuca götürürdü: *"sebep yazılım değil."*

**Nasıl yakalandı.** K1 uygulandı: aynı sorgu, sonuç döndürmesi kesin bir
pencereyle çalıştırıldı. 30 günde 841 kayıt döndü ama hedef pencerede 0. Yerel
saatle denendi → **148 kayıt**.

**Kural.** K2 — bu, kuralın en pahalı örneği.

---

### S9 — KuCoin S3 `start-after`'ı da yok sayıyor → sonsuz döngü

**Ne oldu.** S4'ün düzeltmesi `start-after` kullanıyordu. KuCoin kovası bunu da
yok sayıyor: aynı 1000 nesneyi sonsuza kadar döndürüyor. Boyut ölçümü sonsuz
döngüye girdi.

**Neden zordu.** S4'ün düzeltmesi Binance'te doğrulanmıştı; KuCoin'de test
edilmemişti çünkü KuCoin o aşamada ikili aramayla ölçülüyordu. Yani
**düzeltmenin kendisi doğrulanmamıştı.**

**Nasıl yakalandı.** Script 13 dakika çıktı vermeyince süreç incelendi;
sayfalamanın ilerleyip ilerlemediği tek başına test edildi.

**Kural.** K4 + K6 — düzeltme de bir modüldür, o da doğrulanır.

---

### S10 — Binance zaman damgası birimini ORTA YERDE değiştirmiş

**Ne oldu.** Binance spot arşivleri **2025-01'den itibaren** zaman damgalarını
milisaniyeden **mikrosaniyeye** çevirmiş. 2024-12 dosyasında `1733011200000`,
2025-01 dosyasında `1735689600000000`. Yapılandırmada tek bir
`zaman_birimi: milisaniye` vardı.

**Neden zordu.** Aynı kaynağın, aynı sembolün, aynı zaman diliminin dosyaları.
Adım 2 araştırmasında biçim doğrulaması **2024-01** dosyasıyla yapılmıştı ve
doğruydu. Bir kaynağın biçimini bir kez doğrulamak, o kaynağın **tüm geçmişi**
için yeterli değil.

Fark edilmeseydi: 2025 ve 2026 verisi **56.000 yılına** tarihlenirdi. Fiyatlar
doğru, hacimler doğru, satır sayısı doğru — yalnızca tarihler saçma. Ve
kronolojik sıralama yapıldığı için bu satırlar dosyanın SONUNA giderdi;
"en yeni veri" gibi görünürlerdi.

**Nasıl yakalandı.** K2 uyarınca konan makul-tarih kapısı (2010–2050). Kapı
olmasaydı hata sessizdi.

**Kural.** K2. Ek olarak: birim artık **dosya bazında büyüklükten tespit
ediliyor**, yapılandırmadaki değer yalnızca "beklenen" olarak kullanılıyor ve
uyuşmazlık künyeye yazılıyor.

---

### S11 — Binance vadeli arşivlerine sonradan CSV başlığı eklenmiş

**Ne oldu.** Binance USDT vadeli arşivleri **2022-01'den itibaren** dosyalara
`open_time,open,high,...` başlık satırı eklemiş. 2021-12 ve öncesi başlıksız.
Yapılandırmada tek bir `baslik_satiri: false` vardı.

**Neden zordu.** S10 ile aynı sınıf: aynı kaynak, biçim ortada değişiyor.
Başlık satırı sayıya çevrilemediği için `NaN` üretirdi; `errors="coerce"` ile
okunsaydı tek bir bozuk satır olarak veriye karışır ve fark edilmezdi.

**Nasıl yakalandı.** Zaman sütununda katı sayı dönüşümü (`errors="raise"`
etkisi): "sayıya çevrilemeyen değer" hatası.

**Kural.** K1 + K3. Başlık artık **dosya bazında** tespit ediliyor.

---

### S10–S11 ORTAK DERSİ

> **Bir kaynağın biçimini bir kez doğrulamak yetmez. Kaynaklar biçim değiştirir
> ve bunu duyurmaz.**

Bu yüzden biçim varsayımları artık:
1. Yapılandırmada **beklenen** olarak durur, **dayatma** olarak değil.
2. Her dosyada **fiilen tespit edilir**.
3. Beklenenle uyuşmazlık **künyeye yazılır** ve log'a uyarı düşer.

Ölçüm sonucu: Binance spot 1h'te 89 dosya milisaniye, 36 dosya mikrosaniye;
vadelide 96 dosyanın 72'si başlıklı. Bu değişiklikler artık her parquet
dosyasının künyesinde `bicim_degisiklikleri` altında kayıtlı.

### S12 — Aynı borsa, farklı piyasada farklı biçim; ve başlık yalan söylüyor

**Ne oldu.** İki ayrı sorun aynı kaynakta çıktı:

1. **KuCoin spot ile vadeli farklı biçim kullanıyor.** Spot `saniye` +
   `time,open,close,high,low,volume,turnover` (7 sütun); vadeli `milisaniye` +
   `time,open,high,low,close,volume` (6 sütun). Üstelik spot hacmi taban varlık
   (BTC), vadeli hacmi **kontrat** cinsinden — aynı birimde değiller.
2. **Vadeli 1d dosyalarının başlığı 6 sütun ilan ediyor ama 2025-02-21 öncesi
   veri satırlarında yalnızca 5 alan var** — hacim sütunu yok. Başlık, dosyada
   olmayan bir sütunu vaat ediyor.

**Neden zordu.** Kaynak düzeyinde tek bir biçim tanımı, aynı borsanın yarısını
sessizce okunamaz hale getirdi: 782/1325 dosya atlandı ve seri **iki yıl geç**
başladı. Kapsam kapısı bunu **kaçırdı**, çünkü yalnızca BİTİŞ tarihini
denetliyordu — bitiş doğruydu.

**Nasıl yakalandı.** Dönüşüm çıktısındaki tarih aralığı elle okundu: 1h serisi
2023-01'den başlarken 1d serisi 2025-02'den başlıyordu. Aynı sembolün iki zaman
diliminin farklı tarihte başlaması mantıksızdı.

**Kural.** K7. İki düzeltme yapıldı:
- Biçim artık **piyasa bazında** geçersiz kılınabiliyor (`piyasalar.<ad>.bicim`).
- Kapsam kapısına **başlangıç sapması** ve **okunamayan dosya oranı** (%1 eşik)
  kapıları eklendi. Yalnızca bitişe bakmak yetmiyor.

Eksik SON sütunlar artık `NaN` ile doldurulup **kaydediliyor**; zorunlu OHLC
sütunlarından biri eksikse hâlâ hata fırlatılıyor.


## ÖRÜNTÜ

Dokuz olayın ortak yanı: **hepsi makul görünen bir sonuç üretti.**

| Sessiz hata | Ürettiği "makul" yanlış sonuç |
|---|---|
| S4 | "KuCoin arşivi Mayıs 2024'te durmuş" |
| S5 | "KuCoin arşivinde çok fazla boşluk var" |
| S6 | "Hetzner veri merkezleri bizi engelliyor" |
| S7 | "Ölçüm boyunca hiç yeniden başlatma olmadı" |
| S8 | "Kapanmadan önce hiçbir hata kaydı yok" |
| S10 | "2025–2026 verisi indi ve işlendi" (gerçekte 56.000 yılına tarihlendi) |
| S11 | "Dosya okundu, bir satır eksik" (gerçekte başlık satırı veriye karıştı) |
| S12 | "KuCoin vadeli 1d verisi 2025'te başlıyor" (gerçekte 2023'ten var, 782 dosya okunamadı) |

Hiçbiri istisna fırlatmadı. Hiçbiri log'a uyarı yazmadı. Beşi de rapora
girseydi, sonraki kararlar yanlış temele oturacaktı.

**Çıkarım:** bir sonucun makul görünmesi, doğruluğunun kanıtı değildir — çoğu
zaman tam tersine, sessiz hatanın imzasıdır.
