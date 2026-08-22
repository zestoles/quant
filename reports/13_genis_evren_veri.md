# GENİŞ SEMBOL EVRENİ — VERİ RAPORU

**Üretim anı (UTC):** 2026-08-21T00:07:12Z
**Üreten:** `scripts/30_genis_evren_veri.py`

## 0. İndirme durumu — dürüstlük kaydı (manifest 'başarısız' sayısı)

`data/raw/manifest.json` toplamda 197 'başarısız' kayıt gösteriyor. Bu sayı ÇIPLAK yazılırsa yanıltıcı olur (K1) — gerçek durum:

- **18'i GERÇEK, kalıcı bir boşluk:** `FTTUSDT` (spot, 1h), 2022-12..2023-03 arası 4 ay. Muhtemelen FTX'in Kasım 2022 çöküşüyle bağlantılı bir borsa/veri kesintisi — arşivde o aylar hiç yok, gelecekte de gelmeyecek.
- **179'u KALINTI:** iş listesi üretimindeki iki hatanın (sembol başına gerçek listelenme/delist tarihlerinin başta doğru uygulanmaması — bkz. `docs/DURUM.md` §7i, §7j) düzeltilmeden ÖNCEKİ deneme(ler)inden kalan manifest kayıtları (FTM 72 · XRP 58 · BNB 39 · SOL 10). Güncel iş listesi bunları bir daha ÜRETMİYOR — yeniden denenmeyecekler ve gerçek bir veri eksikliğini TEMSİL ETMİYORLAR, yalnızca geçmiş bir hatanın bookkeeping izi. Manifest temizlenmedi (zararsız, silmek riskli/gereksiz) ama bu ayrım burada kayda geçti.

## 1. Sembol seçim yöntemi — dürüstlük kaydı

**Gerçek point-in-time (her dönemde o dönemde var olan piyasa değeri sıralaması) reconstruction YAPILAMADI** — ücretsiz bir kaynaktan (CoinGecko public API denendi) pratik sürede tarihsel top-N sıralaması elde edilemedi (yalnızca tek-coin geçmiş verisi sunuyor, tarihsel sıralanmış anlık görüntü sunmuyor; ücretli kademe gerektiriyor).

**Kullanılan yöntem (yedek plan, önceden onaylı):**

1. Bugünün en yüksek hacimli ~35 Binance USDT spot çifti (istikrarlı paralar, kaldıraçlı token, tokenize hisse ürünleri HARİÇ tutuldu).
2. Buna ek olarak, artık Binance'te işlem GÖRMEYEN ama arşivde verisi hâlâ bulunan 8 tarihsel önemli sembol eklendi (FTM, EOS, XMR — delist edildi; BUSD, FTT, LUNA, SRM, UST — çöküş/regülasyon sonrası kayboldu). Bu, hayatta kalma yanlılığını AZALTIR ama TAM ORTADAN KALDIRMAZ: bugünün top-35'i, GEÇMİŞTE önemli olup sonradan küçülen ama delist EDİLMEMİŞ (hâlâ işlem gören) coinleri kapsamıyor olabilir — bu yönde kalan yanlılık yukarı yönlüdür (sonuç olduğundan iyi görünebilir).

**Toplam evren: 43 sembol.**

---

## 2. Güven haritası (Faz 0'daki AYNI mantık — `guven.py`)

Etiket sayımı: {'orta': 84, 'dusuk': 19, 'yuksek': 8}

