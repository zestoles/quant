# REBOOT CHECKPOINT — 2026-08-25

## Durum Özeti
- **MAINNET KİLİTLİ** (dokunulmadı). `faz6.testnet: true`.
- **Campaign 1 TAMAMLANDI ve kalıcılaştırıldı:** commit `2d71cbc`
  - Sonuç: **NO ROBUST EDGE FOUND** (6 deney / 14 trial, hepsi REJECTED).
  - Artifact'ler: `docs/FIRST_EDGE_CAMPAIGN_REPORT.md`, `measurements/first_campaign.json`,
    `measurements/research_ledger.jsonl` — DOKUNULMAYACAK (retro-değişiklik yasak).
- **Campaign 2 (ORTOGONAL KAYNAKLAR) — BAŞLADI, İLK KOŞU TAMAMLANMADI.**
  - Son tamamlanan experiment/trial: **YOK** (ilk çalıştırma
    `yakalama_oranlari` uzunluk-mismatch hatasıyla F1-BTC metrik aşamasında
    düştü; kayıt yazılmadan önceydi ⇒ ledger_c2 boş/temiz, duplicate riski yok).
  - DÜZELTME UYGULANDI ama henüz yeniden koşulmadı: `olculer.yakalama_oranlari`
    artık ortak uzunluğa kırpar.
  - Hazır kod: `veri.py` funding/perp/çoklu-borsa yükleyicileri,
    `olculer.py` mandat metrikleri, `scripts/60_v2_kampanya2.py` (F1/F2/F3/F4 +
    post-hoc EXPLORATORY bloğu; tüm preregistration + mandate fingerprint'li).

## Reboot Sonrası İlk Adım (sırayla)
1. `& "C:\quant\.venv\Scripts\python.exe" "C:\quant\scripts\60_v2_kampanya2.py"`
   → hataları düzelterek yeşile getir (script her başta c2-ledger'ı siler ⇒ deterministik).
2. Çıktı doğrula: `measurements/second_campaign.json`, `measurements/research_ledger_c2.jsonl`.
3. Rapor üretici yaz+koş: `scripts/61_v2_kampanya2_rapor.py` → `docs/SECOND_EDGE_CAMPAIGN_REPORT.md`
   (zorunlu başlıklar + tek verdict A/B/C).
4. Regresyon: 18 suite (`00,08,12,20,43,44–54,56,57`) hepsi exit 0 olmalı.
5. Final commit: yalnızca kampanya-2 artifact'leri (`60`,`61`, `veri/olculer`,
   rapor, `measurements/second_campaign.json`, `research_ledger_c2.jsonl`).

## Komutlar
```powershell
cd C:\quant
$p="C:\quant\.venv\Scripts\python.exe"
& $p C:\quant\scripts\60_v2_kampanya2.py
& $p C:\quant\scripts\61_v2_kampanya2_rapor.py   # yazıldıktan sonra
```

## Git Durumu (checkpoint anı)
- HEAD: `2d71cbc` (campaign-1 final) + bu checkpoint commit'i.
- Commit edilmemiş campaign-2 kaynakları: `src/quant/v2/veri.py`,
  `src/quant/v2/olculer.py`, `scripts/60_v2_kampanya2.py`, `docs/REBOOT_CHECKPOINT.md`.
- Üretilmemiş: `second_campaign.json`, `research_ledger_c2.jsonl`, `61_*`, rapor.

## Kampanya-2 Preregistered Kapılar (özet — script içinde fingerprint'li)
- F1/F2 ABSOLUTE_RETURN VALIDATED: OOS CAGR>0, maxDD≤%25, Sharpe≥0.8,
  |corr|≤0.3, ≥2/3 pozitif yıl, WF çoğunluk pozitif, trades≥10.
- F3 KEŞİF üst sınırı: VALIDATION YASAK (eşzamanlı icra günlük veriden
  modellenemez) ⇒ en fazla NEEDS_MORE_EVIDENCE.
- F4 DIVERSIFIER VALIDATED: OOS DD≤0.75×pasif, vol≤0.80×pasif, Sharpe≥pasif,
  downside<upside capture, WF DD iyileşme ≥%50, en kötü yıl pasiften iyi.
