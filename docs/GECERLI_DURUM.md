# GEÇERLİ DURUM — tek bağlayıcı sayfa

**Son güncelleme:** 2026-08-25 · **Bakım:** Claude (devraldı) ·
**MAINNET: KİLİTLİ** (`config/config.yaml: testnet: true`)

> Bu dosya, projenin **şu anda geçerli** durumunu anlatır. Diğer doküman
> katmanları tarihsel kayıttır ve çelişirlerse **bu sayfa geçerlidir**.

---

## 1. Doküman katmanları neden çelişiyor

Devir sırasında üç ayrı katman birbiriyle çelişir bulundu:

| Dosya | Ne diyor | Gerçek |
|---|---|---|
| `README.md` | "Bu depoda trading mantığı **yoktur ve olmayacaktır**" | Yanlış — `src/quant/strateji/`, `faz5/`, `faz6/`, emir adaptörü var |
| `docs/DURUM.md` | "🔒 PROJE DURDURULDU (2026-08-20), repo kilidi" | Aşıldı — 24–26 Ağustos'ta Campaign 4–8 koştu |
| `docs/QUANT_V2_FINAL_HANDOFF_REPORT.md` | V2 üretim dondurma | En güncel katman, ama forward katmanında hatalar vardı (bkz. §3) |

**Karar:** `README.md` ve `DURUM.md` Faz 0–3 dönemi için **tarihsel kayıt**
sayılır; silinmezler. Güncel bağlayıcı durum bu sayfadır.

Hâlâ bağlayıcı olan kural dosyaları:

* `docs/sessiz_hata_kurallari.md` — **K1–K9** ve yaşanmış sessiz hatalar (S1–S21)
* `docs/tasarim_kisitlari.md` — **TK-1..TK-5**
* `config/*CONTRACT*.yaml`, `config/*GATE*.yaml` — **donmuş**, sonuç görüldükten
  sonra gevşetilmez

---

## 2. Şu an ne çalışıyor

Altı Windows zamanlanmış görevi, hepsi **SHADOW** (gerçek emir yok):

| Görev | Ne yapar | Sıklık |
|---|---|---|
| `QuantV2-CarryShadow` | carry motoru forward kanıt | saatlik :07 |
| `QuantV2-C6Shadow` | rezidüel momentum (araştırma) → `108 ... c6resid` | saatlik :43 |
| `QuantV2-C7Shadow` | plain momentum (üretim motoru) → `108 ...` | saatlik :53 |
| `QuantV2-ResearchShadow` | c2/rm araştırma kolektörleri | saatlik :23 |
| `QuantV2-DataRefresh` | veri tazeleme + watchdog zinciri | günlük 00:17 |
| `QuantV2-CCServer` | panel (127.0.0.1:8086) | sürekli |

**Gerçek para izni: HAYIR.** Gate PASS verse bile insan kilidi gerekir
(`docs/MAINNET_CANARY_RUNBOOK.md`).

### Görev ayarları (sağlamlaştırıldı + sessizleştirildi)

Yedisi de artık: `StartWhenAvailable=True` (kaçan koşuyu yakala),
`RestartCount=3` / 5 dk, batarya kısıtı kaldırıldı, `ExecutionTimeLimit=30dk`
(eski PT72H bir sonraki 71 koşuyu bloklardı), `Hidden=True`.

**Sessiz çalışma (2026-08-26).** Görevler `python.exe <script>` olarak
kayıtlıydı ve kullanıcının oturumunda koştuğu için her tetiklemede ekranda
**konsol penceresi açılıp kapanıyordu** — saatte birkaç kez. Artık:

* Eylem `pythonw.exe 111_sessiz.py <hedef>` — `pythonw` konsol **hiç ayırmaz**.
* `111_sessiz.py` çıktıyı `logs/gorevler/<script>.log` dosyasına yazar ve
  yakalanmayan traceback'i de oraya düşürür. `pythonw`'nin bedeli olan
  "stderr kaybı" böylece ödenmez (K1).
* Aynı başlatıcı `subprocess.Popen` varsayılanına `CREATE_NO_WINDOW` ekler:
  günlük bakım zinciri `schtasks` / `taskkill` / `powershell` gibi **konsol**
  araçlarını onlarca kez çağırıyor, onlar da artık pencere açmıyor. Yama
  yalnızca başlatıcı altında etkilidir; elle çalıştırmada davranış değişmez.

> Principal'i `LogonType=S4U` yapmak (oturum açık olmasa da koşma) daha temiz
> olurdu ama **yönetici hakkı** ister ("Erişim engellendi"). Yönetici olarak bir
> kez koşulursa `107` içindeki `$S4U` bayrağı `$true` yapılabilir; `pythonw`
> zaten pencereyi kestiği için şart değildir.

Yeniden uygulamak için (idempotent):

```bash
powershell -File C:\quant\scriptsG_gorev_saglamlastir.ps1
```

