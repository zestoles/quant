"""Faz 5 — kâğıt ticareti motoru (sanal portföy).

`docs/PROJE_KURALLARI.md` §3.8 (2026-08-22): dört ailenin kapanışından
sonra, gerçek para HİÇ girmeden, mevcut stratejilerin sabit noktalarını
ileriye dönük izleme kararı. Repo kilidi (§6.1) aşılmaz:

  * Burada parametre ARAMASI yoktur. İzlenen her portföy, MEVCUT tanımlı
    ızgaralardan önceden sabitlenmiş tek bir noktadır (`config/config.yaml`
    `faz5:` bölümü); izleme sırasında değiştirilemez (K9).
  * Karşılaştırma tabanı K8'dir: aynı sembol/zaman diliminin al-tut'u.
  * GERÇEK PARA YOKTUR ve bu modülle MÜMKÜN DEĞİLDİR: yalnızca sanal hesap
    tutar, borsaya bağlanmaz, API anahtarı istemez.

SÖZLEŞME (nedensellik):
  * `karar[t]` — t barının kapanışında bilinen hedef pozisyon (0/1).
    Strateji katmanının `durum()` çıktısına denktir; nedenselliği K6
    testleri garanti eder (`20_strateji_sozlesme_testi.py`).
  * Emir bir SONRAKİ barın AÇILIŞINDA icra edilir; bu tek gecikme köprüsü
    `isle()` içindeki bekleyen hedef mekanizmasıdır ve başka hiçbir yerde
    kaydırma yapılmaz (S13 dersi: tek geçiş noktası).
  * Ücret iki yönde taker'dır: AL'da miktar = nakit/(fiyat*(1+u)),
    SAT'ta hâsıla = miktar*fiyat*(1-u). S19'un dersi gereği pozisyon,
    fiyat hareketiyle fiilen çarpılır — ayrı bir "maliyet uygulama"
    katmanı YOKTUR.

TOLERANS (TK-1 — bu makine medyan 4,32 saatte uyarısız ölüyor):
  * Durum dosyası ATOMİK yazılır (`provenance.atomik_yaz`): süreç öldürülse
    bile diskte ya eski ya yeni TAM durum bulunur.
  * Her işlenen bar su izini (`son_islenmis_zaman_ms`) ilerletir; yeniden
    başlatma aynı barları TEKRAR İŞLEMEZ — idempotent.
  * Olaylar append-only JSONL'e fsync'le yazılır (`kayit.JsonlKaydedici`).
    Yazım SIRASI: önce durum dosyası, sonra olay günlüğü. İkisi arasında
    ölünce olay satırları eksik kalabilir ama durum ASLA bozulmaz;
    eksik olay, çift sayılmış olaydan iyidir.

VARSAYIM (belgelenmiştir): Binance Vision arşivleri yalnızca TAMAMLANMIŞ
mumları içerir (aylık zip tam aylar; günlük tamamlayıcı geçen günün
dosyasıdır). Bu yüzden serideki her bar kapanmış sayılır.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from quant import provenance


# ---------------------------------------------------------------------------
#  Durum
# ---------------------------------------------------------------------------

def yeni_durum(ad: str, baslangic_nakit: float) -> dict[str, Any]:
    """Boş bir sanal portföy durumu."""
    return {
        "ad": ad,
        "nakit": float(baslangic_nakit),
        "miktar": 0.0,
        "pozisyon": 0,
        "bekleyen_hedef": None,
        "son_islenmis_zaman_ms": None,
        "islem_sayisi": 0,
        "toplam_ucret": 0.0,
        "son_equity": float(baslangic_nakit),
    }


def _alis(durum: dict[str, Any], fiyat: float, ucret_orani: float) -> dict[str, Any]:
    """Nakidin tamamıyla alım. Pozisyon sözleşmesi: ya hep ya hiç (0/1)."""
    miktari = durum["nakit"] / (fiyat * (1.0 + ucret_orani))
    ucret = durum["nakit"] - miktari * fiyat
    olay = {
        "tur": "emir",
        "yon": "AL",
        "fiyat": fiyat,
        "miktar": miktari,
        "ucret": ucret,
        "nakit_sonra": 0.0,
    }
    durum["miktar"] = miktari
    durum["nakit"] = 0.0
    durum["pozisyon"] = 1
    durum["islem_sayisi"] += 1
    durum["toplam_ucret"] += ucret
    return olay


def _satis(durum: dict[str, Any], fiyat: float, ucret_orani: float) -> dict[str, Any]:
    """Varlığın tamamının satımı."""
    brut = durum["miktar"] * fiyat
    hasila = brut * (1.0 - ucret_orani)
    ucret = brut - hasila
    olay = {
        "tur": "emir",
        "yon": "SAT",
        "fiyat": fiyat,
        "miktar": durum["miktar"],
        "hasila": hasila,
        "ucret": ucret,
        "nakit_sonra": hasila,
    }
    durum["nakit"] = hasila
    durum["miktar"] = 0.0
    durum["pozisyon"] = 0
    durum["islem_sayisi"] += 1
    durum["toplam_ucret"] += ucret
    return olay


def islem(durum: dict[str, Any], zaman_ms: np.ndarray, acilis: np.ndarray,
          kapanis: np.ndarray, kararlar: np.ndarray,
          ucret_orani: float,
          *, equity_izi: list | None = None) -> list[dict[str, Any]]:
    """Yeni barları işler; ürettiği olayları döndürür. Durumu yerinde günceller.

    `kararlar[j]`: j barının kapanışında alınan karar (0.0 / 1.0). Bar j'nin
    açılışında, BİR ÖNCEKİ barın kapanışında verilen emir icra edilir.

    `equity_izi`: verilirse her barın kapanış işareti buraya eklenir
    (simülasyon raporlaması içindir; döngü çalıştırıcısı kullanmaz).
    """
    n = len(kararlar)
    if not (len(zaman_ms) == len(acilis) == len(kapanis) == n):
        raise ValueError(
            f"Bar dizilerinin uzunlukları eşit değil: zaman={len(zaman_ms)} "
            f"açılış={len(acilis)} kapanış={len(kapanis)} karar={n}")

    karar = np.asarray(kararlar, dtype="float64")
    if karar.size and np.any(~np.isin(karar, (0.0, 1.0))):
        # NaN sessizce yayılır ve sahte emir üretir — reddedilir (K1).
        raise ValueError("Karar dizisi 0/1 dışında veya NaN değer içeriyor")

    olaylar: list[dict[str, Any]] = []
    for j in range(n):
        # 1. Bekleyen emri BU barın açılışında icra et.
        bekleyen = durum.get("bekleyen_hedef")
        if bekleyen is not None and int(bekleyen) != durum["pozisyon"]:
            fiyat = float(acilis[j])
            if int(bekleyen) == 1:
                o = _alis(durum, fiyat, ucret_orani)
            else:
                o = _satis(durum, fiyat, ucret_orani)
            o["zaman_ms"] = int(zaman_ms[j])
            o["emir_noktasi"] = "acilis"
            olaylar.append(o)
        elif bekleyen is not None:
            # Bekleyen hedef zaten tutulan pozisyona eşitse sessizce temizlenir.
            durum["bekleyen_hedef"] = None

        # 2. Bu barın kapanışındaki karar → sonraki açılış için bekle.
        k = int(karar[j])
        durum["bekleyen_hedef"] = None if k == durum["pozisyon"] else k

        # 3. Su izi + kapanış işareti.
        durum["son_islenmis_zaman_ms"] = int(zaman_ms[j])
        durum["son_equity"] = durum["nakit"] + durum["miktar"] * float(kapanis[j])
        if equity_izi is not None:
            equity_izi.append(durum["son_equity"])
    return olaylar


# ---------------------------------------------------------------------------
#  Kalıcılık — atomik yazım, idempotent devam
# ---------------------------------------------------------------------------

def durum_yaz(yol: str | Path, durum: dict[str, Any]) -> None:
    provenance.atomik_yaz(yol, json.dumps(durum, ensure_ascii=False, indent=1).encode("utf-8"))


def durum_oku(yol: str | Path) -> dict[str, Any] | None:
    p = Path(yol)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def anlik_gorunum(durum: dict[str, Any], son_kapanis: float) -> dict[str, Any]:
    """Raporlama için anlık görüntü (durumu değiştirmez)."""
    equity = durum["nakit"] + durum["miktar"] * son_kapanis
    return {
        "pozisyon": durum["pozisyon"],
        "nakit": durum["nakit"],
        "miktar": durum["miktar"],
        "equity": equity,
        "islem_sayisi": durum["islem_sayisi"],
        "toplam_ucret": durum["toplam_ucret"],
        "son_islenmis_zaman_ms": durum["son_islenmis_zaman_ms"],
    }
