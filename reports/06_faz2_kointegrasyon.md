# FAZ 2 — KOİNTEGRASYON GÖRELİ DEĞER ROTASYONU (aile #2)

**Üretim anı (UTC):** 2026-08-20T13:50:34Z
**Üreten:** `scripts/21_kointegrasyon_kesif.py`

> **Keşif turu, doğrulama değil.** Amaç Faz 3'e girmeye değer parametre
> bölgeleri önermektir. 'Geçti/kaldı' yok; Faz 3 eşikleri burada
> uygulanmaz.

---

## 1. Yapısal not — bu neden klasik çift ticareti DEĞİL

Klasik çift ticareti bir bacağı **açığa satar**. Katalogda yalnızca spot
var ve Faz 2 kararı yalnızca uzun. Burada uygulanan **(A) göreli değer
rotasyonu**: spread'e göre göreli ucuz bacağı tut, eşik içinde nakde çık.

Sonuç: strateji **piyasa nötr DEĞİLDİR**. Bu yüzden kıyas 'sıfır getiri'
değil, eşit ağırlıklı al-tut'tur (K8).

Gerçek uzun/kısa versiyon (B) vadeli veri gerektirir ve ayrı bir Faz 1
genişletme kararıdır — şimdi açılmadı.

## 2. Kıyas ölçütü

**Birincil (sıralama bunun üzerinden):** BTC+ETH eşit ağırlıklı al-tut,
**yeniden dengelemesiz**.

| Veri | Kıyas Sharpe | Kıyas MaxDD | Kıyas getiri | BTC tek | ETH tek |
|---|---|---|---|---|---|
| `BTCUSDT~ETHUSDT|1d` | 0.733 | 87.0% | 9.7× | 0.788 | 0.675 |
| `BTCUSDT~ETHUSDT|1h` | 0.727 | 87.5% | 9.7× | 0.779 | 0.677 |

