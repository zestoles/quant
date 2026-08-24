# QUANT V2 — Sistem Raporu

> **Durum:** İnşa tamamlandı · TÜM testler yeşil · **MAINNET KAPALI** (testnet kilitli).
> **Tarih:** 2026-08-24 · **Çalışma sermayesi:** 75 USDT (gerçekçi model, faucet yok sayılır).
> **Amaç:** Sağlam, sahte edge'i eleyebilen özerk araştırma→doğrulama→portföy→yürütme platformu.
> **Önemli:** Bu sistem "kârlı sonuç bulmak" için DEĞİL, *varsa* edge'i dürüstçe ölçmek ve
> sahte edge üretmemek için kuruldu. **NO ROBUST EDGE FOUND geçerli bir sonuçtur.**

---

## 1. Tamamlanan Fazlar (V2-A → V2-K)

| Faz | Modül(ler) | Sorumluluk | Test |
|-----|------------|------------|------|
| V2-A | `emir_gunlugu`, `mutabakat`, `taze`, `kalp_atisi`, `durum_deposu` | Yürütme & durum sağlamlaştırma: emir günlüğü + client-order-id, uzlaştırma, bayat-veri fail-closed, nabız, başlangıç uzlaştırması | 44 (20) |
| V2-B | `maliyet` | Deterministik maliyet/fill modeli (komisyon + kayma + kısmi dolum) | 45 (27) |
| V2-C | `risk` | Tek deterministik **RiskCore** (kill-switch, aylık cap, izin, boyut) | 46 (19) |
| V2-D | `sinyal` | Ensambli + çok-zaman sinyal birleştirici, aday kaydı | 47 (17) |
| V2-E | `arkatest` | Walk-forward backtest, katı no-look-ahead, kenar raporu | 48 (16) |
| V2-F | `rejim` | Rejim tespiti + çevrimiçi ağırlık (açıklanabilir, sınırlı) | 49 (14) |
| V2-G | `orkestrasyon` | Araştırma→Doğrulama→Canlı tek kapı | 50 (9) |
| V2-H | `izleme` | Sağlık koruyucuları (nabız kopukluğu, düşüş, uzlaşma) | 51 (8) |
| V2-I | `uyari` | Uyarı yöneticisi (öncelik + soğutma) | 52 (7) |
| V2-J | `guvenlik` | Testnet kilidi deneti + gizli sızıntı taraması | 53 (7) |
| V2-K | `dokuman` | Yapısal özet + rapor taslağı | 54 (8) |
| Dash | `panel_verisi` + `55_v2_panel_sunucu` | Dashboard V2 (JSON snapshot + hafif HTTP panel) | 56 (9) |

**Toplam V2 birim testi: 154** (bilinen-cevap, deterministik).
**Mevcut motor regresyonu:** 00, 08 (190), 20 (254), 43 (23), 12 — hepsi YEŞİL.

---

## 2. Mimari ve Veri Akışı

```
                 +-------------------+   adaylar (V2-D)
                 |  ARAŞTIRMA        |   sinyal birleştirici
                 +-------------------+
                           │ tahminler
                           ▼
   GEÇMİŞ OHLCV ──► [V2-E arkatest: walk-forward, NO look-ahead]
                           │ kenar_raporu  ──► ROBUST EDGE? ──(hayır)──► YOK işlem
                           │                                          (NO ROBUST EDGE)
                           ▼ (evet)
                 [V2-F rejim + çevrimiçi ağırlık] ──► güncel ağırlıklı sinyal
                           │
                           ▼
                 [V2-G orkestrasyon] ──► Karar(sinyal, neden, robust_kenar, rejim)
                           │
                           ▼  (canlı sinyal)
   RiskCore [V2-C] ───────┘  tek deterministik kapı (kill-switch, cap, izin, boyut)
                           │
                           ▼
   EmirAdapter [V2-A]  clientOrderId + emir günlüğü (idempotency, reconciliation)
                           │
                           ▼
                 Borsa (TESTNET — gerçek para YOK)
```

**Canlı döngü (`42`)** V2-A (günlük/uzlaşma/nabız/bayat-kapı) ve V2-C
(`RiskCore`) ile entegredir; gerçekçi sermaye modeli korunur (faucet yok sayılır).

---

## 3. Kanıtlanan Özellikler (Fault Campaign)

