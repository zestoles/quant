# FAZ 3 — DOĞRULAMA · AİLE #1 · GEÇME KARTI

**Üretim anı (UTC):** 2026-08-20T16:02:19Z
**Üreten:** `scripts/28_faz3_dogrulama_aile1.py`
**Aday:** aile #1 trend takibi · `ma_kesisim` · `{'kisa': 12, 'uzun': 70}`

> **Karar bağlamı:** plato zayıf olduğu bilinerek gönderildi (`docs/PROJE_KURALLARI.md` §3.4.1) — sonucun ölçülerek, tahmin edilerek değil görülmesi istendi.

> **Kural:** bir adım kalırsa bir sonrakine geçilmez. Eşikler
> `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.
> Aday dört veri kombinasyonunda tanımlı; bir adım **hepsinde de**
> geçmediyse KALDI sayılır.

**Aile #1 kaynağı:** 468 deneme (canlı journal) · varyant başına {'ma_kesisim': 328, 'donchian_kirilim': 80, 'ma_atr_stop': 60}

---

## Geçme kartı

| Adım | Test | Sonuç | Ölçüm | Eşik |
|---|---|---|---|---|
| 0 | Hijyen (UTC · sızıntı · kaydırma · maliyet) | **GEÇTİ** | 3 bar noktasında uçtan uca sızıntı yok, kaydırma doğrulandı | hepsi geçmeli |
| 1 | Temel backtest · örneklem (≥100 işlem) · pay <%25 | **KALDI** | BTCUSDT|1h: 1514 işlem, en büyük tek işlem payı %2.6 · BTCUSDT|1d: 60 işlem, en büyük tek işlem payı %43.4 · ETHUSDT|1h: 1570 işlem, en büyük tek işlem payı %3.8 · ETHUSDT|1d: 54 işlem, en büyük tek işlem payı %48.6 | ≥100 işlem VE tek işlem payı <%25 (§4 eşik 2 ve 3, ikisi de) |

**Koşulmayan adım: 9** — hat, ilk kalan adımda durdu.

## Adım notları

**Adım 0 — Hijyen (UTC · sızıntı · kaydırma · maliyet)**

Maliyet açıkça uygulanıyor: %0,1 taker + 5 bps kayma (S19 düzeltmesi sonrası `maliyet_uygula`: pozisyon getiriye çarpılıyor).

**Adım 1 — Temel backtest · örneklem (≥100 işlem) · pay <%25**

Tek varlık yolunda 'işlem' tanımı aile #3'teki gibi ikame gerektirmiyor: `olcut.tur_sayisi`/`olcut.islemler` doğrudan kullanıldı.

---

## SONUÇ: KALDI

Aday **Adım 1**'de kaldı: Temel backtest · örneklem (≥100 işlem) · pay <%25.

`docs/PROJE_KURALLARI.md` §4: *bir strateji bu eşikleri geçemezse
**eşik değil strateji değişir**.*
