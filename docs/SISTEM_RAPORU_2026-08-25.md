# QUANT PROJESİ — KAPSAMLI SİSTEM RAPORU
**Tarih:** 2026-08-25 · **Durum:** Altyapı + Faz 5 (sanal tur) + Faz 6 (testnet canlı pilot) tamamen kurulu ve doğrulanmış · **Gerçek para:** Henüz YOK (testnet kilitli)

---

## 1. PROJENİN AMACI VE FELSEFESİ

Bu proje, **dürüst, kanıta dayalı, otonom bir kripto alım-satım sistemi** inşa etmektir. Ticaret değil; **altyapı, doğrulama ve güvenlik** üzerine kuruludur.

Temel felsefe kuralları (`docs/PROJE_KURALLARI.md`):
- **K6** — Bilinen-cevap (known-answer) birim testleri; look-ahead (gelecek veri sızıntısı) YOK.
- **K9** — Eşik/parametreler sonuçları görmeden ÖNCE sabitlenir; sonuçlara göre ayar yapılmaz.
- **§6.1 Repo kilidi** — Yeni parametre araması yapılmaz; yeni strateji ailesi = yeni kayıtlı karar.
- **§6.2 Faz 6 mikro-canlı** — S1: tek seferlik 3000 TL · S4: ayda ≤4 işlem · S5: kill-switch −%40 · S7: başarı ölçütü = "tesisat çalışıyor mu", kâr DEĞİL.
- **Tüm zaman damgaları UTC.** Yerel saat hiçbir yerde kullanılmaz.

---

## 2. MEVCUT DURUM (2026-08-25 itibarıyla)

| Alan | Durum |
|---|---|
| Veri altyapısı | ✅ Çalışıyor (Parquet kanonik + türetilmiş, ~20.000 dosya) |
| Strateji motoru (Faz 5) | ✅ Çalışıyor (5 portföy, sanal 10.000 USDT) |
| Canlı pilot (Faz 6) | ✅ Testnet'te çalışıyor (75 USDT, BTC 1d MA kesişimi) |
| Doğrulama testleri | ✅ 190/190 · 254/254 · 23/23 · çapraz doğrulama geçti |
| Otomasyon (zamanlanmış görevler) | ✅ 3 görev, hepsi hatasız (konsol flaşı yok) |
| Makine güvenilirliği | ✅ 48s ölçüm bitti → fiber sonrası 0 kesinti; VPS gerekmez |
| Panel (web izleme) | ✅ Çalışıyor (port 8765, otonom onarım) |
| **Gerçek para** | ⛔ **YOK** — `faz6.testnet: true`, kullanıcı anahtarı bekleniyor |

---

## 3. MİMARİ GENEL BAKIŞ (katmanlar)

```
┌─────────────────────────────────────────────────────────────┐
│  VERİ KATMANI                                                │
│  Binance / KuCoin / Gate.io  →  ham arşiv  →  Parquet       │
│  (scripts/09 indir, 11 dönüştür, 13 kalite, 17 katalog)     │
├─────────────────────────────────────────────────────────────┤
│  ARAŞTIRMA & STRATEJİ                                        │
│  src/quant/strateji/*  (göstergeler, aileler: trend,        │
│  ortalama_donus, kesitsel_momentum, kointegrasyon)          │
│  scripts/19-31 keşif, 20/12 sözleşme & çapraz doğrulama     │
├─────────────────────────────────────────────────────────────┤
│  FAZ 5 — SANAL TUR (paper trading)                          │
│  scripts/33_dongu + 35_durum + 37_tam_gecmis + 38_panel     │
│  src/quant/faz5/motor.py  (sanal hesap, ücret, al-tut baz)  │
├─────────────────────────────────────────────────────────────┤
│  FAZ 6 — MİKRO-CANLI PİLOT                                   │
│  scripts/42_dongu  +  src/quant/faz6/{emir_adapter,         │
│  risk_yoneticisi, bildirim}.py  (ccxt/binance, kill-switch) │
├─────────────────────────────────────────────────────────────┤
│  OTOMASYON & İZLEME                                          │
│  scripts/39_sonda_bakici (otonom onarım)                    │
│  scripts/03_dayaniklilik_sondasi (makine ölçüm)             │
│  scripts/41_panel_sunucu (HTTP izleme)                      │
│  Windows Görev Zamanlayıcı: 3 görev (pythonw)               │
└─────────────────────────────────────────────────────────────┘
```

**Tek parametre kaynağı:** `config/config.yaml` — kodun içinde sabit değer yoktur.

---

## 4. BİLEŞENLER — DETAY

