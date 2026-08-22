# FAZ 2 — AİLE #4: DÜŞÜK FREKANSLI ORTALAMAYA DÖNÜŞ

**Üretim anı (UTC):** 2026-08-20T14:41:32Z
**Üreten:** `scripts/26_aile4_kesif.py`

> **Keşif turu, doğrulama değil.** 'Geçti/kaldı' yok.

---

## 1. Bu aile neden farklı

Önceki üç aile **'hangi varlığı tutayım'** sorusunu soruyordu
(rotasyon/seçim). Bu aile **'ne zaman piyasada olayım'** sorusunu
soruyor — tek varlık, uzun/nakit zamanlama.

## 2. İki tanımsal karar

**(a) Yalnızca 1d.** Gün içi/saatlik varyantlar Faz 2 kararı gereği
elenmiştir: literatürdeki tersine dönüş etkisi kısa vadelidir = sık
işlem = maliyet duvarı. Sonuç: veri kombinasyonu **2** (aile #1'de 4)
— *'en kötü kombinasyon' ölçütü bu yüzden daha zayıf bir dayanıklılık*
*kanıtıdır.*

**(b) Birincil kıyas = AYNI VARLIĞIN al-tut'u**, eşit ağırlıklı
BTC+ETH değil. Gerekçe K8: *kıyas, stratejinin oynadığı aynı oyunun en*
*basit hâli olmalıdır.* Tek varlıkta uzun/nakit oynayan bir stratejiyi
iki varlıklı portföyle kıyaslamak, zamanlama becerisini BTC-ETH göreli
performansıyla karıştırırdı. Eşit ağırlıklı kıyas ikincil olarak verilir.

| Veri | Al-tut Sharpe | Al-tut MaxDD | Al-tut getiri | (ikincil) EA Sharpe |
|---|---|---|---|---|
| `BTCUSDT|1d` | 0.788 | 83.2% | 14.1× | 0.733 |
| `ETHUSDT|1d` | 0.675 | 94.0% | 5.3× | 0.733 |

## 3. Tarama uzayı ve deneme sayısı

**Toplam deneme: 80** — Faz 3'ün PBO/DSR hesabına
devredilir.

- `pencere_gun`: [50, 100, 150, 200] — referans SMA penceresi (gün)
- `sapma_esigi`: [0.05, 0.1, 0.15, 0.2] — girişi tetikleyen aşağı sapma
- `cikis`: ['tam', 'kismi'] — tam: referansa dönüş · kismi: yarı yol

## 4. Maliyet

- Komisyon **%0.1** taker · temel kayma **5 bps**
- Giriş ve çıkışta ayrı ayrı (1 tur = 2 işlem)
- **§4.1** otomatik: aylık işlem > 40 olan noktalar
  'ekonomik olarak geçersiz' etiketlenir, silinmez, deneme sayısında kalır

Hiçbir nokta maliyet duvarını aşmadı — bu aile doğası gereği düşük
frekanslı; beklenen sonuç.

## 5. Sonuçlar

| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık İŞLEM | piyasada |
|---|---|---|---|---|---|---|
| cikis=kismi, pencere_gun=100, sapma_esigi=0.15 | -0.425 | -0.412 | 0.320 | 63.8% | 0.4 | 27% |
| cikis=kismi, pencere_gun=150, sapma_esigi=0.2 | -0.442 | -0.438 | 0.294 | 65.8% | 0.3 | 28% |
| cikis=kismi, pencere_gun=125, sapma_esigi=0.175 | -0.465 | -0.399 | 0.333 | 62.7% | 0.3 | 28% |
| cikis=kismi, pencere_gun=100, sapma_esigi=0.2 | -0.493 | -0.468 | 0.264 | 61.8% | 0.3 | 22% |
| cikis=kismi, pencere_gun=200, sapma_esigi=0.2 | -0.499 | -0.330 | 0.402 | 73.4% | 0.3 | 30% |
| cikis=kismi, pencere_gun=125, sapma_esigi=0.15 | -0.500 | -0.447 | 0.285 | 67.2% | 0.4 | 31% |
| cikis=kismi, pencere_gun=100, sapma_esigi=0.175 | -0.512 | -0.490 | 0.242 | 62.3% | 0.3 | 24% |
| cikis=kismi, pencere_gun=100, sapma_esigi=0.125 | -0.513 | -0.506 | 0.226 | 70.1% | 0.5 | 31% |
| cikis=tam, pencere_gun=150, sapma_esigi=0.2 | -0.524 | -0.410 | 0.322 | 65.5% | 0.2 | 34% |
| cikis=kismi, pencere_gun=50, sapma_esigi=0.2 | -0.529 | -0.437 | 0.294 | 60.0% | 0.3 | 14% |
| cikis=tam, pencere_gun=100, sapma_esigi=0.15 | -0.534 | -0.526 | 0.206 | 70.3% | 0.3 | 34% |
| cikis=kismi, pencere_gun=150, sapma_esigi=0.15 | -0.541 | -0.519 | 0.213 | 67.9% | 0.3 | 32% |

**0/40** nokta her iki kombinasyonda da kıyası geçiyor. En kötü-fazla dağılımı p25=-0.716, p75=-0.532.

## 6. Faz 3'e öneri

> ### Önerilecek bölge YOK.
>
> Hiçbir nokta her iki kombinasyonda da al-tut'u geçemedi.
>
> **Başarısızlık değil, ölçüm sonucu** (yol haritası Bölüm G).

En iyi nokta (kayıt için): `cikis=kismi, pencere_gun=100, sapma_esigi=0.15` · en kötü fazla **-0.425** · ortalama **-0.412**

---

## 7. Bu turun bilinmeyenleri

- Yalnızca **2** veri kombinasyonu (1d kısıtı) — dayanıklılık kanıtı
  önceki ailelerden **zayıf**.
- Sıralama seçilmiş en iyi noktanındır ve **yukarı yanlıdır**.
- Faz 2 dokümanının kendi değerlendirmesi: bu ailede **kanıt zayıf-orta**.
- Kayma sabit bps; kısmi dolum modellenmedi.
- Uzun/nakit; kısa taraf yok (Faz 2 kararı).
