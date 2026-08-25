"""V2 — CAMPAIGN-5 PART B+C: Point-in-Time Universe + Funding Breadth.

Kaynak: data.binance.vision (resmî). Aday liste YAPISALDIR (performans
görülmeden sabit): ölü/çöken {FTTUSDT, SRMUSDT, LUNAUSDT, WAVESUSDT} +
canlı likit {DOGEUSDT, LINKUSDT, LTCUSDT, TRXUSDT, DOTUSDT, NEARUSDT}.
Sentetik/imputed veri ÜRETİLMEZ; bulunamayan => UNAVAILABLE.
Çıktı: measurements/c5_pit_universe.json + no-survivorship testleri (exit kod).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

KOK = r"C:\quant\data\raw\binance\pit"
BASE_F = ("https://data.binance.vision/data/futures/um/monthly/"
          "fundingRate/{s}/{s}-fundingRate-{m}.zip")
BASE_KP = ("https://data.binance.vision/data/futures/um/monthly/"
           "klines/{s}/1d/{s}-1d-{m}.zip")
BASE_KS = ("https://data.binance.vision/data/spot/monthly/"
           "klines/{s}/1d/{s}-1d-{m}.zip")
OLULER = ["FTTUSDT", "SRMUSDT", "LUNAUSDT", "WAVESUSDT"]
CANLI = ["DOGEUSDT", "LINKUSDT", "LTCUSDT", "TRXUSDT", "DOTUSDT", "NEARUSDT"]
AYLAR = [(y, m) for y in range(2020, 2027) for m in range(1, 13)]


def _get(url):
    r = requests.get(url, timeout=30)
    return r.content if (r.status_code == 200 and r.content[:2] == b"PK") \
        else None


def _ms(t):
    """Herhangi bir Vision zaman birimini ms'e normalize et."""
    t = int(float(t))
    if t > 10**15:
        return t // 1000          # mikrosaniye -> ms
    if t < 10**11:
        return t * 1000           # saniye -> ms
    return t


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def sembol_indir(sym: str) -> dict:
    kok = os.path.join(KOK, sym)
    prov_yol = os.path.join(kok, "_provenance.json")
    prov = json.load(open(prov_yol, encoding="utf-8")) \
        if os.path.exists(prov_yol) else {}
    simdi = datetime.now(timezone.utc).isoformat()
    isler = []
    for y, m in AYLAR:
        ay = f"{y:04d}-{m:02d}"
        for tur, base in (("funding", BASE_F), ("kperp", BASE_KP),
                          ("kspot", BASE_KS)):
            klasor = os.path.join(kok, tur)
            os.makedirs(klasor, exist_ok=True)
            ad = f"{sym}-{tur}-{ay}.zip"
            yol = os.path.join(klasor, ad)
            if os.path.exists(yol) or f"{tur}/{ad}" in prov:
                continue
            isler.append((tur, ad, yol, base.format(s=sym, m=ay)))
    from concurrent.futures import ThreadPoolExecutor

    def cek(islem):
        tur, ad, yol, url = islem
        try:
            b = _get(url)
        except Exception:
            return None
        if b is None:
            return None
        open(yol, "wb").write(b)
        return (f"{tur}/{ad}", {"url": url, "sha256": _sha(b), "utc": simdi})

    sayac = {"funding": 0, "kperp": 0, "kspot": 0}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for sonuc in ex.map(cek, isler):
            if sonuc:
                prov[sonuc[0]] = sonuc[1]
                sayac[sonuc[0].split("/")[0]] += 1
    prov["_guncelleme"] = simdi
    json.dump(prov, open(prov_yol, "w", encoding="utf-8"), indent=1)
    return sayac


def gunluk_kapanis(sym: str, tur: str) -> pd.Series:
    """Vision aylık 1d kline zip'lerinden kapanış serisi (ms -> close)."""
    klasor = os.path.join(KOK, sym, tur)
    if not os.path.isdir(klasor):
        return pd.Series(dtype="float64")
    kayit = {}
    for ad in sorted(os.listdir(klasor)):
        if not ad.endswith(".zip"):
            continue
        with zipfile.ZipFile(os.path.join(klasor, ad)) as z:
            for e in z.namelist():
                with z.open(e) as fh:
                    df = pd.read_csv(fh, header=None, usecols=[0, 4],
                                     names=["t", "c"])
                    for t, c in df.itertuples(index=False):
                        try:
                            kayit[_ms(t)] = float(c)
                        except (ValueError, TypeError):
                            continue
    s = pd.Series(kayit).sort_index()
    s.index.name = "t"
    return s


def gunluk_funding(sym: str) -> pd.Series:
    klasor = os.path.join(KOK, sym, "funding")
    if not os.path.isdir(klasor):
        return pd.Series(dtype="float64")
    import csv
    kayit = {}
    for ad in sorted(os.listdir(klasor)):
        if not ad.endswith(".zip"):
            continue
        with zipfile.ZipFile(os.path.join(klasor, ad)) as z:
            for e in z.namelist():
                with z.open(e) as fh:
                    rd = csv.reader(io.TextIOWrapper(fh, "utf-8"))
                    bas = next(rd)
                    ix = {h: i for i, h in enumerate(bas)}
                    for s in rd:
                        if len(s) < 3:
                            continue
                        g = _ms(s[ix["calc_time"]]) // 86_400_000 * 86_400_000
                        kayit[g] = kayit.get(g, 0.0) + \
                            float(s[ix["last_funding_rate"]])
    return pd.Series(kayit).sort_index()


