# FAZ 3 — DOĞRULAMA · GEÇME KARTI

**Üretim anı (UTC):** 2026-08-20T14:26:30Z
**Üreten:** `scripts/25_faz3_dogrulama.py`
**Aday:** aile #3 kesitsel momentum · `{'esik': 0.05, 'pencere_gun': 7}`

> **Kural:** bir adım kalırsa bir sonrakine geçilmez. Eşikler
> `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.
> Aday iki veri kombinasyonunda tanımlı; bir adım **her ikisinde de**
> geçmediyse KALDI sayılır.

**Faz 2 kaynağı:** 56 deneme · 28 benzersiz konfigürasyon · künye 2026-08-20T13:50:38Z (tazelik doğrulandı: sıklaştırma aşamaları kayıtlı)

---

## Geçme kartı

| Adım | Test | Sonuç | Ölçüm | Eşik |
|---|---|---|---|---|
| 0 | Hijyen (UTC · sızıntı · kaydırma · maliyet) | **GEÇTİ** | 3 bar noktasında uçtan uca sızıntı yok, kaydırma doğrulandı | hepsi geçmeli |
| 1 | Temel backtest · örneklem (≥100 işlem) | **GEÇTİ** | BTCUSDT~ETHUSDT|1h: 187 bölüm (tur 1, işlem 373) · BTCUSDT~ETHUSDT|1d: 135 bölüm (tur 1, işlem 269) | ≥100 |
| 2 | Parametre haritasi - genis plato | **GEÇTİ** | gecerli 34 noktanin 29'i pozitif (%85) - adayin gecerli komsularinin hepsi pozitif - sivri uc yok | >=%70 pozitif - komsular pozitif - sivri uc yok |
| 3 | CPCV · alt çeyrek pozitif | **KALDI** | BTCUSDT~ETHUSDT|1h: p25=+0.090 · BTCUSDT~ETHUSDT|1d: p25=-0.002 | p25 > 0 |

**Koşulmayan adım: 7** — hat, ilk kalan adımda durdu. Bu bir eksiklik değil, kuralın uygulanmasıdır: *"belki bir sonrakinde telafi eder" diye devam ettirilmez.*

## Adım notları

**Adım 0 — Hijyen (UTC · sızıntı · kaydırma · maliyet)**

Maliyet açıkça uygulanıyor: %0,1 taker + 5 bps kayma, bacak değişimi iki işlem.

**Adım 1 — Temel backtest · örneklem (≥100 işlem)**

TANIMSAL KARAR: bu strateji nakde hiç dönmüyor, klasik 'tur' sayısı 1'dir ve bu tanımla eşik anlamsızlaşır (her zaman-yatırımda strateji için 1). Eşiğin AMACI (yeterli örneklem) korunacaksa bağımsız karar birimi BACAK TUTMA BÖLÜMÜ'dür. Üç sayı da yukarıda; okuyucu hangi tanımın kullanıldığını görmeden eşiği yorumlamamalı.

**Adım 2 — Parametre haritasi - genis plato**

§4.1 uygulandi: aylik islem > 40 olan 2 nokta plato yargisindan CIKARILDI (silinmedi, etiketli kaldi, PBO/DSR deneme sayisina dahil). Bu noktalarin MALIYETSIZ fazla Sharpe'i pozitiftir - yani kaybi sinyal kararsizligindan degil maliyet duvarini asmaktan gelir.

**Adım 3 — CPCV · alt çeyrek pozitif**

Embargo = pencere uzunluğu; test bloğunun her iki yanından temizlendi.

---

## SONUÇ: KALDI

Aday **Adım 3**'de kaldı: CPCV · alt çeyrek pozitif.

`docs/PROJE_KURALLARI.md` §4: *bir strateji bu eşikleri geçemezse
**eşik değil strateji değişir**.*
