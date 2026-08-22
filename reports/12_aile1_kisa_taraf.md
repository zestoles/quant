# AİLE #1 — KISA TARAF (vadeli, kısıtlı kapsam genişletmesi) · SONUÇ RAPORU

**Üretim anı (UTC):** 2026-08-20
**Üreten:** `scripts/29_aile1_kisa_taraf.py` (ham ölçüm) + kullanıcı kıyas kararı
**Kapsam:** `docs/PROJE_KURALLARI.md` §3.6 — yalnızca aile #1, yalnızca kısa taraf,
yalnızca zaten indirilmiş/checksum doğrulanmış vadeli veri (BTCUSDT/ETHUSDT ×
1h/1d), aynı ızgara (yeni arama yok).

---

## ⚠️ FUNDING MALİYETİ BU ÖLÇÜMDE YOK — baştan açık

Bu NautilusTrader sürümünde (1.231.0) `CryptoPerpetual` enstrüman tanımının
kendisinde funding oranı alanı **yok** — funding, ayrı bir veri akışının
(funding rate stream) parçasıdır. Bu iş paketinde funding verisi
indirilmedi/doğrulanmadı; yol haritası kapsamı da yalnızca zaten
indirilmiş/doğrulanmış OHLCV veriyle sınırlıydı.

**Bu, sonucu İYİMSER yönde etkiler.** Kısa pozisyonda, negatif funding
rejiminde (fonlama oranı negatifken kısa taraf öder) ek bir maliyet
doğardı; bu ölçüme dahil edilmedi. Aşağıdaki sayılar, funding dahil
edilseydi muhtemelen **daha da kötü** çıkardı — zaten negatif olan sonucu
tersine çevirecek bir düzeltme değildir.

---

## Kıyas kararı

**Kullanıcı kararı (2026-08-20): kıyas = 0 getiri (nakitte kalma).**

Gerekçe: kısa bir stratejiyi al-tut (her zaman uzun) ile kıyaslamak K8'in
ruhuna aykırı olurdu — farklı bir oyun oynuyorlar. Alternatif olarak "her
zaman kısa al-tut" değerlendirildi ama reddedildi: dönem boyunca (~2020-2026)
BTC/ETH ~14 kat yükseldiği için sürekli kısa kalmak felaket bir kıyas
üretir ve adayı YAPAY olarak iyi gösterebilirdi — K8'in tam önlemeye
çalıştığı tuzağın tersi.

**Operasyonel karşılığı:** 0-getirili bir serinin Sharpe'ı **tanımsızdır**
(oynaklık sıfır). Dolayısıyla "kıyas=0" ölçütü, **stratejinin kendi
Sharpe'ının pozitif olup olmadığına** indirgenir. Bu, raporun geri
kalanında kullanılan tek geçme ölçütüdür.

---

## Aday: `ma_kesisim_kisa`, `kisa=12, uzun=70` — UZUN TARAF İLE YAN YANA

| Veri | **UZUN** (spot) Sharpe | **UZUN** al-tut Sharpe | **UZUN** fazla | **KISA** (vadeli) Sharpe | **KISA** kıyas (=0) | Sonuç (KISA) |
|---|---|---|---|---|---|---|
| BTCUSDT\|1h | 0,872 | 0,779 | +0,094 | **−0,467** | 0 | **KALDI** |
| BTCUSDT\|1d | 0,940 | 0,788 | +0,151 | **−0,256** | 0 | **KALDI** |
| ETHUSDT\|1h | 0,938 | 0,677 | +0,261 | **−0,336** | 0 | **KALDI** |
| ETHUSDT\|1d | 0,965 | 0,675 | +0,290 | **−0,124** | 0 | **KALDI** |

**Kısa tarafın kendi Sharpe'ı dört kombinasyonun TAMAMINDA negatif** —
kıyas 0 olduğu için "fazla Sharpe" da aynı sayılardır. Uzun taraf her
kombinasyonda pozitif fazla üretirken (asıl Faz 3'e gönderilen ve Adım 1'de
kalan aday budur — `reports/11_faz3_dogrulama_aile1.md`), kısa taraf aynı
merkezde ve aynı kaldıraçsız/vadeli kurulumda net kaybediyor.

