# c2 + rm araştırma zincirleri — ARŞİV (geçersiz lineage)

**Arşivlenme:** 2026-08-25 · Kolektör: `76_c5_research_shadow.py`

İki kol da donmuş C5 sözleşmelerinden saptı; sapmalar zincire sessizce yazıldı.

| Kod | Sapma |
|---|---|
| **R1** | Evrenler sabit kodluydu (C2: 10 sembol, RM: 12 sembol). Sözleşmeler point-in-time evren şart koşuyor. RM'in 12'lisi 45 üyeli PIT havuzunun alfabetik başıydı (CHZ'de kesik). |
| **R2** | C2 sözleşmesi `pencere_gun_ortalama_funding: 14` — **14 GÜN**. Kod `hist[-14:]` alıyordu: 14 funding **OLAYI**, günde 3 olayla **~4,7 gün**. `limit=42` (=14 gün) doğru çekilmiş, sonra yanlış dilimlenmişti. Yani sinyal, etiketinin üçte biri kadar bir pencereyle üretiliyordu. |
| **R3** | RM sözleşmesi "short YALNIZCA gerçek perpetual+funding verisi olan varlıklarda" diyor. Kod bunu 4 elemanlı sabit kümeyle (`BTC, ETH, SOL, XRP`) uyguluyordu ve SOL/XRP evrende **bile yoktu**. Short kitabı yapısal olarak en fazla **BTC/ETH** olabiliyordu. Ölçüldü: gerçek shortable sayısı **37**. |
| **R4** | Son günlük mum bugünün tamamlanmamış günüydü; fetch hataları yutuluyordu (tek koruma `len(...) < 6`). |
| **R5** | C2 sözleşmesi `min_hold_gun: 7` ve "yalnızca çift değiştiğinde" diyor; kod her saat yeni çift yazıyordu. |

Ek olarak `RM_SPOT` içinde `"AR B/USDT".replace(" ", "")` gibi bir yazım
kalıntısı vardı.

Her iki hipotez de **NEEDS_MORE_EVIDENCE** statüsündedir ve C2 handoff
raporunda "fiilen ölü, pasif" olarak kayıtlıdır; yani bu zincirlerden hiçbir
karar üretilmedi. Zincirler silinmedi, buraya taşındı.

Yerine aynı dosyanın spec-uyumlu yeniden yazımı geçti: PIT havuz
(`quant.v2.evren`), 14 GÜNLÜK funding penceresi, borsadan türetilen
shortable listesi, kapanmış mumlar, min-hold takvimi, fail-closed kayıt.
