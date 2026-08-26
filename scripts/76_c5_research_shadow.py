"""V2 — CAMPAIGN-5 PART G: RESEARCH FORWARD SHADOW kolektörü (spec-uyumlu).

İki donmuş araştırma sözleşmesinin (`config/C5_CONTRACT_C2.yaml`,
`config/C5_CONTRACT_RM.yaml`) canlı gözlem modu. İkisi de
**NEEDS_MORE_EVIDENCE** statüsündedir; VALIDATED_FOR_SHADOW DEĞİLDİR.
Gerçek emir gönderme yolu YOKTUR (yalnızca public REST okuma + JSONL yazma).

2026-08-26 yeniden yazımı — düzeltilen sapmalar
-----------------------------------------------
R1  EVREN — İki kol da evreni SABİT KODLUYORDU (C2: 10 sembol, RM: 12 sembol).
    Sözleşmeler `universe_rule: point_in_time; listing<=t<end; >=180g gecmis`
    diyor. RM'in 12'lisi, hakemliğin 45 üyeli PIT havuzunun alfabetik başıydı
    (CHZ'de kesik). Artık evren `quant.v2.evren` üzerinden PIT havuzundan
    türetilir.

R2  C2 PENCERESİ — Sözleşme `pencere_gun_ortalama_funding: 14`, yani 14 GÜN.
    Kod `hist[-14:]` alıyordu: bu 14 funding OLAYIDIR, günde 3 olayla
    ~4,7 gün. (`limit=42` doğru çekilmiş, sonra yanlış dilimlenmişti.)
    Artık funding günlük toplanır ve son 14 GÜN kullanılır.

R3  RM SHORT KURALI — Sözleşme "short YALNIZCA gerçek perpetual+funding verisi
    olan varlıklarda" diyor. Kod bunu 4 elemanlı sabit kümeyle uyguluyordu ve
    o kümedeki SOL/XRP evrende bile yoktu; yani short kitabı yapısal olarak en
    fazla BTC/ETH olabiliyordu. Ölçüldü: gerçek shortable sayısı **37**.
    Artık borsanın kendi piyasa listesinden türetilir.

R4  YARIM MUM / SESSİZ DARALMA — Son günlük mum bugünün tamamlanmamış günüydü;
    fetch hataları yutuluyor, tek koruma sihirli bir taban sayıydı. Artık
    yalnızca kapanmış mumlar kullanılır ve eksik veri varsa gözlem
    `gecerli: false` yazılır (fail-closed), uydurulmaz.

R5  MIN-HOLD — C2 sözleşmesi `min_hold_gun: 7` ve "yalnızca çift değiştiğinde"
    diyor; kod her saat yeni çift yazıyordu. Artık tutma takvimi uygulanır.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone, timedelta

import numpy as np
import yaml

import ccxt

from quant.v2 import evidence as ev
from quant.v2 import evren as evn
from quant.v2.kilit import tek_ornek

KOK = r"C:\quant"
DIR = os.path.join(KOK, "measurements", "research_shadow")
STATE = os.path.join(DIR, "state.json")
C2_CONTRACT = os.path.join(KOK, "config", "C5_CONTRACT_C2.yaml")
RM_CONTRACT = os.path.join(KOK, "config", "C5_CONTRACT_RM.yaml")
GUN_MS = 86_400_000


def _oku(yol, varsayilan):
    try:
        return json.load(open(yol, encoding="utf-8"))
    except Exception:
        return varsayilan


def _yaz_state(state):
    os.makedirs(DIR, exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())


def yaz(klasor, ad, satir):
    ev.append_hashed(os.path.join(klasor, ad), satir)


def yaz_ve_kapat(klasor, ad, satir, state, anahtar):
    """Kanıt satırını yaz ve dedup kaydını AYNI ANDA kalıcılaştır.

    Eski sıralama: satır yazılıyor, `state` ise ancak `main()` sonunda diske
    iniyordu. Arada bir çöküş (ki bir kez fiilen yaşandı: bozuk YAML) dedup
    kaydını yok edip aynı slot için İKİNCİ bir satır yazdırıyordu. Zincir
    denetçisi bunu `duplicate id` olarak yakaladı.
    """
    yaz(klasor, ad, satir)
    state.setdefault("done", []).append(anahtar)
    _yaz_state(state)


def _spec(yol: str) -> dict:
    return yaml.safe_load(open(yol, encoding="utf-8"))


def _min_gecmis(sozlesme: dict, varsayilan: int = 180) -> int:
    m = re.search(r">=\s*(\d+)\s*g", sozlesme.get("universe_rule", ""))
    return int(m.group(1)) if m else varsayilan


# --------------------------------------------------------------------------
# C2 — çapraz varlık funding dispersiyonu
# --------------------------------------------------------------------------
def gunluk_funding(ex_p, sym_duz: str, gun: int) -> dict | None:
    """Son `gun` kapanmış günün GÜNLÜK TOPLAM funding'i (yarım gün hariç)."""
    bugun0 = evn.bugun_baslangic_ms()
    since = bugun0 - (gun + 10) * GUN_MS
    try:
        kayit = ex_p.fetch_funding_rate_history(symbol=sym_duz, since=since,
                                                limit=1000)
    except Exception:
        return None
    gunluk = {}
    for r in kayit:
        g = int(r["timestamp"]) // GUN_MS * GUN_MS
        if g < bugun0:
            gunluk[g] = gunluk.get(g, 0.0) + float(r["fundingRate"])
    return gunluk


