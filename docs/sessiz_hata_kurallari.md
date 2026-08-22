# SESSİZ HATA KURALLARI

> **Bu projenin en büyük tehdidi çöken kod değil, çalışıyormuş gibi görünüp
> makul ama yanlış cevap üreten koddur.**
>
> Çöken kod kendini ihbar eder. Sessiz hata etmez: sayıyı üretir, sayı makul
> görünür, rapora girer, karara etki eder. Faz 3'te bir doğrulama testi sessizce
> yanlış çalışırsa, işe yaramayan bir stratejiye "geçti" damgası basar.

> **Bu tehdit yalnızca kodda değil, ÖLÇÜTTE de vardır.** Kod kusursuz
> çalışırken, yanlış seçilmiş bir ölçüt de aynı sonucu doğurur: doğru
> hesaplanmış, makul görünen, yanlış karara götüren bir sayı. Faz 2'nin ilk
> turu bunun örneğidir — bkz. **K8**.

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

Alt süreç çıktısı, dosya okuma/yazma, ağ yanıtları ve **konsola yazma**da
kodlama **her zaman** açıkça verilir. Platform varsayılanına güvenilmez.

- Alt süreç çıktısı bayt olarak alınır, kodlama bilinçli seçilerek çözülür.
- Çözme hatası yutulmaz; en azından `errors="replace"` ile çözülüp **durum
  bildirilir**.
- **Konsola yazma da bu sınıfa girer, yalnızca alt süreç okuma değil** (S13).
  `print()`/`logger` çağrıları `sys.stdout`'un platform kod sayfasına
  yazar; bu kod sayfası ASCII dışı bir karakteri kodlayamazsa `print()`
  çöker, `logging` üzerinden ise **hiç iz bırakmadan yutulur** — script 0
  çıkış koduyla biter. Bu yüzden stdout/stderr her sürecin başında UTF-8'e
  sabitlenir (`quant/__init__.py`), script bazında değil.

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

### K8 — Bir sonuç, "hiçbir şey yapmama" ile yan yana konmadan yorumlanmaz

**Mutlak bir sayı bir edge kanıtı değildir. Her strateji sonucu, aynı veri
üzerinde en basit alternatifle (kıyas ölçütü) birlikte raporlanır.**

Faz 2'nin ilk turunda trend takibi varyantları dört veri kombinasyonunun
tamamında pozitif Sharpe (~0,67) ve 18/18 parametre noktasında tutarlı
sonuç üretti. Tablolar "umut verici" görünüyordu. Ama aynı dönemde BTC
14 kat yükselmişti: **yalnızca uzun bir strateji, yükselen bir varlıkta
hiçbir beceri olmadan pozitif Sharpe üretir.** Al-tut kıyası eklenince
taranan 204 denemenin hiçbirinin dört kombinasyonun tamamında al-tut'u
geçemediği görüldü; en iyi noktalar 1d'de eşitliğe yakın, 1h'de belirgin
geride kaldı.

Bu, S sınıfı hataların tam kalıbıdır: **hiçbir yerde hata çıkmaz, sayı
makul görünür, karar yanlış temele oturur.** Kıyas olmasaydı bu aile
"3 bölge önerildi" diye Faz 3'e taşınacaktı ve doğrulama hattının tüm
maliyeti, en baştan beri edge içermeyen bir adaya harcanacaktı.

Uygulama kuralları:

- Kıyas ölçütü **rapor aşamasında değil, ölçüt tasarımında** belirlenir;
  sıralama/seçim ölçütü baştan **fazla** (excess) cinsinden olmalıdır.
  Aksi halde ara adımlar (ör. parametre sıklaştırması) yanlış merkez
  etrafında yapılır.
- Kıyas, stratejinin oynadığı **aynı oyunun** en basit hâli olmalıdır:
  yalnızca uzun spot bir strateji için al-tut; nakde çekilme, sabit
  oranlı yeniden dengeleme gibi alternatifler ayrıca değerlendirilebilir.
- Kıyasla eşitlik, üstünlük DEĞİLDİR: aynı Sharpe'ı yarı piyasa
  maruziyetiyle üretmek ilginç olabilir, ama bu ayrı bir iddiadır ve
  ayrıca ölçülmelidir (ör. maksimum düşüş gerçekten azalıyor mu).

### K9 — Eşiğe yakınlık, eşiği esnetmek için gerekçe değildir

**Bir adım eşiğin kılpayı altında kaldıysa bu "aslında geçti" anlamına
gelmez. Protokol yalnızca, adaydan BAĞIMSIZ ve ÖNCEDEN var olan bir
dayanak varsa değişir.**

Bu kural, aynı turda arka arkaya gelen iki olaydan çıktı — ikisi yüzeyde
benzer, özünde zıt:

