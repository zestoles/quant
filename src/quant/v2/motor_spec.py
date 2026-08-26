"""V2 — Aktif motorların spesifikasyon kaynakları: TEK KAYNAK.

Neden bu modül var
------------------
Bu liste üç yerde ayrı ayrı sabit kodlanmıştı:

* `scripts/86_c8_engine_freeze.py`  — parmak izini ÜRETİR
* `scripts/87_gate_controller.py`   — parmak izini DOĞRULAR
* `scripts/106_evidence_auditor.py` — parmak izini DENETLER

Üç kopyanın birbirinden bağımsız sürüklenmesi, bu projedeki en pahalı hata
sınıfının kök nedeniydi. Artık tek tanım burada; üçü de buradan okur.

Kapsam kararı (2026-08-25)
--------------------------
Parmak izi eskiden yalnızca HAKEM kodunu ve sözleşme/gate dosyalarını
kapsıyordu; forward kanıtı fiilen üreten KOLEKTÖRÜ kapsamıyordu. Bu yüzden
kolektör donmuş spec'ten sapabildi (12 sembollük sabit evren, yarım günlük
mum, sessiz evren daralması) ve hiçbir bütünlük kontrolü bunu görmedi.

Kolektörler artık kapsam içindedir: kolektör değişirse parmak izi bozulur ve
health-check ACTION_REQUIRED verir.

2026-08-26 ek: `79_c6_adjudicate.py` de eklendi. Parmak izi yalnızca KOŞUCUYU
(`83`) kapsıyordu; asıl motor (`79.ha_kosu`) kapsam dışıydı. Yani motorun
kendisi değişse bütünlük kontrolü bunu görmezdi — ve nitekim motorda yıllardır
duran bir maliyet hatası (turnover formülü) hiçbir kapıya takılmadı.
"""

from __future__ import annotations

import hashlib

KOK = r"C:\quant"

MOTORLAR: dict[str, dict] = {
    "ENGINE_A_CARRY": {
        "spec_sources": [
            rf"{KOK}\scripts\60_v2_kampanya2.py",       # carry_kosu2 + kural
            rf"{KOK}\config\CARRY_FORWARD_GATE.yaml",
            rf"{KOK}\scripts\66_carry_shadow_collector.py",   # forward üretici
            rf"{KOK}\scripts\109_carry_forward_replay.py",    # forward ekonomisi
        ],
        "spec_ozet": "C3/C4 frozen: trailing30 mean funding>0 -> long spot "
                     "+ short perp; maliyet %0.15/bacak; seg-capital C=1.40",
        "shadow": "QuantV2-CarryShadow (saatlik :07)",
        "gate": "measurements/carry_gate_status.json",
    },
    "ENGINE_B_PLAIN_MOMENTUM": {
        "spec_sources": [
            rf"{KOK}\scripts\79_c6_adjudicate.py",     # MOTORUN KENDISI
            rf"{KOK}\scripts\83_c7_adjudicate.py",      # frozen runner
            rf"{KOK}\config\C7_CONTRACT_PLAIN.yaml",
            rf"{KOK}\config\C7_GATE_PLAIN.yaml",
            rf"{KOK}\scripts\108_momentum_forward_kolektor.py",  # forward üretici
        ],
        "spec_ozet": "C7 frozen: L21 plain top3 cap35 rebal7 PIT long-only "
                     "spot; maliyet %0.15/tur",
        "shadow": "QuantV2-C7Shadow (saatlik :53)",
        "gate": "config/C7_GATE_PLAIN.yaml (evaluator 87)",
    },
}


def kaynaklar(ad: str) -> list[str]:
    return list(MOTORLAR[ad]["spec_sources"])


def bilesik_sha(ad: str) -> str:
    """Motorun spec kaynaklarının sıralı birleşik sha256'sı."""
    h = hashlib.sha256()
    for yol in MOTORLAR[ad]["spec_sources"]:
        with open(yol, "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def agirlik_ver(secim, cap: float) -> dict:
    """Donmuş ağırlıklandırma: açgözlü tavan doldurma (79.ha_kosu ile birebir).

    `wi = min(cap, kalan)` -> top_n=3, cap=0.35 için 0.35 / 0.35 / 0.30.
    EŞİT AĞIRLIK DEĞİLDİR; sözleşme metni "capped equal-weight" dese de
    doğrulanmış OOS sonuçlarını bu kural üretti (tutarsızlık dokümanda).

    Burada durur çünkü hem forward kolektör (108) hem sermaye simülatörü (102)
    aynı kuralı kullanmak zorundadır; ayrı kopyalar sürüklenirdi.
    """
    w, kalan = {}, 1.0
    for s_ in secim:
        wi = min(cap, kalan)
        w[s_] = round(wi, 6)
        kalan -= wi
    return w
