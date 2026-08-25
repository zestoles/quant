# c7plain forward zinciri — ARŞİV (geçersiz lineage)

**Arşivlenme:** 2026-08-25 · **Satır:** 16 (1 takvim günü)

## Neden geçersiz

Bu zincir, donmuş C7 spec'inin ölçtüğünü iddia ettiği şeyi ölçmüyordu.

`config/C7_CONTRACT_PLAIN.yaml`:

    universe_rule: "point_in_time; listing<=t<end; >=180g gecmis"

Hakemlik (`83_c7_adjudicate.py` -> `75_c5_adjudicate.yukle_pit`) **45 üyeli PIT
havuzu** üzerinde yapıldı (`measurements/c5_pit_universe.json`, delisted
temsilciler dâhil, no-survivorship testleri 5/5 PASS).

Kolektör (`85_c7_shadow.py`) ise şu 12 sembolü sabit kodluyordu:

    BTC, ETH, BNB, AAVE, ADA, ALGO, ARB, ATOM, AVAX, AXS, BCH, CHZ

Bu 12, 45'lik listenin alfabetik başıdır — **CHZ'de kesilmiştir**. Point-in-time
değildir, delisted temsili yoktur, tam survivorship yanlılığı taşır.
"45 içinden top-3" ile "12 içinden top-3" aynı strateji değildir.

Sözleşmenin kendi son satırı bu durumu zaten yasaklıyor:

> "Herhangi bir parametre C6 kontrolunden farkliysa bu bir hatadir ve yeni
> lineage gerektirir."

## İkincil kusurlar (aynı zincirde)

* **S6** — `fetch_ohlcv("1d", limit=120)` son mumu bugünün TAMAMLANMAMIŞ
  günüydü; backtest yalnızca kapanmış günleri kullanır. Skor gün içinde
  sürükleniyordu.
* **S7** — fetch hatası `except Exception: continue` ile yutuluyordu; tek
  koruma `len(R) < 6` idi. Daralmış evrenle yazılan satır zincirde tam
  evrenle yazılandan ayırt edilemiyordu (K1 ihlali).

## Ne yapıldı

Zincir **silinmedi**, buraya taşındı. Yerine `108_momentum_forward_kolektor.py`
ile spec-uyumlu yeni lineage başlatıldı (45 havuz, PIT uygunluk, kapanmış
mumlar, fail-closed kayıt). 30 günlük forward sayacı sıfırdan başlar.

Donmuş eşikler (`C7_GATE_PLAIN.yaml`) ve sözleşme DEĞİŞTİRİLMEDİ; düzeltilen
şey spec'in uygulanışıdır, spec'in kendisi değil.

---

## Ek: `c7plain_shadow_v2_ilk_deneme.jsonl` (1 satır)

Düzeltilmiş kolektörün ilk sürümü ağırlığı **eşit** (1/3 her varlık) yazıyordu.
Doğrulanmış koşuyu üreten `79_c6_adjudicate.ha_kosu` ise **açgözlü tavan
doldurma** kullanıyor: `wi = min(CAP_W, kalan)` -> 0.35 / 0.35 / 0.30.

Sözleşme metni (`C6_CONTRACT_HA.yaml: weights`) "capped equal-weight ... artan
nakde" diyor; doğrulanmış uygulama ise tam yatırımlı ve eşit değil. Bu,
sözleşme metni ile hakem kodu arasında ayrı bir tutarsızlıktır ve insan
kararıyla çözülmelidir (rapora işlendi).

Kolektör doğrulanmış UYGULAMAYA hizalandı; bu tek satır geçersiz sayılıp buraya
alındı. Zincir GENESIS'ten yeniden başlar.