Gerekçe **TK-1**: bu makine medyan 4,32 saatte bir uyarısız ölüyor ve eski
ayarlarla kaçan her saatlik koşu telafi edilmeden kayboluyordu. 30 günlük
forward penceresi o ayarlarla doldurulamazdı.

Yeniden uygulamak için (idempotent):

```bash
powershell -File C:\quant\scripts\107_gorev_saglamlastir.ps1
```

---

## 3. Forward kanıt: sayaç 2026-08-25'te SIFIRLANDI

İki momentum zinciri **geçersiz** bulundu ve arşivlendi:

* `measurements/archive/c7plain_pre_s2_fix_20260825/`
* `measurements/archive/c6a_pre_s2_fix_20260825/`

Sebep — kolektörler donmuş spec'ten sapıyordu:

| Kod | Sapma |
|---|---|
| **S2** | Sözleşme point-in-time evren şart koşuyor; hakemlik **45 üyeli PIT havuzunda** yapıldı. Kolektör **12 sembolü sabit kodluyordu** — 45'lik listenin alfabetik başı, CHZ'de kesik. "45 içinden top-3" ≠ "12 içinden top-3". |
| **S6** | Son günlük mum **bugünün tamamlanmamış günüydü**; backtest yalnızca kapanmış günleri kullanır. Skor gün içinde sürükleniyordu. |
| **S7** | Fetch hatası yutuluyordu; daralmış evrenle yazılan satır zincirde tam evrenle yazılandan ayırt edilemiyordu (K1 ihlali). |

Somut fark: doğru evrende seçim **ZEC / AAVE / THETA**, eski evrende
**AAVE / ETH / BCH** idi. ZEC ve THETA eski evrende **yoktu bile**.

Yerine `scripts/108_momentum_forward_kolektor.py` — iki motora tek kod yolu.
Parametreleri sabit kodlamaz; donmuş sözleşmeden ve doğrulanmış hakem
kodundan (`79.TOP_N`, `79.CAP_W`) okur ve çapraz doğrular.

**30 günlük sayaç GENESIS'ten yeniden başladı.**

---

## 4. Donmuş eşiklerin üçü hâlâ ÖLÇÜLEMİYOR

`C7_GATE_PLAIN.yaml` sekiz eşik tanımlıyor. Gate eskiden bunların beşini
sessizce atlayıp yine de PASS verebiliyordu. Artık **fail-closed**: ölçülemeyen
eşik varken statü PASS olamaz.

