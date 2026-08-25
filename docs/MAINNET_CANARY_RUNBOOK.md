# MAINNET CANARY RUNBOOK — HAZIR AMA ÇALIŞTIRILMAMIŞ

> Bu belge **gelecekteki prosedürü** tanımlar. Şu an: `testnet: true` KİLİTLİ,
> API anahtarı istenmedi, gerçek emir GÖNDERİLMEDİ. İlk adım bile insan kararı
> gerektirir.

## 0) Ön koşullar (hepsi zorunlu)
1. `python scripts\92_healthcheck.py --full-tests` → **SYSTEM_OK**
2. `measurements/forward_evidence_status.json`:
   - ENGINE_A_CARRY gate = **PASS** (≥30 gün, ≥90 funding olayı)
   - ENGINE_B_PLAIN_MOMENTUM gate = **PASS** (≥30 gün, ≥4 rebalances,
     selection value > 0 vs EW-passive forward)
   - Her iki zincir bütünlüğü OK
3. DR kampanyası (`dr_results.json`) tüm PASS
4. Sermaye politikası kararı: başlangıç **75 USDT** (min-pratik-sermaye),
   INCOME_MODE DISABLED kalır

## 1) İnsan kilidi açma (elle, sırayla)
- [ ] `config/config.yaml` içinde `faz6.testnet: false` — SADECE elle
      (script/otomasyon bunu yapamaz; healthcheck bundan sonra ACTION_REQUIRED
      verir ve canary penceresi boyunca beklenir)
- [ ] Binance API anahtarları YALNIZCA ortam değişkeni olarak (dosyaya ASLA)
- [ ] Emir-adapter'i canary modda başlat: sadece iki motor, her biri kendi
      frozen spec'i ile, toplam risk bütçesi ≤ 75 USDT

## 2) Canary yürütme kuralları
- Motorlar BAĞIMSIZ: birinin PASS'u diğerini yetkilendirmez
- İlk hafta yalnızca gözlem+emir günlükleri; büyütme YOK
- Her gün `92_healthcheck.py` koşulur; ACTION_REQUIRED → durdur

## 3) Rollback / acil durum
1. Görevleri durdur: `schtasks /Change /TN <görev> /DISABLE` (5 görev listesi
   ops_health'te)
2. Açık pozisyonları kapat: emir-adapter `--flatten` (manuel onaylı)
3. `testnet: true` geri al (kilit yeniden kapanır)
4. Olay kaydı: `docs/incidents/` altına UTC timestamp'li not
5. Yeniden başlama ancak yeni preregistered incident-review deneyi ile

## 4) Kesin yasaklar
- Otomatik "gate PASS → LIVE" geçişi YOK (insan onayı şart)
- Threshold/hypothesis tuning canary sırasında YOK
- Sermaye ekleme Campaign-8 sermaye defteri üzerinden, karışım YOK
