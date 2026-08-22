# FAZ 2 — TREND TAKİBİ KEŞİF TURU

**Üretim anı (UTC):** 2026-08-20T14:41:31Z
**Üreten:** `scripts/19_strateji_kesif.py`

> Bu bir **keşif** turudur, doğrulama değil. Amaç Faz 3'e girmeye
> değer parametre bölgeleri **önermektir**. Hiçbir sonuç 'geçti' veya
> 'kaldı' anlamına gelmez; Faz 3 eşikleri (`docs/PROJE_KURALLARI.md` §4) burada UYGULANMAZ.

---

## 1. Tarama uzayı ve deneme sayısı

**Toplam deneme: 232**

Bu sayı Faz 3'e **devredilir**: Deflated Sharpe ve PBO hesapları
doğrudan buna bağlıdır. Eksik sayım DSR'yi sistematik olarak şişirir.
Sayacın atlanamaz olduğu `20_strateji_sozlesme_testi.py` içinde üç
saldırı senaryosuyla (jetonsuz · sahte jeton · tekrar kullanılan
jeton) gösterilmiştir.

| Varyant | Deneme | Izgara ekseni |
|---|---|---|
| `ma_kesisim` | 92 | kisa=[5, 10, 20, 50], uzun=[50, 100, 150, 200] |
| `donchian_kirilim` | 80 | giris=[20, 40, 60, 80, 100], cikis=[10, 20, 40] |
| `ma_atr_stop` | 60 | kisa=[10, 20], uzun=[50, 100], atr_periyot=[14], atr_carpani=[2, 3, 4] |

Veri kombinasyonu: 4 (BTCUSDT/ETHUSDT × 1h/1d, yalnızca Binance spot).

## 2. Maliyet varsayımları

- Komisyon: **%0.1** taker (Binance spot VIP 0) — 
  Faz 0'da ölçüldü, varsayılmadı (`measurements/14_maliyet_envanteri.json`).
- Temel kayma: **5 bps**; duyarlılık için 0 ve 20 bps ayrıca.
- Maliyet giriş ve çıkışta ayrı ayrı uygulanır (1 tur = 2 işlem).
- Yalnızca uzun, spot (Faz 2 kararı).

## 2b. AL-TUT kıyas ölçütü — bu turun en önemli tablosu

Yalnızca uzun bir strateji, yükselmiş bir varlıkta **hiçbir beceri**
olmadan pozitif Sharpe üretir. Aşağıdaki sayılar, aynı dönemde hiçbir
şey yapmamanın (baştan alıp tutmanın) sonucudur. Her strateji sonucu
bunlarla **yan yana** okunmalıdır; tek başına 'pozitif Sharpe' bir
edge kanıtı değildir.

| Veri | AL-TUT Sharpe | AL-TUT MaxDD | AL-TUT toplam getiri |
|---|---|---|---|
| `BTCUSDT|1d` | 0.788 | 83.2% | 14.1× |
| `BTCUSDT|1h` | 0.779 | 83.9% | 14.0× |
| `ETHUSDT|1d` | 0.675 | 94.0% | 5.3× |
| `ETHUSDT|1h` | 0.677 | 94.3% | 5.3× |

Bundan sonraki tablolarda **fazla Sharpe** = strateji Sharpe − 
aynı serideki AL-TUT Sharpe. Sıralama bu ölçüte göre yapılır: 
soru 'para kazandı mı' değil, **'hiçbir şey yapmamaya göre bir şey
kattı mı'**.

## 3. Varyant bazında kaba performans

### `ma_kesisim`

Kısa SMA uzun SMA'nın üstündeyken uzun pozisyon.

| Parametreler | en kötü FAZLA Sharpe | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık tur | 2× maliyette fazla |
|---|---|---|---|---|---|---|
| kisa=15, uzun=75 | +0.033 | +0.166 | 0.896 | 70.3% | 3.3 | -0.066 |
| kisa=15, uzun=100 | -0.005 | +0.111 | 0.841 | 68.9% | 2.7 | -0.076 |
| kisa=20, uzun=100 | -0.024 | +0.066 | 0.796 | 69.7% | 2.5 | -0.107 |
| kisa=35, uzun=100 | -0.031 | +0.016 | 0.746 | 68.9% | 2.2 | -0.135 |
| kisa=10, uzun=100 | -0.038 | +0.079 | 0.809 | 71.2% | 3.2 | -0.143 |
| kisa=10, uzun=200 | -0.039 | +0.011 | 0.741 | 64.1% | 2.1 | -0.137 |
| kisa=20, uzun=75 | -0.052 | +0.118 | 0.848 | 71.6% | 3.1 | -0.095 |
| kisa=35, uzun=75 | -0.096 | +0.121 | 0.851 | 69.4% | 2.8 | -0.073 |

**Parametre duyarlılığı (kaba):** 
en kötü-fazla-Sharpe dağılımı: p25=-0.246, p75=-0.046, yayılım=0.200. 
**1/23** parametre noktası dört kombinasyonun tamamında AL-TUT'u geçiyor.

### `donchian_kirilim`

Önceki N barın en yükseği kırılınca gir, M barın en düşüğü kırılınca çık.

