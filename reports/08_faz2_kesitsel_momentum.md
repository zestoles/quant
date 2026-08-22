# FAZ 2 — KESİTSEL MOMENTUM (aile #3)

**Üretim anı (UTC):** 2026-08-20T13:50:38Z
**Üreten:** `scripts/23_kesitsel_momentum_kesif.py`

> **Keşif turu, doğrulama değil.** 'Geçti/kaldı' yok; Faz 3 eşikleri
> burada uygulanmaz.

---

## 1. İki bölge, iki hipotez

Ön koşul ölçümü (`reports/07_aile3_on_kosul.md`) gösterdi: **kısa**
pencere aile #2'nin kointegrasyon sinyaliyle mutabakat %26-32 —
kabaca onun **tersi**; **uzun** pencere %41-43 — bağımsızlığa yakın.

Bu yüzden iki bölge **ayrı tablolarda** ve **ayrı sıklaştırmayla**
raporlanır, tek sıralamada birleştirilmez.

Pencere **gün** cinsindendir: `pencere_gun=90` hem 1h hem 1d serisinde
aynı ekonomik hipotezi (üç aylık göreli performans) test eder. Bar
cinsinden verilseydi aynı sayı iki seride farklı ufuklar anlamına gelirdi.

## 2. Kıyas ve sıralama

**Birincil kıyas:** BTC+ETH eşit ağırlıklı al-tut, **dengelemesiz**.
**Sıralama:** fazla Sharpe = strateji − kıyas, en kötü veri
kombinasyonu üzerinden. Baştan sabit (K8).

| Veri | Kıyas Sharpe | Kıyas MaxDD | Kıyas getiri |
|---|---|---|---|
| `BTCUSDT~ETHUSDT|1d` | 0.733 | 87.0% | 9.7× |
| `BTCUSDT~ETHUSDT|1h` | 0.727 | 87.5% | 9.7× |

## 3. Maliyet

- Komisyon **%0.1** taker · temel kayma **5 bps** (0/20 duyarlılık ayrıca)
- Bacak değişimi **iki işlemdir**; maliyet iki bacağın devir hacmi
  toplamı üzerinden.
- Maliyet duvarı karşılaştırması **aylık İŞLEM** üzerinden yapılır
  (aile #2'de düzeltilen ölçüt — 'aylık tur' rotasyonda etkinliği
  ölçmez ve uyarıyı susturur).

## 4. Deneme sayısı

**Toplam: 56** — Faz 3'ün PBO/DSR hesabına devredilir.

## 5. Aile #2 ile örtüşme — otomatik kontrol

