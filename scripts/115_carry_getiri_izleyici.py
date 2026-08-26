"""V2 — CARRY GETİRİ İZLEYİCİSİ: şu an ödüyor mu, ne kadar?

Neden bu araç
-------------
Carry'nin getirisi **önceden gözlemlenebilir**. Strateji funding'i hasat eder;
beklenen getiri, trailing funding oranının kendisidir. Bu, momentum'dan temel
bir farktır: orada "edge var mı" sorusu istatistikseldi, burada aritmetik.

Tam geçmiş ölçümü (6,6 yıl, `114` ile aynı disiplinle doğrulanmış motor):

    yil    BTC net    ETH net   BTC funding (bps/gün)
    2020    %16.84     %29.22    4.71
    2021    %34.88     %44.90    8.39
    2022     %3.43     -%1.29    1.14
    2023     %7.99      %8.37    2.15
    2024    %12.06     %13.83    3.27
    2025     %5.25      %4.97    1.40
    2026     %0.71      %0.15    0.53

Getiri funding'i neredeyse birebir takip ediyor — strateji uydurma bir örüntü
değil, gözlemlenebilir bir getiriyi hasat ediyor. Ama aynı tablo şunu da
söyler: **funding düşükken carry hiçbir şey ödemez.**

Donmuş motorun giriş kuralı `trailing30 ortalama funding > 0`'dır. Yani günde
0,5 bps öderken bile pozisyon açar; o seviyede yıllık brüt ~%1,8, maliyet ve
karşı taraf riski düşülünce geriye anlamlı bir şey kalmaz.

Bu araç ne YAPAR / ne YAPMAZ
----------------------------
YAPAR: şu anki beklenen getiriyi hesaplar, kâr eşiğiyle kıyaslar, GO/NO-GO der.
YAPMAZ: motoru değiştirmez, eşik aramaz, yeni bir alfa iddiası üretmez.

Eşik bir ARAŞTIRMA parametresi DEĞİLDİR; bilinen büyüklüklerden türeyen bir
**başabaş hesabıdır**: yıllık brüt carry, tur maliyetini ve istenen risk
primini aşmalıdır. Bu yüzden ön-kayıt gerektirmez ve deneme sayacını artırmaz.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np

KOK = r"C:\quant"
CIKTI = os.path.join(KOK, "measurements", "carry_getiri_durumu.json")
GUN_MS = 86_400_000
LOOKBACK_GUN = 30          # donmuş sinyalle aynı pencere

# --- başabaş bileşenleri (hepsi BİLİNEN büyüklükler, aranmış değil) --------
UCRET_BACAK_PCT = 0.15     # donmuş maliyet modeli: taker %0.10 + kayma %0.05
BACAK_SAYISI = 2           # spot + perp
TUR_PER_YIL = 2.0          # ölçüldü: 6,6 yılda 11-13 tur
SERMAYE_C = 1.40           # segregated model C
RISK_PRIMI_PCT = 3.0       # karşı taraf/borsa/likidasyon riski için talep
                           # edilen asgari fazla getiri (kullanıcı politikası)


def yillik_brut_carry(gunluk_funding_ort: float) -> float:
    """Trailing günlük toplam funding -> yıllık brüt carry (%)."""
    return gunluk_funding_ort * 365.0 * 100.0


def basabas_yillik_pct() -> dict:
    """Carry'nin aşması gereken yıllık brüt getiri.

    Bileşenler:
      * tur maliyeti: yılda TUR_PER_YIL tur x BACAK_SAYISI bacak x ücret
      * risk primi  : sermaye-C üzerinden talep edilen fazla getiri
    """
    maliyet = TUR_PER_YIL * BACAK_SAYISI * UCRET_BACAK_PCT
    prim = RISK_PRIMI_PCT * SERMAYE_C          # notional cinsine çevir
    return {"tur_maliyeti_pct": maliyet, "risk_primi_pct": prim,
            "toplam_basabas_pct": maliyet + prim}


def guncel_funding(ex_p, sym: str) -> dict | None:
    """Son LOOKBACK_GUN kapanmış günün günlük toplam funding ortalaması."""
    bugun0 = int(datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    since = bugun0 - (LOOKBACK_GUN + 10) * GUN_MS
    try:
        kayit = ex_p.fetch_funding_rate_history(symbol=sym, since=since,
                                                limit=1000)
    except Exception as e:
        return {"sembol": sym, "hata": f"{type(e).__name__}: {str(e)[:60]}"}
    gunluk: dict[int, float] = {}
    for r in kayit:
        g = int(r["timestamp"]) // GUN_MS * GUN_MS
        if g < bugun0:
            gunluk[g] = gunluk.get(g, 0.0) + float(r["fundingRate"])
    pencere = [gunluk[k] for k in sorted(gunluk)[-LOOKBACK_GUN:]]
    if len(pencere) < max(3, LOOKBACK_GUN // 2):
        return {"sembol": sym, "hata": f"yetersiz gecmis ({len(pencere)}g)"}
    ort = float(np.mean(pencere))
    return {"sembol": sym, "pencere_gun": len(pencere),
            "gunluk_ort_funding": ort,
            "gunluk_ort_bps": round(ort * 10_000, 3),
            "yillik_brut_pct": round(yillik_brut_carry(ort), 3)}


def main() -> int:
    import ccxt
    ex_p = ccxt.binanceusdm({"enableRateLimit": True})
    bb = basabas_yillik_pct()

    semboller = []
    for sym in ("BTCUSDT", "ETHUSDT"):
        d = guncel_funding(ex_p, sym)
        if d and "hata" not in d:
            brut = d["yillik_brut_pct"]
            net = brut - bb["tur_maliyeti_pct"]
            d["yillik_net_pct"] = round(net, 3)
            d["roce_c_pct"] = round(net / SERMAYE_C, 3)
            d["basabasi_asiyor"] = brut >= bb["toplam_basabas_pct"]
            d["fazla_pct"] = round(brut - bb["toplam_basabas_pct"], 3)
        semboller.append(d)

    gecerli = [d for d in semboller if "hata" not in d]
    karar = "NO-GO"
    neden = "gecerli funding okumasi yok"
    if gecerli:
        gecenler = [d for d in gecerli if d["basabasi_asiyor"]]
        if gecenler:
            karar = "GO"
            neden = (f"{len(gecenler)}/{len(gecerli)} sembol basabasi asiyor "
                     f"(en iyi fazla: "
                     f"%{max(d['fazla_pct'] for d in gecenler):.2f})")
        else:
            en_iyi = max(gecerli, key=lambda d: d["fazla_pct"])
            karar = "NO-GO"
            neden = (f"hicbiri basabasi asmiyor; en yakin {en_iyi['sembol']} "
                     f"%{en_iyi['fazla_pct']:.2f} eksik")

    out = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "karar": karar,
        "neden": neden,
        "basabas": bb,
        "semboller": semboller,
        "not": ("Bu bir DAGITIM kurali, alfa iddiasi degil. Esik bilinen "
                "buyuklukten turer (maliyet + risk primi); aranmadi, "
                "deneme sayacini artirmaz."),
        "uyari": ("GO otomatik canli yetkisi DEGILDIR. Mainnet kilidi ve "
                  "insan onayi ayri sureclerdir."),
    }
    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())

    print(f"BASABAS: tur maliyeti %{bb['tur_maliyeti_pct']:.2f} + "
          f"risk primi %{bb['risk_primi_pct']:.2f} = "
          f"%{bb['toplam_basabas_pct']:.2f} yillik brut")
    for d in semboller:
        if "hata" in d:
            print(f"  {d['sembol']:10} HATA: {d['hata']}")
            continue
        print(f"  {d['sembol']:10} funding {d['gunluk_ort_bps']:>6.2f} bps/gun "
              f"-> brut %{d['yillik_brut_pct']:>6.2f} "
              f"net %{d['yillik_net_pct']:>6.2f} "
              f"ROCE-C %{d['roce_c_pct']:>6.2f} "
              f"[{'GECER' if d['basabasi_asiyor'] else 'GECMEZ'}]")
    print()
    print(f"KARAR: {karar} — {neden}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
