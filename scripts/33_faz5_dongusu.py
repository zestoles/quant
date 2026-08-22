"""Faz 5 — kâğıt ticaret döngüsü (yakalama çalıştırıcısı).

Her çalıştırmada yapılandırmadaki her portföy için:
  1. Kanonik parquet yüklenir (`veri_erisimi.yukle` — kapsam denetimli).
  2. Karar serisi hesaplanır (göstergeler TÜM geçmişle ısınır; bu meşrudur,
     canlı bir yatırımcının da geçmişi vardır ve karar nedenseldir).
  3. Son işlenen bardan itibaren YENİ barlar sanal motorla işlenir.
  4. Durum ATOMİK kaydedilir, olaylar JSONL'e fsync'le yazılır.

Tekrar çağrılması idempotenttir; süreç öldürülürse kaldığı yerden devam
eder (TK-1). Resident daemon DEĞİLDİR: tasarım "kısa çalıştır + zamanlanmış
görev" modelidir, çünkü makine medyan 4,32 saatte uyarısız kapanıyor.
`--dongue` bayrağı sürekli döngü açar ama önerilmez.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\33_faz5_dongusu.py            # tek tur
    .venv\\Scripts\\python.exe scripts\\33_faz5_dongusu.py --dongue   # döngü (önerilmez)

Karar kaydı: docs/PROJE_KURALLARI.md §3.8 · repo kilidi §6.1 aşılır değil.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone
from typing import Any

import numpy as np

from quant import config as konfig
from quant import kayit
from quant import logging_setup
from quant.faz5 import motor
from quant.provenance import simdi_utc
from quant.strateji.aileler import trend_takibi
from quant.arastirma import veri_erisimi


def _utc_iso(ms: int | None) -> str | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _baslangic_ms(tarih_utc: str) -> int:
    dt = datetime.strptime(tarih_utc, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def strateji_coz(p_cfg: dict[str, Any]) -> tuple[Any, dict[str, Any] | None]:
    """Portföy yapılandırmasını strateji nesnesine çözer ve parametreleri
    BAŞLANGIÇTA doğrular (bilinmeyen/ızgara dışı parametre burada ölür)."""
    tip = p_cfg["tip"]
    if tip == "al_tut":
        return None, None
    if tip != "strateji":
        raise ValueError(f"Bilinmeyen portföy tipi: {tip!r} ({p_cfg['ad']})")
    if p_cfg["aile"] != "trend_takibi":
        # Yeni aile eklemek YENİ bir karardır (§3.8) — sessizce açılmaz.
        raise ValueError(
            f"'{p_cfg['ad']}': aile {p_cfg['aile']!r} §3.8 kapsamında tanımlı değil")
    s = trend_takibi.varyant(p_cfg["varyant"])
    params = dict(p_cfg["parametreler"])
    s.uzay.dogrula(params)          # K1: bilinmeyen/dış değer → hata, sessizlik yok
    return s, params


def _portfoy_islet(cfg: konfig.Config, f5: dict[str, Any], p_cfg: dict[str, Any],
                   kayitci: kayit.JsonlKaydedici, log) -> dict[str, Any]:
    ad = p_cfg["ad"]
    seri = veri_erisimi.yukle(p_cfg["sembol"], p_cfg["zaman_dilimi"],
                              kaynak=f5["kaynak"], piyasa=f5["piyasa"])
    strateji, params = strateji_coz(p_cfg)

    karar_full = np.ones(len(seri), dtype="float64") if strateji is None \
        else np.asarray(strateji.durum(seri, params), dtype="float64")

    bas_ms = _baslangic_ms(f5["tur_baslangici_utc"])
    maske = seri.zaman_ms >= bas_ms
    z = seri.zaman_ms[maske]
    if z.size == 0:
        raise ValueError(f"'{ad}': tur başlangıcından ({f5['tur_baslangici_utc']}) "
                         "itibaren hiç kapalı mum yok — önce veriyi tazeleyin "
                         "(scripts/09_veri_indir.py + scripts/11_parquet_donustur.py)")

    durum_yolu = cfg.yol("olcumler") / "faz5" / "portfoy" / f"{ad}.json"
    durum = motor.durum_oku(durum_yolu)
    yeni_mi = durum is None
    if yeni_mi:
        durum = motor.yeni_durum(ad, f5["sanal_sermaye_usdt"])

    wm = durum.get("son_islenmis_zaman_ms")
    if wm is not None:
        m2 = z > wm
        z, a, k, kar = z[m2], seri.acilis[maske][m2], seri.kapanis[maske][m2], karar_full[maske][m2]
    else:
        a, k, kar = seri.acilis[maske], seri.kapanis[maske], karar_full[maske]

    islenen = len(z)
    olaylar: list[dict[str, Any]] = []
    if islenen:
        # SIRA KRİTİK (motor dokümanı): önce atomik durum, sonra olay günlüğü.
        olaylar = motor.islem(durum, z, a, k, kar, float(f5["taker_ucret_orani"]))
        motor.durum_yaz(durum_yolu, durum)
        for o in olaylar:
            kayitci.yaz({"portfoy": ad, "oturum_tur": "emir", **o})

    son_kapanis = float(k[-1]) if islenen else None
    if son_kapanis is None:
        # Yeni bar yoksa son işlenen barın kapanışını bulmak için su izini kullan.
        i = int(np.searchsorted(seri.zaman_ms, wm, side="left"))
        son_kapanis = float(seri.kapanis[i])

    gorunum = motor.anlik_gorunum(durum, son_kapanis)
    ozet = {
        "portfoy": ad,
        "oturum_tur": "ozet",
        "yeni_portfoy": yeni_mi,
        "islenen_bar": islenen,
        "uretilen_emir": len(olaylar),
        "son_bar_ms": durum.get("son_islenmis_zaman_ms"),
        **gorunum,
    }
    kayitci.yaz({"zaman_utc": simdi_utc(), **ozet})
    log.info("  %-32s bar=%-5d emir=%-2d poz=%d equity=%.2f (%+.2f%%)",
             ad, islenen, len(olaylar), gorunum["pozisyon"], gorunum["equity"],
             (gorunum["equity"] / f5["sanal_sermaye_usdt"] - 1) * 100)
    return ozet


def tur(cfg: konfig.Config, log) -> list[dict[str, Any]]:
    f5 = cfg["faz5"]
    olcum = cfg.yol("olcumler") / "faz5"
    with kayit.JsonlKaydedici(olcum / "olaylar.jsonl") as kayitci:
        return [_portfoy_islet(cfg, f5, p, kayitci, log) for p in f5["portfoyler"]]


def main() -> int:
    ayristir = argparse.ArgumentParser(description="Faz 5 kâğıt ticaret döngüsü")
    ayristir.add_argument("--dongue", action="store_true",
                          help="sürekli döngü (önerilmez — TK-1; zamanlanmış görev tercih edilir)")
    args = ayristir.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, "33_faz5_dongusu")
    f5 = cfg["faz5"]
    log.info("Faz 5 kâğıt ticaret döngüsü · tur başlangıcı=%s · ücret=%.4f · "
             "portföy sayısı=%d", f5["tur_baslangici_utc"], f5["taker_ucret_orani"],
             len(f5["portfoyler"]))
    while True:
        tur(cfg, log)
        if not args.dongue:
            return 0
        time.sleep(int(f5.get("dongu_araligi_saniye", 3600)))


if __name__ == "__main__":
    raise SystemExit(main())