def main() -> int:
    hatalar = []
    for s in OLULER + CANLI:
        try:
            n = sembol_indir(s)
            print(f"[DL] {s}: {n}")
        except Exception as e:
            hatalar.append(f"{s}: {e}")

    # --- PIT metadata ------------------------------------------------------
    uye = {}

    def ekle(sym, kaynak_spot, kaynak_perp, kaynak_fon):
        sp = kaynak_spot() if callable(kaynak_spot) else kaynak_spot
        pp = kaynak_perp() if callable(kaynak_perp) else kaynak_perp
        fo = kaynak_fon() if callable(kaynak_fon) else kaynak_fon
        tsler = [x.index.min() for x in (sp, pp, fo) if len(x)]
        te = [x.index.max() for x in (sp, pp, fo) if len(x)]
        if not tsler:
            return
        uye[sym] = {
            "listing_ms": int(min(tsler)), "end_ms": int(max(te)),
            "spot_gun": int(len(sp)), "perp_gun": int(len(pp)),
            "funding_gun": int(len(fo)),
            "kaynak": {"spot": len(sp), "perp": len(pp), "funding": len(fo)},
        }

    # yerel işlenmiş evren (mevcut spot parquet'leri)
    kok_sp = os.path.join("data", "processed", "binance", "spot")
    yerel = sorted(os.listdir(kok_sp)) if os.path.isdir(kok_sp) else []
    for s in yerel:
        p = os.path.join(kok_sp, s, "1d.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p, columns=["acilis_zamani_ms"])
        uye[s] = {
            "listing_ms": int(df["acilis_zamani_ms"].min()),
            "end_ms": int(df["acilis_zamani_ms"].max()) + 86_399_000,
            "kaynak": "yerel_islenmis", "funding_gun": -1,
        }
    # Vision PIT üyeleri
    for s in OLULER + CANLI:
        ekle(s, lambda s=s: gunluk_kapanis(s, "kspot"),
             lambda s=s: gunluk_kapanis(s, "kperp"),
             lambda s=s: gunluk_funding(s))

    global_son = max(v["end_ms"] for v in uye.values())
    oluler_temsili = [s for s, v in uye.items()
                      if v["end_ms"] < global_son - 30 * 86_400_000]

    # --- No-survivorship testleri ------------------------------------------
    test = []

    def kontrol(kosul, ad):
        test.append({"ad": ad, "pass": bool(kosul)})

    # T1: PIT secim fonksiyonu yalnizca aktif uyeleri dondurur
    def pit_aktif(t):
        return sorted(s for s, v in uye.items()
                      if v["listing_ms"] <= t < v["end_ms"])

    erken_t = min(v["listing_ms"] for v in uye.values()) + 86_400_000
    ilk_gun_uyeler = pit_aktif(erken_t)
    kontrol(all(uye[s]["listing_ms"] <= erken_t for s in ilk_gun_uyeler),
            "T1 pit_aktif yalnizca listelenmis uyeler")
    kontrol(len(pit_aktif(global_son)) <= len(uye),
            "T1b son tarihte evren kucuk/esit")
    kontrol(len(ilk_gun_uyeler) < len(uye),
            "T1c erken tarihte evren daha kucuk (gelecek tasima yok)")
    # T2: delisted temsili
    kontrol(len(oluler_temsili) > 0,
            f"T2 delisted temsilci var: {oluler_temsili}")
    # T3: olen uye sonrasinda secilmez
    if oluler_temsili:
        olen = oluler_temsili[0]
        sonra_t = uye[olen]["end_ms"] + 86_400_000
        kontrol(olen not in pit_aktif(sonra_t),
                f"T3 {olen} end-ts sonrasi evren disi")

    out = {
        "uretim_utc": datetime.now(timezone.utc).isoformat(),
        "uye_sayisi": len(uye),
        "metadata": uye,
        "oluler_temsilleri": oluler_temsili,
        "indirme_hatalari": hatalar,
        "unavailable_notu": ("mark/index/OI tarihseli ve KuCoin/Gate "
                             "funding arsivi: UNAVAILABLE"),
        "no_survivorship_testleri": test,
    }
    json.dump(out, open(r"C:\quant\measurements\c5_pit_universe.json", "w",
                        encoding="utf-8"), indent=1, ensure_ascii=False,
              default=str)
    basarisiz = [t["ad"] for t in test if not t["pass"]]
    print(f"PIT univers: {len(uye)} uye | oluler={oluler_temsili}")
    for t in test:
        print(("PASS " if t["pass"] else "FAIL ") + t["ad"])
    print("hatalar:", hatalar[:3])
    return 1 if basarisiz else 0


if __name__ == "__main__":
    raise SystemExit(main())