| | Adım 2 (kabul edildi) | Adım 3 (reddedildi) |
|---|---|---|
| Ne oldu | `esik=0` noktası platoyu bozuyordu | 1d'de CPCV p25 = −0,0017 |
| Dayanak | **Faz 0'ın maliyet duvarı** — bu adaydan bağımsız, aylar önce ölçülmüş | yok; yalnızca sayının sıfıra yakınlığı |
| Doğrulayıcı kanıt | maliyetsiz plato **tamamen düz** → kayıp sinyalden değil maliyetten | yok |
| Sonuç | test alanı tanımı düzeltildi (§4.1), **genel ve ileriye dönük** kural olarak | protokol değişmedi, aday reddedildi |

**Ayırt edici test — bir istisna önerildiğinde sırayla sorulur:**

1. Dayanak bu adaydan **bağımsız** mı, yoksa bu aday için mi üretildi?
2. Dayanak sonucu görmeden **önce** var mıydı?
3. Bağımsız bir ölçüm onu **doğruluyor** mu (ör. maliyetsiz platonun düz
   çıkması)?
4. Kural **genel** yazılabiliyor mu — gelecekteki adayların aleyhine de
   işleyecek şekilde?

Dördü birden "evet" değilse, o bir eşik gevşetmesidir ve
`docs/PROJE_KURALLARI.md` §4 gereği yapılmaz.

**Aynı disiplinin iki uzantısı:**

- **Kalan bir adımdan sonra komşu parametre aranmaz.** Aday Faz 2'de
  sabitlenir; kaldıktan sonra "acaba yanındaki nokta geçer miydi" diye
  bakmak, doğrulama hattını parametre aramaya çevirir ve tüm PBO/DSR
  düzeltmesini geçersiz kılar.
- **Yapılandırma sonucu gördükten sonra sorgulanmaz.** CPCV'nin grup/blok
  sayısı ve embargo uzunluğu gibi seçimler baştan ilan edilir. Farklı ama
  **önceden ilan edilmiş** bir yapılandırma meşrudur; sonucu görüp
  değiştirmek değildir.

---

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

---

### S13 — Konsol kodlaması: aynı kök, iki farklı sessizlik

**Ne oldu.** `16_pencere_durumu.py` bir Unicode `→` karakteri yazdırırken
`UnicodeEncodeError` ile çöktü (konsol kod sayfası `cp1254`, S7'deki PowerShell
kod sayfasıyla aynı sınıf). Bu script `print()` kullanıyordu; çöktüğü için
**fark edildi**.

Ama proje genelinde 17 scriptin 16'sı çıktıyı `print()` değil ortak
`logging_setup.kur()` üzerinden yazıyor. Aynı karakter bir `logger.info()`
çağrısına konup denendiğinde:

```
--- Logging error ---
UnicodeEncodeError: 'charmap' codec can't encode character '→' ...
```

stderr'e basıldı, **ama script çökmedi — çıkış kodu 0 ile bitti.** Sebep
kendi kodumuz değil: `logging.Handler.emit()` yazma hatasını yakalayıp
`handleError()`'a yönlendiriyor, o da traceback'i yazıp **devam ediyor**.
Aynı anda dosya handler'ı (`encoding="utf-8"` ile açık) o satırı doğru
yazdığı için log dosyası temiz görünüyordu — yalnızca **konsolda** o satır
kayboluyordu.

**Neden zordu.** S7'nin ikizi ama ters yönde: S7'de alt süreç çıktısını
okurken çöküyordu (girdi), burada kendi çıktımızı konsola yazarken oluyor
(çıktı). K5 o zaman yalnızca "alt süreç/dosya okuma" olarak yorumlanmıştı;
konsola yazmanın da aynı sınıfa girdiği açık yazılmamıştı. `print()` yolu
çöktüğü için gürültülü, `logging` yolu yutulduğu için sessiz — ikisi de aynı
kökten (`sys.stdout`'un platform kod sayfası) geliyor.

**Nasıl yakalandı.** Çöken script'in traceback'i S7 ile aynı imzayı taşıyordu
(`charmap codec`). Aynı kök hatanın `logging` üzerinden sessiz kaldığı,
mevcut kodda küçük bir tekrar-üretme scriptiyle doğrulandı: aynı karakter
`logger.info()`'a verildi, çıkış kodu 0 döndü, konsolda satır görünmedi.

**Nasıl düzeltildi.** Script bazında yama yapılmadı — tek script'i düzeltmek
diğer 16'sını (ve gelecekteki her yeni script'i) korumasız bırakırdı.
`quant/__init__.py`'de, paket import edilir edilmez `sys.stdout` ve
`sys.stderr` UTF-8'e sabitleniyor (`errors="backslashreplace"` — çözülemeyen
karakter varsa görünür kalsın, `?`'ye dönüşüp kaybolmasın). Bu paket her
script tarafından (doğrudan ya da `quant.config`/`quant.kayit` üzerinden
dolaylı) import edildiği için `print()` kullanan tek script de, `logging`
kullanan 16 script de aynı düzeltmeyi miras alıyor.

