# AİLE #3 ÖN KOŞULU — momentum ile kointegrasyon aynı mekanizma mı?

**Üretim anı (UTC):** 2026-08-20T12:49:49Z
**Üreten:** `scripts/22_aile3_on_kosul.py` · ham sonuç: `measurements/22_aile3_on_kosul.json`

## Soru

İki aile art arda elendi. Aile #3'e (kesitsel momentum) tam güçle
girmeden önce: bu sinyal, aile #2'nin kointegrasyon spread'iyle
çoğunlukla **aynı zamanlarda aynı varlığı** mı işaret ediyor?

## Neden iki ölçüt

**Ham korelasyon bu soruyu cevaplamaz.** Spread bir göreli-fiyat,
momentum bir göreli-getiri ölçüsüdür; A, B'den iyi performans
gösterdiğinde ikisi de yükselir — korelasyonun pozitif çıkması
neredeyse mekaniktir ve bağımlılık kanıtı değildir.

Asıl ölçüt **mutabakat oranı**: iki stratejinin aynı varlığı seçtiği
barların oranı. Ticaret yönleri zıttır (kointegrasyon **ucuzu**,
momentum **kazananı** tutar), bu yüzden pozitif sinyal korelasyonu
düşük mutabakata karşılık gelir. **%50 = bağımsız**; %100 veya %0 =
tek mekanizma (ikincisi ters işaretlisi).

## Sonuç

- Medyan korelasyon: **+0.377** (aralık +0.128 … +0.597)
- Medyan |korelasyon|: **0.377**
- Medyan mutabakat: **37.4%** (aralık 25.8% … 48.4%)
- Bağımsızlıktan (%50) sapma: **0.126**

### Okuma: KISMEN ÖRTÜŞÜYOR — bağımsızlık sınırlı

| Veri | koint (pencere/tazeleme) | momentum penceresi | korelasyon | mutabakat |
|---|---|---|---|---|
| `BTCUSDT~ETHUSDT|1h` | 750/250 | 168 | +0.422 | 30.5% |
| `BTCUSDT~ETHUSDT|1h` | 750/250 | 720 | +0.444 | 26.1% |
| `BTCUSDT~ETHUSDT|1h` | 750/250 | 2160 | +0.187 | 42.5% |
| `BTCUSDT~ETHUSDT|1h` | 750/250 | 4320 | +0.162 | 37.1% |
| `BTCUSDT~ETHUSDT|1h` | 1000/250 | 168 | +0.404 | 32.7% |
| `BTCUSDT~ETHUSDT|1h` | 1000/250 | 720 | +0.469 | 25.8% |
| `BTCUSDT~ETHUSDT|1h` | 1000/250 | 2160 | +0.215 | 41.0% |
| `BTCUSDT~ETHUSDT|1h` | 1000/250 | 4320 | +0.179 | 35.9% |
| `BTCUSDT~ETHUSDT|1h` | 500/50 | 168 | +0.453 | 26.5% |
| `BTCUSDT~ETHUSDT|1h` | 500/50 | 720 | +0.357 | 32.0% |
| `BTCUSDT~ETHUSDT|1h` | 500/50 | 2160 | +0.158 | 42.6% |
| `BTCUSDT~ETHUSDT|1h` | 500/50 | 4320 | +0.128 | 40.3% |
| `BTCUSDT~ETHUSDT|1d` | 750/250 | 30 | +0.264 | 41.1% |
| `BTCUSDT~ETHUSDT|1d` | 750/250 | 60 | +0.397 | 39.5% |
| `BTCUSDT~ETHUSDT|1d` | 750/250 | 90 | +0.492 | 39.7% |
| `BTCUSDT~ETHUSDT|1d` | 750/250 | 180 | +0.597 | 37.0% |
| `BTCUSDT~ETHUSDT|1d` | 1000/250 | 30 | +0.187 | 47.6% |
| `BTCUSDT~ETHUSDT|1d` | 1000/250 | 60 | +0.272 | 48.4% |
| `BTCUSDT~ETHUSDT|1d` | 1000/250 | 90 | +0.343 | 47.2% |
| `BTCUSDT~ETHUSDT|1d` | 1000/250 | 180 | +0.427 | 46.8% |
| `BTCUSDT~ETHUSDT|1d` | 500/50 | 30 | +0.348 | 37.8% |
| `BTCUSDT~ETHUSDT|1d` | 500/50 | 60 | +0.444 | 34.7% |
| `BTCUSDT~ETHUSDT|1d` | 500/50 | 90 | +0.490 | 34.4% |
| `BTCUSDT~ETHUSDT|1d` | 500/50 | 180 | +0.463 | 33.9% |

## Sınırlar

- Bu ölçüm **sinyallerin örtüşmesini** ölçer, getirilerini değil. Düşük
  örtüşme, aile #3'ün kazanacağı anlamına gelmez — yalnızca farklı bir
  şey sorduğu anlamına gelir.
- Yalnızca iki varlıklı evrende ölçüldü. Kesitsel momentum asıl olarak
  geniş evrenlerde anlamlıdır; iki varlıkta 'kesit' bir ikili seçime
  indirgenir ve ailenin literatürdeki hâlini tam temsil etmez.
- Mutabakat oranı barları eşit ağırlıklandırır; sinyalin güçlü olduğu
  anlar ayrıca ağırlıklandırılmadı.
