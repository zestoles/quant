"""V2 — CARRY forward replay: donmuş motoru ileri pencerede aynen koşturur.

Neden bu dosya var
------------------
`70_carry_gate_eval.py` forward metriklerini shadow satırlarından türetmeye
çalışıyordu ve bu mümkün değildi:

* Kolektör (`66`) yalnızca piyasa gözlemi yazıyor; **stratejinin pozisyonda
  olup olmadığını kaydetmiyor**. Donmuş spec "trailing-30 ortalama günlük
  funding > 0 ise aç" diyor. Sinyal durumu bilinmeden forward net PnL
  hesaplanamaz — "her zaman pozisyondayız" varsaymak funding rejimine göre
  sonucu şişirir ya da düşürür.
* Bu yüzden gate'te iki eşik **sabit "geçer" değerine** kodlanmıştı:
  `maliyet_mult = 1.0` ve `dd_pct = 0.0`. İkisi de donmuş eşikle
  karşılaştırılıp otomatik PASS üretiyordu.

Çözüm: forward penceresinde donmuş motorun **kendi fonksiyonlarını** çağır.
`60_v2_kampanya2.acik_maske_funding` ve `.carry_kosu2` — yani backtest'i üreten
kodun ta kendisi. Böylece forward ile tarihsel arasında mekanik farkı olamaz.

Shadow zinciri bu hesapta **kanıt değil, kapsam belgesidir**: kesintisiz
gözlem yaptığımızı ve boşlukları gösterir. Ekonomik değerlendirme gerçek
günlük seriler üzerinden donmuş motorla yapılır.
"""

from __future__ import annotations

import importlib.util
import os
from datetime import datetime, timezone


import numpy as np

KOK = r"C:\quant"
KAMPANYA2 = os.path.join(KOK, "scripts", "60_v2_kampanya2.py")

# Donmuş sinyal parametreleri (ENGINE_A_CARRY özeti: "trailing30 mean funding>0")
LOOKBACK_GUN = 30
ESIK = 0.0
GUN_MS = 86_400_000


class _Seri:
    """`carry_kosu2`'nin beklediği asgari mum serisi arayüzü.

    Donmuş fonksiyon yalnızca `len()`, `.kapanis` ve `.zaman_ms` kullanıyor;
    tam `BarSerisi` alanlarını (acilis/yuksek/dusuk/hacim) üretmek forward
    yolda gereksiz veri uydurmak olurdu.
    """

    __slots__ = ("kapanis", "zaman_ms")

    def __init__(self, kapanislar, zaman_ms):
        self.kapanis = np.asarray(kapanislar, dtype="float64")
        self.zaman_ms = np.asarray(zaman_ms, dtype="int64")

    def __len__(self):
        return len(self.kapanis)


def _mod(yol: str, ad: str):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _gun(ts_ms: int) -> int:
    return int(ts_ms) // GUN_MS * GUN_MS


def gunluk_seriler(ex_s, ex_p, sym: str, adet: int = 200) -> dict:
    """Spot/perp günlük kapanışları + günlük toplam funding.

    Yalnızca KAPANMIŞ günler döner (bugünün yarım mumu atılır) — backtest de
    kapanmış günlerle çalışır.
    """
    bugun0 = _gun(int(datetime.now(timezone.utc).timestamp() * 1000))

    def kapanislar(ex, market):
        ham = ex.fetch_ohlcv(market, "1d", limit=adet)
        return {_gun(c[0]): float(c[4]) for c in ham if _gun(c[0]) < bugun0}

    spot = kapanislar(ex_s, sym)
    perp = kapanislar(ex_p, sym)

    fon: dict[int, float] = {}
    since = (bugun0 - adet * GUN_MS)
    kayit = ex_p.fetch_funding_rate_history(symbol=sym, since=since, limit=1000)
    for r in kayit:
        g = _gun(int(r["timestamp"]))
        if g < bugun0:
            fon[g] = fon.get(g, 0.0) + float(r["fundingRate"])
    return {"spot": spot, "perp": perp, "fon": fon}


