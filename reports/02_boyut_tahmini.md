# ADIM 3 ÖN ADIMI — İNDİRME BOYUTU

**Üretim anı (UTC):** 2026-08-19T10:31:53Z
**Üreten:** `scripts/06_boyut_tahmini.py`
**Ham veri:** `measurements/06_boyut_tahmini.json`

Bu rapor **tahmin değil ölçümdür**. Sıkıştırılmış boyutlar S3 listelemesinin
`Size` alanından ve `Content-Length` başlığından alınmıştır. Parquet oranı,
temsilî dosyalar **gerçekten indirilip projenin kullanacağı şemayla parquet'e
çevrilerek** ölçülmüştür.

---

## 1. SONUÇ

| Büyüklük | Değer |
|---|---|
| Ham arşiv (sıkıştırılmış) | **1.1 GB** |
| Dosya sayısı | 46,202 |
| Parquet (ağırlıklı tahmin) | **1.73 GB** |
| **TOPLAM DİSK** | **2.83 GB** |

Ham arşivler dönüşümden sonra **silinmez** (`veri.ham_arsivleri_sakla: true`),
bu yüzden toplam = ham + parquet.

---

## 2. KAYNAK BAZINDA

| Kaynak | Dosya | Zip (MB) | Checksum (MB) | Günlük tamamlayıcı (MB) |
|---|---|---|---|---|
| **binance** | 2992 | 874.7 | 0.10 | 18.2 |
| **kucoin** | 42448 | 231.5 | 1.20 | — |
| **gateio** | 762 | 5.7 | 0.00 | — |

- **binance** — birincil; spot + USDT vadeli, dört zaman dilimi, 2017-08'den.
- **kucoin** — denetçi; dört zaman dilimi ama **günlük dosyalar** olduğu için
  dosya sayısı çok yüksek (42,448 nesne).
- **gateio** — denetçi; yalnızca 1h + 1d indirileceği için toplam çok küçük.

---

## 3. ZAMAN DİLİMİ BAZINDA

| ZD | Zip (MB) | Pay | Parquet/zip oranı | Parquet (MB) |
|---|---|---|---|---|
| `1m` | 891.7 | 80.2% | 1.595 | 1422.3 |
| `5m` | 193.2 | 17.4% | 1.4161 | 273.6 |
| `1h` | 24.5 | 2.2% | 1.429 | 35.0 |
| `1d` | 2.3 | 0.2% | 4.8455 | 11.3 |

**1m tek başına toplamın büyük bölümünü oluşturuyor.** Karar gereği 1m
indirilecek ancak trend takibi araştırması 1h/1d üzerinde yürüyecek; 1m şimdilik
**arşiv** niteliğinde ve Faz 4 için saklanıyor.

---

## 4. PARQUET ORANI — ÖLÇÜM

Oran zaman dilimi bazında **ayrı ayrı** ölçüldü. Tek bir zaman diliminden ölçüp
hepsine uygulamak hatalı olurdu.

| ZD | Ay | Satır | Zip (MB) | CSV (MB) | Parquet (MB) | parquet/zip |
|---|---|---|---|---|---|---|
| `1m` | 2018-06 | 42495 | 1.90 | 5.80 | 3.00 | 1.5541 |
| `1m` | 2022-06 | 43200 | 2.10 | 6.20 | 3.30 | 1.5973 |
| `1m` | 2026-06 | 43200 | 2.00 | 6.40 | 3.30 | 1.6336 |
| `5m` | 2018-06 | 8499 | 0.40 | 1.20 | 0.60 | 1.3354 |
| `5m` | 2022-06 | 8640 | 0.40 | 1.30 | 0.60 | 1.3534 |
| `5m` | 2026-06 | 8640 | 0.40 | 1.30 | 0.70 | 1.5596 |
| `1h` | 2018-06 | 709 | 0.00 | 0.10 | 0.10 | 1.4139 |
| `1h` | 2022-06 | 720 | 0.00 | 0.10 | 0.10 | 1.4096 |
| `1h` | 2026-06 | 720 | 0.00 | 0.10 | 0.10 | 1.4635 |
| `1d` | 2018-06 | 30 | 0.00 | 0.00 | 0.00 | 4.9004 |
| `1d` | 2022-06 | 30 | 0.00 | 0.00 | 0.00 | 4.7727 |
| `1d` | 2026-06 | 30 | 0.00 | 0.00 | 0.00 | 4.8633 |

### Parquet neden zip'ten BÜYÜK?

Oranların hepsi 1'in üzerinde: parquet dosyaları kaynak zip'ten büyük çıkıyor.
Sebep, iki dosyanın farklı şeyler saklaması:

- **Zip**, metin CSV saklıyor. Fiyatlar `42283.58000000` gibi ondalık metin;
  tekrar eden sıfırlar ve rakam örüntüleri deflate ile çok iyi sıkışıyor.
- **Parquet**, aynı değerleri `float64` ikili sayı olarak saklıyor. İkili
  gösterimin entropisi yüksek, sıkıştırma payı düşük. Ayrıca projenin şeması
  ek bir `acilis_zamani_utc` sütunu taşıyor.

Bu bir sorun değil, bir takas: parquet sütun bazlı okuma, tip güvenliği ve
şemaya gömülü künye sağlıyor.

### `1d` oranı neden çok yüksek (4.8455)?

Bir aylık 1d dosyası yalnızca ~30 satır. Parquet'in şema, sütun üstbilgileri ve
altbilgi maliyeti sabittir; satır sayısı düştükçe bu sabit maliyet oransal
olarak büyür. Mutlak büyüklük önemsiz (toplam 1d verisi
2.3 MB), bu yüzden toplam
üzerinde etkisi yok.

---

## 5. YÖNTEM

- Binance ve KuCoin: S3 listelemesi (`marker` sayfalaması) her nesnenin `Size`
  alanını döndürüyor → sıkıştırılmış toplam **kesin**.
- Gate.io: listeleme sunmuyor → her ay için `HEAD` ile `Content-Length`.
- Parquet: 4 zaman dilimi × 3 dönem (2018-06 / 2022-06 / 2026-06) = 12 dosya
  indirilip gerçekten dönüştürüldü. Erken/orta/geç dönem seçildi çünkü
  sıkıştırma oranı piyasa volatilitesine göre değişiyor.
- Sayfalama, `docs/sessiz_hata_kurallari.md` **K4** gereği ilerleme kontrolü
  yapıyor; ilerlemezse `RuntimeError` fırlatıyor (bkz. **S4**, **S9**).