| Eşik | Durum |
|---|---|
| `min_calendar_days` | ✅ ölçülüyor |
| `min_rebalance_events` | ✅ ölçülüyor (artık gerçek rebalans, saatlik slot değil) |
| `max_stale_gap_hours` | ✅ ölçülüyor (eskiden hiç bakılmıyordu) |
| `max_forward_drawdown_pct` | ✅ ölçülüyor |
| `max_top3_concentration_pct` | ✅ ölçülüyor (kâr payı olarak — sözleşmenin dediği) |
| `benchmark_relative_floor` | ✅ ölçülüyor (`C6_GATE_HA.yaml`'daki açık tanımla) |
| `cost_calibration_max_mult_of_base` | ❌ **gerçek fill yok** |
| `max_model_vs_forward_deviation_pp` | ❌ model ileri-getiri serisi üretilmiyor |
| `recon_tol_per_event_frac` | ❌ mutabakat için gerçek emir kaydı yok |

**Sonuç:** sistem bugünkü haliyle **PASS veremez** — yalnızca `FAIL` ya da
`INSUFFICIENT_EVIDENCE`. Bu bir arıza değil, dürüst muhasebedir: shadow modu
bu üç eşiğin gerektirdiği kanıtı üretemez.

Bunu açmanın tek meşru yolu `99_testnet_mirror.py`'ye gerçek **testnet** kimlik
bilgisi vermek ve ona zamanlanmış görev kurmaktır. Şu an DRY_RUN, görevi yok.
**İnsan kararı ve insan eliyle anahtar tanımı gerekir** — anahtarları kod
giremez, yalnızca ortam değişkeninden okunur ve hiçbir yere yazılmaz.

Hazırlık ve devreye alma tek komuta indirildi:

```bash
C:\quant\.venv\Scripts\python.exe C:\quant\scripts\110_testnet_hazirlik.py
```

Eksik ne varsa adım adım söyler. Anahtarlar tanımlandıktan sonra `--kur` ile
saatlik görev kurulur ve sağlamlaştırma otomatik uygulanır.

> **Not:** mirror'da anahtar eklendiği an patlayacak bir hata bulundu ve
> düzeltildi: `ccxt.create_order` çağrısı zorunlu `side` argümanını **her
> koşulda `None`** geçiyordu (`None if side=="BUY" else None`), yön yalnızca
> `params` içine konmuştu; ayrıca sembol biçimi motorlar arasında tutarsızdı.
> İkisi de yalnızca gerçek kimlik bilgisi varken çalışan kod yolundaydı — yani
> tam işe yarayacağı anda başarısız olurdu.

---

## 4b. Carry motoru (ENGINE_A) — 2026-08-26 denetimi

Momentum denetiminden sonra carry motoru da denetlendi ve **daha ağır** kusurlar
bulundu. Eşikler değiştirilmedi; uygulama düzeltildi.

| Kod | Sapma | Durum |
|---|---|---|
| **C1** | Gate'te `maliyet_mult = 1.0` ve `dd_pct = 0.0` **sabit kodluydu**. İkisi de donmuş eşikle kıyaslanıp **otomatik PASS** üretiyordu. Yani kapı, iki güvenlik ölçütünü hiç ölçmeden geçirebiliyordu. | düzeltildi |
| **C2** | 13 eşikten **4'ü hiç değerlendirilmiyordu**: `min_annualized_roce_pct_capitalC`, `min_free_margin_buffer_frac_C`, `max_margin_utilization_x`, `recon_abs_error_tol_per_event`. | 3'ü ölçülür oldu, 1'i ölçülemez |
| **C3** | Aynı funding olayı hem ileriye (`funding_next_ts`) hem geriye (`funding_ts`) dönük sayılıyordu → **90 olaylık eşik ~45 gerçek olayla** doluyordu. Veriyle doğrulandı: 16 → 8. | düzeltildi |
| **C4** | Takvim kapsamı **gelecek** zaman damgalarını sayıyordu (bir sonraki funding anı). Veriyle doğrulandı: 3 gün → 2 gün. | düzeltildi |
| **C5** | `net_pnl` yerine **brüt yıllık carry** kıyaslanıyordu; maliyet hiç düşülmüyordu ve sermaye-C çarpanı yoksayılıyordu. | düzeltildi |
| **C6** | `_oku_pred()` herhangi bir hatada sessizce **0.0** dönüyordu; o durumda kalibrasyon testi "carry sıfıra 3 puan yakın mı"ya dönüşüyordu. | artık sessiz değil |
| **C7** | `basis` **uygulama sonrası** fiyatlardan türüyordu (bid/ask geçişi + kayma), yani gerçek piyasa basis'inin ~2×kayma altındaydı — ama `basis_stress_hard_limit` piyasa basis'ine bakmalı. | `basis_mid` eklendi |

### En derin sorun: sinyal kaydedilmiyordu

Kolektör yalnızca piyasa gözlemi yazıyordu; **stratejinin o an pozisyonda olup
olmadığı hiçbir yerde kayıtlı değildi.** Donmuş spec "trailing-30 ortalama
günlük funding > 0 ise aç" diyor. Sinyal bilinmeden forward net PnL sadık
şekilde hesaplanamaz — "hep pozisyondayız" varsaymak funding rejimine göre
sonucu şişirir ya da düşürür. Gate'teki sabit kodlu değerlerin asıl sebebi
buydu.

İki düzeltme:

1. **Kolektör sinyali canlı yazıyor** (`pozisyon_acik`,
   `trailing30_ort_gunluk_funding`). Sonradan hesaplansa "geriye dönük
   hesaplandı" şerhi taşırdı; ön-kayıt disiplini kararın **anında** yazılmasını
   gerektirir. Hesaplanamazsa `None` + gerekçe yazılır, uydurulmaz.
2. **Forward ekonomisi donmuş motorun kendi koduyla koşuyor**
   (`109_carry_forward_replay.py` → `60.acik_maske_funding` + `60.carry_kosu2`).
   Böylece forward ile tarihsel arasında mekanik farkı olamaz.

Mekanik sağlaması (90 günlük geriye dönük replay, yalnızca doğrulama amaçlı):
BTC net **+%1,31 / 89 gün** → yıllık ~%5,4 notional → ROCE-C ~%3,8. Tarihsel
C3 değeri %5,63 idi; aynı mertebe, funding rejimi bugün daha düşük.

### Maliyet eşiği: vekil ölçüm

`realized_cost_max_mult_of_base` gerçek fill ister. Onun yerine kolektörün
zaten kaydettiği **gerçek bid/ask'tan** yarı-spread + komisyon hesaplanıp donmuş
taban maliyetle kıyaslanıyor. Çıktıda `maliyet_notu: "VEKIL"` olarak
etiketlenir — fill kalibrasyonu yerine geçmez, ama sabit `1.0`'dan sonsuz kez
dürüsttür.

---

## 4c. Araştırma zincirleri (c2 + rm) — 2026-08-26 denetimi

Üçüncü ve son kolektör grubu. İkisi de **NEEDS_MORE_EVIDENCE**; hiçbir karar
üretmediler. Yine de saatlik kanıt yazdıkları için denetlendi.

| Kod | Sapma |
|---|---|
| **R1** | Evrenler sabit kodluydu (C2: 10, RM: 12 sembol). RM'inki yine 45'lik PIT havuzunun alfabetik başıydı. |
| **R2** | C2 sözleşmesi `pencere_gun_ortalama_funding: 14` — **14 GÜN**. Kod `hist[-14:]` alıyordu: 14 funding **olayı**, günde 3 olayla **~4,7 gün**. `limit=42` (=14 gün) doğru çekilip yanlış dilimlenmişti. Sinyal, etiketinin **üçte biri** kadar pencereyle üretiliyordu. |
| **R3** | RM sözleşmesi "short YALNIZCA gerçek perp+funding olan varlıklarda" diyor. Kod bunu 4 elemanlı sabit kümeyle (`BTC, ETH, SOL, XRP`) uyguluyordu ve **SOL/XRP evrende bile yoktu** — short kitabı yapısal olarak en fazla BTC/ETH olabiliyordu. Ölçüldü: gerçek shortable **37**. |
| **R4** | Yarım günlük mum + sessiz evren daralması (diğer kolektörlerle aynı). |
| **R5** | C2 `min_hold_gun: 7` diyor; kod her saat yeni çift yazıyordu. |

Düzeltme sonrası: C2 **33 sembol** değerlendiriyor, RM'in gerçek short kitabı
var (örn. SAND / FIL / ALGO).

### Donmuş sözleşme geçerli YAML değildi

`config/C5_CONTRACT_RM.yaml` `yaml.safe_load` ile **hiç açılamıyordu** (24.
satırda çok satırlı liste öğesinin girintisi). Yani bu sözleşme hiçbir zaman
makine tarafından okunmadı; RM parametreleri kodda sabitti ve sözleşmeyle hiç
karşılaştırılmadı. Sapmaların görünmemesinin sebeplerinden biri budur.

Yalnızca bir devam satırının girintisi düzeltildi; **boşluk dışı tek karakter
bile değişmedi** (makineyle doğrulandı). Eski sha mühürle birebir uyuşuyordu,
yani dosya donduğundan beri kurcalanmamıştı. `73_c5_freeze.py` değişikliği doğru
şekilde reddetti; bypass edilmedi, mühür kayıt altında yenilendi →
`measurements/archive/research_c2_rm_pre_fix_20260825/C5_CONTRACT_RM_MUHUR_YENILEME.md`

### Kendi hatam: çift kayıt

Yeni kolektörün ilk koşusunda c2 satırı yazıldı, ardından rm bozuk YAML
yüzünden çöktü ve dedup kaydı (`state.json`, yalnızca `main()` sonunda
yazılıyordu) diske hiç inmedi → ikinci koşuda aynı slot tekrar yazıldı.
`106_evidence_auditor` bunu `duplicate id` olarak yakaladı, healthcheck
`ACTION_REQUIRED` verdi — denetim zinciri amacına uygun çalıştı.

Düzeltme: `yaz_ve_kapat()` — kanıt satırı ve dedup kaydı **aynı anda** fsync'le
kalıcılaşır; kolektörün bütün çıkış yolları buradan geçer. Aynı desen eski
kolektörde de vardı, araya çöküş girmediği için görünmemişti.

---

## 4d. Eşzamanlılık: kolektör tek-örnek kilidi

Slot tekilleştirmesi bir **kontrol-et/kullan yarışına** (TOCTOU) açıktı:

```
1. state.json oku  ->  slot yazilmis mi?
2. hayirsa KANIT SATIRINI YAZ
3. state.json'a slotu isle
```

İki süreç 1. adımı diğerinin 3. adımından önce yaparsa ikisi de "yazılmamış"
görür. Fiilen yaşandı: `QuantV2-C7Shadow` `:53`'te koşarken `89_dr_faults`
idempotentlik testi için aynı kolektörü elle çalıştırdı → zincirde
`duplicate id`.

Görev ayarındaki `MultipleInstances: IgnoreNew` yalnızca **görevin kendisinin**
ikinci kez başlamasını engeller; dışarıdan gelen koşuyu korumaz.

**Çözüm:** `src/quant/v2/kilit.py` — üç kolektör de (66, 76, 108) tek-örnek
kilidi altında koşuyor. Kilit PID + zaman damgası taşır; sahibi ölürse
(TK-1'de olağan) `ttl` sonra devralınır, böylece ölü kilit kolektörü süresiz
durduramaz.

K6 gereği kilit öz-test kapısına eklendi: `tek_ornek_kilidi` **7/7**.
Toplam öz-test 190 → **197**.

Ayrıca kanıt satırı ile dedup kaydı artık **aynı anda** fsync'le kalıcılaşıyor
(`yaz_ve_kapat`), böylece iki adım arasındaki bir çöküş de çift kayıt
üretemiyor.

---

## 4e. Sermaye eşiği: "75 USDT" hesaplanmış bir sayı değildi

`102_capital_sim.py` `MINIMUM_PRACTICAL_CAPITAL_USDT` üretiyor ve bu sayı devir
raporunda **"minKap 75USDT"** olarak geçiyordu. Eşik şöyle bulunuyordu:

```python
seviyeler = [75, 125, 250, ...]
min_pratik = ilk seviye ki >=2 varlik alinabilsin
```

Tarama **75'ten başlıyordu**, dolayısıyla sonuç her koşulda 75 çıkıyordu —
yani ızgaranın alt sınırının kendisi. Ayrıca `simule()` üç ayrı hata
taşıyordu: alınabilir varlık sayısı formülü yanlıştı (tek varlığın tavan
tahsisine kaç min-notional sığdığını sayıyordu), ağırlık **eşit** varsayılıyordu
(doğrulanmış motor 0,35/0,35/0,30 kullanır) ve `rounding_loss` sermayenin
%105'iyle karşılaştırma yaptığı için anlamsızdı.

Düzeltilmiş, 1 USDT adımla taranan gerçek eşikler:

| Ölçüt | Eşik |
|---|---|
| En az 2 varlık alınabilir | **15 USDT** |
| Tam kitap (3 varlık) alınabilir | **17 USDT** |

Yani operasyonel taban 75 değil ~17 USDT'dir. **Bu bir tavsiye değildir** —
likidite/spread (§5) ve borsa lot-size adımlaması ayrı kalemlerdir ve lot-size
bu simülasyonda modellenmemiştir.

Ağırlıklandırma kuralı artık tek kaynaktan gelir (`quant.v2.motor_spec.
agirlik_ver`); forward kolektör ve sermaye simülatörü aynı fonksiyonu kullanır.

---

## 4f. Testnet mirror açıldı — ve yapısal bir sınır ortaya çıktı

**2026-08-26:** Kullanıcı testnet anahtarını tanımladı, `QuantV2-TestnetMirror`
saatlik görevi kuruldu. İlk gerçek fill alındı (`order_id 8208259`, BTC/USDT,
gecikme 2,56 sn) — yani T1 düzeltmesi tuttu.

Açılışta üç ağır hata daha bulundu, hepsi "yalnızca kimlik bilgisi varken
çalışan" kod yolundaydı:

| Kod | Sapma |
|---|---|
| **T3** | `reconcile_once()` `satirlar[n] = ...` yazıyordu; `n` **eşleşen kayıt sayacıydı**, satırın konumu değil → ilk uzlaştırma dosyanın **birinci satırını eziyordu**. Üstelik dosyayı yerinde yeniden yazıyordu; bu hash-**zincirli** append-only bir kanıt dosyasıdır. Bir `PENDING` satır vardı, yani bir sonraki koşuda ledger bozulacaktı. Uzlaştırma artık **yeni satır** olarak eklenir, geçmiş asla değişmez (makineyle doğrulandı). |
| **T4** | Mirror her varlık için sabit `quantity=0.001` ve **sahte** `intended_price=100.0` kullanıyordu. BTC'de tesadüfen ~78 USDT tutuyordu, ZEC'de 0,78 USDT kalıp her saat `Filter failure: NOTIONAL` veriyordu. Sahte hedef fiyat yüzünden kayma ölçümü de anlamsızdı (dolan 78.521'e karşı "hedef 100"). Boyut artık gerçek strateji notional'inden türer. |
| **T5** | `intent_id` miktar+fiyatı da hash'liyordu. Bunlar artık canlı fiyattan geldiği için aynı slot içinde yeniden çalıştırma **yeni bir kimlik** üretip **ikinci bir gerçek emir** gönderirdi. Kimlik artık motor+slot+sembol+yön. |

### Testnet komisyon almıyor — kalibrasyon yarım kalıyor

Tur maliyeti ölçümü için al+sat probu eklendi (pozisyonu düz bırakır, böylece
testnet portföyü kaymaz). İlk ölçüm: ZEC/USDT, 25,98 USDT notional, tur kayması
**%0,00127**.

Ama her işlemde `fee.cost = 0`: **Binance testnet komisyon kesmiyor**, oysa
donmuş model bacak başına %0,10 taker varsayıyor. Yani testnet maliyetin
yalnızca **kayma yarısını** ölçebiliyor.

Ham sayıyı tabanla kıyaslamak "maliyet modelden 160 kat ucuz" gibi **sahte** bir
sonuç verir ve eşiği haksız geçirirdi. Bu yüzden prob `komisyon_temsili: false`
ve `maliyet_kalibrasyonu_gecerli: false` yazar; `model_esdeger` komisyonu
**modelden ekler, ölçmez** (%0,201 → taban çarpanı 0,671).

**Sonuç:** testnet'i açmak `recon_*` eşiklerini ölçülebilir hale getirir, ama
`cost_calibration_max_mult_of_base`'i **açmaz** — komisyon bileşeni yalnızca
gerçek borsada ölçülebilir. Kapılar bunu artık sabit bir listeden değil,
`quant.v2.yurutme` üzerinden **ledger'dan** türetiyor: testnet ilerledikçe
liste kendiliğinden kısalır, kısalmayan kalem dürüstçe açık kalır.

---

## 4g. GÜVENLİK: loglara düz metin API anahtarı yazılıyordu

**2026-08-26, bakım turunda bulundu.** `ccxt` DEBUG seviyesinde her HTTP
isteğinin TAM başlığını yazıyor:

```
'X-MBX-APIKEY': '<gerçek anahtar>'
```

`config.yaml`'da `loglama.dosya_seviye: DEBUG` olduğu için bu diske düşüyordu.
**11 dosyada 200 başlık**, toplam ~200 MB log (logs/ dizininin %96'sı).

Sızan anahtar `BINANCE_API_KEY` idi ve kullanıcının **zaten sildiği** eski
anahtardı (401 `-2015` alıyordu), yani canlı bir kimlik açığa çıkmadı.

### Neden yıllarca görülmedi

Projede sızıntı dedektörü **vardı** (`guvenlik.gizli_sizintisi_var_mi`) ama
deseni yalnızca `apiKey=...` / `secret=...` biçimini yakalıyordu. Başlık
biçiminde `APIKEY` ile `:` arasında **tırnak** var:

    'X-MBX-APIKEY': '...'

Desendeki `\s*[=:]` bu tırnağı geçemiyordu → hiç eşleşmedi.

### Düzeltme

* Desen genişletildi: başlık biçimi, `signature=`, `authorization` dahil.
* `guvenlik.maskele()` eklendi — **iki katmanlı**: (1) ortamdaki gerçek
  değerin birebir geçtiği her yer (desen kaçırsa bile yakalar), (2) desen.
* `logging_setup` artık maskeleme filtresini **her handler'a** takıyor.
  İlk deneme filtreyi kök *logger*'a takmıştı ve anahtar yine diske düştü:
  alt logger'lardan (`ccxt.base.exchange`) yayılan kayıtlar parent logger'ın
  filtrelerini **atlar**. Handler filtreleri her satırda çalışır.
* `ccxt` gürültülü-logger listesine eklendi (WARNING'e indirildi) — hem
  sızıntı hem 20 MB/5 saat log üretimi kesildi.
* Mevcut 11 log dosyasındaki 200 başlık maskelendi.
* K6 öz-testi eklendi: `gizli_maskeleme` **7/7**. Toplam 197 → **204**.

---

## 4h. Denetim kör noktası: `Quant-*` görevleri

Denetim boyunca `QuantV2-*` desenini taradım; **üç eski görev** bu desenin
dışındaydı ve hiç görülmedi:

| Görev | Script | Durum |
|---|---|---|
| `Quant-Faz6-Dongu` | `42_faz6_canli_dongusu.py` | **DEVRE DIŞI BIRAKILDI** |
| `Quant-Faz5-Bakim` | `36_gunluk_bakim.py` | çalışıyor (veri indirme; `71` ile örtüşüyor) |
| `Quant-Sonda-Bekcisi` | `39_sonda_bakici.py` | çalışıyor (Faz 0 sonda penceresi çoktan doldu) |

`Quant-Faz6-Dongu` neden kapatıldı:

* **Gerçek piyasa emri gönderiyor** (`adapter.piyasa_emri` → `create_order`).
* V2 kapı mimarisinin **tamamen dışında**: donmuş spec parmak izi yok, kanıt
  zinciri yok, gate kontrolü yok.
* Ayrı kimlik değişkeni kullanıyor (`BINANCE_API_KEY`, testnet'inkiler değil)
  ve o değişken hâlâ **silinmiş eski anahtarı** taşıyor → her saat 401.
* Kredential sızıntısının kaynağı buydu.

Kapatma **geri döndürülebilir**: `Enable-ScheduledTask -TaskName
"Quant-Faz6-Dongu"`. Ama açmadan önce V2 mimarisine bağlanması gerekir.

> Ayrıca `BINANCE_API_KEY` / `BINANCE_API_SECRET` ortam değişkenleri hâlâ
> kayıtlı ve ölü anahtarı taşıyor. Kullanılmıyorlarsa silinmeleri önerilir.

---

## 4i. 🔴 MOMENTUM MOTORU İŞLEM MALİYETİ KESMİYORDU

**2026-08-26.** Bu, projedeki en ağır bulgudur ve tüm momentum sonuçlarını
etkiler. Tekrarlanabilir denetim: `scripts/114_maliyet_hatasi_denetimi.py`
→ `reports/maliyet_hatasi_denetimi.md`

`79_c6_adjudicate.ha_kosu` — **C6 rezidüel ve C7 plain momentum hakemliklerinin
ikisini de üreten motor** — turnover'ı şöyle hesaplıyordu:

```python
don = abs(sum(w_yeni.get(s,0) - w.get(s,0) for s in ...))   # toplamın MUTLAĞI
```

Ağırlıklar her zaman 1'e toplandığı için bu **her tam rebalansta 0**'dır:

| | değer | kesilen maliyet |
|---|---|---|
| `abs(sum(Δw))` (motorda olan) | 0,0 | **%0,00** |
| `sum(abs(Δw))` (doğrusu) | 2,0 | %0,30 |

Sonuç: ~9 yıllık, haftalık rebalanslı backtest boyunca toplam **%0,15**
komisyon kesilmiş — yani yalnızca ilk giriş.

### Neden yıllarca görülmedi

Hata **oranda değil formülde** olduğu için maliyet duyarlılık analizi de
boştu. Ölçüldü: `cf` 10 katına çıkarıldığında OOS CAGR **bit değişmiyor**
(%13,66'da sabit). Yani kampanyanın *"breakeven ≥ 3,0× taban maliyet"*
iddiası, hiçbir bozulma gösteremeyecek bir analizden çıkmıştı.

### Doğru maliyetle gerçek tablo

Yeniden yazım orijinali **birebir** üretiyor (sadakat farkı `0.000000` puan);
tek değişken turnover formülü.

| Maliyet | OOS CAGR | Toplam komisyon |
|---|---|---|
| Mevcut motor (formül bozuk) | %13,66 | %0,15 |
| Doğru, ×0,5 | %9,43 | %29,2 |
| **Doğru, ×1,0 (sözleşmenin kendi varsayımı)** | **%5,36** | %58,5 |
| Doğru, ×1,5 | %1,43 | %87,7 |
| Doğru, ×2,0 | −%2,35 | %116,9 |
| EW pasif kıyas | −%6,94 | — |

**Gerçek breakeven: ~1,69×** taban maliyet.

### Sözleşmenin kendi kriteriyle sonuç

`C7_CONTRACT_PLAIN.yaml` red kriteri: **`breakeven < 2x`**

1,69 < 2,0 → **RED**. Bu benim koyduğum bir eşik değil; sözleşmenin kendi
kriteri, doğru maliyetle uygulandığında tetikleniyor.

`ENGINE_B_PLAIN_MOMENTUM` statüsü **ASKIYA ALINDI**; kolektör artık
"VALIDATED_FOR_SHADOW" yazmıyor. Araştırma defterine kaydedildi:
`C8-MALIYET-HATASI`.

### Motor DÜZELTİLDİ (2026-08-26)

`79_c6_adjudicate.ha_kosu` turnover formülü `sum(abs(Δw))` olarak düzeltildi.
Bu bir **spec değişikliği değildir** — sözleşme zaten `cost_model: bacak basi
%0.15 tur` diyordu; kod bunu uygulamıyordu. Düzeltme kodu sözleşmeye uydurur.

Düzeltilmiş motorla, maliyet artık fiilen kesiliyor:

| Kol | OOS CAGR | Toplam komisyon |
|---|---|---|
| PLAIN (C7) | %5,36 | %58,5 |
| RESIDUAL (C6) | %4,95 | %41,7 |
| EW pasif kıyas | −%6,94 | — |

İki kol da pasif kıyası hâlâ yeniyor (seçim değeri ~11–12 pp), ama breakeven
1,69× ile sözleşmenin `< 2x` red eşiğinin altında.

`79` artık motor parmak izine **dahil**. Eskiden parmak izi yalnızca koşucuyu
(`83`) kapsıyordu; motorun kendisi kapsam dışıydı — bu yüzden yıllardır duran
maliyet hatası hiçbir bütünlük kapısına takılmadı.

### Kapsam

* **Etkilenen:** C7 plain momentum, C6 rezidüel momentum (ikisi de `ha_kosu`).
* **Etkilenmeyen:** carry — `60_v2_kampanya2.carry_kosu2` maliyeti durum
  değişiminde `eq *= (1 - cf)` ile doğrudan keser, bu hatadan bağımsızdır.

### 30 gün beklemenin anlamı

Yok. Motor, forward kanıt toplanmadan **kendi backtest'inde** reddediliyor.
Bekleme süresi tartışması bu bulguyla birlikte konusuz kalır.

---

## 4j. CARRY: motor sağlam, getiri funding'e bağlı — ve izlenebilir

Momentum'daki maliyet hatasından sonra carry motoru **ölçülerek** doğrulandı
(kod okuyup varsaymak yetmez): maliyet oranı değiştirildiğinde sonuç
değişiyor, yani `carry_kosu2` maliyeti fiilen kesiyor. Momentum'un hatası
carry'de **yok**.

### Tam geçmiş, maliyet duyarlılığı (6,6 yıl OOS)

| | Taban maliyet | 3× maliyet | Tur sayısı |
|---|---|---|---|
| BTC | %7,25 | %6,27 | 11 |
| ETH | %7,63 | %7,14 | 13 |

Breakeven ızgaranın **dışında** — 3× maliyette bile edge duruyor. Sebep:
yılda ~2 tur. Momentum'un 52 rebalansına karşı turnover 25 kat düşük.
**Maliyet duyarlılığının tamamı turnover'dan geliyor.**

### Getiri funding'i birebir takip ediyor

| Yıl | BTC net | ETH net | BTC funding (bps/gün) |
|---|---|---|---|
| 2020 | %16,84 | %29,22 | 4,71 |
| 2021 | %34,88 | %44,90 | 8,39 |
| 2022 | %3,43 | −%1,29 | 1,14 |
| 2023 | %7,99 | %8,37 | 2,15 |
| 2024 | %12,06 | %13,83 | 3,27 |
| 2025 | %5,25 | %4,97 | 1,40 |
| 2026 | %0,71 | %0,15 | 0,53 |

Bu, carry'nin **overfit olmadığının kanıtıdır**: uydurma bir örüntü değil,
doğrudan gözlemlenebilir bir getiriyi hasat ediyor. Aynı tablo şunu da söyler:
funding düşükken carry hiçbir şey ödemez.

2026 ortalaması Şubat–Nisan'daki **negatif** funding yüzünden düşük; sinyal o
dönemde nakde geçmiş (2026 pozisyon oranı %60, 2025'te %100). Yani donmuş
`trailing30 > 0` kuralı işini yapıyor.

### Getiri izleyicisi (yeni)

`scripts/115_carry_getiri_izleyici.py` — carry'nin beklenen getirisi
**önceden gözlemlenebilir** olduğu için "şu an ödüyor mu" sorusu istatistiksel
değil aritmetiktir. İzleyici trailing-30 funding'den yıllık brüt getiriyi
hesaplar ve başabaşla kıyaslar:

```
başabaş = tur maliyeti (2 tur/yıl × 2 bacak × %0,15) + risk primi (%3 × C)
        = %0,60 + %4,20 = %4,80 yıllık brüt
```

Eşik bir **araştırma parametresi değildir**; bilinen büyüklüklerden türeyen bir
başabaş hesabıdır. Bu yüzden ön-kayıt gerektirmez ve deneme sayacını artırmaz.

Ölçüm anındaki durum (2026-08-26):

| Sembol | funding | yıllık brüt | net | ROCE-C | |
|---|---|---|---|---|---|
| BTCUSDT | 1,91 bps/gün | %6,98 | %6,38 | **%4,56** | geçer |
| ETHUSDT | 1,51 bps/gün | %5,52 | %4,92 | **%3,51** | geçer |

**Karar: GO** — ama `GO` otomatik canlı yetkisi **değildir**; mainnet kilidi ve
insan onayı ayrı süreçlerdir.

İzleyici günlük bakım zincirine bağlandı (`71` → `carry_getiri_karari`).

---

## 5. Bilinen açık riskler

* **Likidite/spread** — S2 düzeltmesi seçimi daha ince isimlere kaydırdı.
  Ölçülen: THETA/USDT spread **5,66 bps**, 24s hacim **$756k**; BCH 3,76 bps.
  Model bacak başına %0,05 (5 bps) slippage varsayıyor — THETA bunu aşıyor.
  Emir boyutu (~22–26 USDT) küçük olduğu için piyasa etkisi ihmal edilebilir,
  ama spread modelin payını yiyor.
* **Sözleşme ↔ uygulama tutarsızlığı (çözülmemiş)** — `C6_CONTRACT_HA.yaml`
  ağırlığı "capped equal-weight ... artan nakde" diye tarif ediyor; doğrulanmış
  koşu (`79.ha_kosu`) ise açgözlü tavan doldurma kullanıyor: **0,35 / 0,35 /
  0,30**, tam yatırımlı, nakit artığı yok. Kolektör doğrulanmış **uygulamaya**
  hizalandı. Hangisinin bağlayıcı olduğu **insan kararı bekliyor**.
* **Çoklu-test** — momentum ailesinde birikimli deneme sayısı yüksek
  (Faz 3'te 1132, V2'de 82). "VALIDATED_FOR_SHADOW" etiketleri bu sayı hesaba
  katılmadan okunmamalı.
* **TK-1** — beklenmedik kapanmaların kök nedeni hâlâ bilinmiyor.
* **Tek makine** — yedek zip alınıyor (`105_backup_rotate.py`), ama coğrafi
  yedek yok.
* **Karşı taraf riski** — hiçbir modelde fiyatlanmadı.

---

## 6. Sağlık kontrolü

```bash
C:\quant\.venv\Scripts\python.exe C:\quant\scripts\92_healthcheck.py --full-tests
```

2026-08-25 itibarıyla yeşil kapılar: `08` **190/190** · `20` **254/254** ·
`89_dr_faults` **7/7** · `106_evidence_auditor` **PASS** · `92` **SYSTEM_OK**.

---

## 7. Motor spec parmak izleri

Kaynak listesi artık **tek yerde**: `src/quant/v2/motor_spec.py`.
Eskiden `86` / `87` / `92` / `106` içinde **dört ayrı kopya** vardı ve
birbirinden bağımsız sürüklenebiliyorlardı — bu, S2'nin kök nedeniydi.

Parmak izi artık **forward kolektörü de kapsıyor**. Kolektör spec'ten saparsa
health-check `ACTION_REQUIRED` verir. Eskiden kapsamıyordu; sapma bu yüzden
aylarca görünmedi.
