# PROJE KURALLARI — gerekçe ve karar kaydı

Bu dosya `docs/DURUM.md`'nin tamamlayıcısıdır. DURUM.md repoyu ve altyapıyı
anlatır; bu dosya **kararların gerekçesini ve bağlayıcılığını** taşır. Buradaki
maddeler proje boyunca değişmez veya yalnızca burada açıkça değiştirilerek
değişir — kod içinde, sohbet sırasında veya bir fazın ortasında sessizce
gevşetilmez.

---

## 1. Sermaye kuralları

- **Sadece kaybedilebilir para.** Aylık sabit ritimle eklenir.
- **Kaybı telafi etmek için ekstra para eklenmez.** Bir dönem kayıpla
  kapandıysa bir sonraki dönemin katkısı büyütülmez.
- **Ödünç veya aile birikimi girmez.**
- **Sermaye yalnızca sistemin kendi kazancıyla ve sabit ritimle büyür.**
  Dışarıdan büyütme yok; büyüme kanıtlanmış performansa bağlı.

**Gerekçe:** Bu proje bir gelir kaynağı değil, bir kanıt üretme sürecidir
(bkz. §7, `docs/DURUM.md` §1). Kayıp kovalama davranışı §6'da tek başına bir
durdurma şartı olarak ayrıca kayıtlı — bu kural onun önlenmesi içindir.

---

## 2. Faz sırası

| Faz | İçerik | Durum |
|---|---|---|
| 0 | Fizibilite — veri, dayanıklılık, maliyet | **Kapandı** |
| 1 | Altyapı kararları / lisans | **Kapandı** — 2026-08-20 (§2.1) |
| 2 | Strateji seçimi | **Kapandı** — dört aile de tükendi (#2/#4 elendi, #1/#3 Faz 3'e gönderildi ve orada reddedildi) |
| 3 | Doğrulama fabrikası | **Kapandı — PROJE DURDURULDU** (§6.1, 2026-08-20). İki tam tur + bir kesin ön-eleme, üçü de reddedildi/elendi. |
| 4 | Maliyet ve icra gerçekçiliği | **Açılmadı** — durdurma kararı öncesinde |
| 5 | Gerçek zamanlı kâğıt ticareti | **Açılmadı** — hiçbir aşamada sermaye riske girmedi |
| 6 | Mikro canlı test | **Açılmadı** |
| 7 | Ölçekleme | **Açılmadı** |

> **PROJE DURDURULDU — 2026-08-20.** Bu haliyle canlıya geçilmiyor. Ayrıntı
> ve resmi karar kaydı: §6.1. Bu bir başarısızlık değil, bir sonuçtur.

**Takvim:** Canlı paraya ~8 ay. Faz 3'ten ilk turda geçen strateji çıkmazsa ve
tur dönülürse toplam **10–14 ay**. Bu bir gecikme değil, para kaybetmeden
öğrenmenin fiyatıdır — takvim asla eşiğin önüne geçmez.

**Faz 5'in süresi kısaltılamaz.** Gerekçe: süreyi belirleyen takvim değil
işlem sayısı ve görülen piyasa rejimi sayısıdır; az örnekle görülen iyi sonuç
şanstan ayırt edilemez.

---

### 2.1 Faz 1 altyapı kararları — 2026-08-20

Bunlar **geri dönülemez** kabul edilir: Faz 3'ün doğrulama hattı, Faz 5'in
kâğıt ticareti ve Faz 6'nın canlı icrası bu seçimlerin üstünde yaşayacak.

| Karar | Seçim | Bağlayıcı gerekçe |
|---|---|---|
| **Framework** | NautilusTrader v1.231.0 (LGPL-3.0-or-later) | **TK-1** — tek belgeli reconciliation sözleşmesi. Süreç medyan 4,32 saatte bir uyarısız ölüyor; kurtarma zayıfsa diğer sekiz kriterin toplamı bir anlam taşımıyor |
| **Durum kalıcılığı** | Memurai v4.1.2 (Windows native Redis) | **TK-1** — otomatik başlatmada tek katman (Windows servisi). Docker iki katman gerektirirdi (Desktop → container), uyarısız kapanma sonrası daha çok arıza noktası |
| **Lisans** | Engel yok; paylaşım şartı doğmuyor | LGPLv3 Bölüm 0, `Strategy` alt sınıflamasını "Application" sayıyor; Bölüm 4 uygulamanın kendi kaynağını istemiyor. GPL-3.0'ın (Freqtrade) çözülmemiş "combined work" riski burada yok |

Ayrıntılı karşılaştırma ve doğrulanmadı-etiketli maddeler:
`reports/04_framework_karsilastirma.md`.

**Faz 1 kapanış kanıtı (2026-08-20):** TK-1 kabul testi `9/9` geçti —
Cache→Memurai→AOF zinciri sert öldürmeden sağ çıktı, otomatik kurtarma
elle müdahale olmadan tamamlandı. Ham sonuç:
`measurements/18_tk1_kurtarma_testi.json`.

**Bu kararlarla birlikte doğan iki hatırlatma** (`docs/tasarim_kisitlari.md`):
**TK-4** — sistem paylaşılmadan önce LGPL uyumu için gerçek hukuki teyit
alınır (bu proje kapsamında yapılmadı). **TK-5** — aynı an için Memurai
lisans teyidi.

**Bir kural olarak kaydedilen ders (S17 eki):** *kurulumun başarılı olması,
yapılandırmanın doğru olduğu anlamına gelmez.* Memurai kurulduğunda servis
`Running` + `Automatic` görünüyordu ama AOF kapalıydı, diskte hiç kalıcılık
dosyası yoktu ve servis kurtarma eylemi tanımsızdı — yani TK-1 fiilen
karşılanmıyordu. Bundan sonra kurulan her altyapı bileşeni, "kuruldu"
denmeden önce **davranışıyla** sınanır.

**Faz 3'ün istatistik katmanı framework'ten bağımsızdır.** CPCV, PBO, DSR,
walk-forward, Monte Carlo hiçbir adayda yerleşik değildi (karşılaştırma
§2-5 madde 6); bu katman her durumda kendi kodumuz olacak ve `dogrulama.py`
K6 disipliniyle test edilecek. Framework seçimi bu katmanı kısıtlamıyor.

---

## 3. Faz 2 kararı — strateji aileleri

**Test sırası (birincilden başlayarak):**

1. Zaman serisi momentum / trend takibi — **birincil aday**
2. Kointegrasyona dayalı çift ticareti
3. Kesitsel momentum
4. Düşük frekanslı ortalamaya dönüş

**Rafta:** Funding hasadı — sermaye eşiği (~5.000 $) geçilene kadar
değerlendirmeye alınmaz.

**Elenenler:** Market making, latency-kritik zincir üstü stratejiler (bkz.
`docs/DURUM.md` §1 — kapatılan yol), tüm yüksek frekanslı varyantlar, körü
körüne cüzdan kopyalama.

**Eleme gerekçesi:** Maliyet duvarı. Faz 0 ölçümü ayda 20 turun yılda **%38**,
ayda 100 turun **%91**'ini komisyona yediğini gösterdi (tam rakamlar:
`reports/00_faz0_kapanis_raporu.md` §1.3). Bu frekansları gerektiren aileler,
matematiksel olarak bu sermaye ölçeğinde anlamsız — strateji kalitesinden
bağımsız bir eleme.