Referans nokta (aile #2, fazla Sharpe ölçütüyle journal'dan seçildi):
`{'cikis_esigi': 0.0, 'giris_esigi': 2.25, 'pencere': 750, 'yeniden_tahmin': 250}`

Her noktanın pozisyon serisi, bu referansın **ters çevrilmiş**
serisiyle karşılaştırılır. Tabloda **aralık** verilir (ortalama
değil): ortalama, bir veri kombinasyonundaki yüksek örtüşmeyi
diğerinin düşüğüyle gizleyip bayrağı susturabilirdi. Bayrak, **en
yüksek** kombinasyon **>%80** olduğunda
ise nokta **⚑** ile bayraklanır: o nokta yeni bir hipotez değil,
aile #2'nin negatifidir ve ayrı bir aile olarak sayılmaz.

## 6. Sonuçlar

### KISA pencere bölgesi (7-30 gün)

Ön koşul: aile #2 ile mutabakat %26-32. **Bu bölgedeki bir kazanan, yeni bir hipotez olmayabilir** — örtüşme sütununa bakın.

| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık İŞLEM | aile #2 ters uyumu (aralık) |
|---|---|---|---|---|---|---|
| esik=0.05, pencere_gun=7 | +0.222 | +0.243 | 0.973 | 81.0% | 3.0 | 39%–64% |
| esik=0.075, pencere_gun=7 | +0.215 | +0.224 | 0.954 | 80.5% | 1.8 | 43%–66% |
| esik=0.05, pencere_gun=14 | +0.185 | +0.210 | 0.939 | 78.5% | 2.3 | 39%–68% |
| esik=0.025, pencere_gun=7 | +0.180 | +0.217 | 0.947 | 82.8% | 5.2 | 42%–61% |
| esik=0.05, pencere_gun=30 | +0.164 | +0.196 | 0.926 | 81.6% | 1.5 | 42%–72% |
| esik=0.1, pencere_gun=30 | +0.129 | +0.150 | 0.880 | 81.4% | 1.0 | 41%–72% |
| esik=0.1, pencere_gun=14 | +0.107 | +0.165 | 0.895 | 82.2% | 1.1 | 39%–68% |
| esik=0.1, pencere_gun=7 | +0.061 | +0.133 | 0.863 | 80.0% | 1.2 | 42%–65% |
| esik=0.0, pencere_gun=30 | -0.171 | -0.022 | 0.708 | 84.6% | 11.8 | 42%–72% |
| esik=0.0, pencere_gun=14 | -0.359 | -0.109 | 0.621 | 88.6% | 18.2 | 41%–66% |

**8/11** nokta her iki veri kombinasyonunda da kıyası geçiyor. En kötü-fazla dağılımı: p25=-0.055, p75=+0.182.

### UZUN pencere bölgesi (90-270 gün)

Ön koşul: aile #2 ile mutabakat %41-43 — **asıl bağımsız hipotez**.

| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık İŞLEM | aile #2 ters uyumu (aralık) |
|---|---|---|---|---|---|---|
| esik=0.05, pencere_gun=270 | -0.092 | -0.070 | 0.660 | 84.9% | 0.5 | 55%–56% |
| esik=0.1, pencere_gun=180 | -0.104 | -0.075 | 0.654 | 84.4% | 0.4 | 51%–56% |
| esik=0.075, pencere_gun=270 | -0.108 | -0.106 | 0.624 | 85.4% | 0.4 | 56%–56% |
| esik=0.05, pencere_gun=180 | -0.123 | -0.114 | 0.616 | 83.0% | 0.6 | 50%–60% |
| esik=0.025, pencere_gun=270 | -0.130 | -0.109 | 0.621 | 84.4% | 0.9 | 55%–56% |
| esik=0.05, pencere_gun=90 | -0.135 | -0.130 | 0.599 | 92.5% | 0.9 | 45%–61% |
| esik=0.1, pencere_gun=90 | -0.135 | -0.128 | 0.601 | 91.5% | 0.5 | 45%–57% |
| esik=0.1, pencere_gun=270 | -0.144 | -0.144 | 0.585 | 86.8% | 0.4 | 55%–56% |
| esik=0.0, pencere_gun=180 | -0.207 | -0.153 | 0.577 | 84.6% | 4.1 | 51%–61% |
| esik=0.0, pencere_gun=270 | -0.271 | -0.197 | 0.533 | 85.9% | 4.3 | 55%–56% |

**0/11** nokta her iki veri kombinasyonunda da kıyası geçiyor. En kötü-fazla dağılımı: p25=-0.176, p75=-0.116.

### Parametre kırılganlığı uyarısı

`esik` (histerezis bandı) sonucu **işaret değiştirecek kadar** etkiliyor:
bandsız (`esik=0`) noktalar kaybediyor, bandlı olanlar kazanıyor. Bu,
kazancın önemli bir bölümünün momentum sinyalinden değil **devir hızı
düşürmekten** geldiğini gösteriyor. Faz 3'ün 4. eşiği (parametre
haritasında geniş plato) tam bu tür bağımlılığı sınar; burada
uygulanmaz, ama okuyucunun görmesi gerekir.

## 7. Maliyet duvarı uyarısı

Hiçbir nokta ayda 40 işlem eşiğini aşmıyor.

## 8. Faz 3'e önerilen bölgeler

**Öneridir, karar değildir** (`docs/PROJE_KURALLARI.md` §5).

**KISA bölge — dikkatle okunmalı:**

1. **esik=0.05, pencere_gun=7** — en kötü fazla **+0.222**
2. **esik=0.075, pencere_gun=7** — en kötü fazla **+0.215**
3. **esik=0.05, pencere_gun=14** — en kötü fazla **+0.185**

---

## 9. Bu turun bilinmeyenleri

- **İki varlıklı evrende 'kesit' bir ikili seçime indirgenir.** Kesitsel
  momentum literatürde geniş evrenlerde anlamlıdır; bu tur ailenin
  literatürdeki hâlini **temsil etmez**.
- Sıralama seçilmiş en iyi noktanındır ve **yukarı yanlıdır**; aşırı uyum
  düzeltmesi yok (CPCV/PBO/DSR — Faz 3).
- Yalnızca **2** veri kombinasyonu; dayanıklılık kanıtı zayıf.
- Örtüşme ölçütü pozisyon serilerini karşılaştırır, **getirileri değil**;
  düşük örtüşme farklı sonuç garantisi vermez.
- Kayma sabit bps; kısmi dolum modellenmedi.
