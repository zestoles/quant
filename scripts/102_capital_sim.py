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

from quant.v2 import motor_spec as ms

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
    """Verilen sermayede donmuş momentum kitabının kaçı fiilen alınabilir.

    Eski uygulamada üç hata vardı:

    1. `alinabilir = int(kapital * CAP_W // MIN_NOTIONAL)` — bu, TEK bir
       varlığın tavan tahsisine kaç adet min-notional sığdığını sayar; kaç
       VARLIK alınabileceğiyle ilgisi yoktur. 20 USDT'de 1 döndürüyordu; oysa
       0.35/0.35/0.30 ağırlıklarla üç bacak da (7 / 7 / 6 USDT) min-notional'ın
       üzerindedir.
    2. `kullanilan = alinabilir * (1/TOP_N) * kapital` — EŞİT ağırlık varsayar;
       doğrulanmış motor açgözlü tavan doldurma kullanır (0.35/0.35/0.30).
    3. `rounding_loss` tavan-toplamını (sermayenin %105'i) gerçekle
       karşılaştırıyordu; anlamsız bir sayı üretiyordu.

    Doğrusu: bacak `kapital * w_i >= MIN_NOTIONAL` ise alınabilir.
    Borsa lot-size adımlaması burada modellenmez (ayrı kalem).
    """
    agirliklar = list(ms.agirlik_ver(list(range(TOP_N)), CAP_W).values())
    bacaklar = [kapital * w for w in agirliklar]
    alinabilir_bacaklar = [n for n in bacaklar if n >= MIN_NOTIONAL]
    kullanilan = sum(alinabilir_bacaklar)
    atil = sum(n for n in bacaklar if n < MIN_NOTIONAL)
    return {
        "capital_usdt": kapital,
        "agirliklar": [round(w, 4) for w in agirliklar],
        "bacak_notional_usdt": [round(n, 2) for n in bacaklar],
        "momentum_assets": len(alinabilir_bacaklar),
        "momentum_notional_usdt": round(kullanilan, 2),
        "unused_cash_usdt": round(kapital - kullanilan, 2),
        "min_notional_altinda_kalan_usdt": round(atil, 2),
        "carry_required_usdt": round(kapital * CARRY_CAP_KATSAYI, 2),
        "momentum_required_usdt": round(kapital, 2),
        "concentration_max_pct": CAP_W * 100,
        "not_lot_size": "borsa lot-size adimlamasi modellenmedi",
    }


def main() -> int:
    seviyeler = [10, 15, 20, 25, 50, 75, 125, 250, 500, 1000, 2500, 5000]
    tablo = [simule(k) for k in seviyeler]
    # MINIMUM_PRACTICAL eskiden "izgarada >=2 varlik veren ILK seviye" idi ve
    # izgara 75'ten basliyordu -> sonuc HER ZAMAN 75 cikiyordu. Yani rapordaki
    # "minKap 75USDT" hesaplanmis bir sonuc degil, taramanin alt sinirinin
    # kendisiydi. Artik gercek esik 1 USDT adimla aranir.
    def _ilk_esik(gereken_varlik: int):
        k = 1.0
        while k <= 10_000:
            if simule(k)["momentum_assets"] >= gereken_varlik:
                return round(k, 2)
            k += 1.0
        return None

    min_pratik = _ilk_esik(2)
    min_tam_kitap = _ilk_esik(TOP_N)
    out = {
        "not": ("Sadece operasyonel uygulanabilirlik; getiri sermaye "
                "seviyesine göre OPTİMİZE EDİLMEZ."),
        "tablo": tablo,
        "MINIMUM_PRACTICAL_CAPITAL_USDT": min_pratik,
        "MINIMUM_TAM_KITAP_CAPITAL_USDT": min_tam_kitap,
        "esik_turetimi": ("1 USDT adimla taranarak bulundu; "
                          "eskiden izgaranin alt siniri (75) "
                          "dondurulyordu"),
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
    print("MIN_PRACTICAL (>=2 varlik):", min_pratik)
    print("MIN_TAM_KITAP (3 varlik) :", min_tam_kitap)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