**Fazla Sharpe** = strateji − birincil kıyas. Sıralama ve sıklaştırma
merkezi **baştan** bu ölçüte göre sabitlendi (aile #1'in düzeltmesi).

## 3. Maliyet varsayımları

- Komisyon **%0.1** taker (Binance spot VIP 0, Faz 0 ölçümü)
- Temel kayma **5 bps**; 0/20 bps duyarlılık ayrıca
- **Bacak değişimi iki işlemdir** (birini sat, diğerini al) — maliyet
  iki bacağın devir hacmi toplamı üzerinden alınır.

> **Neden 'tur' değil 'işlem' raporlanıyor:** rotasyonda `cikis_esigi=0`
> gibi bir ayarda strateji bir kez pozisyona girip nakde hiç dönmez
> (tur = 1) ama bacaklar arasında yüzlerce kez geçiş yapar. 'Aylık tur'
> bu durumda ~0 görünür ve okuyan 'neredeyse hiç işlem yok' sanır —
> maliyet doğru hesaplandığı hâlde. Maliyet duvarı karşılaştırması bu
> yüzden **aylık işlem** üzerinden yapılır (Faz 0'ın 20 tur eşiği =
> 40 işlem).

## 4. Tarama uzayı ve deneme sayısı

**Toplam deneme: 102** — Faz 3'ün PBO/DSR hesabına
devredilir.

- `pencere`: [250, 500, 1000] — hedge oranı tahmin penceresi (bar)
- `yeniden_tahmin`: [50, 250] — parametrelerin tazelenme sıklığı (bar)
- `giris_esigi`: [1.5, 2.0, 2.5] — |z| bu değeri aşınca pozisyon açılır
- `cikis_esigi`: [0.0, 0.5] — |z| bu değerin altına inince nakde çıkılır
- Kısıt: cikis_esigi < giris_esigi ve yeniden_tahmin <= pencere
- Veri kombinasyonu: **2** (BTCUSDT~ETHUSDT|1d, BTCUSDT~ETHUSDT|1h)

> **Sınır:** aile #1'de 4 veri kombinasyonu vardı, burada 2 — çift,
> iki sembolü tek seriye indirgiyor. 'En kötü kombinasyon' ölçütü bu
> yüzden daha zayıf bir dayanıklılık kanıtıdır.

## 5. Sonuçlar

| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık İŞLEM | piyasada | yarı ömür (bar) |
|---|---|---|---|---|---|---|---|
| cikis_esigi=0.0, giris_esigi=2.25, pencere=750, yeniden_tahmin=250 | -0.053 | -0.008 | 0.722 | 84.0% | 0.7 | 88% | 155 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=1000, yeniden_tahmin=150 | -0.101 | -0.098 | 0.632 | 85.0% | 0.6 | 81% | 176 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=750, yeniden_tahmin=150 | -0.103 | -0.033 | 0.697 | 84.7% | 0.8 | 88% | 150 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=1000, yeniden_tahmin=250 | -0.108 | -0.093 | 0.637 | 85.3% | 0.6 | 81% | 219 |
| cikis_esigi=0.0, giris_esigi=2.5, pencere=1000, yeniden_tahmin=250 | -0.132 | -0.082 | 0.647 | 85.1% | 0.6 | 81% | 219 |
| cikis_esigi=0.0, giris_esigi=2.5, pencere=1000, yeniden_tahmin=50 | -0.145 | -0.089 | 0.641 | 83.7% | 0.6 | 81% | 168 |
| cikis_esigi=0.0, giris_esigi=2.0, pencere=1000, yeniden_tahmin=50 | -0.148 | -0.130 | 0.600 | 84.1% | 0.7 | 81% | 168 |
| cikis_esigi=0.0, giris_esigi=2.5, pencere=1000, yeniden_tahmin=150 | -0.160 | -0.113 | 0.617 | 85.7% | 0.6 | 81% | 176 |
| cikis_esigi=0.0, giris_esigi=2.0, pencere=1000, yeniden_tahmin=250 | -0.168 | -0.124 | 0.605 | 86.0% | 0.7 | 81% | 219 |
| cikis_esigi=0.0, giris_esigi=2.5, pencere=750, yeniden_tahmin=250 | -0.185 | -0.140 | 0.590 | 83.8% | 0.6 | 81% | 155 |

**Parametre duyarlılığı:** en kötü-fazla dağılımı p25=-0.599, p75=-0.336. **0/51** nokta her iki kombinasyonda da kıyası geçiyor.

> **Dikkat — en üst sıradaki noktaların hepsinde `cikis_esigi=0.0`.**
> Bu, çıkış koşulunun (|z| <= 0) pratikte hiç tetiklenmediği anlamına
> gelir: strateji bir kez girip nakde dönmez, yalnızca bacak
> değiştirir. Yani bu konfigürasyonlar klasik 'ortalamaya dönüş turu'
> yapmıyor; yavaş bir **göreli değer eğilimi** taşıyor. §6'daki
> 'geri dönmeyen %100' değeri bunun ölçümüdür, bir kırılma kanıtı
> değil.

## 6. İlişki niteliği — yapısal kırılma göstergesi

Kointegrasyon ilişkisi zamanla bozulabilir. Aşağıdaki ölçüt bir **eleme
kriteri değildir**, görünürlük içindir: spread eşiği aştı ama çıkış
eşiğine geri dönmedi mi?

| Parametreler | bölüm | geri dönmeyen | en uzun açık (bar) |
|---|---|---|---|
| cikis_esigi=0.0, giris_esigi=2.25, pencere=750, yeniden_tahmin=250 | 1 | 100% | 77863 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=1000, yeniden_tahmin=150 | 1 | 100% | 77683 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=750, yeniden_tahmin=150 | 1 | 100% | 77874 |
| cikis_esigi=0.0, giris_esigi=2.25, pencere=1000, yeniden_tahmin=250 | 1 | 100% | 77683 |
| cikis_esigi=0.0, giris_esigi=2.5, pencere=1000, yeniden_tahmin=250 | 1 | 100% | 77674 |

## 7. Maliyet duvarı uyarısı

Raporlanan hiçbir nokta ayda 40 işlem eşiğini aşmıyor.

## 8. Faz 3'e önerilen bölgeler

**Öneridir, karar değildir** (`docs/PROJE_KURALLARI.md` §5).

> ### Önerilecek bölge YOK.
>
> Taranan hiçbir parametre noktası, her iki veri kombinasyonunda da
> eşit ağırlıklı al-tut'u geçemedi.
>
> **Başarısızlık değil, ölçüm sonucu** — yol haritası Bölüm G.

En iyi nokta (kayıt için): `cikis_esigi=0.0, giris_esigi=2.25, pencere=750, yeniden_tahmin=250` · en kötü fazla **-0.053** · ortalama **-0.008**

---

## 9. Bu turun bilinmeyenleri

- **Formal kointegrasyon testi (ADF) yapılmadı.** Engle-Granger'ın
  yalnızca birinci aşaması (OLS hedge oranı) uygulandı; gerekçe
  `aileler/kointegrasyon.py` modül dokümanında. Faz 3'e taşınırsa
  formal test orada eklenmelidir.
- Sıralama seçilmiş en iyi noktanın sayılarıdır ve **yukarı yanlıdır**;
  aşırı uyum düzeltmesi yapılmadı (CPCV/PBO/DSR — Faz 3).
- Yalnızca **2** veri kombinasyonu var; dayanıklılık kanıtı zayıf.
- Kayma sabit bps; emir defteri derinliğine bağlı gerçekçi kayma Faz 4.
- Kısmi dolum ve dolmayan emirler modellenmedi.
- Rotasyon **piyasa nötr değildir**; düşüş rejiminde her iki bacak da
  düşerse nakde çıkış dışında koruma yoktur.
