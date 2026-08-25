"""V2 — CAMPAIGN-8 §5: Momentum DD-güvenlik zarfı — RiskCore trade-off kanıtı.

Alfa sinyali DOKUNULMAZ; mevcut deterministik RiskCore kuralı (-X% kill ->
nakit, geri giriş YOK) farklı eşiklerle AYRI simüle edilir. En iyisi SEÇİLMEZ;
sermaye-politikası kararı için takas kanıtı üretilir.
"""

from __future__ import annotations

import importlib.util
import json

import numpy as np

from quant.v2 import olculer as ol


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def overlay(r, esik_pct):
    eq = [1.0]
    poz = True
    tepe = 1.0
    nakit_gun = 0
    kacan_arti = 0.0
    anahtar_sayisi = 0
    for x in r:
        gunluk = x if poz else 0.0
        if not poz and x > 0:
            kacan_arti += x * 100
        eq.append(eq[-1] * (1 + gunluk))
        tepe = max(tepe, eq[-1])
        if poz:
            if (tepe - eq[-1]) / tepe >= esik_pct / 100.0:
                poz = False
                anahtar_sayisi += 1
        else:
            nakit_gun += 1
    rr = np.diff(np.array(eq)) / np.array(eq[:-1])
    sh, _so = ol.sharpe_sortino(rr, PPY := 365.0)
    return {
        "esik_pct": esik_pct,
        "toplam_getiri_pct": (eq[-1] - 1) * 100,
        "cagr_pct": ol.cagr_yuzde(eq, PPY),
        "maxdd_pct": ol._maks_dusuk(eq),
        "sharpe": sh,
        "nakit_gun_orani": round(nakit_gun / max(len(r), 1), 3),
        "kacan_artisi_pct": round(kacan_arti, 1),
        "kill_tetikleme_sayisi": anahtar_sayisi,
    }


def main() -> int:
    k79 = _mod(r"C:\quant\scripts\79_c6_adjudicate.py", "k79t")
    m74 = _mod(r"C:\quant\scripts\74_pit_universe.py", "k74t")
    k75 = _mod(r"C:\quant\scripts\75_c5_adjudicate.py", "k75t")
    H = k75.yukle_pit(m74)
    PLAIN = k79.ha_kosu(H, kontrol=True)
    r = PLAIN["r"]
    tablo = [overlay(r, e) for e in (100, 50, 45, 40, 35, 30)]
    # 100 = asla tetiklenmez -> saf alfa referansı
    out = {"not": ("Takas KANITIDIR; en iyi eşik SEÇİLMEDİ. Sermaye politikası "
                   "kararı ileride insan+preregistration ile yapılacaktır."),
           "referans_saf_alfa": tablo[0],
           "senaryolar": tablo[1:]}
    json.dump(out, open("measurements/riskcore_tradeoffs.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False)
    for t in tablo:
        print(f"esik={t['esik_pct']}% cagr={t['cagr_pct']:.1f}% "
              f"dd={t['maxdd_pct']:.1f}% nakit={t['nakit_gun_orani']:.0%} "
              f"kacan={t['kacan_artisi_pct']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