**Kontrol edilenler.** Kod tabanındaki tüm geniş `except Exception` blokları
(indirici.py, sonda.py, dogrulama.py, script'ler) tek tek okundu: hiçbiri
`logger`/`print` çağrısının kendisini sarmıyor — sessiz yutulan tek nokta
`logging` modülünün **kendi içindeki** `handleError()` idi, kullanıcı kodunda
değil. `indirici.py:166` ve `06_boyut_tahmini.py:199`'daki `except Exception:
pass` blokları bu koddan bağımsız (journal kapama / HTTP HEAD toplama) ve bu
hatayla ilgisiz, ama genel olarak K5'in "bare except" riski taşıdıkları not
edildi — kapsam dışı bırakıldı, ayrı bir konu.

**Kural.** K5. Ayrıca: kodlama sabitlemesi **script başına değil, tek
merkezi ithal noktasında** yapılır — aksi halde her yeni script aynı hatayı
tazeden üretebilir.

---

### S14 — pandas 3.x Copy-on-Write, NautilusTrader'ın yazılabilir buffer varsayımını kırıyor

**Ne oldu.** Faz 1'de kanonik parquet'i NautilusTrader `Bar` nesnelerine
çeviren köprü yazılırken (`src/quant/nautilus_koprusu.py`), kütüphanenin
resmi `BarDataWrangler.process()` yolu her çağrıda çöktü:
`ValueError: buffer source array is read-only`. Kök neden: `process()`
dahili olarak `data.values`'i Cython'a `double[:]` (yazılabilir memoryview)
olarak veriyor; pandas 3.x'te Copy-on-Write zorunlu hâle geldiği için (artık
kapatılamıyor — `pd.set_option("mode.copy_on_write", False)` sessizce
etkisiz kalıyor, hata vermeden hiçbir şey değiştirmiyor) `.values` her zaman
salt-okunur bir görünüm döndürüyor.

**Neden zordu.** Hata görünür ve anlaşılır (bir Cython `ValueError`'ı) —
S7/S13'ün aksine sessiz değildi. Asıl risk, bunu "kütüphane bozuk, başka
bir dönüşüm yöntemi dene" diyip yüzeysel bir yamayla (ör. veriyi elle
kopyalayıp `.values.flags.writeable = True` ile zorlamak) geçiştirmekti —
bu, `process()`'in kendi içindeki ikinci bir `.values` çağrısını (kendi
ürettiği ara nesnede) etkilemediği için işe yaramadı ve gerçek çözüm için
kaynağı (`wranglers.pyx`, pakette gömülü geliyor) okumak gerekti.

**Nasıl yakalandı.** Kaynak (`wranglers.pyx`) doğrudan okundu:
`process()`'in `data.values`'i `map()` ile `_build_bar()`'a beslediği
görüldü. `_build_bar()` `cpdef` olduğu için Python'dan doğrudan
çağrılabiliyor — çözüm, `process()`'i hiç kullanmamak: kendi ürettiğimiz
(`np.column_stack`, taze/sahipli/yazılabilir) satır dizisiyle
`_build_bar()`'ı doğrudan çağırmak.

**Kural.** K1 + K7. Üçüncü parti bir kütüphanenin "resmi" arayüzü
ortamdaki bir bağımlılık sürümüyle uyuşmadığında, yüzeysel bir zorlama
yerine kaynağı okuyup düşük seviyeli, kontrolü bizde olan bir alternatif
kurulur — ve bu alternatif kendi K6 testiyle doğrulanır (bkz. S13'ün
"kodlama sınıfı" dersiyle aynı aile: platform/kütüphane varsayımına
güvenilmez).

---

### S15 — pandas 3.x'te `DatetimeIndex` varsayılan çözünürlüğü artık ns değil (S3'ün ikizi)

**Ne oldu.** Aynı köprü kodunda, NautilusTrader'ın
`prepare_event_and_init_timestamps()` yardımcı fonksiyonu bir
`pd.DatetimeIndex`'ten ns cinsinden epoch üretmesi beklenirken, üretilen
değer **1000 kat küçük** çıktı — 2024 tarihli bir bar, nanosaniye olarak
yorumlandığında 1970'in ilk aylarına düşüyordu.

**Neden zordu.** Fonksiyon **hiçbir hata fırlatmadı**, geçerli görünen bir
sayı döndürdü — S10/S11'in aynı imzası ("makul görünen ama yanlış sonuç").
Kök neden: pandas 3.x'te `pd.DatetimeIndex(...)` artık varsayılan olarak
`datetime64[us]` (mikrosaniye) çözünürlüğü üretiyor, `datetime64[ns]`
değil. Kütüphane fonksiyonu index'in ns olduğunu varsayıp `.asi8`
benzeri bir dönüşüm yapıyor; birim us olunca sonuç 1000 kat küçük çıkıyor.

**Nasıl yakalandı.** K1: sonuç, bağımsız bilinen bir değerle
(`pd.Timestamp(...).value`) çapraz karşılaştırıldı, 1000 kat fark hemen
görüldü. Bu, `08_modul_oz_testleri.py`'nin `test_saglik` grubunda
zaten yorumla kayıtlı olan **S3 ile birebir aynı hata sınıfı**
("pandas 3.x'te DatetimeIndex çözünürlüğü ns OLMAYABİLİR") — farklı bir
kütüphanede (NautilusTrader) yeniden karşımıza çıktı.

**Kural.** K2 + K7. `DatetimeIndex` her kullanılmadan önce
`.as_unit("ns")` ile **açıkça** ns'ye zorlanır; "pandas zaten ns kullanır"
varsayımı — ki bu artık S3 ve S15 ile iki kez yanlış çıktı — bir daha
yapılmaz. Bu proje ns varsayan her yeni entegrasyonda (üçüncü parti
kütüphane olsun olmasın) aynı kontrol tekrarlanır.

---

### S21 — Sembol listesi genişledi, iş üretimi "hepsi 2017'den beri var" varsayımını üç boyutta taşıdı

**Bağlam.** Geniş sembol evreni iş paketi (2026-08-21), `09_veri_indir.py`
ile 43 sembolün 1h/1d verisi indirilirken.

**Ne oldu — ÜÇ AYRI varyant, aynı kök neden.** `is_listesi.binance_isleri()`
her sembol için aylık arşiv iş listesini piyasa düzeyi sabit bir
`fiili_baslangic`ten (spot: 2017-08) kuruyordu — bu, BTCUSDT/ETHUSDT için
doğruydu (ikisi de o tarihten beri listeli) ama 41 yeni sembolün ÇOĞU
yıllar SONRA listelendi:

1. **Alt sınır (sembol boyutu):** SOLUSDT gibi 2020'de listelenmiş bir
   sembol için 2017-2020 arası ~35 ay, HER BİRİ 5 kez üstel geri çekilmeli
   (5-40 sn) denenip 404 alıyordu.
2. **Üst sınır (aynı boyut, ters uç):** delist edilmiş semboller (FTM, EOS,
   XMR, BUSD, SRM, UST) için arşiv `son_ay`e (indirme anındaki güncel ay)
   kadar GİTMİYOR — aynı retry fırtınası bu kez dizinin sonunda tekrarlandı.
3. **Piyasa boyutu (kullanıcı/koordinatör tarafından bulundu):** sembol
   listesi KAYNAK düzeyinde (`k["semboller"]`) paylaşılıyordu — yalnızca
   SPOT veri istenmişken, aynı 41 sembol usdt_vadeli piyasası için de iş
   üretti. Çoğu sembolün vadeli sözleşmesi ya hiç yok ya da spot'tan çok
   sonra listelendi (BNBUSDT örneği: spot 2017-11, ama override körü körüne
   vadeliye de uygulandı) — üçüncü bir retry fırtınası.

**Nasıl yakalandı.** İlki ve ikincisi kendi taramamda log'daki WARNING
yığınıyla (aynı iş defalarca "5 sn/10 sn/20 sn/40 sn sonra tekrar" diye
loglanıyordu). Üçüncüsü BEN GÖRMEDİM — indirme arka planda sürerken
kullanıcı/koordinatör log'u ayrıca izleyip 21:54 civarındaki
`usdt_vadeli|BNBUSDT|1d|aylik|2018-XX` desenini fark etti ve kök nedeni
(sembol override'ının piyasadan bağımsız uygulanması) doğru teşhis ederek
bana bildirdi — ben yalnızca ilk iki varyantı bulmuştum, üçüncüsünü
gözden kaçırmıştım.

**Düzeltme — üçü de aynı ilkeyle:** hiçbir tarih/kapsam varsayımı BİRDEN
FAZLA boyuta (sembol × piyasa × yön) sessizce taşınmaz; her boyut kendi
override'ını taşır ve override YOKSA en YAKIN (en dar) varsayılana düşülür,
en GENİŞ olana değil. `fiili_baslangic_sembol`/`fiili_bitis_sembol` (spot
S3 listelemesinden CANLI ölçüldü) + piyasa düzeyi `semboller` override'ı
(`usdt_vadeli` artık yalnızca ihtiyaç duyulan BTCUSDT/ETHUSDT'yi görür).

**Kural.** K1 + K7. Bir varsayımı bir boyutta (sembol) düzeltmek, AYNI
varsayımın başka bir boyutta (piyasa) hâlâ geçerli olduğu anlamına gelmez
— her yeni genişletme, "bu varsayım hangi eksenlerde sabitti, şimdi
hangileri artık değişken" sorusu YENİDEN sorularak yapılır. **Bu türden
hatalar tek başlarına küçük görünür (birer WARNING, çökme yok) ama
toplamda saatlerce/günlerce boşa geçen zamana dönüşür** — üçü birlikte,
düzeltilmeden bırakılsaydı bu iş paketinin veri indirme adımı gerçekçi
olarak günler sürebilirdi.

---

### S20 — Canlı borsa parametresi geçmişe uygulandı (yakalandı, ölçüme sızmadı)

**Bağlam.** Aile #1 kısa taraf iş paketi (2026-08-20), `CryptoPerpetual`
enstrüman tanımı yazılırken.

**Ne oldu.** BTCUSDT vadeli enstrümanının `price_precision`'ı, Binance'in
**bugünkü** `fapi/v1/exchangeInfo` yanıtındaki `tickSize=0,10`'dan
(→ price_precision=1) türetildi — spot enstrümanın "canlı doğrulandı"
emsaliyle tutarlı görünen bir seçimdi. Ama bu proje 2020'den bu yana
**arşivlenmiş** kanonik veri taşıyor; tick size zaman içinde değişmiş
olabilir (BTC fiyatı büyüdükçe borsalar tick'i genişletir). Gerçek veri
cent (2 ondalık) hizasındaydı; price_precision=1 ile yuvarlamak eski
barlarda **0,05 birimlik kayıplı yuvarlamaya** yol açtı.

**Neden S19 ile aynı aile.** İkisi de "aracı doğru kuruldu, ama girdiyle
sınanmadı" hatası. S19'da fonksiyon sıfır getiriyle sınandığı için asıl
işi görünmedi; burada enstrüman **hiç gerçek veriyle round-trip
edilmeden** "canlı doğrulama" yeterli sayılmıştı.

**Nasıl yakalandı — ÖLÇÜME SIZMADAN.** Bu turda `08_modul_oz_testleri.py`ye
eklenen round-trip testi (K6: gerçek kanonik veriyle satır satır
karşılaştırma, `nautilus_koprusu`'nun spot testiyle **aynı disiplin**)
BTCUSDT'de 0,0500000000001819 fark verdi — sıfıra yakın tolerans (1e-9)
anında kırıldı. Hiçbir keşif/Faz 3 ölçümü bu enstrümanla çalıştırılmamıştı;
hata üretime hiç girmedi.

**Düzeltme.** "Canlı sorgu" yerine "gözlenen veri" ölçütü: dört
kombinasyonun (BTCUSDT/ETHUSDT × 1h/1d, 58104+2421 satır) TAMAMI cent
hizasında olduğu doğrudan taranarak doğrulandı, price_precision=2'ye
(spot'la aynı) sabitlendi.

**Kural.** K6 + K7. **Bir borsa parametresini "canlı" doğrulamak, o
parametrenin ARŞİVLENMİŞ geçmiş veri için de geçerli olduğunu KANITLAMAZ**
— tick size, lot size, min notional gibi değerler zamanla değişir. Yeni
bir enstrüman/veri kaynağı entegre edilirken hassasiyet seçimi her zaman
**gözlenen veriden** doğrulanır (bu dosyanın barındırdığı en eski
disiplinlerden biri — spot enstrüman zaten bunu yapıyordu; bu olay o
disiplinin GEVŞETİLMEMESİ gerektiğini yeniden kanıtladı), canlı API yanıtı
yalnızca "bugün ne kadar hassas olmalı" sorusuna cevap verir, "geçmiş veri
ne kadar hassastı" sorusuna değil.

---

### S19 — Pozisyon getiriye hiç çarpılmadı: ölçülen şey "al-tut eksi maliyet"ti

**Bu, listenin en pahalısı — bir aileyi yanlışlıkla eledi.**

**Ne oldu.** `olcut.maliyet_uygula()` (tek varlık yolu) şunu döndürüyordu:

```python
return g - degisim * islem_maliyeti      # HATALI
```

`p * g` çarpımı **hiç yoktu**. Pozisyon yalnızca devir hacmi (maliyet)
hesabında kullanılıyor, getiriye uygulanmıyordu. Yani strateji ne yaparsa
yapsın — piyasada olsun ya da nakitte — ölçülen getiri **al-tut getirisi
eksi işlem maliyeti**ydi.

**Sonucu.** Fazla Sharpe (strateji − al-tut) yapısal olarak **her zaman
≤ 0** çıkıyordu; maliyet dışında hiçbir şey ekleyemezdi. Aile #1'in
"hiçbir nokta al-tut'u geçemedi" sonucu bu yüzden bir ölçüm değil, bir
**totoloji**ydi. Aile #4 de aynı yoldan geçti.

**Neden zordu.** Hiçbir yerde hata çıkmadı. Sharpe makul, MaxDD makul,
işlem sayısı makul. Tek ipucu, sayıların al-tut'a **şüpheli derecede
benzemesiydi** — ve o benzerlik "strateji al-tut'u geçemiyor" diye
okunabilecek kadar makul görünüyordu.

**K6 neden yakalamadı.** Maliyet testi **sıfır getirili** bir seriyle
yazılmıştı:

```python
net = olcut.maliyet_uygula([0, 1, 0], [0.0, 0.0, 0.0], 0.001, 0.0)
```

Sıfır getiride `p*g` ile `g` **aynıdır** — eksik çarpım görünmez. Test
maliyet bileşenini doğru sınıyordu; **fonksiyonun asıl işini hiç
sınamıyordu.**

**Nasıl yakalandı.** Aile #4'ün sonuçlarında üç şey aynı anda tuhaftı:
strateji zamanın %21-42'sinde piyasadayken (i) Sharpe'ı al-tut'unkiyle
üçüncü haneye kadar aynı, (ii) MaxDD'si al-tut'unkiyle aynı, (iii) 35
farklı parametre noktasında fazla Sharpe −0,003…−0,011 gibi imkânsız
derecede dar bir bantta. Elle `poz*g` ile fonksiyonun çıktısı
karşılaştırıldı: 0,395 fark.

**Düzeltme.** `return p * g - degisim * islem_maliyeti`. Ayrıca hizasız
dizi artık `ValueError` fırlatıyor.

**Etki alanı (taranarak sınırlandı).** Yalnızca tek varlık yolu:
**aile #1** (trend takibi) ve **aile #4** (ortalamaya dönüş). Aile #2 ve
#3 ile Faz 3 hattı `maliyet_uygula_cift()` kullanıyor — o fonksiyon
`pa*ga + pb*gb - maliyet` hesaplıyor, **doğru**.

**Düzeltme sonrası sonuçlar değişti:**

| Aile | S19 öncesi | S19 sonrası |
|---|---|---|
| #1 trend takibi | "0 nokta al-tut'u geçti" → **elendi** | **1/58 nokta geçti** (`ma_kesisim kisa=15 uzun=75`, en kötü +0,033); MaxDD %63-76 vs al-tut %83-94 |
| #4 ortalamaya dönüş | en iyi −0,003 (sıfıra yakın) | en iyi **−0,425** (kesin negatif) |

**Kural.** K6 + K8. İki ders:

1. **Bir fonksiyonun ASIL işi, yan işiyle birlikte sınanmaz — ayrı
   sınanır.** Maliyet testi maliyeti doğruladı ama çarpımı doğrulamadı.
   Test girdisi, sınanan davranışı **ayırt edebilecek** şekilde seçilir;
   sıfır getiri `p*g` ile `g`'yi ayırt edemez.
2. **Kıyasa şüpheli derecede benzeyen bir sonuç, kıyasın kendisinin
   ölçülüyor olabileceğinin işaretidir.** Özellikle: farklı parametreler
   birbirinden farklı sonuç üretmiyorsa (dar bant), parametre muhtemelen
   hiç uygulanmıyordur.

---

### S18 — Aynı uzunlukta iki seri, hizalı sanıldı

**Ne oldu.** Faz 2 aile #2 (çift ticareti) için BTCUSDT ve ETHUSDT 1h
serileri yüklendi. **İkisi de tam 78.781 bar**, ikisi de aynı tarihte
başlayıp aynı tarihte bitiyor. Eşit uzunluk + eşit uç tarihler, "bu iki
seri hizalı" demek için fazlasıyla ikna edici görünüyordu.

Değildi. `np.array_equal(a.zaman_ms, b.zaman_ms)` **False** döndü:
2018-02-09 09:28 → 2018-02-11 03:28 arasındaki **43 ardışık barın** zaman
damgası saat başında değil, ve BTC ile ETH arasında **11 milisaniye** fark
var (`...:28:14.789` ve `...:28:14.800`). Binance arşivinde o döneme ait
bir kayıt anomalisi.

**Neden tehlikeli.** Çift ticareti iki serinin **aynı ana ait** fiyatlarını
karşılaştırır. Zaman damgasına göre yapılan saf bir birleştirme (inner join)
bu 43 barı sessizce düşürürdü — ya da daha kötüsü, indise göre eşleştirme
yapılsaydı hiç fark edilmezdi ve iki varlık **11 ms kaymayla** eşleşmiş
sayılırdı. İkisi de hata vermez.

Bu, S sınıfının yeni bir üyesi: önceki sessiz hatalar **bir** serinin
biçimiyle ilgiliydi; bu, **iki** serinin birbirine göre konumuyla ilgili.
Tek seri denetlense her ikisi de kusursuz görünür.

**Nasıl yakalandı.** Çift kurulmadan önce hizalama açıkça sınandı —
"aynı uzunlukta, öyleyse hizalı" varsayımı test edildi ve düştü.

**Nasıl çözüldü.** `CiftSerisi.hizala()` zaman damgalarını bar aralığına
(1h → 3.600.000 ms) **yuvarlar**, sonra kesişim alır. Yuvarlama sonrası
78.781 benzersiz damga kalıyor (tekrar yok) ve iki seri birebir hizalanıyor.
Kaç barın yuvarlandığı ve kaç barın kesişimde kaybolduğu künyeye yazılır;
kayıp oran eşiği aşarsa hata fırlatılır — sessizce daraltılmış bir kesişim
üzerinde araştırma yapılmaz (K1).

**Kural.** K1 + K7. Ek olarak: **iki seri birlikte kullanılacaksa,
hizalılıkları varsayılmaz — fiilen sınanır.** Eşit uzunluk hizalılık kanıtı
değildir.

---

### S17 — Kurulum başarısızlığı yükseltilmemiş oturuma özgüydü, makine genelinde arıza değildi

**Ne oldu.** Memurai (TK-5) `winget` ile bu aracın çalıştığı (yükseltilmemiş,
UAC token'ında Administrators "deny only") oturumdan kurulmaya çalışıldığında
`SFXCA: Failed to create temp directory. Error code 5` ile MSI 1603 hatası
verdi. İlk yorum "SYSTEM temp klasörü bozuk/eksik" oldu — ama bu klasör
zaten normalde Administrators'a bile kapalı olduğu için bu çıkarım
**doğrulanamadı**, aşırı iddialıydı. Kullanıcı aynı komutu kendi tam
etkileşimli oturumunda çalıştırınca sorunsuz kuruldu.

**Neden zordu.** Hata mesajı ("Erişim reddedildi") hem "bu makinede genel
bir bozukluk var" hem "bu belirli oturumun izin bağlamı eksik" hikâyesiyle
aynı derecede uyumluydu — ayırt etmek için üçüncü bir veri noktası
(başka bir oturumdan aynı komut) gerekti.

**Nasıl yakalandı.** Aynı komut, ikinci bağımsız bir oturumda (kullanıcının
kendi tam etkileşimli oturumu) çalıştırıldı — K1'in ruhu: "sonuç sıfır/hatalı
çıktığında önce sorgunun/bağlamın kendisi doğrulanmadan yorumlanmaz."

**Kural.** K1. Bir kurulum/komut yükseltilmemiş veya otomasyon bağlamından
başarısız olduğunda, önce "makine genelinde bir sorun mu, yoksa bu
bağlama mı özgü" ayrımı yapılır — ikinci ihtimal atlanıp doğrudan sistem
düzeyinde bir arıza sonucuna varılmaz. Aynı desen tekrar çıkarsa refleks:
**önce kullanıcının kendi (tam yetkili) oturumunda dene.**

**EK — kurulumun geçmesi, yapılandırmanın doğru olduğu anlamına gelmez.**
Memurai kurulduktan sonra servis `Running` ve `StartType: Automatic`
görünüyordu; yüzeysel bakışta TK-1 karşılanmış gibiydi. Fiilen sınandığında
iki ayrı açık çıktı:

1. **AOF kapalıydı** (`appendonly no`). Diskte ne `.aof` ne `.rdb` dosyası
   vardı — RDB anlık görüntü kuralları (en sıkı olanı `60 sn / 10.000
   değişiklik`) hiç tetiklenmemişti. Yazılan bilinen anahtar, kaydetmeden
   sonlanma sonrası tamamen kayboldu. Bu, tam olarak S7 sınıfı bir tuzak:
   NautilusTrader "Redis'e yazdım" der, Redis varsayılan ayarında diske
   yazmaz — **iki katman da kendi işini yapmış görünür, sonuç sessiz veri
   kaybıdır.**
2. **Servis kurtarma eylemi tanımsızdı** (`sc qfailure` boş). Süreç
   öldüğünde servis `Stopped` kaldı ve kendiliğinden dönmedi; `Automatic`
   yalnızca makine yeniden başlarken devreye giriyor.

Üstelik düzeltme sırasında **üçüncü** bir tuzak çıktı: `CONFIG SET
appendonly yes` çalıştı ama `CONFIG REWRITE` "Invalid argument" ile
başarısız oldu (izin sorunu değil; `config_file` yolundaki çift eğik
çizgi şüpheli). Yani ayar yalnızca bellekte açıktı, `memurai.conf` hâlâ
`appendonly no` diyordu — bir sonraki yeniden başlatmada **sessizce geri
dönecekti** ve o an yapılacak bir kalıcılık testi yanlışlıkla "kalıcılık
çalışmıyor" sonucunu verecekti. Bu yüzden `08_modul_oz_testleri.py`'deki
`kalicilik_yapilandirmasi` grubu hem çalışan sunucuyu **hem de conf
dosyasını** ayrı ayrı sınar.

Doğrulama sonuçları (2026-08-20, AOF + servis kurtarma açıkken):
ani ölümden sonra bilinen anahtar birebir döndü, otomatik kurtarma
**5,6 saniyede** tamamlandı.

---

### S16 — Araştırma ajanının "doğrulanmadı" dediği bir iddia, gerçek sürümde yanlış çıktı

**Ne oldu.** Faz 1 framework karşılaştırma raporu (`reports/04_framework_karsilastirma.md`)
için yapılan araştırmada, bir alt-ajan NautilusTrader'ın Cache kalıcılığı
için "Redis (`RedisCacheConfig`) veya PostgreSQL (`PostgresCacheConfig`)"
seçenekleri olduğunu yazmıştı, kaynak göstererek. NautilusTrader gerçekten
kurulup `nautilus_trader.config.DatabaseConfig` doğrudan incelendiğinde
(2026-08-20), `type` alanının yalnızca `{'redis'}` değerini kabul ettiği
görüldü — Postgres seçeneği bu sürümde (1.231.0) **yok**.

**Neden zordu.** Araştırma raporunun kendisi özenliydi, kaynak/tarih
etiketliydi ve o an için makul görünüyordu — ama bir dokümantasyon
sayfasının (muhtemelen eski/nightly bir sürüme ait) okunmasına dayanıyordu,
kurulu koda karşı sınanmamıştı.

**Nasıl yakalandı.** TK-1 kanıtı için gerçek bir Cache backend'i kurmaya
geçilince (Faz 1 iş paketi), `DatabaseConfig`'in kendisi Python'dan
doğrudan import edilip incelendi — bu proje her zaman yaptığı şeyi burada
da yaptı: iddiaya değil, kurulu koda baktı.

**Kural.** K7'nin doğrudan uzantısı: **bir araştırma ajanının bulduğu bir
kaynağı bir kez okumak, o kaynağın hâlâ doğru olduğunu doğrulamak değildir**
— tıpkı bir veri kaynağının biçimini bir kez doğrulamanın tüm geçmişini
doğrulamak olmadığı gibi (S10-S11 ortak dersi). Karar/mimari etkileyen her
araştırma bulgusu, gerçek sistem kurulduğunda yeniden, kodun kendisine
bakılarak sınanır — özellikle "hangi backend'ler destekleniyor" gibi
sürüme duyarlı iddialarda.

---

## ÖRÜNTÜ

On olayın ortak yanı: **hepsi makul görünen bir sonuç üretti.**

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
| S13 | "Script başarıyla bitti" (gerçekte konsol satırı `logging` içinde sessizce yutuldu) |
| S14 | (S14 sessiz değildi — görünür çöktü; listeye "yüzeysel yamayla geçiştirilebilirdi" dersi için eklendi) |
| S15 | "Bar 2024'ten" (gerçekte ts_event 1000 kat küçük, 1970'e düşmüştü) |
| S16 | "NautilusTrader Postgres de destekliyor" (gerçekte kurulu sürüm yalnızca Redis) |
| S17 | "Bu makinede kurulum engelleniyor" (gerçekte yalnızca yükseltilmemiş oturuma özgüydü) |
| S18 | "İki seri de 78.781 bar, hizalılar" (gerçekte 43 bar 11 ms kaymış) |
| S19 | "Trend takibi al-tut'u geçemiyor" (gerçekte pozisyon getiriye hiç uygulanmıyordu) |

Çoğu istisna fırlatmadı, log'a uyarı yazmadı. Rapora girselerdi, sonraki
kararlar yanlış temele oturacaktı.

**Çıkarım:** bir sonucun makul görünmesi, doğruluğunun kanıtı değildir — çoğu
zaman tam tersine, sessiz hatanın imzasıdır.
