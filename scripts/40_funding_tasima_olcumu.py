"""§3.9 — Funding harvesting (cash-and-carry) tarihsel taşıma ekonomisi.

SABİT kural (keşif YOK — `docs/PROJE_KURALLARI.md` §3.9):
son 30 günün ortalama funding oranı > 0 iken uzun spot + eşit bedel kısa
USDT-M vadeli pozisyon TUTULUR; ≤ 0 iken düz durulur. Karar t gününde
alınır, pozisyon t+1 açılışında kurulur/dağıtılır.

Getiri bileşenleri (notional = 1'e normalize):
  * basis pnl : S_cik/S_gir − P_cik/P_gir        (delta-nötr kitap)
  * funding   : tutum günlerindeki olay oranları (pozitif oran → kısa ALIR)
  * komisyon  : tur başına 4 bacak × taker (spot al/sat + vadeli sat/al)

VARSAYIMLAR (belgelenmiş): notional sabit (funding bileşiği yok), slipaj
yok, mark price ≈ günlük kapanış. Hepsi iyimser taraf — sonuç ÜST SINDIR.

Eşikler §3.9'dan (K9 — sonuç görülmeden yazıldı):
  E1 medyan (kayan 365g) yıllık net getiri ≥ %8
  E2 en kötü kayan 90g pencere ≥ %0
  E3 pozisyon değişimi ≤ 4/ay

Çıktı: measurements/faz5/funding_tasima_olcumu.json (+ künye)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np

from quant import config as konfig
from quant import logging_setup
from quant import provenance
from quant.arastirma import veri_erisimi

SCRIPT_ADI = "40_funding_tasima_olcumu"
GUN_MS = 86_400_000


def _funding_yukle(kok: Path, sembol: str) -> tuple[np.ndarray, np.ndarray]:
    """API sayfalarından (ts_ms, rate) dizisini kurar; K6 denetimleriyle."""
    kayitlar = []
    klasor = kok / "data" / "raw" / "binance" / "funding_api" / sembol
    for dosya in sorted(klasor.glob("sayfa_*.json")):
        for k in json.loads(dosya.read_text(encoding="utf-8")):
            kayitlar.append((int(k["fundingTime"]), float(k["fundingRate"])))
    kayitlar.sort()
    ts = np.array([k[0] for k in kayitlar], dtype="int64")
    oran = np.array([k[1] for k in kayitlar], dtype="float64")
    if len(ts) == 0 or not np.all(np.diff(ts) > 0):
        raise ValueError(f"{sembol}: funding serisi boş veya tekrar ediyor")
    gunluk_ortalama = len(ts) / ((ts[-1] - ts[0]) / GUN_MS)
    if abs(gunluk_ortalama - 3.0) > 0.5:
        raise ValueError(
            f"{sembol}: funding sıklığı beklenmedik ({gunluk_ortalama:.2f}/gün)")
    return ts, oran


def _pencere_getirisi(gunluk_net: np.ndarray, pencere: int, adim: int = 7) -> list[float]:
    """Kayan pencere bileşik getirileri (log uzayında)."""
    logr = np.log1p(gunluk_net)
    sonuc = []
    for i in range(0, max(len(logr) - pencere, 0), adim):
        sonuc.append(float(np.exp(logr[i:i + pencere].sum()) - 1.0))
    return sonuc


def _olc(sembol: str, cfg, ucret: float) -> dict:
    spot = veri_erisimi.yukle(sembol, "1d")
    perp = veri_erisimi.yukle(sembol, "1d", piyasa="usdt_vadeli")
    # İki seri hizalı olmalı (S18 dersi): yuvarla-kesişim al.
    ortak = np.intersect1d(spot.zaman_ms, perp.zaman_ms)
    ms = ortak
    s_kapanis = spot.kapanis[np.isin(spot.zaman_ms, ortak)]
    p_kapanis = perp.kapanis[np.isin(perp.zaman_ms, ortak)]
    s_acilis = spot.acilis[np.isin(spot.zaman_ms, ortak)]
    p_acilis = perp.acilis[np.isin(perp.zaman_ms, ortak)]

    f_ts, f_oran = _funding_yukle(cfg.kok, sembol)

    # --- SABİT kural: kayan 30g ortalama > 0 → ertesi gün tut ---
    pencere_ms = 30 * GUN_MS
    bas_i = int(np.searchsorted(ms, f_ts[0] + pencere_ms))   # 30g dolu tarihler
    tut = np.zeros(len(ms), dtype=bool)
    j0 = 0
    j1 = 0
    for i in range(bas_i, len(ms)):
        sinir = ms[i] - pencere_ms
        while j1 < len(f_ts) and f_ts[j1] < ms[i]:
            j1 += 1
        while j0 < j1 and f_ts[j0] < sinir:
            j0 += 1
        if j1 - j0 >= 60:                       # en az ~20 günlük örnek
            tut[i] = f_oran[j0:j1].mean() > 0.0
    # tut[i]: i. GÜNDE pozisyon tutulur (karar i-1 kapanışında verilmiştir).

    # --- Günlük net getiri dizisi ---
    n = len(ms)
    net = np.zeros(n, dtype="float64")
    bloklar = []
    aktif = None
    degisim = 0
    for i in range(1, n):
        if tut[i] and aktif is None:
            aktif = i
            degisim += 1                        # giriş
            net[i] -= 2 * ucret                 # spot AL + vadeli SAT
        elif not tut[i] and aktif is not None:
            degisim += 1                        # çıkış
            net[i] -= 2 * ucret                 # spot SAT + vadeli AL
            bloklar.append((aktif, i))
            aktif = None
        if aktif is not None:
            net[i] += (s_kapanis[i] / s_kapanis[i - 1]
                       - p_kapanis[i] / p_kapanis[i - 1])
            d0, d1 = int(np.searchsorted(f_ts, ms[i - 1])), \
                int(np.searchsorted(f_ts, ms[i]))
            net[i] += float(f_oran[d0:d1].sum())
    if aktif is not None:                        # seri sonu hâlâ tutuluyor
        bloklar.append((aktif, n))

    yil = (ms[-1] - ms[max(bas_i, 1)]) / (365.25 * GUN_MS)
    toplam = float(np.prod(1.0 + net[bas_i:]) - 1.0)
    yillik = ((1.0 + toplam) ** (1.0 / max(yil, 1e-9)) - 1.0) * 100.0
    yilliklar = [(1.0 + g) ** (365.25 / (365.25)) - 1.0
                 for g in _pencere_getirisi(net[bas_i:], 365)]
    e1_medyan = float(np.median(yilliklar) * 100) if yilliklar else float("nan")
    e90 = _pencere_getirisi(net[bas_i:], 90, adim=1)
    e2_enkotu = min(e90) * 100 if e90 else float("nan")
    ay_sayisi = yil * 12
    e3_siklik = degisim / ay_sayisi

    # bağlam: tutulan günlerdeki ortalama yıllıklandırılmış funding
    tutulan = int(tut.sum())
    ctx_oranlar = []
    j0 = j1 = 0
    for i in range(bas_i, n):
        while j1 < len(f_ts) and f_ts[j1] < ms[i]:
            j1 += 1
        while j0 < j1 and f_ts[j0] < ms[i] - GUN_MS:
            j0 += 1
        if tut[i] and j1 > j0:
            ctx_oranlar.append(float(f_oran[j0:j1].mean()))
    ctx_yillik = float(np.mean(ctx_oranlar) * 3 * 365 * 100) if ctx_oranlar else float("nan")

    return {
        "sembol": sembol,
        "donem": (str(datetime.fromtimestamp(int(ms[bas_i]) / 1000, tz=timezone.utc).date()),
                  str(datetime.fromtimestamp(int(ms[-1]) / 1000, tz=timezone.utc).date())),
        "gun": n - bas_i,
        "tutulan_gun": tutulan,
        "blok": len(bloklar),
        "toplam_net_yuzde": round(toplam * 100, 2),
        "yillik_net_yuzde": round(yillik, 2),
        "E1_medyan_365g_yuzde": round(e1_medyan, 2),
        "E2_enkotu_90g_yuzde": round(e2_enkotu, 2),
        "E3_degisim_per_ay": round(e3_siklik, 2),
        "baglam_funding_yillik_yuzde": round(ctx_yillik, 2),
        "esik_gecer": {
            "E1_ge8": bool(e1_medyan >= 8.0),
            "E2_ge0": bool(e2_enkotu >= 0.0),
            "E3_le4": bool(e3_siklik <= 4.0),
        },
    }


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    ucret = float(cfg["faz5"]["taker_ucret_orani"])
    sonuclar = [_olc(s, cfg, ucret) for s in ("BTCUSDT", "ETHUSDT")]

    hedef = cfg.yol("olcumler") / "faz5" / "funding_tasima_olcumu.json"
    provenance.atomik_yaz(hedef, json.dumps(
        {"not": "slipaj yok, notional sabit — iyimser üst sınır",
         "esikler": {"E1": "medyan 365g >= %8", "E2": "enkotu 90g >= %0",
                     "E3": "<=4 degisim/ay"},
         "sonuclar": sonuclar}, ensure_ascii=False, indent=1).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="§3.9 cash-and-carry ölçümü (sabit kural)",
        parametreler={"ucret_orani": ucret, "tam_config": cfg.ham}, cikti=hedef))

    print("=" * 74)
    print("§3.9 FUNDING HARVESTING — cash-and-carry (SABİT kural, keşif yok)")
    print("=" * 74)
    for r in sonuclar:
        g = r["esik_gecer"]
        print(f"{r['sembol']}: {r['donem'][0]}→{r['donem'][1]} · "
              f"tutulan {r['tutulan_gun']}/{r['gun']} gün · {r['blok']} blok")
        print(f"  toplam net %{r['toplam_net_yuzde']} · yıllık "
              f"%{r['yillik_net_yuzde']} · bağlam funding %"
              f"{r['baglam_funding_yillik_yuzde']}")
        durum = lambda ok: "GEÇTİ" if ok else "KALDI"
        print(f"  E1 medyan365g=%{r['E1_medyan_365g_yuzde']:>7} "
              f"[{durum(g['E1_ge8'])}] · "
              f"E2 enkötü90g=%{r['E2_enkotu_90g_yuzde']:>7} [{durum(g['E2_ge0'])}] · "
              f"E3={r['E3_degisim_per_ay']}/ay [{durum(g['E3_le4'])}]")
    print("=" * 74)
    print("ÜÇÜ BİRDEN GEÇEN SEMBOL YOKSA AİLE KAPANIR (§3.9).")
    print(f"JSON: {hedef}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