Ek ölçümler (aday):

| Veri | MaxDD | Toplam getiri | İşlem | Aylık işlem | Piyasada kalma oranı |
|---|---|---|---|---|---|
| BTCUSDT\|1h | %95,0 | −%87,7 | 1142 | 14,3 | %46,9 |
| BTCUSDT\|1d | %85,2 | −%74,0 | 44 | 0,6 | %45,2 |
| ETHUSDT\|1h | %95,8 | −%91,9 | 1164 | 14,6 | %47,3 |
| ETHUSDT\|1d | %86,0 | −%71,1 | 38 | 0,5 | %43,7 |

---

## Aynı ızgara — genel tarama sonucu

Uzun tarafın mevcut ızgarası (kaba tur ∪ S19-sonrası yoğun sıklaştırma:
`kisa∈{5,8,10,12,15,18,20,25,30,50}`, `uzun∈{50,55,60,65,70,75,80,90,100,150,200}`,
kısıt `kisa<uzun`) **aynen** kısa yöne uygulandı — yeni arama yapılmadı.

**109 geçerli nokta × 4 veri kombinasyonu = 436 deneme**
(`measurements/29_aile1_kisa_journal.jsonl`).

> **Dört kombinasyonun TAMAMINDA kendi Sharpe'ı pozitif olan nokta: 0/109 (%0,0).**

Bu, adayın (kisa=12, uzun=70) yalnız kendisinin değil, **etrafındaki tüm
komşuluğun** kısa yönde sistematik olarak kaybettiği anlamına gelir —
darlık/plato tartışması bile açılmıyor, sonuç ızgaranın genelinde tutarlı.

---

## Yorum

Bu, aile #1'in (trend takibi) uzun ve kısa taraflarının simetrik
davranmadığını gösteriyor: MA kesişiminin uzun tarafı 2017-2026 arası
BTC/ETH'in güçlü yükseliş rejiminde (uzun taraf al-tut'u da geçen bir
kenar bulmuştu — Faz 3 Adım 1'de başka bir sebeple kaldı), kısa tarafı
ise aynı yükseliş rejiminde **beklendiği gibi** kaybediyor: piyasa net
yukarı giderken düşüş sinyaline göre kısa kalmanın maliyeti (kaçırılan
yükseliş + işlem maliyeti) telafi edilmiyor. Bu "trend takibinin düşüş
rejiminde işe yaramadığı" genel bir iddia değil — ölçülen, **bu spesifik
dönemde, bu spesifik piyasada** kısa tarafın kazanmadığıdır.

---

## SONUÇ: KISA TARAF ELENDİ

Kıyas (0 getiri) altında **hiçbir ızgara noktası** dört kombinasyonun
tamamında geçmedi. Aday **Faz 3'e gönderilmedi** — ölçüm bunu gerektirmeyecek
kadar kesin (aday ve tüm komşuluğu negatif).

**Aile #1 artık hem uzun hem kısa yönüyle test edildi ve tükendi.**

---

## Bu turun bilinmeyenleri (dürüstlük kaydı)

- **Funding maliyeti yok** (yukarıda) — sonucu iyimser yönde etkiler, yani
  gerçek sonuç muhtemelen burada gösterilenden de kötüdür.
- Kayma varsayımı (5 bps) uzun taraftan **ölçülmeden** taşındı — vadelide
  ayrı bir kayma ölçümü bu turun kapsamı dışındaydı.
- CPCV/PBO/DSR/Monte Carlo/walk-forward/rejim ayrıştırması **koşulmadı** —
  Faz 3'e gönderilmediği için gerek kalmadı; sonuç bu yüzden bir "geçme
  kartı" değil, bir ön-eleme ölçümüdür (aile #1'in uzun tarafının S19
  sonrası yoğun sıklaştırmasıyla aynı disiplin: ucuz ölçümle zaten görülen
  bir sonuca pahalı tur harcanmaz).
- Yalnızca `ma_kesisim`'in ters çevrilmiş hâli test edildi; `donchian_kirilim`
  ve `ma_atr_stop`'un kısa versiyonları bu iş paketinin kapsamı dışındaydı
  (kapsam dar tutuldu: "yeni sinyal türü aranmıyor").
