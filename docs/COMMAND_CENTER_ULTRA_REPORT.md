# COMMAND CENTER ULTRA — UI/UX REBUILD REPORT

**Tarih:** 2026-08-25 · Kapsam: **yalnızca UI/observability** · Motorlara,
gate'lere, scheduler'a, araştırma kayıtlarına DOKUNULMADI · **MAINNET LOCKED**.

## 1) Veri-Doğruluk Denetimi (§1) — düzeltilenler
| UI alanı | Eski | Kök neden | Yeni |
|---|---|---|---|
| Takip edilen sermaye | **$3,000** (YANLIŞ) | Sim defterine 3000 USDT yatırılmıştı (Faz-6'nın 3000 TRY'si USD sanılmış) | **75.00 USDT** (kanonik, Faz-6 çalışma sermayesi) |
| Forward PnL | $41.50 (uydurma demo) | Sim'e elle PnL girilmişti | **Collecting** (forward kanıt yok) |
| Current DD | 0.00% | Eksik veriye 0 varsayımı | **Collecting** |
| TRY gösterimi | yok | — | FX kaynağı olmadığından **gösterilmez** (yalnızca güvenilir kaynaktan) |
| Integrity detayı | `?` | zincir anahtar eşleşmiyordu | `OK (legacy rows present)` |
| Momentum holdings | — | satır anahtarı `long_book_capped_equal` idi | düzeltildi |
| `None%` sızıntıları | 2 alan | None formatlanmadan basılıyordu | `—` |

Kural: veri yoksa `Collecting` / `N/A`; asla 0 uydurulmaz. UI gerçeğe uyar.

## 2) Mimari (önce/sonra)
- **Önce:** tek uzun "mühendis sayfası", tablo ağırlıklı, $3000 hatası, port 8086 kapık.
- **Sonra:** tek-dosya **SPA** (hash-router; 8 sayfa) + tasarım sistemi (token'lar,
  tabular-numara tipografi, yüzey hiyerarşisi) + `/api/snapshot.json` poll (60s)
  + kalıcı localhost servisi. Framework YOK; offline güvenilirlik korunudu.

## 3) Sayfalar / rotalar
`#/overview · engines · portfolio · evidence · risk · operations · research · settings`
(Overview 1920×1080'de fold-üstü: hero → engines → Now → activity).

## 4) Dürüstlük bileşenleri
- Kalıcı **SHADOW MODE / REAL-MONEY DISABLED / MAINNET LOCKED** şeridi.
- Historical ≠ Forward: tarihsel metrikler yalnızca `Historical research (not
  forward)` açılırında; equity grafiğinde tarihsel seri ayrı sekmede ve etiketli.
- Karar paneli: eylem + tek-cümle gerekçe + kural referansı (`View details`);
  zincir-düşünce YOK.
- Sahte kontrol YOK: BUY/SELL/ENABLE LIVE butonu hiçbiri yok; UI salt-okunur.

## 5) Evidence görselleştirme
Her motor için 7-8 maddelik checklist; durumlar donuk controller çıktısından:
`Pass / Waiting / Fail / Insufficient` (binary ölçütlere sahte yüzde YOK;
sayısal ölçütler `13/90` biçiminde).

## 6) HTTP servisi (§26 — kalıcı düzeltme)
- `scripts/96_cc_server.py`: `127.0.0.1:8086`, tek-örnek
  (`allow_reuse_address=False`), localhost-only, salt-okunur, istek-başı
  heartbeat (`cc_server_heartbeat.json`).
- Rotalar: `/` (SPA), `/api/snapshot.json`, `/api/research.json`, `/api/health`.
- Kalıcılık: `QuantV2-CCServer` saatlik görev (çökerse ≤1 sa'de döner) +
  watchdog her döngüde port-uç noktasını yoklayıp gerekirse `/Run` tetikler.
  Reboot sonrası otomatik ayakta; PowerShell penceresi gerektirmez.

## 7) Healthcheck entegrasyonu (§27)
`92_healthcheck.py` artık şunları denetler: `/api/health` 200, ana sayfa
`QUANT V2` marker'lı, `/api/snapshot.json` geçerli-utc, `mainnet_locked=true`.
8086 kapalıysa → **ACTION_REQUIRED: "Command Center HTTP service unavailable"**
(diğer kriterler zayıflatılmadı).

## 8) Responsive / erişilebilirlik
- Test edilen genişlikler: 2560×1440, 1920×1080, 1366×768, 390×844
  (Edge headless; not: headless min pencere ~492px dayattığı için ≤520px
  breakpoint'i tek-kolona geçirir — gerçek 390px telefonda da aynı davranış).
- ≤1024 sidebar ikon-şeride düşer (tercih localStorage'da), ≤520 hero tek kolon.
- Renk-tek-başına-durum yok (metin+rozet), `:focus-visible` halkaları,
  semantik nav/table/details, `prefers-reduced-motion` destekli.

## 9) Ekran görüntüleri
`dev/screenshots/cc_1920x1080.png · cc_2560x1440.png · cc_1366x768.png ·
cc_390x844.png` (görsel denetim yapıldı; taşma/kesme giderildi).

## 10) Regresyon & güvenlik
- 23/23 suite yeşil (UI değişikliği motor/gate koduna dokunmadı).
- `92_healthcheck` → SYSTEM_OK (sunucu kontrolleri dahil).
- Mainnet kilidi: config + snapshot + UI üç katmanda da doğrulandı.

## 11) Dosyalar
`scripts/95_command_center.py` (yeni), `scripts/96_cc_server.py` (yeni),
`scripts/71_data_watchdog.py` (CCServer+V3 zinciri), `scripts/92_healthcheck.py`
(HTTP denetimi), `docs/command_center.html`, `docs/research.json`,
`measurements/ui_snapshot.json`, `measurements/capital/state_sim.json`
(dürüst sıfırlama), `dev/screenshots/*`.

## 12) Commit
`git rev-parse --short HEAD` → bu rapor yazıldığı andaki işaret
aşağıdaki nihai commit'tedir (bkz. commit mesajı).
