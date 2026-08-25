"""V2 — CAMPAIGN-PRD §10/§11: Sermaye katkı simülatörü + LADDER altyapısı.

Sadece operasyonel sorulara cevap verir (getiri optimizasyonu YAPMAZ):
- momentum'da kaç varlık tutulabilir (min notional $5, cap %35)
- rounding / kullanılmayan nakit
- carry sermaye ihtiyacı (segregated C=1.40 × notional)
- MINIMUM_PRACTICAL_CAPITAL_USDT

Ladder: CANARY→LARGE kavramsal durumlar; auto-promotion YASAK, enabled=false.
"""

from __future__ import annotations

import json
import os

KOK = r"C:\quant"
MIN_NOTIONAL = 5.0
CAP_W = 0.35
TOP_N = 3
CARRY_CAP_KATSAYI = 1.40      # segregated C modeli (Campaign-3)

LADDER = {
    "enabled": False,
    "auto_promotion": False,
    "states": ["CANARY", "MICRO", "SMALL", "MEDIUM", "LARGE"],
    "promotion_requirements": [
        "sufficient live duration (>=30g/ kademe)",
        "reconciliation history clean (>=10 olay)",
        "maxDD constraint (kademe basina tanimlanir, insan onayli)",
        "operational uptime >= %99 (30g)",
        "risk events = 0 (CRITICAL)",
        "strategy forward gate PASS",
    ],
    "human_approval": "ZORUNLU",
    "not": "Equity artışı TEK BAŞINA terfi sebebi DEĞİLDİR.",
}


def simule(kapital: float) -> dict:
    alinabilir = min(TOP_N, int(kapital * CAP_W // MIN_NOTIONAL)) \
        if kapital >= MIN_NOTIONAL / CAP_W else 0
    kullanilan = alinabilir * (1.0 / TOP_N) * kapital
    rounding_kayip = max(0.0, kapital * CAP_W * alinabilir - kullanilan)
    return {
        "capital_usdt": kapital,
        "momentum_assets": alinabilir,
        "momentum_notional_usdt": round(kullanilan, 2),
        "unused_cash_usdt": round(kapital - kullanilan, 2),
        "rounding_loss_usdt": round(rounding_kayip, 4),
        "carry_required_usdt": round(kapital * CARRY_CAP_KATSAYI, 2),
        "momentum_required_usdt": round(kapital, 2),
        "cash_reserve_usdt": round(max(0, kapital - kullanilan), 2),
        "concentration_max_pct": CAP_W * 100,
    }


def main() -> int:
    seviyeler = [75, 125, 250, 500, 1000, 2500, 5000]
    tablo = [simule(k) for k in seviyeler]
    min_pratik = next((k for k, t in zip(seviyeler, tablo)
                       if t["momentum_assets"] >= 2), None)
    out = {
        "not": ("Sadece operasyonel uygulanabilirlik; getiri sermaye "
                "seviyesine göre OPTİMİZE EDİLMEZ."),
        "tablo": tablo,
        "MINIMUM_PRACTICAL_CAPITAL_USDT": min_pratik,
        "ladder": LADDER,
    }
    os.makedirs(os.path.join(KOK, "measurements", "capital"), exist_ok=True)
    json.dump(out, open(os.path.join(KOK, "measurements", "capital",
                                     "ladder_sim.json"), "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False)
    json.dump(LADDER, open(os.path.join(KOK, "config",
                                        "CAPITAL_LADDER.json"), "w",
                           encoding="utf-8"), indent=1, ensure_ascii=False)
    for t in tablo:
        print(f"{t['capital_usdt']:>5} USDT -> varlık {t['momentum_assets']} "
              f"· carry-req {t['carry_required_usdt']} · nakit "
              f"{t['unused_cash_usdt']}")
    print("MIN_PRACTICAL:", min_pratik)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