def replay(sym: str, pencere_bas_ms: int, ex_s, ex_p) -> dict | None:
    """Donmuş carry motorunu forward penceresinde koşturur.

    `pencere_bas_ms`: forward gözlemin başladığı an. Sinyalin ısınması için
    ondan önceki LOOKBACK_GUN gün de yüklenir ama SONUÇ yalnızca pencereden
    itibaren raporlanır.
    """
    k60 = _mod(KAMPANYA2, "k60_replay")
    S = gunluk_seriler(ex_s, ex_p, sym)
    ortak = sorted(set(S["spot"]) & set(S["perp"]))
    if len(ortak) < LOOKBACK_GUN + 3:
        return {"sembol": sym, "olgun": False,
                "neden": f"ortak gunluk seri kisa ({len(ortak)})"}

    ortak_arr = np.array(ortak, dtype="int64")
    fon_gun = ortak_arr
    fon_oran = np.array([S["fon"].get(int(t), 0.0) for t in ortak],
                        dtype="float64")
    idx_fon = {int(t): i for i, t in enumerate(ortak_arr)}

    acik = k60.acik_maske_funding(fon_gun, fon_oran, ortak_arr, idx_fon,
                                  LOOKBACK_GUN, ESIK)

    spot_s = _Seri([S["spot"][int(t)] for t in ortak], ortak_arr)
    perp_s = _Seri([S["perp"][int(t)] for t in ortak], ortak_arr)

    sonuc = k60.carry_kosu2(spot_s, perp_s, fon_gun, fon_oran, acik)
    eq = np.array(sonuc["equity_net"], dtype="float64")

    # forward dilim: pencere başlangıcından itibaren
    bas_gun = _gun(pencere_bas_ms)
    i0 = int(np.searchsorted(ortak_arr, bas_gun, side="left"))
    if i0 >= len(ortak_arr) - 1:
        # Forward penceresinde henüz TAMAMLANMIŞ gün yok. Bu bir hata değil;
        # uydurulmuş %0 getiri yerine dürüst "olgunlaşmadı" cevabıdır.
        return {"sembol": sym, "olgun": False,
                "neden": "forward penceresinde kapanmis gun yok",
                "son_kapali_gun_utc": datetime.fromtimestamp(
                    int(ortak_arr[-1]) / 1000, timezone.utc).date().isoformat()}
    dilim = eq[i0:]
    if len(dilim) < 2 or dilim[0] <= 0:
        return {"sembol": sym, "olgun": False, "neden": "dilim kisa"}
    norm = dilim / dilim[0]

    zirve = np.maximum.accumulate(norm)
    dd_pct = float(np.max((zirve - norm) / zirve) * 100.0)
    gun_sayisi = len(norm) - 1
    net_getiri = float(norm[-1] - 1.0)

    # pencere içi funding (brüt carry) ve pozisyon süresi
    fon_pencere = fon_oran[i0:]
    acik_pencere = acik[i0:]
    acik_gun = int(np.sum(acik_pencere))
    brut_carry = float(np.sum(fon_pencere[acik_pencere]))
    # payda: dilimdeki gün SAYISI (equity dizisi bir eleman uzundur)
    dilim_gun = len(acik_pencere)

    return {
        "sembol": sym,
        "olgun": True,
        "pencere_gun": gun_sayisi,
        "pozisyon_gun": acik_gun,
        "pozisyon_orani": round(acik_gun / max(dilim_gun, 1), 3),
        "net_getiri_notional_pct": net_getiri * 100.0,
        "brut_carry_pencere_pct": brut_carry * 100.0,
        "forward_dd_pct": dd_pct,
        "tur_sayisi": int(sonuc["trades"]),
        "ilk_gun_utc": datetime.fromtimestamp(
            int(ortak_arr[i0]) / 1000, timezone.utc).date().isoformat(),
        "son_gun_utc": datetime.fromtimestamp(
            int(ortak_arr[-1]) / 1000, timezone.utc).date().isoformat(),
    }
