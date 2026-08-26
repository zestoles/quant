"""V2 — Point-in-time evren kurma: TEK KAYNAK.

Neden bu modül var
------------------
Dört ayrı forward kolektör (`80`, `85`, `76` × 2 kol) evrenlerini birbirinden
bağımsız SABİT KODLUYORDU. Hepsi aynı iki kusuru taşıyordu:

* Sözleşmeler `universe_rule: point_in_time; listing<=t<end; >=180g gecmis`
  diyor; kolektörler ise 10–12 sembollük donuk listeler kullanıyordu. Momentum
  listelerinin 12'si, hakemliğin kullandığı 45 üyeli PIT havuzunun **alfabetik
  başıydı** (CHZ'de kesik).
* Fetch hatası `except: continue` ile yutuluyor, tek koruma `len(...) < N` gibi
  sihirli bir taban oluyordu. Daralmış evrenle yazılan satır, zincirde tam
  evrenle yazılandan ayırt edilemiyordu (K1 ihlali).

Aday havuz artık hakemliğin kullandığı dosyanın ta kendisinden okunur:
`measurements/c5_pit_universe.json`. İkinci bir liste YOKTUR.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

KOK = r"C:\quant"
PIT = os.path.join(KOK, "measurements", "c5_pit_universe.json")
GUN_MS = 86_400_000


def aday_havuz(bicim: str = "ccxt") -> list[str]:
    """Hakemliğin PIT havuzu. `bicim`: "ccxt" (BTC/USDT) veya "duz" (BTCUSDT)."""
    pit = json.load(open(PIT, encoding="utf-8"))
    duz = sorted(s for s in pit["metadata"] if s.endswith("USDT"))
    if bicim == "duz":
        return duz
    return [s[:-4] + "/USDT" for s in duz]


def bugun_baslangic_ms() -> int:
    g = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0,
                                           microsecond=0)
    return int(g.timestamp() * 1000)


def kapali_gunluk(ex, mkt: str, adet: int = 400) -> list:
    """Yalnızca KAPANMIŞ günlük mumlar; bugünün yarım mumu atılır.

    Backtest `range(t-L, t)` ile yalnızca kapanmış günleri kullanır. Kolektörler
    saatlik koştuğu için yarım mum skoru gün içinde sürüklüyordu.
    """
    ham = ex.fetch_ohlcv(mkt, "1d", limit=adet)
    sinir = bugun_baslangic_ms()
    return [c for c in ham if int(c[0]) < sinir]


def spot_uygunluk(ex, havuz, min_gun: int, deneme: int = 2) -> dict:
    """Point-in-time uygunluk + kapanmış günlük kapanışlar.

    Dönen sözlük: `uygun` (liste), `kapanislar` {mkt: [(ts, kapanis)]},
    `dislanan` {mkt: gerekçe}, `veri_hatasi` {mkt: hata}, `son_kapali_ms`.

    Delist/pasif semboller `dislanan`a girer — forward'da fiilen işlem
    görmedikleri için bu, PIT kuralının DOĞRU uygulanmasıdır, veri uydurmak
    değildir. `veri_hatasi` boş değilse çağıran gözlemi GEÇERSİZ saymalıdır.
    """
    try:
        piyasalar = ex.load_markets()
    except Exception as e:
        return {"uygun": [], "kapanislar": {}, "dislanan": {},
                "veri_hatasi": {"*": f"load_markets: {type(e).__name__}"},
                "son_kapali_ms": None}

    uygun, dislanan, veri_hatasi, kapanislar = [], {}, {}, {}
    son_kapali = None
    for mkt in havuz:
        p = piyasalar.get(mkt)
        if p is None or not p.get("active", False) or not p.get("spot", False):
            dislanan[mkt] = "listede_yok_veya_pasif"
            continue
        mumlar, hata = None, None
        for _ in range(deneme):
            try:
                mumlar = kapali_gunluk(ex, mkt)
                break
            except Exception as e:
                hata = f"{type(e).__name__}: {str(e)[:60]}"
        if mumlar is None:
            veri_hatasi[mkt] = hata
            continue
        if len(mumlar) < min_gun:
            dislanan[mkt] = f"yetersiz_gecmis({len(mumlar)}g)"
            continue
        kapanislar[mkt] = [(int(c[0]), float(c[4])) for c in mumlar]
        uygun.append(mkt)
        son_kapali = max(son_kapali or 0, int(mumlar[-1][0]))
    return {"uygun": uygun, "kapanislar": kapanislar, "dislanan": dislanan,
            "veri_hatasi": veri_hatasi, "son_kapali_ms": son_kapali}


def perp_uygunluk(ex_perp, semboller_duz) -> dict:
    """Gerçek perpetual + funding verisi olan semboller.

    C5-RM sözleşmesi: "Short bacak YALNIZCA gerçek perpetual+funding verisi olan
    varlıklarda açılır ... sıfır-maliyet varsayımı YASAK."

    Eski kolektör bunu 4 elemanlı SABİT bir kümeyle uyguluyordu ve o kümedeki
    SOL/XRP evrende bile yoktu — yani short kitabı fiilen en fazla BTC/ETH
    olabiliyordu. Artık borsanın kendi piyasa listesinden türetilir.
    """
    try:
        piyasalar = ex_perp.load_markets()
    except Exception as e:
        return {"shortable": [], "hata": f"load_markets: {type(e).__name__}"}
    out = []
    for s in semboller_duz:
        ad = s[:-4] + "/USDT:USDT"
        p = piyasalar.get(ad)
        if p and p.get("active") and p.get("swap") and p.get("linear"):
            out.append(s)
    return {"shortable": sorted(out), "hata": None}