### 3.1 Tur sonuçları

| # | Aile | Durum | Sonuç |
|---|---|---|---|
| 1 | Zaman serisi momentum / trend takibi | **REDDEDİLDİ** — Faz 3 Adım 1 (2026-08-20) | Aday (`ma_kesisim, kisa=12, uzun=70`, +0,094) Faz 3'e plato zayıf olduğu bilinerek gönderildi; Adım 1'de kaldı. Ayrıntı §3.5. |
| 2 | Kointegrasyona dayalı çift ticareti | **ELENDİ** (2026-08-20) | Göreli değer rotasyonu (spot, yalnızca uzun). 102 deneme; **0/51 parametre noktası eşit ağırlıklı al-tut'u geçemedi** (en iyi −0,053). |
| 3 | Kesitsel momentum | **REDDEDİLDİ** — Faz 3 Adım 3 (2026-08-20) | Faz 2'de aday çıktı (+0,222), Faz 3'te CPCV'de durdu. Ayrıntı §3.2. |
| 4 | Düşük frekanslı ortalamaya dönüş | **ELENDİ** (2026-08-20) | 70 deneme, yalnızca 1d. **0/35 nokta kıyası geçemedi**; en iyi −0,425 (S19 düzeltmesi sonrası). |

### 3.4 S19 düzeltmesi — aile #1'in elenmesi GEÇERSİZ (2026-08-20)

Aile #4 taranırken bulunan **S19** (`docs/sessiz_hata_kurallari.md`), tek
varlık yolundaki bütün ölçümleri geçersiz kıldı: `maliyet_uygula()`
pozisyonu getiriye çarpmıyordu, dolayısıyla ölçülen şey **al-tut eksi
maliyet**ti ve fazla Sharpe yapısal olarak **her zaman ≤ 0** çıkıyordu.

**Aile #1'in "hiçbir nokta al-tut'u geçemedi" sonucu bir ölçüm değil, bir
totolojiydi.** Bu karar geçersizdir.

Düzeltme sonrası yeniden koşuldu (232 deneme):

| Veri | Strateji SR | Al-tut SR | Fazla | MaxDD (strateji / al-tut) |
|---|---|---|---|---|
| BTCUSDT\|1h | 0,812 | 0,779 | **+0,033** | %72,3 / %83,9 |
| BTCUSDT\|1d | 0,866 | 0,788 | **+0,078** | %69,9 / %83,2 |
| ETHUSDT\|1h | 0,937 | 0,677 | **+0,260** | %75,7 / %94,3 |
| ETHUSDT\|1d | 0,968 | 0,675 | **+0,292** | %63,2 / %94,0 |

Aday: `ma_kesisim · kisa=15 · uzun=75`. Trend takibinin asıl iddiası
(**düşüşü azaltmak**) ilk kez görünür durumda: MaxDD %63-76, al-tut %83-94.

**Ama açık bir zayıflık var:** dört kombinasyonun tamamında kıyası geçen
nokta **58'de 1**. Bu, Faz 3 Adım 2'nin (geniş plato) sınayacağı türden
bir darlıktır ve şimdiden bilinmektedir.

#### 3.4.1 Yoğun sıklaştırma sonucu (2026-08-20) — plato YOK

Darlığın gerçek mi yoksa ızgara seyrekliğinin artefaktı mı olduğunu Faz 3'e
girmeden öğrenmek için adayın çevresi yoğun tarandı: `kisa` 8-30 × `uzun`
55-100, **236 yeni deneme** (defter toplamı **468** — hepsi PBO/DSR'ye dahil).

**Cevap: kısmen artefakt, ama plato yine de yok.**

- Geçen nokta sayısı **1 → 11** çıktı (82 ekonomik olarak geçerli nokta
  içinde, **%13,4**). Yani seyreklik gerçekten gizliyormuş.
- Ama parametre yüzeyi **ezici çoğunlukla negatif** (−0,05 … −0,73);
  pozitif hücreler sıfırın hemen üstünde (+0,011 … +0,094) **dağınık
  adacıklar**.
- En iyi noktanın (`kisa=12, uzun=70`, +0,094) **dört doğrudan
  komşusundan ikisi negatif** — `uzun=65`'te işaret bir ızgara adımında
  +0,094'ten −0,097'ye dönüyor.

Karşılaştırma: aile #3'ün Adım 2 platosu 34 noktanın 29'uydu (%85).
Buradaki %13,4 ve komşu işaret dönmesi, **Faz 3 Adım 2'nin tam olarak
reddetmek için var olduğu** desendir (dar/kırılgan optimum).

**Karar: aday Faz 3'e gönderilmedi** — pahalı bir turu, sonucu ucuz
ölçümle zaten görülebilen bir adaya harcamamak için. Bu bir eşik
uygulaması değil, bir **ön eleme**dir; aday reddedilmedi, *bekletildi*.

**Etkilenmeyen aileler:** #2 ve #3 çift (iki bacaklı) yolu kullanıyordu
(`maliyet_uygula_cift`, doğru hesaplıyor); onların sonuçları geçerliliğini
korur. Faz 3 hattı da aynı doğru fonksiyonu kullanıyor.

---

### 3.5 Aile #1 — Faz 3 sonucu: REDDEDİLDİ (2026-08-20)

**Aday:** `ma_kesisim, kisa=12, uzun=70` (yoğun sıklaştırmanın en iyi noktası,
+0,094 — §3.4.1). **Kullanıcı kararı:** plato zayıf olduğu (%13,4 pozitif,
komşu işaret dönmesi) bilinerek yine de Faz 3'e gönderildi — "sonucu tahmin
ederek değil ölçerek görmek istiyorum."

Geçme kartı: `reports/11_faz3_dogrulama_aile1.md` ·
ham ölçüm: `measurements/28_faz3_dogrulama_aile1.json` ·
script: `scripts/28_faz3_dogrulama_aile1.py`

| Adım | Sonuç |
|---|---|
| 0 Hijyen | GEÇTİ |
| **1 Örneklem (≥100 işlem) VE tek işlem payı (<%25)** | **KALDI** — 1d'de ikisi de: BTCUSDT 60 işlem (payı %43,4) · ETHUSDT 54 işlem (payı %48,6). 1h rahat geçiyor (1514/1570 işlem, payı %2,6/%3,8). |
| 2-10 | **koşulmadı** |

**Durduğu yer beklenenden erken.** §3.4.1'in öngörüsü Adım 2'nin (plato)
kalması yönündeydi; onun yerine Adım 1'de, ve farklı bir mekanizmayla kaldı:
günlük zaman diliminde ~9 yılda yalnızca ~30 tur var, ve bu turlardan biri
(büyük bir boğa rallisini yakalayan) toplam kârın neredeyse yarısını
oluşturuyor. Saatlik zaman diliminde aynı sorun yok (payı %3'ün altında) —
yani darlık yalnızca 1d'de, düşük işlem sayısının doğal sonucu olarak
ortaya çıkıyor.

**K6 refleksiyle değerlendirme:** bu, S19 türü bir "kıyasa şüpheli
benzerlik" tuzağı değil — açıklanabilir bir mekanizma (az sayıda turda tek
bir büyük ralli baskın çıkıyor) ve yalnızca bir zaman diliminde. Ölçüm
aracı değil, stratejinin kendisi bu testte düşük çıktı. Durdurmaya gerek
görülmedi.

**Metodolojik not (dürüstlük kaydı):** aile #3'ün Faz 3 scripti
(`25_faz3_dogrulama.py`) Adım 1'de yalnızca eşik #2'yi (≥100 işlem)
kapılıyordu, eşik #3'ü (tek işlem payı <%25) hesaplayıp raporluyor ama
kapı olarak uygulamıyordu. Bu script (aile #1, tek varlık yolu) §4'ün
*"eşiklerin hepsi sağlanmalı"* kuralını ikisi için de doğrudan uyguladı.
Aile #3'ün sonucunu bu fark ETKİLEMEDİ (o tur zaten Adım 3'te ayrı bir
sebeple kalmıştı) ama kayda geçirilir — ileride biri aile #3'ün geçme
kartını yeniden okursa eşik #3'ün orada fiilen kapı olmadığını bilsin.

**Deneme sayısı:** Adım 4/5 aile #1'in TÜM deftöründen (üç varyant, 468
deneme) canlı okunacaktı; Adım 1'de kalındığı için koşulmadı.