### 4.1 VERİ KATMANI (`src/quant/indirici.py`, `okuyucu.py`, `nautilus_koprusu.py`)
- **Kaynaklar:** Binance (birincil, spot+futures arşivi), KuCoin & Gate.io (denetçi/çapraz doğrulama).
- **Kapsam:** 43 sembol (BTC/ETH + yüksek hacimli + 8 tarihsel delist edilmiş), zaman dilimleri 1m/5m/1h/1d.
- **İş akışı:** `09_veri_indir` (paralel, yalnızca yeni bar, checksum, bilinen-eksik-aylar), `11_parquet_donustur` (kanonik Parquet + türetilmiş 1h→1d), `17_nautilus_katalog` (NautilusTrader kataloğu), `13_kalite_denetimi` (donmuş fiyat, sıfır hacim, borsalar arası sapma).
- **Dürüstlük özellikleri:** `fiili_baslangic_sembol` / `fiili_bitis_sembol` (S3 ile canlı tespit edildi, K1), `bilinen_eksik_aylar` (FTX dönemi FTTUSDT boşluğu belgelendi), `tcp_adres_ailesi_sirasi: [v4,v6]` (IPv6 tuzağı düzeltildi).

### 4.2 STRATEJİ & ARAŞTIRMA (`src/quant/strateji/`, `arastirma/`)
- **Strateji aileleri:** `trend_takibi` (MA kesişimi, Donchian), `ortalama_donus`, `kesitsel_momentum`, `kointegrasyon`.
- **Doğrulama:** `20_strateji_sozlesme_testi` (motor çıktısı = katalog, 254/254), `12_capraz_dogrulama` (bağımsız implementasyonlar), `08_modul_oz_testleri` (190/190 modül).
- **Keşif:** scripts/19-31 ile 4 aile keşfedildi; **yalnızca MA kesişimi 10/50 Faz 6'ya seçildi** (repo kilidi: yeni aile = yeni karar).

