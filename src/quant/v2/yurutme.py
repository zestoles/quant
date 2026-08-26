"""V2 — Yürütme kanıtı okuyucu: kapıların fill-gerektiren eşikleri için.

Donmuş kapıların bir kısmı **gerçek fill** ister ve shadow modu bunları
üretemez:

* `cost_calibration_max_mult_of_base` / `realized_cost_max_mult_of_base`
* `recon_tol_per_event_frac` / `recon_abs_error_tol_per_event`
* `max_model_vs_forward_deviation_pp` (kısmen)

Bu modül `measurements/testnet_mirror/execution_ledger.jsonl`'i okuyup
hangilerinin FİİLEN ölçülebildiğini söyler. Ölçülemeyeni "ölçüldü" saymaz.

Testnet'in yapısal sınırı
-------------------------
Binance testnet **komisyon almaz** (her işlemde `fee.cost = 0`), oysa donmuş
maliyet modeli bacak başına %0.10 taker + %0.05 kayma varsayar. Yani testnet
maliyetin yalnızca **kayma yarısını** ölçebilir. Ham testnet maliyetini tabanla
kıyaslamak "maliyet modelden 160 kat ucuz" gibi sahte bir sonuç verir ve eşiği
haksız geçirirdi. Bu yüzden kolektör `komisyon_temsili` bayrağını yazar ve
burada ona bakılır.
"""

from __future__ import annotations

import json
import os

LEDGER = os.path.join(r"C:\quant", "measurements", "testnet_mirror",
                      "execution_ledger.jsonl")


def _satirlar(yol: str = LEDGER) -> list[dict]:
    if not os.path.exists(yol):
        return []
    out = []
    for satir in open(yol, encoding="utf-8"):
        s = satir.strip()
        if not s:
            continue
        try:
            out.append(json.loads(s))
        except Exception:
            continue
    return out


def maliyet_kalibrasyonu(yol: str = LEDGER) -> dict:
    """Gerçek fill'lerden tur maliyeti kalibrasyonu.

    `gecerli` yalnızca borsa FİİLEN komisyon kestiyse True olur.
    """
    problar = [o for o in _satirlar(yol)
               if o.get("schema") == "cost_probe_v1" and o.get("gecerli")]
    if not problar:
        return {"gecerli": False, "olcum_sayisi": 0,
                "neden": "gecerli maliyet probu yok"}
    temsili = [o for o in problar if o.get("komisyon_temsili") is True]
    son = problar[-1]
    ort_mult = sum(o.get("maliyet_mult_taban") or 0
                   for o in problar) / len(problar)
    return {
        "gecerli": bool(temsili),
        "olcum_sayisi": len(problar),
        "komisyonlu_olcum_sayisi": len(temsili),
        "ortalama_maliyet_mult_taban": round(ort_mult, 3),
        "son_olculen_kayma_tur_pct": son.get("olculen_kayma_tur_pct"),
        "son_model_esdeger_tur_pct": son.get("model_esdeger_tur_maliyet_pct"),
        "neden": (None if temsili else
                  "borsa komisyon kesmiyor (testnet); maliyetin komisyon "
                  "yarisi OLCULEMEDI, yalnizca kayma olculdu"),
    }


def mutabakat(yol: str = LEDGER) -> dict:
    """Uzlaştırma kayıtlarından fill sapması.

    Uzlaştırma satırları append-only'dir (geçmiş ASLA değiştirilmez); her satır
    `ref_intent_id` ile ilgili emre atıfta bulunur.
    """
    recon = [o for o in _satirlar(yol) if o.get("schema") == "recon_v1"]
    if not recon:
        return {"gecerli": False, "olay": 0, "neden": "uzlastirma kaydi yok"}
    sapmalar = [abs(o["sapma_bps"]) for o in recon
                if o.get("sapma_bps") is not None]
    return {
        "gecerli": bool(sapmalar),
        "olay": len(recon),
        "sapma_olcumu": len(sapmalar),
        "maks_sapma_bps": max(sapmalar) if sapmalar else None,
        "maks_sapma_frac": (max(sapmalar) / 10_000.0) if sapmalar else None,
        "eslesmeyen": sum(1 for o in recon
                          if o.get("reconciliation") != "MATCHED"),
        "neden": None if sapmalar else "sapma hesaplanabilen kayit yok",
    }


def durum(yol: str = LEDGER) -> dict:
    """Kapıların kullanacağı özet."""
    mk = maliyet_kalibrasyonu(yol)
    mu = mutabakat(yol)
    return {"maliyet": mk, "mutabakat": mu,
            "ledger_satir": len(_satirlar(yol))}
