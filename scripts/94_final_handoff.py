"""V2 — CAMPAIGN-8 §16: FINAL HANDOFF REPORT üretici."""

from __future__ import annotations

import glob
import json
import subprocess

KOK = r"C:\quant"


def _oku(yol, v=None):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return v


def main() -> int:
    fwd = _oku(r"C:\quant\measurements\forward_evidence_status.json", {})
    eng = _oku(r"C:\quant\measurements\engine_fingerprints.json", {})
    dr = _oku(r"C:\quant\measurements\dr_results.json", {})
    ops = _oku(r"C:\quant\measurements\ops_health.json", {})
    cap = _oku(r"C:\quant\measurements\capital\state_sim.json", {})
    c6p = _oku(r"C:\quant\measurements\campaign6_portfolio.json", {})
    rtc = _oku(r"C:\quant\measurements\riskcore_tradeoffs.json", {})

    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True, cwd=KOK).stdout.strip()

    ledger_ozet = []
    toplam = 0
    for yol in sorted(glob.glob(KOK + r"\measurements\research_ledger_c*.jsonl")):
        d = t = 0
        for s in open(yol, encoding="utf-8"):
            try:
                k = json.loads(s)
                d += 1
                t += int(k.get("trial_sayisi", 0))
            except Exception:
                pass
        ledger_ozet.append((yol.split("research_ledger_")[-1][:-6], d, t))
        toplam += t

    A = fwd.get("ENGINE_A_CARRY", {})
    B = fwd.get("ENGINE_B_PLAIN_MOMENTUM", {})

    L = [f"# QUANT V2 — FINAL HANDOFF REPORT\n",
         f"**Üretim UTC:** 2026-08-25 · **Commit:** `{head[:12]}` · "
         "**MAINNET: LOCKED (`testnet: true`)**\n"]

    L.append("\n## Şu an çalışanlar (Ox Alpha'sız)")
    for g in ("QuantV2-CarryShadow :07", "QuantV2-ResearchShadow :23",
              "QuantV2-C6Shadow :43", "QuantV2-C7Shadow :53",
              "QuantV2-DataRefresh günlük 00:17 (+watchdog)"):
        var = ops.get("gorevler", {}).get(g.split()[0], {}).get("var")
        L.append(f"- {g} — {'✔ kayıtlı' if var else '⚠'}")

    L.append("\n## Donmuş motorlar ve geçmiş doğrulama")
    for ad, m in eng.items():
        L.append(f"- **{ad}** spec-sha `{m['sha256_bilesik'][:16]}…` · "
                 f"{m['ozet']} · görev: {m['shadow_gorev']}")
    L.append("- Tarihsel statüler: Carry=VALIDATED_FOR_SHADOW (C2) → adversarial "
             "C3'te ayakta, forward bekliyor; Plain Momentum=VALIDATED_FOR_SHADOW "
             "(C7); Residual Momentum=NEEDS_MORE_EVIDENCE (yalnızca araştırma "
             "kanıtı); C2 Dispersion=NEEDS_MORE_EVIDENCE (fiilen ölü, pasif).")

    L.append("\n## Forward gate durumları (canlı değerlendirme)")
    L.append(f"- CARRY: **{A.get('sonuc', A.get('statu'))}** "
             f"({(A.get('kapsam') or {})})")
    L.append(f"- MOMENTUM: **{B.get('statu')}** gün={B.get('gun')} "
             f"rebalans={B.get('rebalans_olayi')} · rebalans başı seçim "
             f"değeri={B.get('ortalama_rebalans_secim_degeri_pp')}pp · "
             f"top3 KÂR payı=%{B.get('top3_kar_payi_pct')}")
    _olcmz = (B.get("olculemeyen_esikler") or {}) | (
        A.get("olculemeyen_esikler") or {})
    if _olcmz:
        L.append(f"- **Ölçülemeyen donmuş eşik: {len(_olcmz)}** — "
                 f"{', '.join(sorted(_olcmz))}. Bunlar gerçek fill ister; "
                 "shadow modu üretemez, dolayısıyla PASS mümkün değildir.")
    L.append("- Zincir bütünlüğü: " + ", ".join(
        f"{k.split('/')[-1]}:{v['durum']}"
        for k, v in fwd.get("zincir_butunlugu", {}).items()))
    L.append("**Gerçek para izni şu an: HAYIR.** PASS bile insan kilidi ister "
             "(bkz. docs/MAINNET_CANARY_RUNBOOK.md).")

    L.append("\n## Reboot / internet / felaket senaryoları")
    L.append(f"- DR kampanyası: {dr.get('ozet')} — idempotent kolektörler, "
             "hash-zincirli append-only kanıt, bozuk/yarım satırda FAIL-closed, "
             "bağlantısızlıkta uydurma YOK.")
    L.append("- Reboot: Task Scheduler görevleri saatlik/günlük tetiklenir; "
             "kolektör catch-up son olayları geri yükler; watchdog >26h sessizlikte "
             "görevi yeniden başlatır.")

    L.append("\n## Sermaye & gelir (SIMULATION)")
    L.append(f"- Katkı defteri sim: contributions={cap.get('contributions_usdt')} "
             f"· pnl={cap.get('trading_pnl_usdt')} · fees={cap.get('fees_usdt')} · "
             f"HWM={cap.get('hwm_usdt')} · INCOME_MODE=DISABLED "
             "(açmak için politika mührünün insan kararıyla değişmesi gerekir).")

    L.append("\n## Portföy V1 (diagnostik; canlı dağıtım DISABLED)")
    if c6p:
        pft = c6p.get("portfoy", {})
        L.append(f"- inverse-vol ağırlıklar {c6p['portfoy']['agirliklar'] if 'portfoy' in c6p else ''} "
                 f"Sharpe={pft.get('sharpe')} · kor(carry,res)="
                 f"{c6p.get('kor_carry_residual')}")

    L.append("\n## RiskCore takas kanıtı (seçim yapılmadı)")
    for t in rtc.get("senaryolar", []):
        L.append(f"- eşik %{t['esik_pct']}: CAGR {t['cagr_pct']:.1f}% · DD "
                 f"%{t['maxdd_pct']:.1f} · nakit %{t['nakit_gun_orani']*100:.0f}")

    L.append("\n## Araştırma muhasebesi (Campaign 1–7)")
    L.append("| ledger | deney | trial |")
    L.append("|---|---|---|")
    for ad, d, t in ledger_ozet:
        L.append(f"| {ad} | {d} | {t} |")
    L.append(f"| **TOPLAM** | | **{toplam}** |")

    L.append("\n## Sağlık kontrolü")
    L.append("```powershell")
    L.append(r"C:\quant\.venv\Scripts\python.exe C:\quant\scripts\92_healthcheck.py --full-tests")
    L.append("```")
    L.append("Çıktı: `SYSTEM_OK` veya `ACTION_REQUIRED` + gerekçeler. "
             "Yedekleme/geri-yükleme: `93_backup_restore.py` (sır taranır, restore "
             "geçici konumda sayı+boyut eşleşmesiyle kanıtlanır; son sonuç "
             "`measurements/last_backup.json`).")

    L.append("\n## Bilinen kalıntı riskler")
    for r_ in [
        "Forward kanıt henüz ~2 günlük; gate'lerin dolması haftalar alacak.",
        "Momentum DD'si tarihsel %38; RiskCore kill-switch geri-girişsiz "
        "getiriyi negatife çeviriyor (takas tablosu) — sermaye politikası "
        "kararı verilmemiş.",
        "Maliyet modeli spread'i ayrıca modellemez; gerçek fill kalibrasyonu "
        "shadow'da birikecek.",
        "FTT/LUNA gibi katastrofik varlık geçmişi UNAVAILABLE (hipotetik sınır "
        "uygulandı).",
        "Tek makine bağımlılığı: yedek zip düzenli alınmalı (93 script'i mevcut; "
        "otomatik zamanlama kullanıcıya bırakıldı).",
        "Exchange/counterparty riski hiçbir modelde fiyatlanmadı.",
    ]:
        L.append(f"- {r_}")

    L.append("\n## Sonuç")
    L.append("Sistem, Ox Alpha olmadan aylarca ileriye dönük kanıt toplayabilir; "
             "iki bağımsız ekonomik motor donmuş spesifikasyonlarıyla gözlem "
             "altında; mainnet'e giden tek yol mühürlü gate PASS + elle insan "
             "kilidi + runbook adımlarıdır.")

    open(r"C:\quant\docs\QUANT_V2_FINAL_HANDOFF_REPORT.md", "w",
         encoding="utf-8").write("\n".join(L) + "\n")
    print("Final handoff raporu yazıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
