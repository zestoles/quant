# QUANT V2 — FINAL HANDOFF REPORT

**Üretim UTC:** 2026-08-25 · **Commit:** `1b8d4bfd0f84` · **MAINNET: LOCKED (`testnet: true`)**


## Şu an çalışanlar (Ox Alpha'sız)
- QuantV2-CarryShadow :07 — ✔ kayıtlı
- QuantV2-ResearchShadow :23 — ✔ kayıtlı
- QuantV2-C6Shadow :43 — ✔ kayıtlı
- QuantV2-C7Shadow :53 — ✔ kayıtlı
- QuantV2-DataRefresh günlük 00:17 (+watchdog) — ✔ kayıtlı

## Donmuş motorlar ve geçmiş doğrulama
- **ENGINE_A_CARRY** spec-sha `b7b2ad6e6c25a39a…` · C3/C4 frozen: trailing30 mean funding>0 -> long spot + short perp; maliyet %0.15/bacak; seg-capital C=1.40 · görev: QuantV2-CarryShadow (saatlik :07)
- **ENGINE_B_PLAIN_MOMENTUM** spec-sha `c13c9ade99bc66d2…` · C7 frozen: L21 plain top3 cap35 rebal7 PIT long-only spot; maliyet %0.15/tur · görev: QuantV2-C7Shadow (saatlik :53)
- Tarihsel statüler: Carry=VALIDATED_FOR_SHADOW (C2) → adversarial C3'te ayakta, forward bekliyor; Plain Momentum=VALIDATED_FOR_SHADOW (C7); Residual Momentum=NEEDS_MORE_EVIDENCE (yalnızca araştırma kanıtı); C2 Dispersion=NEEDS_MORE_EVIDENCE (fiilen ölü, pasif).

## Forward gate durumları (canlı değerlendirme)
- CARRY: **INSUFFICIENT_EVIDENCE** ({'gun': 2, 'olay': 8, 'gerekli_gun': 30, 'gerekli_olay': 90, 'max_bosluk_saat': 8.0})
- MOMENTUM: **COLLECTING** gün=1 rebalans=1 · rebalans başı seçim değeri=Nonepp · top3 KÂR payı=%None
- **Ölçülemeyen donmuş eşik: 4** — cost_calibration_max_mult_of_base, max_model_vs_forward_deviation_pp, recon_abs_error_tol_per_event, recon_tol_per_event_frac. Bunlar gerçek fill ister; shadow modu üretemez, dolayısıyla PASS mümkün değildir.
- Zincir bütünlüğü: carry_shadow.jsonl:OK_LEGACY_VAR, c2_research_shadow.jsonl:OK, rm_research_shadow.jsonl:OK, c6a_shadow.jsonl:OK, c7plain_shadow.jsonl:OK
**Gerçek para izni şu an: HAYIR.** PASS bile insan kilidi ister (bkz. docs/MAINNET_CANARY_RUNBOOK.md).

## Reboot / internet / felaket senaryoları
- DR kampanyası: {'pass': 7, 'toplam': 7} — idempotent kolektörler, hash-zincirli append-only kanıt, bozuk/yarım satırda FAIL-closed, bağlantısızlıkta uydurma YOK.
- Reboot: Task Scheduler görevleri saatlik/günlük tetiklenir; kolektör catch-up son olayları geri yükler; watchdog >26h sessizlikte görevi yeniden başlatır.

## Sermaye & gelir (SIMULATION)
- Katkı defteri sim: contributions=75.0 · pnl=0.0 · fees=0.0 · HWM=75.0 · INCOME_MODE=DISABLED (açmak için politika mührünün insan kararıyla değişmesi gerekir).

## Portföy V1 (diagnostik; canlı dağıtım DISABLED)
- inverse-vol ağırlıklar {'carry': 0.75, 'residual': 0.25} Sharpe=None · kor(carry,res)=None

## RiskCore takas kanıtı (seçim yapılmadı)
- eşik %50: CAGR -7.4% · DD %52.5 · nakit %92
- eşik %45: CAGR -6.1% · DD %46.1 · nakit %92
- eşik %40: CAGR -5.2% · DD %41.8 · nakit %93
- eşik %35: CAGR -4.4% · DD %37.3 · nakit %97
- eşik %30: CAGR -3.5% · DD %31.7 · nakit %97

## Araştırma muhasebesi (Campaign 1–7)
| ledger | deney | trial |
|---|---|---|
| c2 | 5 | 11 |
| c3 | 10 | 38 |
| c4 | 6 | 9 |
| c5 | 4 | 14 |
| c6 | 4 | 8 |
| c7 | 2 | 2 |
| c8 | 2 | 1 |
| **TOPLAM** | | **83** |

## Sağlık kontrolü
```powershell
C:\quant\.venv\Scripts\python.exe C:\quant\scripts\92_healthcheck.py --full-tests
```
Çıktı: `SYSTEM_OK` veya `ACTION_REQUIRED` + gerekçeler. Yedekleme/geri-yükleme: `93_backup_restore.py` (sır taranır, restore geçici konumda sayı+boyut eşleşmesiyle kanıtlanır; son sonuç `measurements/last_backup.json`).

## Bilinen kalıntı riskler
- Forward kanıt henüz ~2 günlük; gate'lerin dolması haftalar alacak.
- Momentum DD'si tarihsel %38; RiskCore kill-switch geri-girişsiz getiriyi negatife çeviriyor (takas tablosu) — sermaye politikası kararı verilmemiş.
- Maliyet modeli spread'i ayrıca modellemez; gerçek fill kalibrasyonu shadow'da birikecek.
- FTT/LUNA gibi katastrofik varlık geçmişi UNAVAILABLE (hipotetik sınır uygulandı).
- Tek makine bağımlılığı: yedek zip düzenli alınmalı (93 script'i mevcut; otomatik zamanlama kullanıcıya bırakıldı).
- Exchange/counterparty riski hiçbir modelde fiyatlanmadı.

## Sonuç
Sistem, Ox Alpha olmadan aylarca ileriye dönük kanıt toplayabilir; iki bağımsız ekonomik motor donmuş spesifikasyonlarıyla gözlem altında; mainnet'e giden tek yol mühürlü gate PASS + elle insan kilidi + runbook adımlarıdır.
