"""Faz 5 — kâğıt ticaret durum raporu.

Okuma-yazma yapmaz; her portföyün güncel sanal değerini, K8 al-tut
karşılaştırmasını ve veri tazelik uyarısını yazdırır. "Bot şu an ne
yapıyor?" sorusunun tek komutluk cevabı budur.

Karşılaştırma (K8): strateji portföyünün getirisi, aynı sembol/zaman
diliminin `altut_*` portföyüyle yan yana konur. Al-tut ile kıyaslanmadan
hiçbir sonuç yorumlanamaz.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\35_faz5_durumu.py

Çıkış kodu 0 = tamam · 2 = henüz hiç koşu yapılmamış.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from quant import config as konfig
from quant.arastirma import veri_erisimi
from quant.faz5 import motor


def _utc_iso(ms: int | None) -> str:
    if ms is None:
        return "-"
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%m-%d %H:%M")


def main() -> int:
    cfg = konfig.yukle()
    f5 = cfg["faz5"]
    portfoy_dir = cfg.yol("olcumler") / "faz5" / "portfoy"

    satirlar = []
    for p in f5["portfoyler"]:
        ad = p["ad"]
        yol = portfoy_dir / f"{ad}.json"
        d = motor.durum_oku(yol)
        if d is None:
            print(f"Durum dosyası yok: {yol}")
            print("Önce döngüyü çalıştırın: scripts\\33_faz5_dongusu.py")
            return 2
        seri = veri_erisimi.yukle(p["sembol"], p["zaman_dilimi"],
                                  kaynak=f5["kaynak"], piyasa=f5["piyasa"])
        son_kapanis = float(seri.kapanis[-1])
        g = motor.anlik_gorunum(d, son_kapanis)
        getiri = (g["equity"] / f5["sanal_sermaye_usdt"] - 1) * 100
        bar_yasi_saat = ((datetime.now(timezone.utc).timestamp() * 1000
                          - int(seri.zaman_ms[-1])) / 3_600_000)
        satirlar.append({
            "ad": ad, "tip": p["tip"], "sembol": p["sembol"],
            "zd": p["zaman_dilimi"], "poz": g["pozisyon"], "equity": g["equity"],
            "getiri": getiri, "islem": g["islem_sayisi"],
            "ucret": g["toplam_ucret"], "son_bar": _utc_iso(g["son_islenmis_zaman_ms"]),
            "yas_saat": bar_yasi_saat,
        })

    altut = {s["sembol"] + "|" + s["zd"]: s["getiri"]
             for s in satirlar if s["tip"] == "al_tut"}

    baslik = (f"{'portföy':<28} {'poz':>3} {'equity':>12} {'getiri%':>8} "
              f"{'vs al-tut':>10} {'işlem':>5} {'ücret':>8} {'son bar':>12} {'yaş(s)':>7}")
    print("=" * len(baslik))
    print("FAZ 5 — KÂĞIT TİCARET DURUMU (sanal para · gerçek değil)")
    print(f"tur başlangıcı: {f5['tur_baslangici_utc']} · sermaye: "
          f"{f5['sanal_sermaye_usdt']:.0f} USDT · ücret: {f5['taker_ucret_orani']}")
    print("=" * len(baslik))
    print(baslik)
    print("-" * len(baslik))
    for s in satirlar:
        fark = ""
        if s["tip"] != "al_tut":
            taban = altut.get(s["sembol"] + "|" + s["zd"])
            fark = f"{s['getiri'] - taban:+.2f}" if taban is not None else "-"
        print(f"{s['ad']:<28} {s['poz']:>3} {s['equity']:>12.2f} "
              f"{s['getiri']:>+8.2f} {fark:>10} {s['islem']:>5} "
              f"{s['ucret']:>8.2f} {s['son_bar']:>12} {s['yas_saat']:>7.1f}")

    maks_yas = max(s["yas_saat"] for s in satirlar)
    eski_esik = 48.0
    print("-" * len(baslik))
    if maks_yas > eski_esik:
        print(f"⚠ VERİ ESKİ ({maks_yas:.0f} saat) — döngü yeni mum görmüyor.")
        print("  Tazeleme: .venv\\Scripts\\python.exe scripts\\09_veri_indir.py"
              " && scripts\\11_parquet_donustur.py")
        print("  Sonra:     .venv\\Scripts\\python.exe scripts\\33_faz5_dongusu.py")
    else:
        print("Veri güncel.")
    print()
    print("Not: getiri SANALDIR. Karar kaydı §3.8: en az 90 gün dolmadan ve")
    print("al-tut ile yan yana konmadan (K8) hiçbir sonuç yorumlanmaz (K9).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