---

### 3.3 Aile #3 — Faz 3 sonucu: REDDEDİLDİ (2026-08-20)

**Aday:** kesitsel momentum, `esik=0,05 · pencere_gun=7`.
Geçme kartı: `reports/09_faz3_dogrulama.md` ·
ham ölçüm: `measurements/25_faz3_dogrulama.json`

| Adım | Sonuç |
|---|---|
| 0 Hijyen | GEÇTİ |
| 1 Örneklem (≥100) | GEÇTİ — 187/135 bacak-tutma bölümü |
| 2 Parametre haritası | **GEÇTİ** — geçerli 34 noktanın 29'u pozitif (%85), adayın komşularının hepsi pozitif, sivri uç yok |
| **3 CPCV (p25 > 0)** | **KALDI** — 1h: p25 = +0,090 · **1d: p25 = −0,0017** |
| 4-10 | **koşulmadı** — kural gereği kalan adımdan sonra devam edilmez |

**Durduğu nokta kılpayıydı** (1d medyanı +0,185, bölmelerin %75'i pozitif,
p25 sıfırın binde ikisi altında) — ve tam da bu yüzden kaydedilmesi gerekir:
yakınlık, geçirme gerekçesi sayılmadı. Gerekçe
`docs/sessiz_hata_kurallari.md` **K9** olarak kurala çevrildi.

**Kaldıktan sonra komşu parametre ARANMADI.** Aday Faz 2'de sabitlenmişti;
kalan bir adımdan sonra komşu aramak doğrulama hattını parametre aramaya
çevirir ve PBO/DSR düzeltmesini geçersiz kılar. CPCV yapılandırması da
(8 grup / 2 test bloğu / embargo = pencere uzunluğu) sonucu gördükten
sonra sorgulanmadı.

**Bu tur boş geçmedi:** Adım 2'de ortaya çıkan ekonomik geçerlilik sorunu,
bu adaya özel bir istisna olarak değil **genel ve ileriye dönük bir kural**
olarak yazıldı (§4.1) ve geriye dönük adaletlilik kontrolünden geçti.

---

### 3.2 Faz 2 çıkış kararı — 2026-08-20

**Aile #4 beklenmeden Faz 3'e geçiliyor. Aday: aile #3, en iyi nokta
`esik=0,05, pencere_gun=7`.**

**Gerekçe (kullanıcı):** Faz 3 tam olarak "bu aday gerçek mi şans mı"
sorusuna cevap verecek yerdir. Adayın iki kırmızı bayrağı (eşik
kırılganlığı, düzeltmesiz en-iyi-56 seçimi) **orada test edilecek, burada
tahmin edilmeyecek**. Aile #4 sırada bekliyor; aday Faz 3'te kalırsa
devreye girer.

**Faz 3'te öncelik sırası — adayın özel riskine göre.** Standart 11 adım
(§4) aynen geçerli, ama şu ikisi **en başta ve en sıkı** uygulanır:

1. **Adım 2 — parametre haritası.** `esik=0` civarındaki uçurum özellikle
   incelenir: plato gerçekten **geniş** mi, yoksa **"esik=0 hariç geniş"**
   mi? İkincisi kabul edilebilir bir plato DEĞİLDİR.
2. **Adım 4/5 — PBO/DSR.** Deneme sayısı (**56**) ve tarama uzayının şekli
   künyeden alınır, düzeltme buna göre yapılır.
   Kaynak: `reports/08_faz2_kesitsel_momentum.md.meta.json` →
   `parametreler.deneme_defteri` (`toplam_deneme`, `izgara_tanimi` —
   `asama_1_kaba` + `asama_2_kisa` + `asama_2_uzun` genişletilmiş uzaylar
   dahil).

**Aile #1 — trend takibi (elendi).** Rapor:
`reports/05_faz2_strateji_secimi.md`. Üç varyant (MA kesişimi, Donchian
kırılımı, MA+ATR stop), 204 deneme, BTCUSDT/ETHUSDT × 1h/1d.

Ham sayılar umut verici görünüyordu (dört kombinasyonda da pozitif Sharpe
~0,67). Al-tut kıyası eklenince tablo tersine döndü: en iyi noktalar 1d'de
eşitliğe yakın (−0,004 fazla Sharpe), 1h'de belirgin geride (−0,12).
Maksimum düşüş de azalmıyordu (%83,2 — al-tut ile aynı), oysa trend
takibinin asıl iddiası budur. Bu turun genel dersi
`docs/sessiz_hata_kurallari.md` **K8** olarak kayıtlıdır.

**Elemenin kapsamı — abartılmamalı.** Bu sonuç "trend takibi işe yaramaz"
demek DEĞİLDİR. Ölçülen: *bu aile, **yalnızca uzun** tarafıyla, spot
üzerinde, iki sembolde ve iki zaman diliminde, al-tut'a göre bir şey
katmadı.* Ailenin **kısa tarafı** — düşüş rejimindeki asıl iddiası —
Faz 2 kararı gereği hiç ölçülmedi.

**Kısa taraf hakkında karar (2026-08-20):** şimdi açılmayacak. Vadeli
veriyle genişletmek Faz 1'in kapsamını yeniden açmak olurdu ve literatür
bu konuda net değil ("kanıt: karışık"). Kısa taraf, ileride bir aile
doğrulanır ve sermaye büyürse **ayrı bir genişletme kararı** olarak ele
alınır.