- **A1 Uzlaştırma sınıflandırması** — TAMAM / BELIRSIZ ayrımı deterministik.
- **A2 Çökme-penceresi / yinelenen emir önleme** — `musteri_emir_id` → `clientOrderId`; aynı niyet tekrar emir üretmez.
- **A3 Kısmi dolum** — günlük `toplam_dolum` ile doğru uzlaştırma.
- **A4 Atomik yazma** — `provenance.atomik_yaz` (tmp + fsync + os.replace) doğrulandı.
- **A5 Bayat-veri fail-closed** — bayat/kopuk bar → emir KURULMAZ.
- **A6 Nabız** — `KalpAtisi` + `bekci_karari` sağlık sinyali.
- **İşlem maliyeti** — B serisi: AL/SAT, kayma, kısmi dolum, döngü maliyeti bilinen-cevap.
- **Risk** — C serisi: kill-switch sınır dahil, aylık cap, min-notional, boyut (spot, kaldıraçsız).
- **Backtest** — E serisi: look-ahead YOK (bar i kapanışı, yalnızca past[:i]); exact PnL; walk-forward sızıntısız; **NO ROBUST EDGE** dürüstçe raporlanır.
- **Çevrimiçi öğrenme** — F serisi: ağırlık güncelleme deterministik, `min_w` alt sınırı, normalize.
- **Güvenlik** — J serisi: `testnet:true` kilitli; gizli desen taraması pozitif/negatif.

---

## 4. Uyum (Master Directive)

| Kural | Durum |
|-------|-------|
| **MAINNET LOCK** — `faz6.testnet: true`, gerçek anahtar/cüzdan dokunulmaz | ✅ KORUNDU (config 624. satır) |
| **EXISTING SYSTEM PRESERVATION** — Faz5/Faz6 davranışı korundu | ✅ Gerçekçi sermaye modeli bozulmadı |
| **LIVE AI BOUNDARY** — ajanlar emir gönderemez; RiskCore tek kapı | ✅ `RiskCore` tek deterministik yetki; ajan bypass edemez |
| **MONEY GATE** — mainnet'e GEÇMEMELİ | ✅ **GEÇMEDİ** (testnet kilitli kaldı) |

---

## 5. Sonuç ve Dürüst Değerlendirme

Sistem, *işlem yapmaya hazır, sağlam bir ölçüm ve doğrulama altyapısıdır*.
V2-E/V2-G hattı, herhangi bir strateji adayını walk-forward backtest'ten
geçirerek **sahte edge'i eleyecek** şekilde tasarlandı:

- Naif/rastgele adaylar → `kenar_raporu` → **NO ROBUST EDGE FOUND** → otomatik YOK işlem.
- Sistem asla "kâr buldu" yanılgısı üretmez; edge yoksa işlem yapmaz.

**Bu, başarılı bir sonuçtur.** Platformun amacı kâr GARANTİ etmek değil,
kâr eden bir edge varsa onu *kanıta kanıta* bulmak ve gerçek paraya geçmeden
önce tüm risk kapılarını zorlamaktır. Mevcut haliyle:
- Canlı döngü yalnızca **testnet**'te, 75 USDT ile, aylık ≤4 işlem, kill-switch −40% ile çalışır.
- Gerçek paraya geçiş bilinçli bir karar gerektirir ve bu raporda **yapılmamıştır**.

---

## 6. Çalıştırma

```powershell
# V2 birim testleri
.\.venv\Scripts\python.exe scripts\44_v2a_yurutme_dayanikliligi.py
.\.venv\Scripts\python.exe scripts\45_v2b_maliyet.py
.\.venv\Scripts\python.exe scripts\46_v2c_risk.py
.\.venv\Scripts\python.exe scripts\47_v2d_sinyal.py
.\.venv\Scripts\python.exe scripts\48_v2e_arkatest.py
.\.venv\Scripts\python.exe scripts\49_v2f_rejim.py
.\.venv\Scripts\python.exe scripts\50_v2g_orkestrasyon.py
.\.venv\Scripts\python.exe scripts\51_v2h_izleme.py
.\.venv\Scripts\python.exe scripts\52_v2i_uyari.py
.\.venv\Scripts\python.exe scripts\53_v2j_guvenlik.py
.\.venv\Scripts\python.exe scripts\54_v2k_dokuman.py
.\.venv\Scripts\python.exe scripts\56_v2_panel.py

# Dashboard V2
.\.venv\Scripts\python.exe scripts\55_v2_panel_sunucu.py 8086

# Canlı döngü (testnet)
.\.venv\Scripts\python.exe scripts\42_faz6_canli_dongusu.py
```

---

*Rapor otomatik olarak V2-K (`dokuman`) yardımcısıyla tutarlı üretilmiştir.
Tüm iddialar yukarıdaki deterministik testlerle kanıtlanabilir.*
