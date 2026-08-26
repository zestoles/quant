"""V2 — S2/S6/S7 DÜZELTMESİ: momentum forward kolektörü (iki motor, tek kod).

Neden yeniden yazıldı
---------------------
Eski kolektörler (`85_c7_shadow.py` plain, `80_c6_shadow.py` rezidüel) birbirinin
kopyasıydı ve donmuş spec'lerden üç noktada sapıyordu. Sapmalar kanıt zincirine
sessizce yazılıyordu:

S2  EVREN — Sözleşme `universe_rule: point_in_time; listing<=t<end; >=180g
    gecmis` diyor; hakemlik (`83_c7_adjudicate` / `79_c6_adjudicate` ->
    `75_c5_adjudicate.yukle_pit`) **45 üyeli PIT havuzu** üzerinde yapıldı
    (`measurements/c5_pit_universe.json`). Kolektörler ise 12 sembolü SABİT
    KODLUYORDU ve bu 12, 45'lik listenin alfabetik başıdır — CHZ'de kesilmiştir.
    "45 içinden top-3" ile "12 içinden top-3" aynı strateji değildir.

S6  YARIM MUM — `fetch_ohlcv("1d", limit=120)` son mumu BUGÜNÜN tamamlanmamış
    günüdür. Backtest `penc = range(t-L, t)` ile yalnızca KAPANMIŞ günleri
    kullanır. Kolektörler saatlik koştuğu için skor gün içinde sürükleniyordu.

S7  SESSİZ DARALMA — fetch hatası `except Exception: continue` ile yutuluyor,
    tek koruma `len(R) < 6` idi. Daralmış evrenle yazılan satır zincirde tam
    evrenle yazılandan ayırt edilemiyordu (K1 ihlali).

Kopyala-yapıştır bu sapmaların KÖK NEDENİYDİ: iki kolektör ayrı ayrı sürüklendi.
Bu dosya ikisini tek kod yolunda birleştirir; motorlar yalnızca SKOR
fonksiyonunda ayrışır.

Kurallar
--------
* Parametreler SABİT KODLANMAZ. `top_n` ve varlık tavanı, doğrulanmış koşuyu
  fiilen üreten `79_c6_adjudicate.py`'den (TOP_N / CAP_W) okunur; sözleşmede de
  yazılıysa ÇAPRAZ DOĞRULANIR ve uyuşmazlıkta satır yazılmaz (fail-closed).
* Ağırlıklandırma `79.ha_kosu` ile birebir: açgözlü tavan doldurma
  (0.35 / 0.35 / 0.30), eşit ağırlık DEĞİL.
* Yalnızca KAPANMIŞ günlük mumlar.
* Ölçemediğinde satır UYDURMAZ: `gecerli: false` + gerekçe. Zincir sürekli
  kalır, boşluk görünür olur.
* Kitap yalnızca `rebal_gun`'de değişir; saatlik satır bir GÖZLEMDİR.

Gerçek emir YOKTUR. `mainnet_emir: false` her satırda.

Kullanım:  python 108_momentum_forward_kolektor.py [c7plain|c6resid]
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta

import numpy as np
import yaml

import ccxt

from quant.v2 import evidence as ev
from quant.v2 import evren as evn
from quant.v2.kilit import tek_ornek

KOK = r"C:\quant"
PIT = os.path.join(KOK, "measurements", "c5_pit_universe.json")
ADJ79 = os.path.join(KOK, "scripts", "79_c6_adjudicate.py")

MOTORLAR = {
    "c7plain": {
        "contract": os.path.join(KOK, "config", "C7_CONTRACT_PLAIN.yaml"),
        "dizin": os.path.join(KOK, "measurements", "research_shadow", "c7plain"),
        "dosya": "c7plain_shadow.jsonl",
        "schema": "c7plain_shadow_v2",
        "reziduel": False,
        "statu": "PLAIN VALIDATED_FOR_SHADOW (gercek emir YOK)",
    },
    "c6resid": {
        "contract": os.path.join(KOK, "config", "C6_CONTRACT_HA.yaml"),
        "dizin": os.path.join(KOK, "measurements", "research_shadow", "c6a"),
        "dosya": "c6a_shadow.jsonl",
        "schema": "c6a_shadow_v2",
        "reziduel": True,
        "statu": "RESIDUAL NEEDS_MORE_EVIDENCE (arastirma; gercek emir YOK)",
    },
}


def _mod(yol: str, ad: str):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def spec_yukle(motor: dict) -> dict:
    """Donmuş sözleşme + doğrulanmış hakem kodundan parametreler.

    `TOP_N` / `CAP_W` doğrulanmış sonuçları fiilen üreten 79'dan gelir. C7
    sözleşmesi bunları ayrıca yazdığı için çapraz doğrulanır; uyuşmazlık bir
    HATADIR ve gözlem yazılmaz.
    """
    k79 = _mod(ADJ79, "k79_spec")
    c = yaml.safe_load(open(motor["contract"], encoding="utf-8"))
    s = c.get("signal", {})

    m = re.search(r">=\s*(\d+)\s*g", c.get("universe_rule", ""))
    if not m:
        raise ValueError("universe_rule içinde '>=Ng gecmis' bulunamadı")

    sp = {
        "contract_version": c.get("contract_version"),
        "L": int(s.get("lookback_gun", s.get("reziduel_L"))),
        "rebal": int(s["rebal_gun"]),
        "beta_pencere": int(s.get("beta_pencere_gun", 90)),
        "min_gecmis_gun": int(m.group(1)),
        "top_n": int(k79.TOP_N),
        "cap": float(k79.CAP_W),
        "agirlik_kurali": "acgozlu tavan doldurma (79.ha_kosu ile birebir)",
        "capraz_dogrulama": [],
    }
    if "top_n" in s:
        sp["capraz_dogrulama"].append(
            ("top_n", int(s["top_n"]), sp["top_n"]))
    if "agirlik_cap_varlik" in s:
        sp["capraz_dogrulama"].append(
            ("cap", float(s["agirlik_cap_varlik"]), sp["cap"]))
    sp["capraz_uyusmazlik"] = [a for a, b, d in sp["capraz_dogrulama"]
                               if b != d]
    return sp


# aday_havuz / bugun_baslangic_ms / kapali_gunluk buradan KALDIRILDI:
# ayni yardimcilarin 76'daki kopyalari ile ayrisma riski vardi. Tek kaynak:
# src/quant/v2/evren.py
def aday_havuz() -> list[str]:
    """Hakemliğin PIT havuzu (ccxt biçiminde)."""
    return evn.aday_havuz("ccxt")


kapali_gunluk = evn.kapali_gunluk


def agirlik_ver(secim: list[str], cap: float) -> dict[str, float]:
    """79.ha_kosu ile birebir: açgözlü tavan doldurma, eşit ağırlık DEĞİL.

    top_n=3, cap=0.35 icin -> 0.35 / 0.35 / 0.30 (toplam 1.0).
    """
    w, kalan = {}, 1.0
    for s in secim:
        wi = min(cap, kalan)
        w[s] = round(wi, 6)
        kalan -= wi
    return w


def main(argv: list[str]) -> int:
    ad = argv[1] if len(argv) > 1 else "c7plain"
    if ad not in MOTORLAR:
        print("bilinmeyen motor:", ad, "->", list(MOTORLAR))
        return 2
    # Slot tekillestirmesi kontrol-et/kullan yarisina acikti: zamanlanmis
    # gorev ile elle/DR kosusu ayni anda "slot yazilmamis" gorup iki satir
    # yazabiliyordu (fiilen yasandi). Kilit bunu kapatir.
    with tek_ornek(f"kolektor_{ad}") as aldim:
        if not aldim:
            print(f"baska bir ornek calisiyor ({ad}); atlandi")
            return 0
        return _kosu(ad)


def _kosu(ad: str) -> int:
    motor = MOTORLAR[ad]
    jsonl = os.path.join(motor["dizin"], motor["dosya"])
    durum_yolu = os.path.join(motor["dizin"], "state.json")

    now = datetime.now(timezone.utc)
    slot = now.strftime("%Y-%m-%dT%H")
    state = json.load(open(durum_yolu, encoding="utf-8")) \
        if os.path.exists(durum_yolu) else {}
    if slot in state.get("done", []):
        print("slot zaten:", slot)
        return 0

    def yaz(satir):
        ev.append_hashed(jsonl, satir)

    spec = spec_yukle(motor)
    havuz = aday_havuz()
    ortak_kok = {"schema": motor["schema"], "slot_utc": slot, "motor": ad,
                 "spec": spec, "mainnet_emir": False}

    if spec["capraz_uyusmazlik"]:
        yaz({**ortak_kok, "gecerli": False,
             "neden": f"spec capraz uyusmazlik: {spec['capraz_uyusmazlik']}"})
        _state_kapat(state, slot, now, durum_yolu)
        print("GECERSIZ: spec capraz uyusmazlik", spec["capraz_uyusmazlik"])
        return 0

    ex = ccxt.binance({"enableRateLimit": True})
    try:
        piyasalar = ex.load_markets()
    except Exception as e:
        yaz({**ortak_kok, "gecerli": False,
             "neden": f"load_markets: {type(e).__name__}"})
        _state_kapat(state, slot, now, durum_yolu)
        print("GECERSIZ: load_markets basarisiz")
        return 0

    # --- point-in-time uygunluk + kapanmış seriler -----------------------
    gerekli = spec["beta_pencere"] + spec["L"] + 5
    uygun, dislanan, veri_hatasi = [], {}, {}
    seri_getiri: dict[str, dict[int, float]] = {}
    son_kapali = None
    for mkt in havuz:
        p = piyasalar.get(mkt)
        if p is None or not p.get("active", False) or not p.get("spot", False):
            # Delist/pasif: forward'da bu sembol FİİLEN işlem görmez. Bu,
            # point-in-time kuralının doğru uygulanmasıdır (uydurma yok).
            dislanan[mkt] = "listede_yok_veya_pasif"
            continue
        mumlar, hata = None, None
        for _ in range(2):
            try:
                mumlar = kapali_gunluk(ex, mkt)
                break
            except Exception as e:
                hata = f"{type(e).__name__}: {str(e)[:60]}"
        if mumlar is None:
            veri_hatasi[mkt] = hata
            continue
        if len(mumlar) < max(spec["min_gecmis_gun"], gerekli):
            dislanan[mkt] = f"yetersiz_gecmis({len(mumlar)}g)"
            continue
        ts = [int(c[0]) for c in mumlar]
        k = np.array([float(c[4]) for c in mumlar])
        r = k[1:] / k[:-1] - 1.0
        seri_getiri[mkt] = dict(zip(ts[1:], r.tolist()))
        uygun.append(mkt)
        son_kapali = max(son_kapali or 0, ts[-1])

    ortak = {**ortak_kok,
             "aday_havuz_boyutu": len(havuz),
             "uygun_evren_boyutu": len(uygun),
             "uygun_evren": uygun,
             "dislanan": dislanan,
             "veri_hatasi": veri_hatasi,
             "son_kapali_gun_utc": (
                 datetime.fromtimestamp(son_kapali / 1000,
                                        timezone.utc).isoformat()
                 if son_kapali else None)}

    # --- fail-closed: eksik veri varsa gözlem GEÇERLİ SAYILMAZ -----------
    if veri_hatasi or len(uygun) < spec["top_n"]:
        yaz({**ortak, "gecerli": False,
             "neden": ("veri hatasi: eksik sembol -> evren tam degil"
                       if veri_hatasi else "uygun evren top_n'den kucuk")})
        _state_kapat(state, slot, now, durum_yolu)
        print("GECERSIZ:", len(veri_hatasi), "veri hatasi; uygun=", len(uygun))
        return 0

    # --- ortak zaman ekseni (kesişim), en yeni önce ----------------------
    ortak_ts = set.intersection(*(set(seri_getiri[s]) for s in uygun))
    eksen = sorted(ortak_ts)[-(spec["beta_pencere"] + spec["L"]):]
    if len(eksen) < spec["beta_pencere"] + spec["L"]:
        yaz({**ortak, "gecerli": False,
             "neden": f"ortak takvim kisa: {len(eksen)} gun"})
        _state_kapat(state, slot, now, durum_yolu)
        print("GECERSIZ: ortak takvim kisa", len(eksen))
        return 0

    R = {s: np.array([seri_getiri[s][t] for t in eksen]) for s in uygun}
    idx_r = np.mean(np.vstack([R[s] for s in uygun]), axis=0)

    # --- skor: yalnızca KAPANMIŞ günler ----------------------------------
    L = spec["L"]
    puanlar = {}
    for s in uygun:
        if motor["reziduel"]:
            x = idx_r[-spec["beta_pencere"]:]
            y = R[s][-spec["beta_pencere"]:]
            vx = float(np.var(x))
            b = float(np.cov(y, x)[0, 1] / vx) if vx > 0 else 0.0
            puanlar[s] = float(np.sum(R[s][-L:] - b * idx_r[-L:]))
        else:
            puanlar[s] = float(np.sum(R[s][-L:]))

    anlik = [s for s, _ in sorted(puanlar.items(), key=lambda kv: kv[1],
                                  reverse=True)[:spec["top_n"]]]

    # --- rebalans takvimi: kitap yalnızca rebal_gun'de değişir -----------
    bugun = now.date()
    son_reb = state.get("rebalans_gunu")
    son_reb_d = (datetime.strptime(son_reb, "%Y-%m-%d").date()
                 if son_reb else None)
    rebalans = (son_reb_d is None or
                (bugun - son_reb_d) >= timedelta(days=spec["rebal"]))
    kitap = anlik if rebalans else (state.get("kitap") or anlik)
    if rebalans:
        state["rebalans_gunu"] = bugun.isoformat()
        state["kitap"] = kitap

    yaz({**ortak,
         "gecerli": True,
         "rebalans": rebalans,
         "long_book_capped_equal": kitap,
         "anlik_siralama_top_n": anlik,
         "agirliklar": agirlik_ver(kitap, spec["cap"]),
         "agirlik_varlik_basi_ust_sinir": spec["cap"],
         "puanlar": {s: round(v, 6) for s, v in puanlar.items()},
         "statu": motor["statu"]})
    _state_kapat(state, slot, now, durum_yolu)
    print(f"{ad} v2 yazildi: {slot} evren={len(uygun)}/{len(havuz)} "
          f"rebalans={rebalans} kitap={kitap}")
    return 0


def _state_kapat(state: dict, slot: str, now: datetime, yol: str) -> None:
    state.setdefault("done", []).append(slot)
    state["done"] = state["done"][-500:]
    state["son_utc"] = now.isoformat()
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