**Aile #2 — kointegrasyon rotasyonu (elendi).** Rapor:
`reports/06_faz2_kointegrasyon.md`. 102 deneme, BTCUSDT~ETHUSDT × 1h/1d.

**Yapısal not:** klasik çift ticareti bir bacağı açığa satar; spotta bu
mümkün olmadığı için uygulanan **(A) göreli değer rotasyonu**dur — göreli
ucuz bacağı tut. Bu varyant **piyasa nötr değildir**, bu yüzden kıyas
"sıfır getiri" değil **eşit ağırlıklı al-tut** seçildi (kullanıcı onayı,
K8 gereği baştan sabitlendi).

Sonuç: taranan 51 parametre noktasının **hiçbiri** her iki veri
kombinasyonunda da kıyası geçemedi; en iyi nokta −0,053 fazla Sharpe.
Sıralama ölçütü ve sıklaştırma merkezi bu turda **baştan** fazla Sharpe'a
göre sabitlendi — aile #1'deki hatanın düzeltmesi.

**(B) gerçek uzun/kısa çift ticareti:** vadeli veri gerektirir (indirilmiş
ve doğrulanmış durumda ama katalogda değil). İstenirse **ayrı bir Faz 1
genişletme kararı** olarak ele alınır — bu turda açılmadı.

**Aile #3 — kesitsel momentum (ADAY ÇIKTI).** Rapor:
`reports/08_faz2_kesitsel_momentum.md`. 56 deneme, BTCUSDT~ETHUSDT × 1h/1d.
Faz 2'nin **ilk pozitif sonucu**.

Ön koşul turu (`reports/07_aile3_on_kosul.md`) iki bölgeyi ayırmıştı; sonuç
beklenenin **tersi** çıktı:

| Bölge | Ön koşul beklentisi | Sonuç |
|---|---|---|
| KISA (7-30 gün) | "aile #2'nin tersi olabilir, beklenti düşük" | **8/11 nokta kıyası geçti**, en iyi +0,222 |
| UZUN (90-270 gün) | "asıl bağımsız hipotez" | **0/11** |

En iyi nokta (`esik=0,05, pencere_gun=7`) her iki zaman diliminde de **tüm**
pasif alternatifleri geçiyor: Sharpe 0,991/0,955 · BTC tek 0,779/0,788 ·
ETH tek 0,677/0,675 · eşit ağırlıklı 0,727/0,733. 2× maliyette Sharpe 0,896.
Ayda ~3 işlem — maliyet duvarından uzak.

**Aile #2'nin negatifi DEĞİL:** otomatik örtüşme kontrolü ters uyum
%39-64 verdi (bayrak eşiği %80). Yani bu, kointegrasyonun ters çevrilmişi
değil.

**Ama iki çekince rapora yazıldı:**
1. **Parametre kırılganlığı** — `esik=0` (bandsız) noktalar KAYBEDİYOR
   (−0,359'a kadar), bandlılar kazanıyor. Kazancın önemli bir kısmı
   momentum sinyalinden değil **devir hızı düşürmekten** geliyor olabilir.
   Faz 3'ün 4. eşiği (geniş plato) tam bunu sınar.
2. **Seçilmiş en iyi noktanın sayısıdır ve yukarı yanlıdır** — 56 denemenin
   en iyisi. Aşırı uyum düzeltmesi Faz 3'ün işi.

---

## 4. Faz 3 eşikleri — önceden sabit, gevşetilmez

Kill criteria ölçümden önce yazılır (Değişmez Kural 4). Aşağıdaki eşiklerin
**hepsi** sağlanmalı; biri bile kalırsa strateji o turda geçmez.

| # | Eşik |
|---|---|
| 1 | Sızıntı testi: karıştırılmış (shuffled) veride kâr yok |
| 2 | ≥100 işlem |
| 3 | Tek işlem, toplam kârın <%25'ini oluşturuyor |
| 4 | Parametre haritasında geniş plato (dar/kırılgan optimum değil) |
| 5 | CPCV dağılımının alt çeyreği pozitif |
| 6 | PBO < 0,30 |
| 7 | DSR pozitif **ve** t-istatistik ≥2,5 (hedef 3,0) |
| 8 | Walk-forward dönemlerinin ≥%60'ı pozitif |
| 9 | Rejim ayrıştırmasında (boğa/ayı/yatay/yüksek vol) hiçbirinde felaket yok |
| 10 | Monte Carlo: %95 senaryoda tolerans içinde |
| 11 | Zamanlama / rebalance seçimine duyarsız |
| 12 | 2× maliyette hâlâ pozitif |

### 4.1 Ekonomik geçerlilik kısıtı — Adım 2'nin plato değerlendirmesi

**Parametre ızgarası, Faz 0'ın maliyet duvarı kısıtını (aylık işlem > 40 →
ekonomik olarak geçersiz) ihlal eden noktaları Adım 2'nin plato
değerlendirmesinden hariç tutar. Bu noktalar backtest'ten SİLİNMEZ; raporda
"ekonomik olarak geçersiz" etiketiyle görünür kalır ve PBO/DSR deneme
sayısına dahil edilmeye DEVAM EDER.**

**Kapsam — dar tutulmuştur.** Kısıt yalnızca **Adım 2'nin plato yargısını**
etkiler. Diğer on adımın hiçbirinde uygulanmaz; özellikle:

- **Deneme sayısı değişmez.** Ekonomik olarak geçersiz bir nokta da
  *arandı*; PBO ve DSR düzeltmesi onu saymaya devam eder. Deneme sayısını
  "temizlemek" kuralı arka kapıdan gevşetmek olurdu.
- Nokta raporda kalır ve etiketlenir — okuyucu neyin neden dışarıda
  bırakıldığını görmeden plato yargısını değerlendiremez.

**Gerekçe.** Eşik #4 (geniş plato) *kırılgan / veri madenciliği ürünü*
optimumu yakalamak için vardır: sonucun tam bir parametre değerine
tutunması. Aylık 40 işlemi aşan bir nokta ise farklı bir sebeple kaybeder —
**bu adaydan bağımsız olarak, Faz 0'da önceden ölçülmüş** bir kısıtı
(`reports/00_faz0_kapanis_raporu.md` §1.3) ihlal ettiği için. O nokta
"kırılgan" değil, **ekonomik olarak uygulanamaz**dır; plato genişliğini
onun üzerinden yargılamak, ölçülmek istenen şeyi ölçmez.

**Bu bir eşik gevşetmesi DEĞİL, test alanının tanımındaki bir
düzeltmedir** — ve bu ayrımın sürdürülebilmesi için kural **ileriye dönük
ve geneldir**: bir sonraki aday için de, o adayın lehine ya da aleyhine
olmasına bakılmaksızın otomatik işler.

**Karar tarihi:** 2026-08-20, aile #3 adayı Adım 2'de dururken alındı.