def c2_gozlem(ex_p, slot, state) -> None:
    sz = _spec(C2_CONTRACT)
    pencere_gun = int(sz["signal"]["pencere_gun_ortalama_funding"])   # 14 GÜN
    min_hold = int(sz["signal"]["min_hold_gun"])
    min_gecmis = _min_gecmis(sz)

    duz = evn.aday_havuz("duz")
    perp = evn.perp_uygunluk(ex_p, duz)
    hedef = os.path.join(DIR, "c2")
    dosya = "c2_research_shadow.jsonl"
    ortak = {"schema": "c2_research_shadow_v2", "slot_utc": slot,
             "spec": {"contract_version": sz.get("contract_version"),
                      "pencere_gun": pencere_gun, "min_hold_gun": min_hold,
                      "min_gecmis_gun": min_gecmis},
             "aday_havuz_boyutu": len(duz),
             "mainnet_emir": False}

    if perp["hata"]:
        yaz_ve_kapat(hedef, dosya,
                     {**ortak, "gecerli": False, "neden": perp["hata"]},
                     state, "c2:" + slot)
        return

    shortable = set(perp["shortable"])
    ort_funding, dislanan, veri_hatasi = {}, {}, {}
    for s in duz:
        if s not in shortable:
            dislanan[s] = "perp_yok"
            continue
        g = gunluk_funding(ex_p, s, max(pencere_gun, min_gecmis))
        if g is None:
            veri_hatasi[s] = "funding gecmisi alinamadi"
            continue
        if len(g) < min_gecmis:
            dislanan[s] = f"yetersiz_funding_gecmisi({len(g)}g)"
            continue
        son = [g[k] for k in sorted(g)[-pencere_gun:]]
        if len(son) < pencere_gun:
            dislanan[s] = f"pencere_kisa({len(son)}g)"
            continue
        ort_funding[s] = float(np.mean(son))

    ortak.update({"uygun_evren_boyutu": len(ort_funding),
                  "uygun_evren": sorted(ort_funding),
                  "dislanan": dislanan, "veri_hatasi": veri_hatasi})

    if veri_hatasi or len(ort_funding) < 2:
        yaz_ve_kapat(hedef, dosya,
                     {**ortak, "gecerli": False,
                      "neden": ("veri hatasi: evren tam degil" if veri_hatasi
                                else "uygun evren 2'den kucuk")},
                     state, "c2:" + slot)
        return

    sirali = sorted(ort_funding.items(), key=lambda kv: kv[1])
    aday_uzun, aday_kisa = sirali[0][0], sirali[-1][0]

    # min-hold: çift yalnızca tutma süresi dolunca değişir (sözleşme rebalance)
    bugun = datetime.now(timezone.utc).date()
    son_deg = state.get("c2_cift_tarih")
    son_deg_d = datetime.strptime(son_deg, "%Y-%m-%d").date() if son_deg else None
    tutulan = state.get("c2_cift")
    sure_doldu = son_deg_d is None or \
        (bugun - son_deg_d) >= timedelta(days=min_hold)
    rebalans = False
    if tutulan is None or (sure_doldu and [aday_uzun, aday_kisa] != tutulan):
        tutulan = [aday_uzun, aday_kisa]
        state["c2_cift"] = tutulan
        state["c2_cift_tarih"] = bugun.isoformat()
        rebalans = True
    uzun, kisa = tutulan

    yaz(hedef, dosya, {
        **ortak, "gecerli": True, "rebalans": rebalans,
        "uzun_leg": uzun, "kisa_leg": kisa,
        "aday_uzun_leg": aday_uzun, "aday_kisa_leg": aday_kisa,
        "pencere_gun": pencere_gun,
        "uzun_ort_gunluk_funding": ort_funding.get(uzun),
        "kisa_ort_gunluk_funding": ort_funding.get(kisa),
        "dispersion_yillik_pct": round(
            (ort_funding[aday_kisa] - ort_funding[aday_uzun]) * 365 * 100, 2),
        "tum_ranks": [(s, round(f, 8)) for s, f in sirali],
        "hipotetik_maliyet_bacak_pct": 0.15,
        "statu": "C2 NEEDS_MORE_EVIDENCE (arastirma; gercek emir YOK)"})
    state.setdefault("done", []).append("c2:" + slot)
    _yaz_state(state)   # dedup kaydi ROW ile ayni anda kalici olmali