| Sembol | Zaman dilimi | Dosya var mı | Güven | Gerekçe (kısa) |
|---|---|---|---|---|
| AAVEUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| AAVEUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| ADAUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 81, 'mikros |
| ADAUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 81, 'mikros |
| ALGOUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 67, 'mikros |
| ALGOUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 67, 'mikros |
| ARBUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 22, 'mikros |
| ARBUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 22, 'mikros |
| ATOMUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| ATOMUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| AVAXUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| AVAXUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| AXSUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 50, 'mikros |
| AXSUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 50, 'mikros |
| BCHUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 62, 'mikros |
| BCHUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 62, 'mikros |
| BNBUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 86, 'mikros |
| BNBUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 86, 'mikros |
| BTCUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikros |
| BTCUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikros |
| BUSDUSDT | 1d | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2023-12-15T00:00:00Z tarihinde bitiyor ama en geç indi |
| BUSDUSDT | 1h | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2023-12-15T04:00:00Z tarihinde bitiyor ama en geç indi |
| CHZUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 64, 'mikros |
| CHZUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 64, 'mikros |
| DASHUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 70, 'mikros |
| DASHUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 70, 'mikros |
| DOGEUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 66, 'mikros |
| DOGEUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 66, 'mikros |
| ENJUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| ENJUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| EOSUSDT | 1d | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| EOSUSDT | 1h | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| ETCUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| ETCUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| ETHUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikros |
| ETHUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 89, 'mikros |
| FILUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| FILUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| FTMUSDT | 1d | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 67, 'mikros |
| FTMUSDT | 1h | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 67, 'mikros |
| FTTUSDT | 1d | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| FTTUSDT | 1h | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| IOTAUSDT | 1d | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| IOTAUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| LINKUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 72, 'mikros |
| LINKUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 72, 'mikros |
| LTCUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 85, 'mikros |
| LTCUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 85, 'mikros |
| LUNAUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| LUNAUSDT | 1h | evet | **dusuk** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| MANAUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| MANAUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| NEARUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| NEARUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 51, 'mikros |
| NEOUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 86, 'mikros |
| NEOUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 86, 'mikros |
| ONTUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| ONTUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| QTUMUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 82, 'mikros |
| QTUMUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 82, 'mikros |
| SANDUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| SANDUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| SOLUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| SOLUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 53, 'mikros |
| SRMUSDT | 1d | evet | **yuksek** | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mant |
| SRMUSDT | 1h | evet | **yuksek** | Checksum doğrulandı, biçim tutarlı, süreksizlik yok, boşluk eşiğin altında, mant |
| THETAUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| THETAUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 69, 'mikros |
| TRXUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| TRXUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 79, 'mikros |
| UNIUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| UNIUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 52, 'mikros |
| USTUSDT | 1d | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2022-05-13T00:00:00Z tarihinde bitiyor ama en geç indi |
| USTUSDT | 1h | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2022-05-13T00:00:00Z tarihinde bitiyor ama en geç indi |
| VETUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 78, 'mikros |
| VETUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 78, 'mikros |
| XLMUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| XLMUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| XMRUSDT | 1d | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2024-02-20T00:00:00Z tarihinde bitiyor ama en geç indi |
| XMRUSDT | 1h | evet | **dusuk** | Kapsam kapısı kaldı: Veri 2024-02-20T02:00:00Z tarihinde bitiyor ama en geç indi |
| XRPUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| XRPUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 80, 'mikros |
| XTZUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 64, 'mikros |
| XTZUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 64, 'mikros |
| ZECUSDT | 1d | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 70, 'mikros |
| ZECUSDT | 1h | evet | **orta** | Kaynak içinde biçim değişmiş (tespit edilen birimler: {'milisaniye': 70, 'mikros |

**Düşük güven etiketlerinin bilinen nedenleri (dürüstlük kaydı,
otomatik gerekçe metninin ötesinde açıklama):**

- **BUSD/EOS/FTM/UST/XMR** (1h+1d, 10 kombinasyon): 'kapsam kapısı kaldı' — veri, en son indirilen aydan birkaç gün (6-19 gün) ÖNCE bitiyor. Bu, S10 sınıfı bir kaynak-biçim sorunu DEĞİL — bu beş sembol Binance'ten DELİST edildi (`fiili_bitis_sembol`, `config.yaml`) ve delisting ayın ortasında/herhangi bir günde olur, ay sonunda değil. Kapı bunu otomatik ayırt edemiyor (Faz 0'ın 'hâlâ aktif sembol beklenenden erken bitti' senaryosu için tasarlandı), bu yüzden etiket düşük kalıyor — ama sebep bekleniyor ve zararsız.
- **FTTUSDT|1h** (ölçek sıçraması, hacim 113×, Ekim→Kasım 2022): muhtemelen GERÇEK bir piyasa olayı — FTX'in Kasım 2022 çöküşü sırasında FTT hacminin patlaması. Birim/kaynak hatasından ayırt edilemedi, düşük güven olarak kalıyor (temkinli taraf seçildi).
- **IOTAUSDT|1d** (ondalık hassasiyet sıçraması, Mayıs→Haziran 2018): bu GERÇEKTEN S10/S11 sınıfı bir kaynak biçimi şüphesi olabilir — fiyatın ondalık hane sayısı piyasa hareketiyle açıklanamaz. Araştırmada kullanılmadan önce ayrıca incelenmeli.

---

## 3. Likidite etiketleri (SİLİNMEDİ, yalnızca işaretlendi)

Eşik: ortalama günlük USD hacmi (son 90 gün, 1d) < $1,000,000

| Sembol | Ort. günlük USD hacim (90g) | Yeterli likidite |
|---|---|---|
| QTUMUSDT | $220,252 | **HAYIR** |
| FTTUSDT | $379,408 | **HAYIR** |
| NEOUSDT | $400,028 | **HAYIR** |
| MANAUSDT | $445,702 | **HAYIR** |
| ONTUSDT | $457,969 | **HAYIR** |
| THETAUSDT | $505,712 | **HAYIR** |
| XTZUSDT | $545,606 | **HAYIR** |
| LUNAUSDT | $588,845 | **HAYIR** |
| ENJUSDT | $737,922 | **HAYIR** |
| VETUSDT | $815,194 | **HAYIR** |
| SANDUSDT | $961,020 | **HAYIR** |
| IOTAUSDT | $1,021,076 | evet |
| AXSUSDT | $1,611,474 | evet |
| ETCUSDT | $1,838,888 | evet |
| ATOMUSDT | $2,096,068 | evet |
| ALGOUSDT | $2,482,354 | evet |
| CHZUSDT | $3,908,944 | evet |
| SRMUSDT | $4,641,798 | evet |
| ARBUSDT | $4,789,132 | evet |
| DASHUSDT | $5,563,512 | evet |
| FILUSDT | $6,972,352 | evet |
| BCHUSDT | $9,565,520 | evet |
| LTCUSDT | $12,575,024 | evet |
| AAVEUSDT | $13,780,575 | evet |
| XMRUSDT | $14,140,516 | evet |
| AVAXUSDT | $14,661,250 | evet |
| UNIUSDT | $14,875,364 | evet |
| LINKUSDT | $15,998,878 | evet |
| ADAUSDT | $24,770,140 | evet |
| EOSUSDT | $28,310,838 | evet |
| TRXUSDT | $32,978,009 | evet |
| XLMUSDT | $33,737,831 | evet |
| DOGEUSDT | $40,649,403 | evet |
| NEARUSDT | $49,179,787 | evet |
| BUSDUSDT | $74,247,544 | evet |
| BNBUSDT | $81,200,041 | evet |
| XRPUSDT | $87,412,206 | evet |
| FTMUSDT | $91,428,557 | evet |
| ZECUSDT | $111,872,745 | evet |
| SOLUSDT | $152,357,078 | evet |
| USTUSDT | $217,954,861 | evet |
| ETHUSDT | $474,923,236 | evet |
| BTCUSDT | $1,051,166,629 | evet |

---

## 4. Çapraz doğrulama kapsamı — dürüstlük kaydı

Çapraz kaynak doğrulaması (K7, denetçi kaynakla sapma ölçümü) bu turda **yalnızca BTCUSDT/ETHUSDT için** zaten mevcuttu (Faz 0). Yeni 41 sembol için AYRI bir denetçi-kaynak karşılaştırması YAPILMADI — kapsam dar tutuldu (iş paketi: 'küçük ve hedefli'). Bu sembollerin güven etiketi yalnızca Binance'in KENDİ checksum'ına ve `13_kalite_denetimi.py`'nin biçim/boşluk/mantıksızlık kontrollerine dayanıyor — S10/S11 tipi bir 'kaynak biçimini duyurmadan değiştirdi' riski, çapraz doğrulama olmadan yalnızca TEK kaynaktan (Binance) görülebilir kalıyor.
