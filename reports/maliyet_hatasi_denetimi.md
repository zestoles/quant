# Maliyet hatası denetimi — momentum motoru komisyon kesmiyordu

**Üretim:** 2026-08-26T13:10:13.470326+00:00

Sadakat farkı: **0.000000** puan (yeniden yazım orijinali birebir üretiyor; tek değişken turnover formülü)

## Formül

```python
# motorda olan  (her tam rebalansta 0 verir, ağırlıklar 1'e toplanır)
don = abs(sum(w_yeni.get(s,0) - w.get(s,0) for s in ...))
# olması gereken
don = sum(abs(w_yeni.get(s,0) - w.get(s,0)) for s in ...)
```

## Maliyet duyarlılığı — ORİJİNAL formül

| çarpan | OOS CAGR | toplam ücret |
|---|---|---|
| 0.5x | %13.66 | %0.07 |
| 1.0x | %13.66 | %0.15 |
| 1.5x | %13.66 | %0.22 |
| 2.0x | %13.66 | %0.30 |
| 3.0x | %13.66 | %0.45 |

Tüm çarpanlarda sonuç **aynı** mı: **True** — aynıysa duyarlılık analizi hiçbir bozulma gösteremezdi, yani "breakeven >= 3.0x" iddiası boştur.

## Maliyet duyarlılığı — DÜZELTİLMİŞ formül

| çarpan | OOS CAGR | toplam ücret |
|---|---|---|
| 0.5x | %9.43 | %29.23 |
| 1.0x | %5.36 | %58.46 |
| 1.5x | %1.43 | %87.68 |
| 2.0x | %-2.35 | %116.91 |
| 3.0x | %-9.51 | %175.36 |

**Gerçek breakeven: ~1.69x** taban maliyet.

Sözleşme red kriteri: `breakeven < 2.0x` -> **REDDEDİLİR**

## Kapsam

* Etkilenen: C7 plain momentum ve C6 rezidüel momentum (ikisi de `ha_kosu`).
* Etkilenmeyen: carry (`carry_kosu2` maliyeti durum değişiminde doğrudan keser).