# --------------------------------------------------------------------------
# RM — rezidüel momentum (long/short, market-neutral)
# --------------------------------------------------------------------------
def rm_gozlem(ex_s, ex_p, slot, state) -> None:
    sz = _spec(RM_CONTRACT)
    beta_pencere = int(sz["signal"]["beta_pencere_gun"])
    L = int(sz["signal"]["momentum_L_birincil"])
    rebal = int(sz["signal"]["rebal_gun"])
    min_gecmis = _min_gecmis(sz)

    havuz = evn.aday_havuz("ccxt")
    U = evn.spot_uygunluk(ex_s, havuz, max(min_gecmis, beta_pencere + L + 5))
    hedef = os.path.join(DIR, "rm")
    dosya = "rm_research_shadow.jsonl"
    ortak = {"schema": "rm_research_shadow_v2", "slot_utc": slot,
             "spec": {"contract_version": sz.get("contract_version"),
                      "beta_pencere_gun": beta_pencere, "L": L,
                      "rebal_gun": rebal, "min_gecmis_gun": min_gecmis},
             "aday_havuz_boyutu": len(havuz),
             "uygun_evren_boyutu": len(U["uygun"]),
             "uygun_evren": U["uygun"],
             "dislanan": U["dislanan"], "veri_hatasi": U["veri_hatasi"],
             "mainnet_emir": False}

    if U["veri_hatasi"] or len(U["uygun"]) < 6:
        yaz_ve_kapat(hedef, dosya,
                     {**ortak, "gecerli": False,
                      "neden": ("veri hatasi: evren tam degil"
                                if U["veri_hatasi"]
                                else "uygun evren 6'dan kucuk")},
                     state, "rm:" + slot)
        return

    seri = {}
    for mkt, kl in U["kapanislar"].items():
        ts = [t for t, _ in kl]
        k = np.array([c for _, c in kl], dtype="float64")
        r = k[1:] / k[:-1] - 1.0
        seri[mkt] = dict(zip(ts[1:], r.tolist()))
    ortak_ts = set.intersection(*(set(v) for v in seri.values()))
    eksen = sorted(ortak_ts)[-(beta_pencere + L):]
    if len(eksen) < beta_pencere + L:
        yaz_ve_kapat(hedef, dosya,
                     {**ortak, "gecerli": False,
                      "neden": f"ortak takvim kisa ({len(eksen)}g)"},
                     state, "rm:" + slot)
        return

    R = {s: np.array([seri[s][t] for t in eksen]) for s in U["uygun"]}
    idx = np.mean(np.vstack([R[s] for s in U["uygun"]]), axis=0)

    puanlar, betalar = {}, {}
    for s, r in R.items():
        x = idx[-beta_pencere:]
        vx = float(np.var(x))
        b = float(np.cov(r[-beta_pencere:], x)[0, 1] / vx) if vx > 0 else 0.0
        betalar[s] = b
        puanlar[s] = float(np.sum(r[-L:] - b * idx[-L:]))

    # Sözleşme: short YALNIZCA gerçek perp+funding olan varlıklarda.
    duz_map = {s: s.split("/")[0] + "USDT" for s in U["uygun"]}
    perp = evn.perp_uygunluk(ex_p, sorted(duz_map.values()))
    if perp["hata"]:
        yaz_ve_kapat(hedef, dosya,
                     {**ortak, "gecerli": False, "neden": perp["hata"]},
                     state, "rm:" + slot)
        return
    perp_set = set(perp["shortable"])
    shortable = {m for m, d in duz_map.items() if d in perp_set}

    sirali = sorted(puanlar.items(), key=lambda kv: kv[1])
    longs = [s for s, _ in reversed(sirali[-3:])]
    shorts = [s for s, _ in sirali if s in shortable][:3]

    bugun = datetime.now(timezone.utc).date()
    son_reb = state.get("rm_rebalans_tarih")
    son_reb_d = datetime.strptime(son_reb, "%Y-%m-%d").date() if son_reb else None
    rebalans = son_reb_d is None or (bugun - son_reb_d) >= timedelta(days=rebal)
    if rebalans:
        state["rm_kitap"] = {"long": longs, "short": shorts}
        state["rm_rebalans_tarih"] = bugun.isoformat()
    kitap = state.get("rm_kitap") or {"long": longs, "short": shorts}

    yaz(hedef, dosya, {
        **ortak, "gecerli": True, "rebalans": rebalans,
        "long_book": kitap["long"], "short_book": kitap["short"],
        "anlik_long": longs, "anlik_short": shorts,
        "shortable_sayisi": len(shortable),
        "puanlar": {s: round(v, 6) for s, v in puanlar.items()},
        "betalar": {s: round(b, 3) for s, b in betalar.items()},
        "not": "short yalnizca gercek perp+funding olan varliklarda",
        "statu": "RM NEEDS_MORE_EVIDENCE (arastirma; gercek emir YOK)"})
    state.setdefault("done", []).append("rm:" + slot)
    _yaz_state(state)


def main() -> int:
    # bkz. 108: kontrol-et/kullan yarisi -> cift kayit
    with tek_ornek("kolektor_research") as aldim:
        if not aldim:
            print("baska bir ornek calisiyor (research); atlandi")
            return 0
        return _kosu()


def _kosu() -> int:
    os.makedirs(DIR, exist_ok=True)
    now = datetime.now(timezone.utc)
    slot = now.strftime("%Y-%m-%dT%H")
    state = _oku(STATE, {})
    yapilan = state.get("done", [])
    if "c2:" + slot in yapilan and "rm:" + slot in yapilan:
        print("bu slot zaten yazildi:", slot)
        return 0

    ex_s = ccxt.binance({"enableRateLimit": True})
    ex_p = ccxt.binanceusdm({"enableRateLimit": True})
    if "c2:" + slot not in yapilan:
        c2_gozlem(ex_p, slot, state)
    if "rm:" + slot not in yapilan:
        rm_gozlem(ex_s, ex_p, slot, state)

    state["son_kosultma_utc"] = now.isoformat()
    state["done"] = state.get("done", [])[-500:]
    _yaz_state(state)
    print("research-shadow yazildi:", slot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