**Geriye dönük adaletlilik kontrolü (aynı tarihte yapıldı).** Kuralın
yalnızca kazanan adaya yontulmadığı fiilen sınandı — 362 denemenin
tamamı tarandı:

| Aile | Deneme | Duvarı aşan | Maks aylık işlem |
|---|---|---|---|
| #1 trend takibi | 204 | **0** | 39,3 |
| #2 kointegrasyon | 102 | **0** | 13,2 |
| #3 momentum | 56 | **1** | 43,4 |

Kural tek bir noktayı etkiliyor. Ayrıca aile #1 ve #2 **Adım 2'ye hiç
ulaşmadı** (Faz 2'de kıyas karşılaştırmasında elendiler), dolayısıyla kural
onlara yapısal olarak uygulanamazdı. Not: aile #1'in maksimumu 39,3 —
duvarın kılpayı altında; kural o aileye "değmiyor" değil, "kılpayı
değmiyor".

---

**Bağlayıcı ilke:** Bir strateji bu eşikleri geçemezse **eşik değil strateji
değişir.** Eşiği gevşetmek, doğrulama hattının amacını (bkz. `PROJE_DOSYASI...
md` — "Bilinen Zayıf Noktalar") ortadan kaldırır.

---

## 3.6 Kısıtlı kapsam genişletmesi — aile #1 kısa taraf (vadeli) · 2026-08-20

**Karar (kullanıcı):** Faz 3'ün iki tam turu da kaldığında (§3.3, §3.5),
resmi durdurmadan önce **dar ve tek seferlik** bir genişletme açıldı: aile
#1'in kısa tarafı, yalnızca zaten indirilmiş/doğrulanmış vadeli veride
(BTCUSDT/ETHUSDT, 1h/1d), uzun tarafın MEVCUT ızgarasıyla (yeni arama yok).

**Gerekçe:** Bölüm G'nin "iki tam tur" şartı yalnızca **uzun-spot**
evreninde tükendi; trend takibinin literatürdeki asıl iddiası düşüş
rejiminde korunmaktı ve bu hiç sınanmamıştı. "Dört aile denendi ve
tükendi" ile "dört aile denendi, en güçlü adayın asıl iddiası hiç
sınanmadı" arasındaki farkı kapatmak için.

**Kapsam sınırları (uygulandı, aşılmadı):** yeni parametre araması yok,
yeni sinyal/aile yok, yeni veri indirilmedi, aynı ızgara ters yönde
kullanıldı, ayrı ve küçük bir Faz 1 iş paketi (CryptoPerpetual enstrüman
tanımı) açıldı — tam kapsamlı değil.

**Sonuç: ELENDİ.** Rapor: `reports/12_aile1_kisa_taraf.md` · deneme
defteri: `measurements/29_aile1_kisa_journal.jsonl` (436 deneme) · script:
`scripts/29_aile1_kisa_taraf.py`.

| Veri | Kısa taraf Sharpe (kıyas=0, funding hariç) |
|---|---|
| BTCUSDT\|1h | −0,467 |
| BTCUSDT\|1d | −0,256 |
| ETHUSDT\|1h | −0,336 |
| ETHUSDT\|1d | −0,124 |

Dört kombinasyonun TAMAMINDA negatif. Izgaradaki **109 noktanın 0'ı**
(%0,0) dört kombinasyonda birden pozitif Sharpe verdi — darlık değil,
sistematik kayıp. Faz 3'e gönderilmedi (ölçüm bunu gerektirmeyecek kadar
kesin — aile #1'in uzun tarafının §3.4.1'deki ön-eleme disipliniyle aynı
mantık).

**Kıyas kararı (kullanıcı, K8 gereği sonuç görülmeden sabitlendi):**
0 getiri (nakit) — al-tut veya "her zaman kısa al-tut" değil (ikincisi
boğa piyasasında adayı yapay olarak iyi gösterirdi, K8'in önlemeye
çalıştığı tuzağın tersi).

**Funding maliyeti bu ölçümde YOK** (bu NautilusTrader sürümünde
`CryptoPerpetual`'da funding alanı yok, ayrı veri akışı gerekir,
indirilmedi) — sonucu **iyimser** yönde etkiler; dürüstlük kaydı olarak
rapora yazıldı.