| Parametreler | en kötü FAZLA Sharpe | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık tur | 2× maliyette fazla |
|---|---|---|---|---|---|---|
| cikis=40, giris=90 | -0.038 | +0.046 | 0.776 | 64.2% | 1.4 | -0.066 |
| cikis=40, giris=80 | -0.088 | +0.040 | 0.770 | 65.9% | 1.5 | -0.076 |
| cikis=40, giris=70 | -0.170 | +0.020 | 0.750 | 68.6% | 1.6 | -0.103 |
| cikis=40, giris=100 | -0.179 | -0.025 | 0.705 | 65.6% | 1.3 | -0.134 |
| cikis=40, giris=40 | -0.218 | -0.043 | 0.687 | 74.3% | 2.1 | -0.190 |
| cikis=40, giris=60 | -0.229 | -0.010 | 0.720 | 70.7% | 1.7 | -0.141 |
| cikis=30, giris=90 | -0.261 | -0.027 | 0.703 | 63.2% | 1.6 | -0.161 |
| cikis=30, giris=80 | -0.329 | -0.045 | 0.685 | 63.8% | 1.7 | -0.185 |

**Parametre duyarlılığı (kaba):** 
en kötü-fazla-Sharpe dağılımı: p25=-0.722, p75=-0.227, yayılım=0.495. 
**0/20** parametre noktası dört kombinasyonun tamamında AL-TUT'u geçiyor.

### `ma_atr_stop`

MA kesişimiyle gir, zirveden ATR katı kadar geri çekilince çık.

| Parametreler | en kötü FAZLA Sharpe | ort. fazla | ort. Sharpe | ort. MaxDD | ort. aylık tur | 2× maliyette fazla |
|---|---|---|---|---|---|---|
| atr_carpani=4, atr_periyot=14, kisa=10, uzun=75 | -0.169 | -0.029 | 0.700 | 72.5% | 3.8 | -0.265 |
| atr_carpani=4, atr_periyot=14, kisa=15, uzun=75 | -0.187 | -0.077 | 0.653 | 72.2% | 3.8 | -0.314 |
| atr_carpani=4, atr_periyot=14, kisa=15, uzun=100 | -0.226 | -0.141 | 0.589 | 73.9% | 3.7 | -0.376 |
| atr_carpani=4, atr_periyot=14, kisa=20, uzun=100 | -0.236 | -0.141 | 0.588 | 77.8% | 3.8 | -0.378 |
| atr_carpani=4, atr_periyot=14, kisa=10, uzun=100 | -0.248 | -0.089 | 0.641 | 73.2% | 3.7 | -0.322 |
| atr_carpani=4, atr_periyot=14, kisa=20, uzun=50 | -0.260 | -0.174 | 0.556 | 80.0% | 4.0 | -0.413 |
| atr_carpani=4, atr_periyot=14, kisa=10, uzun=50 | -0.308 | -0.144 | 0.586 | 82.7% | 3.8 | -0.378 |
| atr_carpani=3, atr_periyot=14, kisa=10, uzun=100 | -0.448 | -0.206 | 0.524 | 81.0% | 5.4 | -0.559 |

**Parametre duyarlılığı (kaba):** 
en kötü-fazla-Sharpe dağılımı: p25=-0.815, p75=-0.242, yayılım=0.573. 
**0/15** parametre noktası dört kombinasyonun tamamında AL-TUT'u geçiyor.

## 4. Maliyet duvarı uyarısı

Raporlanan hiçbir nokta ayda 20 tur eşiğini aşmıyor.

## 5. Faz 3'e önerilen bölgeler

**Bunlar önerilerdir, karar değildir.** Hangi bölgenin Faz 3'e
gireceğine kullanıcı karar verir (`docs/PROJE_KURALLARI.md` §5).

1. **`ma_kesisim`** — kisa=15, uzun=75
   - Dört kombinasyonun tamamında AL-TUT'un üstünde; en kötüsü **+0.033** fazla Sharpe.
   - Ortalama işlem sıklığı ayda **3.3 tur** — maliyet duvarı açısından rahat bölgede.

---

## 6. Bu turun bilinmeyenleri

Dürüstlük kaydı — bu rapor neyi **göstermez**:

- Buradaki hiçbir sayı aşırı uyuma karşı düzeltilmemiştir. Sıralama, seçilmiş en iyi noktanın sayılarıdır ve **yukarı yanlıdır**.
- Rejim ayrıştırması, walk-forward, CPCV, PBO, DSR ve Monte Carlo **yapılmamıştır** — hepsi Faz 3'ün işidir.
- Kayma sabit bir bps olarak modellendi; emir defteri derinliğine bağlı gerçekçi kayma Faz 4'te ölçülecektir.
- Kısmi dolum ve dolmayan emirler modellenmemiştir.
- Yalnızca uzun taraf test edildi (Faz 2 kararı); ailenin kısa tarafı hiç görülmedi. Trend takibinin düşüş rejimindeki asıl iddiası bu turda ÖLÇÜLMEDİ.
- **Sıklaştırma aşaması (Aşama 2), ham Sharpe'a göre seçilmiş bir merkezin çevresini taradı** — AL-TUT kıyası rapor aşamasında eklendiği için. Yani sıklaştırma, yanlış ölçüte göre seçilmiş bir bölgede yapıldı. Hiçbir bölge kıyası geçmediğinden sonuç değişmez, ama bir sonraki turda merkez seçimi fazla-Sharpe'a göre yapılmalıdır.
- AL-TUT kıyası tek bir alternatiftir; nakit tutma, sabit oranlı yeniden dengeleme gibi başka kıyaslar denenmedi.