### 4.3 FAZ 5 — SANAL TUR (`scripts/33_faz5_dongusu.py`, `src/quant/faz5/motor.py`)
- **5 portföy:** al-tut BTC/ETH (baz), MA kesişimi 10/50 BTC/ETH, Donchian 20/10 BTC.
- **Motor:** Bağımsız sanal hesap (10.000 USDT/portföy), %0.1 taker ücret (al+sat), al-tut karşılaştırma tabanı (K8).
- **Çıktı:** Her bar işlenir, equity takip edilir, `35_durum` raporu + `38_panel` HTML üretir. Tur 2026-08-01'den başlar.
- **Güncel sonuçlar (2026-08-23 verisi):** al-tut BTC **+22,6%**, al-tut ETH **+31,2%**, MA kesişimi BTC +14,2% (al-tut'a −8,4 pp geride), Donchian BTC +22,6%.

### 4.4 FAZ 6 — MİKRO-CANLI PİLOT (`scripts/42_faz6_canli_dongusu.py`, `src/quant/faz6/`)
- **Akış:** Sinyal (kanonik BTCUSDT 1d MA10/50) → Emir (ccxt/binance) → Mutabakat → Telegram.
- **Gerçekçi sermaye modeli:** `calisma_sermaye_usdt: 75` (~3000 TL). Testnet/cüzdan fazlası GÖRMEZDEN GELİNİR (faucet 10k USDT yok sayılır).
- **Güvenlik katmanı (`risk_yoneticisi.py`):**
  - **Kill-switch:** çalışma sermayesi referansına göre −%40 → SAT + sistemi DURDUR (testnet'te GERÇEK EMİRLE test edildi, geçti).
  - **Aylık limit:** ≤4 işlem (S4).
  - **Min notional:** 11 USDT (S4); güvenli miktar yuvarlama.
  - **İdempotency:** Tekrar çalıştırmada çift emir OLUŞMAZ (islem_sayisi sabit kalır — doğrulandı).
- **Anahtar yönetimi:** Yalnızca env değişkeni (`BINANCE_API_KEY/SECRET`), hiçbir anahtar koda/loga yazılmaz. Canlı anahtar chat'te asla paylaşılmaz.
- **Testnet durumu (şu an):** Değer 76,64 USDT (+%2,19), pozisyon=1 (BTC tutuyor), durdu=false, işlem sayısı=1.

### 4.5 RİSK & GÜVENLİK
- Look-ahead yasağı (`dogrulama.py`), bilinen-cevap testleri (`43_faz6_oz_testleri`, 23/23).
- Kill-switch canlı tatbikatı: referans yapay 200'a çekildi → sistem −%40'ı tespit etti → SAT emri gitti (id 6441925) → durdu=true, exit=3 → sonra temiz restore.
- Repo kilidi: parametre araması yok.

### 4.6 OTOMASYON & İZLEME
- **3 Windows Görev Zamanlayıcı görevi (pythonw, konsol flaşı yok):**
  - `Quant-Faz6-Dongu` — saatlik (Faz 6 döngüsü)
  - `Quant-Sonda-Bekcisi` — saatlik (sondayı + paneli otonom onarır)
  - `Quant-Faz5-Bakim` — 6 saatte bir (indir → dönüştür → katalog → tur → rapor → panel)
- **Makine güvenilirlik sondası (`03_dayaniklilik_sondasi`):** 48s ölçüm (DNS/TCP/HTTP katmanları, Avrupa DC'leri). Sonuç: fiber sonrası son 11s oturumda **0 kesinti**, 2/8138 geçici DNS hatası.
- **Panel (`41_faz5_panel_sunucu`):** HTTP sunucu (port 8765), `psutil` ile (tasklist flaşı yok), FAZ6 kartı + portföy kartları + makine sağlığı + katlanabilir geçmiş/funding. Bekçi tarafından otonom yeniden başlatılır.

---

## 5. DOĞRULAMA — KANIT TABLOSU

| Test | Komut | Sonuç |
|---|---|---|
| Temel doğrulama | `00_temel_dogrula.py` | exit 0 |
| Modül öz-testleri | `08_modul_oz_testleri.py` | **190/190** |
| Strateji sözleşme | `20_strateji_sozlesme_testi.py` | **254/254** |
| Faz 6 öz-testleri | `43_faz6_oz_testleri.py` | **23/23** |
| Çapraz doğrulama | `12_capraz_dogrulama.py` | exit 0 |
| Faz 6 idempotency | `42` tekrar çalıştır | işlem sayısı 1 → 1 (çift emir yok) |
| Kill-switch tatbikat | testnet canlı | SAT tetiklendi, durdu=true ✓ |
| Panel uçları | HTTP | 7/7 uç 200 |
| Son 24s log | ERROR/CRITICAL taraması | **SIFIR** |

---

## 6. GERÇEKTEN ÇALIŞANLAR vs EKSİK/YARI

### ✅ Tam çalışan
- Veri indirme/dönüştürme/kalite/katalog zinciri
- Faz 5 sanal tur motoru + durum + panel
- Faz 6 testnet döngüsü (sinyal→emir→mutabakat), kill-switch, idempotency
- 3 zamanlanmış görev + otonom onarım (bekçi)
- Makine güvenilirlik ölçümü + rapor çıktısı

### ⚠️ Kısmi / sınırlı
- **Faz 6 yalnızca LONG BTC 1d.** Short/futures yok. Tek strateji (MA kesişimi 10/50).
- **Gerçek para YOK.** Testnet kilitli; canlı anahtar + 3000 TL bekleniyor.
- **Telegram bildirimleri pasif** (bot token verilmemiş → no-op fallback).
- **Ev bilgisayarı:** yeniden başlatmada bot duraklar (1d cadence ile tolere edilir; bekçi yeniden ayağa kaldırır). VPS opsiyonel.
- **Veri tazeliği:** En son indirme 2026-08-23 (bakım zinciri her 6s tazeler; "veri_eski>48s" uyarısı normal).

### ⛔ Kapalı / kapsam dışı
- **Funding harvesting (§3.9):** Kapalı.
- **Faz 4 dolum/kayma modellemesi:** Veri hazır (Bybit/OKX tick), işlenmedi.
- **Yeni strateji aileleri canlıda:** Keşfedildi ama Faz 6'ya alınmadı (repo kilidi).
- **Çoklu varlık / short:** Yok.

---

## 7. ÖZELLİKLER LİSTESİ (kullanıcı ne yapabilir)

1. **Otomatik veri tazeleme** — 6 saatte bir yeni mumlar iner, tur ilerler.
2. **5 portföyün canlı sanal takibi** — al-tut'a karşı strateji performancesı.
3. **Web panel** — tek bakışta FAZ6 + portföyler + makine sağlığı.
4. **Testnet canlı bot** — gerçek borsa akışında (parasız) emir üretir, kill-switch korur.
5. **Otonom onarım** — sonda ve panel düşerse bekçi kaldırır.
6. **Makine güvenilirlik raporu** — kesinti/gecikme ölçümü.
7. **Tam doğrulama zinciri** — her değişiklik testlerle kanıtlanır.
8. **Dürüstlük garantileri** — look-ahead yok, parametreler önceden sabit, anahtarlar gizli.

---

## 8. EKSİK TARAFLAR / RİSKLER / BİLİNEN SINIRLAR

1. **Ev PC yeniden başlatmaları** — bot PC kapalıyken işlem yapamaz (1d için kritik değil, ama kaçırılan gün = o gün trade yok).
2. **Tek strateji, tek varlık, tek yön** — çeşitlendirme yok; MA kesişimi geri kalabilir (turda −8,4 pp).
3. **Telegram yok** — hata/anahtar olayda telefon uyarısı yok.
4. **Veri ~2 gün bayat** — piyasa hızlı hareket ederse sinyal gecikmeli (1d mum zaten gecikmeli).
5. **Canlı anahtar henüz yok** — gerçek para için kullanıcı aksiyonu şart.
6. **Strateji edge'i kanıtlanmadı** — tur sadece gözlem; 90 gün sonunda değerlendirilecek.

---

## 9. ÖNERİLEN EKLEMELER

1. **Telegram botu aktifleştir** (en yüksek değer) — her işlem/uyarı telefona.
2. **Faz 6 equity grafiği panelde** — canlı portföy eğrisi.
3. **Bekçiye Faz 6 sağlık kontrolü** — döngü düşerse uyarı (şu an sonda+panel korunuyor).
4. **Otomatik haftalık performans özeti** — Sharpe, max drawdown, al-tut farkı.
5. **Yeni strateji aileleri canlıda** (RSI, momentum) — §6.1 gereği yeni kayıtlı karar şart.
6. **VPS (opsiyonel)** — 7/24 kesintisiz istenirse.
7. **Çoklu varlık / short (futures)** — risk artar, ayrı değerlendirme.
8. **"Edge var mı?" karar matrisi** — 90 günlük tur sonunda otomatik geçen/kalan raporu.
9. **Funding harvesting (§3.9) futures'ta yeniden açılabilir.**
10. **Faz 4 dolum/kayma modellemesi** — gerçekçi maliyet simülasyonu.

---

## 10. CANLIYA GEÇİŞ CHECKLIST (gerçek para)

- [ ] Kullanıcı Binance'te **Enable Withdrawals KAPALI** API anahtarı oluşturur
- [ ] Anahtar + secret yerel `.env`'ye yazılır (chat'e DEĞİL)
- [ ] Binance'e 3000 TL yatırılır → USDT'ye çevrilir
- [ ] `config.yaml` içinde `faz6.testnet: false` yapılır (karar kaydı düşülür)
- [ ] İlk gerçek tur birlikte izlenir (beklenen: AL ~75 USDT BTC)
- [ ] `Quant-Faz6-Dongu` görevi otomatik gerçek hesapta çalışır
- [ ] 30 gün sonra §6.2 S7 değerlendirmesi (kesintisiz/mutabakatlı çalışma)

---

## 11. TEKNİK REFERANSLAR

**Önemli dosyalar:**
- `config/config.yaml` — tek parametre kaynağı (faz5/faz6 blokları)
- `scripts/42_faz6_canli_dongusu.py` — Faz 6 canlı döngü
- `src/quant/faz6/{emir_adapter,risk_yoneticisi,bildirim}.py`
- `scripts/33_faz5_dongusu.py` + `src/quant/faz5/motor.py` — sanal tur
- `scripts/39_sonda_bakici.py` — otonom onarım
- `scripts/41_faz5_panel_sunucu.py` — web izleme (port 8765)
- `scripts/36_gunluk_bakim.py` — 6s bakım zinciri
- `docs/PROJE_KURALLARI.md` — resmi kurallar (K6/K9/§6.1/§6.2)

**Çalıştırma örnekleri:**
```powershell
# Testleri çalıştır
.venv\Scripts\python.exe scripts\08_modul_oz_testleri.py config\config.yaml
.venv\Scripts\python.exe scripts\12_capraz_dogrulama.py

# Faz 6 testnet döngüsü (saatlik görev zaten yapar)
.venv\Scripts\python.exe scripts\42_faz6_canli_dongusu.py config\config.yaml

# Paneli başlat
.venv\Scripts\pythonw.exe scripts\41_faz5_panel_sunucu.py
# Tarayıcı: http://127.0.0.1:8765/
```

**Önemli config anahtarları:**
```yaml
faz6:
  testnet: true              # CANLI İÇİN: false (karar gerekir)
  calisma_sermaye_usdt: 75   # ~3000 TL çalışan bütçe
  kill_switch_dusus_yuzde: 40
  maks_islem_per_ay: 4
faz5:
  portfoyler: [5 adet, hepsi sabit nokta]
```

---

## 12. SONUÇ

Sistem **altyapı, doğrulama ve güvenlik açısından üretime hazırdır.** Tüm testler yeşil, otomasyon otonom, kill-switch gerçek emirle kanıtlandı, makine güvenilirliği fiber sonrası sorunsuz. Tek eksik **kullanıcı aksiyonu**: gerçek Binance anahtarı + 3000 TL yatırma. O gerçekleştiğinde `testnet:false` ile ilk gerçek tur güvenle başlatılabilir.