**Bu turda bulunan yeni sessiz hata → S20** (`sessiz_hata_kurallari.md`):
vadeli enstrümanın `price_precision`'ı önce CANLI `fapi/v1/exchangeInfo`
tickSize'ından türetilmişti (BTCUSDT → 1); bu, arşivlenmiş 2020-2026
verisiyle uyumsuz kayıplı yuvarlamaya yol açtı (K6 round-trip testi
0,05 farkla yakaladı, hiçbir ölçüme sızmadan). Düzeltme: gözlenen veriden
(spot'takiyle aynı disiplin) price_precision=2.

**AİLE #1 ARTIK HEM UZUN HEM KISA YÖNÜYLE TEST EDİLDİ VE TÜKENDİ.**
Bölüm G değerlendirmesi artık "dört aile hem uzun hem kısa yönüyle
tükendi" temelinde yapılabilir — `docs/DURUM.md` §7g.

---

## 3.7 Geniş sembol evreni — kesitsel momentum GENİŞ EVREN · 2026-08-21

**Karar (kullanıcı):** §6.1 kapanış kaydı geçerliliğini korurken, `docs/DURUM.md`
§7h'deki açık kapılardan biri ("geniş sembol evreni") resmen açıldı.

**Gerekçe:** Kesitsel momentum (aile #3) literatürde geniş evren için
tasarlanmıştır — evrendeki tüm sembolleri geçmiş getiriye göre sıralayıp
üst N'i tutmak. Faz 2/3'te bu aile 2 sembole (BTCUSDT~ETHUSDT) sıkıştırılıp
ikili bir seçime indirgenmişti (§3.2, §3.3) — ailenin haksız/eksik bir
testiydi. Bu tur aileyi ASIL tasarımıyla test etti.

**Kapsam:** yalnızca bu aile, yalnızca spot, yalnızca 1d, 43 sembol
(Binance). Eski dört ailenin (uzun+kısa) sonucu İPTAL EDİLMEDİ — bu ayrı,
ek bir tur.

**Veri (Aşama A):** 43 sembol — bugünün en likit ~35 Binance USDT spot
çifti + 8 tarihsel önemli delist edilmiş sembol (FTM/EOS/XMR/BUSD/FTT/
LUNA/SRM/UST — hayatta kalma yanlılığını azaltmak için). Gerçek
point-in-time piyasa değeri sıralaması ücretsiz kaynaktan pratik sürede
elde edilemedi; kalan yanlılık dürüstlük kaydı olarak
`reports/13_genis_evren_veri.md`'ye yazıldı. Güven haritası: 8 yüksek ·
84 orta · 19 düşük (86 spot kombinasyon).

**Bu turda bulunan yeni sessiz hata → S21** (`docs/sessiz_hata_kurallari.md`):
sembol listesi genişledi, iş üretimi "hepsi 2017'den beri var" varsayımını
üç boyutta (sembol alt sınırı, üst sınırı/delisting, PİYASA) taşıdı —
üçü de düzeltildi. Piyasa boyutunu kullanıcı/koordinatör buldu.

**Aşama B — keşif (24 nokta, doğrulama değil):** parametre uzayı
`n_tut∈{3,5,10} × denge_gün∈{7 haftalık,30 aylık} × pencere_gün∈{30,60,90,180}`.
Kıyas (K8, **sonuç görülmeden** sabitlendi): evrenin eşit ağırlıklı
al-tut'u (dengelenmeden, dönem başındaki mevcut semboller). §4.1 aynen
uygulandı — bu turda hiçbir nokta aylık işlem duvarını (40) aşmadı, hepsi
ekonomik olarak geçerli kaldı.

| Ölçüt | Sonuç |
|---|---|
| Ekonomik geçerli nokta | 24/24 |
| Kıyası geçen (pozitif fazla Sharpe) | **9/24 (%37,5)** |
| En iyi nokta | n_tut=5, denge_gün=7, pencere_gün=30 → fazla +0,461 |

**%37,5 < %70 plato eşiği — GENİŞ PLATO DEĞİL.** Desen ilginç ama karar
kuralını değiştirmiyor (K9): haftalık dengeleme (denge_gün=7) noktalarının
çoğu (10/12) pozitif, aylık dengeleme (denge_gün=30) neredeyse tamamı
(1/12) negatif. Momentumun aylık ölçekte çözülmesi ekonomik olarak makuldür
ama bu, önceden sabitlenmiş 24 noktalık ızgarayı sonuç görüldükten sonra
yalnızca haftalık alt kümeye daraltıp yeniden değerlendirme GEREKÇESİ
DEĞİLDİR — bu tam olarak K9'un yasakladığı şey.

**Sonuç: Faz 3'e GÖNDERİLMEDİ.** Aile #1'in §3.4.1'deki ön-eleme
disipliniyle aynı mantık: dar/kırılgan plato, pahalı bir Faz 3 turuna
değmez. Rapor: `reports/14_kesitsel_momentum_genis.md` · deneme defteri:
`measurements/31_kesitsel_momentum_genis_journal.jsonl` (24 deneme) ·
script: `scripts/31_kesitsel_momentum_genis_kesif.py`.

**BEŞ YÖNTEMİN DE (dört orijinal aile, hem uzun hem kısa yönüyle + bu
geniş evren kesitsel momentum varyantı) TÜKENDİĞİ artık daha sağlam bir
zeminde söylenebilir.** §6.1'in bu ışıkta yeniden değerlendirilmesi
kullanıcıya bırakılır — bu bölüm o kararı DEĞİŞTİRMEZ, yalnızca yeni
kanıtı kaydeder.

---

## 3.8 Faz 5 izleme döngüsü — KÂĞIT TİCARET (gölge mod) · 2026-08-22

**Karar (kullanıcı):** Proje kapanışta beklerken, gerçek para HİÇ girmeden,
kurulu altyapının canlı kalması için bir **kâğıt ticareti izleme döngüsü**
açılır. Bu, §6.1 kapanış kararını DEĞİŞTİRMEZ ve repo kilidine AYKIRI
DEĞİLDİR; çünkü:

1. **Parametre araması YOKTUR.** İzlenen her portföy, MEVCUT tanımlı
   ızgaralardan önceden sabitlenmiş tek bir noktadır (`config/config.yaml`
   `faz5:` bölümü): al-tut tabanları (BTCUSDT/ETHUSDT · 1d) + `ma_kesisim`
   (10/50) × 2 sembol + `donchian_kirilim` (20/10). İzleme sırasında
   parametre/eşik değişikliği yapılamaz (K9); yapılacak olması yeni bir
   karar gerektirir.
2. **Yeni kanıt üretme iddiası YOKTUR.** Döngünün amacı (a) altyapıyı canlı
   tutmak, (b) elenen stratejilerin *ileriye dönük* davranışını gözlemlemek,
   (c) TK-1'in (4,32 saatlik kapanmalar) operasyonel maliyetini sürekli
   ölçmektir. Sonuç görülüp yorumlanması ancak aşağıdaki önceden sabit
   eşiklerle mümkündür.
3. **Gerçek para bu mimariyle MÜMKÜN DEĞİLDİR:** motor yalnızca sanal hesap
   tutar (`src/quant/faz5/motor.py`), borsaya bağlanmaz, API anahtarı
   istemez.

**ÖNCEDEN SABİTLENMİŞ EŞİKLER (K9 — sonuç görülmeden yazıldı):**

| Eşik | Değer |
|---|---|
| Değerlendirme için minimum tur süresi | **90 gün** dolmadan hiçbir yorum yapılmaz |
| Karşılaştırma tabanı (K8) | Aynı sembol/zaman diliminin `altut_*` portföyü; fark olmadan hiçbir sonuç yorumlanmaz |
| Gerçek para (Faz 6 mikro canlı) ön koşulları | (a) ≥90 gün kesintisiz gölge koşusu, (b) ölçülmüş pozitif fazla **ve** Faz 3 eşiklerini geçen ayrı bir doğrulama turu, (c) sermaye ≥ ~5.000 $, (d) TK-1 makine güvenilirliğinin çözülmüş olması. Dördü birden yoksa konu AÇILMAZ. |

**Uygulama:** `scripts/33_faz5_dongusu.py` (yakalama çalıştırıcısı;
idempotent, çökme toleranslı — TK-1 gereği resident daemon değil),
`scripts/34_faz5_oz_testleri.py` (K6: **27/27**, bilinen cevaplı kapalı
formlar + nedensellik/sızıntı + idempotent devam), `scripts/35_faz5_durumu.py`
(tek komutluk durum raporu). Olaylar `measurements/faz5/olaylar.jsonl`,
durumlar `measurements/faz5/portfoy/*.json`.

---

## 3.9 Funding harvesting ailesi — ARAŞTIRMA TURU · 2026-08-22

**Karar (kullanıcı):** §7h'deki "funding harvesting" açık kapısı resmen
açılır. Bu, §6.1'i değiştirmez; repo kilidi uyarınca YENİ bir karar olarak
kaydedilir.

**Strateji biçimi — SABİT, keşif yok:** cash-and-carry = uzun spot +
eşit bedel kısa USDT-M vadeli (BTCUSDT, ETHUSDT). Tek kural: son 30 günün
ortalama funding oranı > 0 iken pozisyon tutulur, ≤ 0 iken kapatılır.
Karar günlük alınır. Parametre araması YAPILMAZ (K9).

**Veri:** Binance fapi public `fundingRate` uç noktası (`scripts/32_funding_veri_edinim.py`
— ham değişmez + journal + künye). Checksum SUNULMUYOR ve tek kaynak → güven
etiketi en fazla ORTA; sonuç buna göre çekincelenir.

**ÖLÇÜTLER VE EŞİKLER — SONUÇ GÖRÜLMEDEN ÖNCE sabitlendi (K9):**

| # | Ölçüt | Eşik |
|---|---|---|
| E1 | Medyan net yıllık taşıma getirisi (funding geliri − 4 bacak taker komisyonu − basis hareketi) | **≥ %8** |
| E2 | En kötü 90 günlük pencerede kümülatif net getiri | **≥ %0** |
| E3 | Pozisyon değiştirme sıklığı | **aylık ≤ 4** |

ÜÇÜ DE GEÇMEDİKÇE aile Faz 6'ya taşınmaz. Herhangi biri kalıcı olarak
başarısızsa aile KAPANIR (Faz 2 disiplini). Ölçüm tarihsel taşıma
ekonomisidir; canlı likidite/kısa-vade sapma riski ayrıca Faz 6 konusudur.

---

## 6.2 FAZ 6 — MİKRO-CANLI DENEME · 2026-08-22

**Karar (kullanıcı):** Faz 6, önceden sabitlenmiş ön koşulların (§3.9 E-tabanı:
90 gün gölge ✓✗ / kenar ✗ / ≥$5k ✗ / makine 🟡) ÜÇÜ SAĞLANMADAN,
kullanıcının açık iradesiyle ve **yalnızca aşağıdaki dar sınırlarla** açılır.
Bu, §3.9'un geçersiz kılınması DEĞİLDİR: burada amaç kenar aramak değil,
**tesisat denemesidir** — sinyal ile gerçek borsa arasındaki zincirin
hatasız çalıştığının kanıtlanması.

**Sabit sınırlar (K9 — sonuç görülmeden yazıldı):**

| # | Kural |
|---|---|
| S1 | Sermaye: **tek seferlik 3.000 TL.** Kayıp halinde ek para konulmaz; kar halinde eklenmez |
| S2 | Yalnızca **spot BTC/USDT**, yalnızca uzun, kaldıraç yok, türev yok |
| S3 | Strateji: `ma_kesisim(kisa=10, uzun=50)` BTC\|1d — parametre değiştirilemez |
| S4 | İşlem sıklığı ≤ **4/ay**; minimum emir büyüklüğü altında emir kurulmaz |
| S5 | **Kill-switch:** toplam hesap değeri girişten itibaren **−%40**'a inerse tüm pozisyon kapatılır, sistem durur, karar kullanıcıya döner |
| S6 | Borsa: Binance global (veri kaynağıyla aynı venue). Anahtarlar çekim izni OLMADAN oluşturulur, makine dışına çıkmaz, depoya girmez |
| S7 | Başarı ölçütü **kâr değildir**: 30 gün boyunca kesintisiz, mutabakatlı (yerel=borsa), uyarılan, denetlenebilir emir akışı = sistem TAMAM |
| S8 | Bu denemenin sonucu hiçbir şekilde §6.1'in veya kapalı ailelerin kararını DEĞİŞTİRMEZ |

**Dürüst beklenti kaydı:** kenar olmadığından beklenen değer bilinemez;
tasarım üst zarar sınırı −%40'tır (~1.200 TL). "Sürekli arttırma" bir hedef
olarak saygıyla kaydedilmiştir ama bu denemenin ölçtüğü şey onun
**sağlanması değil**, sistemin gerçek piyasa koşullarındaki davranışıdır.

---

## 5. Çalışma şekli

- **Kullanıcı aracı rolündedir, kod yazmaz.** Kod, refactor, test ve analiz
  Claude Code tarafından yapılır (bkz. Yol Haritası Bölüm E).
- **Önce plan, onay sonra kod.** Plan onaylanmadan uygulamaya geçilmez.
- **Adım adım, her adımda dur.** Çok adımlı işler tek seferde sonuna kadar
  götürülmez; ara noktalarda durup onay beklenir.
- **Beklenmedik sonuç gizlenmez.** Ölçüm, test veya kod beklenenden farklı bir
  sonuç verdiğinde bu susturulmaz veya "düzeltilip" es geçilmez — olduğu gibi
  raporlanır.
- **K1–K9 ve TK-1..TK-5 bağlayıcıdır.** Yeni kod yazılmadan önce
  `docs/sessiz_hata_kurallari.md` ve `docs/tasarim_kisitlari.md` okunur; bu
  kurallar burada tekrar edilmez.

---

## 6. Durdurma şartları

Aşağıdakilerden biri gerçekleşirse proje durur (bu, başarısızlık değil geçerli
bir sonuçtur):

- Faz 3'ten **iki tam tur** sonunda hiçbir strateji eşikleri geçemezse
  — **GERÇEKLEŞTİ ve KARAR RESMEN ALINDI: 2026-08-20.** Ayrıntı §6.1.
- Maliyet modeli tüm adayları negatife çevirirse
- Kâğıt fazında sistem **12 hafta** insan müdahalesi olmadan ayakta kalamazsa
- Canlı sonuç kâğıttan **açıklanamaz** şekilde saparsa
- **Kayıp kovalama davranışı** başlarsa — bu teknik değil kişisel bir kill
  switch'tir; sistemin değil kullanıcının durdurduğu tek şart budur

---

## 6.1 RESMİ KAPANIŞ KARARI — 2026-08-20

**Karar (kullanıcı):** Proje durduruluyor. Bu haliyle canlıya geçmiyor.

**Gerekçe — §6 madde 1, harfiyen gerçekleşti:** Faz 3'ten iki tam tur
sonunda hiçbir strateji eşikleri geçemedi, ve bu iki turun tükettiği alan
üçüncü bir doğrulayıcı ölçümle (aile #1 kısa taraf) daha da sağlamlaştırıldı:

| Tur | Aile | Kapsam | Sonuç | Durduğu yer |
|---|---|---|---|---|
| Faz 2 eleme | #2 kointegrasyon rotasyonu | spot, uzun | ELENDİ | Faz 2 — 102 deneme, 0/51 nokta kıyası geçti |
| Faz 2 eleme | #4 ortalamaya dönüş | spot, uzun | ELENDİ | Faz 2 — 70 deneme, 0/35 nokta (S19 sonrası) |
| **Faz 3 tur 1** | #3 kesitsel momentum | spot, uzun | **REDDEDİLDİ** | Adım 3 — CPCV p25 (1d) = −0,0017 |
| **Faz 3 tur 2** | #1 trend takibi (uzun) | spot, uzun | **REDDEDİLDİ** | Adım 1 — 1d'de örneklem VE tek-işlem-payı ikisi de kaldı |
| **Ön-eleme (kesin)** | #1 trend takibi (kısa) | vadeli, kısa | **ELENDİ** | Izgara geneli — 109/109 nokta negatif, Faz 3'e gerek kalmadı |

**Toplam deneme sayısı (dört ailenin tamamı, tüm aşamalar, tüm fazlar):**

| Aile | Deneme | Journal |
|---|---|---|
| #1 trend takibi — uzun | 468 | `measurements/19_kesif_journal.jsonl` |
| #1 trend takibi — kısa | 436 | `measurements/29_aile1_kisa_journal.jsonl` |
| #2 kointegrasyon rotasyonu | 102 | `measurements/21_koint_journal.jsonl` |
| #3 kesitsel momentum | 56 | `measurements/23_momentum_journal.jsonl` |
| #4 ortalamaya dönüş | 70 | `measurements/26_aile4_journal.jsonl` |
| **TOPLAM** | **1132** | |

**Bu bir başarısızlık değil, bir sonuçtur.** Proje hiçbir noktada gerçek
sermaye riske atmadı — Faz 5 (kâğıt ticareti) ve Faz 6 (mikro canlı test)
hiç açılmadı. 1132 denemeyle, iki tam Faz 3 doğrulama turuyla ve önceden
sabitlenmiş eşiklerle (hiçbiri sonuç görüldükten sonra gevşetilmeden — K9)
disiplinli bir ölçüm yapıldı ve bu ölçüm "bu dört aile, bu evrende,
bu dönemde işe yaramıyor" sonucuna vardı. Yol haritasının kendi ifadesiyle:
*"kaybetmeden durmak da bir sonuçtur."* Sermaye kuralları (§1) hiçbir
noktada ihlal edilmedi; kayıp kovalama davranışı devreye girmedi çünkü
kayıp hiç olmadı.

**Referans — bu kararın dayandığı disiplin kaydı.** Tam detay
`docs/sessiz_hata_kurallari.md`'de; burada yalnızca liste (ansiklopedi
burada tekrarlanmaz):

*K1-K9 (sessiz hata kuralları — genel, ileriye dönük):*

| # | Başlık |
|---|---|
| K1 | Boş/sıfır sonuç asla "sorun yok" değildir |
| K2 | Zaman dilimi varsayımı asla yapılmaz |
| K3 | Sıralama ve seçim davranışı tesadüfe bırakılmaz |
| K4 | Sayfalama ilerlemiyorsa hata fırlatılır |
| K5 | Metin kodlaması açıkça belirtilir |
| K6 | Her ölçüm modülü, bilinen cevaplı bir girdiyle önce kendisi test edilir |
| K7 | Dış kaynakların biçimi zamanla değişir ve bu duyurulmaz |
| K8 | Bir sonuç, "hiçbir şey yapmama" ile yan yana konmadan yorumlanmaz |
| K9 | Eşiğe yakınlık, eşiği esnetmek için gerekçe değildir |

*S1-S20 (yaşanmış sessiz hatalar — kronolojik değil, konu bazlı sırayla):*

| # | Başlık |
|---|---|
| S1 | `git status --porcelain` çıktısında ilk dosya adından harf yenmesi |
| S2 | `pip-licenses` kendini listelemiyor |
| S3 | pandas 3.x zaman damgası birimini yükseltmiyor |
| S4 | KuCoin S3 listelemesi sessizce ilk 1000 nesnede kesiliyor |
| S5 | Boşluk taramasında yanlış zaman dilimi adı |
| S6 | IPv6 adresi alfabetik sıralamayla seçiliyordu |
| S7 | PowerShell çıktısı kodlama hatası → "hiç olay yok" |
| S8 | `Get-WinEvent` zaman penceresini yerel saat sanıyor |
| S9 | KuCoin S3 `start-after`'ı da yok sayıyor → sonsuz döngü |
| S10 | Binance zaman damgası birimini ORTA YERDE değiştirmiş |
| S11 | Binance vadeli arşivlerine sonradan CSV başlığı eklenmiş |
| S12 | Aynı borsa, farklı piyasada farklı biçim; ve başlık yalan söylüyor |
| S13 | Konsol kodlaması: aynı kök, iki farklı sessizlik |
| S14 | pandas 3.x Copy-on-Write, NautilusTrader'ın yazılabilir buffer varsayımını kırıyor |
| S15 | pandas 3.x'te `DatetimeIndex` varsayılan çözünürlüğü artık ns değil (S3'ün ikizi) |
| S16 | Araştırma ajanının "doğrulanmadı" dediği bir iddia, gerçek sürümde yanlış çıktı |
| S17 | Kurulum başarısızlığı yükseltilmemiş oturuma özgüydü, makine genelinde arıza değildi |
| S18 | Aynı uzunlukta iki seri, hizalı sanıldı |
| S19 | Pozisyon getiriye hiç çarpılmadı: ölçülen şey "al-tut eksi maliyet"ti — **projenin en pahalı hatası, bir aileyi yanlışlıkla eledi** |
| S20 | Canlı borsa parametresi geçmişe uygulandı (yakalandı, ölçüme sızmadı) |

**Rafta kalan, KAPATILMAMIŞ açık kapılar** — bu proje kapsamında elenmedi,
hiç açılmadı; ileride **ayrı bir karar** gerektirir, bu kapanışın bir
parçası değildir. Tam liste ve gerekçe `docs/DURUM.md` §7h.

**REPO KİLİDİ — 2026-08-20 itibarıyla:**

> **Bu kapanış kararından sonra: hiçbir yeni parametre araması, hiçbir
> eşik gevşetmesi, hiçbir "belki şu değişikliğiyle" turu açılmaz.**
> §4'ün bağlayıcı ilkesi son sözdür: *"bir strateji bu eşikleri geçemezse
> eşik değil strateji değişir"* — ve dört ailenin dördü de artık bu
> cümlenin öznesi. Bu dosyadaki hiçbir eşik (§4), hiçbir kural (K1-K9),
> hiçbir tasarım kısıtı (TK-1..TK-5) bu kapanıştan sonra geriye dönük
> gevşetilemez. `docs/DURUM.md` §7h'deki açık kapılardan biri ileride
> açılırsa, bu **yeni bir karar** olarak buraya (yeni bir alt bölüm
> olarak, §6.1'i değiştirmeden) kaydedilir — mevcut kayıt DEĞİŞTİRİLMEZ.

**Güncelleme — 2026-08-20:** `docs/DURUM.md` §7h'deki "geniş sembol evreni"
kapısı resmen açıldı. Gerekçe: kesitsel momentum ailesi (#3) 2 sembole
sıkıştırılmıştı; bu, literatürdeki (geniş evren, göreli sıralama) tasarımına
aykırıydı ve ailenin adil bir testi değildi. Ayrıntı ve sonuç: §3.7,
`reports/13_genis_evren_veri.md`, `reports/14_kesitsel_momentum_genis.md`.
Yukarıdaki §6.1 kaydının GERİ KALANI DEĞİŞMEDİ — dört ailenin (uzun+kısa)
kapanışı geçerliliğini koruyor; bu yalnızca bir açık kapının resmen
açıldığının kaydı.

---

## 7. Bu dosyanın kapsamı

Bu dosya **karar ve gerekçe** taşır; **durum ve ilerleme** taşımaz — o
`docs/DURUM.md`'dedir. Bir karar burada değiştiğinde DURUM.md'nin ilgili
bölümü de güncellenir; ikisi çelişirse bu dosya (kural) bağlayıcıdır, DURUM.md
(anlık durum) ona göre düzeltilir.
