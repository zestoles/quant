"""Yapılandırmadan indirilecek dosya listesini üretir.

Her kaynağın URL deseni, dosya adlandırması ve tarih aralığı farklı. Bu modül o
farkları tek yerde toplar; indirici kaynak ayrımı bilmez.

Tarih aralıkları `reports/01_veri_kaynaklari.md`'de canlı HTTP istekleriyle
doğrulanmış fiili başlangıçlardan gelir — belgeden değil.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterator

from .indirici import Indirilecek


def _aylar(bas: str, son: str) -> Iterator[str]:
    """'2017-08' .. '2026-07' arası 'YYYY-MM' üretir."""
    y, m = int(bas[:4]), int(bas[5:7])
    sy, sm = int(son[:4]), int(son[5:7])
    while (y, m) <= (sy, sm):
        yield f"{y}-{m:02d}"
        m += 1
        if m == 13:
            y, m = y + 1, 1


def _gunler(bas: str, son: str) -> Iterator[date]:
    g = date.fromisoformat(bas)
    s = date.fromisoformat(son)
    while g <= s:
        yield g
        g += timedelta(days=1)


# ---------------------------------------------------------------------------

def binance_isleri(k: dict, ham_kok: Path, son_ay: str, son_gun: str,
                   zaman_dilimleri: list[str] | None = None) -> list[Indirilecek]:
    """Aylık arşivler + aylık arşivin bittiği aydan sonrası için günlük dosyalar."""
    zdler = zaman_dilimleri or k["zaman_dilimleri"]
    isler: list[Indirilecek] = []
    taban = k["taban_url"].rstrip("/")

    for piyasa, p in k["piyasalar"].items():
        for sem in k["semboller"]:
            for zd in zdler:
                # --- aylık ---
                for ay in _aylar(p["fiili_baslangic"], son_ay):
                    ad = f"{sem}-{zd}-{ay}.zip"
                    url = f"{taban}/{p['yol']}/{sem}/{zd}/{ad}"
                    isler.append(Indirilecek(
                        anahtar=f"binance|{piyasa}|{sem}|{zd}|aylik|{ay}",
                        url=url,
                        hedef=ham_kok / "binance" / piyasa / sem / zd / "aylik" / ad,
                        checksum_url=url + k["checksum"]["uzanti"],
                        checksum_algoritmasi=k["checksum"]["algoritma"],
                        etiketler={"kaynak": "binance", "piyasa": piyasa,
                                   "sembol": sem, "zaman_dilimi": zd,
                                   "birim": "aylik", "donem": ay},
                    ))
                # --- günlük tamamlayıcı: aylık arşivin son ayından SONRASI ---
                gyol = p["yol"].replace("/monthly/", "/daily/")
                ilk_gun = date.fromisoformat(son_ay + "-01")
                # son_ay'ın bittiği günün ertesi
                ilk_gun = (ilk_gun.replace(day=28) + timedelta(days=4))
                ilk_gun = ilk_gun.replace(day=1)
                for g in _gunler(ilk_gun.isoformat(), son_gun):
                    ad = f"{sem}-{zd}-{g.isoformat()}.zip"
                    url = f"{taban}/{gyol}/{sem}/{zd}/{ad}"
                    isler.append(Indirilecek(
                        anahtar=f"binance|{piyasa}|{sem}|{zd}|gunluk|{g.isoformat()}",
                        url=url,
                        hedef=ham_kok / "binance" / piyasa / sem / zd / "gunluk" / ad,
                        checksum_url=url + k["checksum"]["uzanti"],
                        checksum_algoritmasi=k["checksum"]["algoritma"],
                        etiketler={"kaynak": "binance", "piyasa": piyasa,
                                   "sembol": sem, "zaman_dilimi": zd,
                                   "birim": "gunluk", "donem": g.isoformat()},
                    ))
    return isler


def kucoin_isleri(k: dict, ham_kok: Path, son_gun: str,
                  zaman_dilimleri: list[str] | None = None) -> list[Indirilecek]:
    """KuCoin yalnızca günlük dosya sunuyor; aylık toplu arşiv yok."""
    zdler = zaman_dilimleri or k["zaman_dilimleri"]
    isler: list[Indirilecek] = []
    taban = k["taban_url"].rstrip("/")

    for piyasa, p in k["piyasalar"].items():
        sonek = p.get("sembol_soneki", "")
        for sem_temel in k["semboller"]:
            sem = sem_temel + sonek
            for zd in zdler:
                for g in _gunler(p["fiili_baslangic"], son_gun):
                    ad = f"{sem}-{zd}-{g.isoformat()}.zip"
                    url = f"{taban}/{p['yol']}/{sem}/{zd}/{ad}"
                    isler.append(Indirilecek(
                        anahtar=f"kucoin|{piyasa}|{sem}|{zd}|gunluk|{g.isoformat()}",
                        url=url,
                        hedef=ham_kok / "kucoin" / piyasa / sem / zd / ad,
                        checksum_url=url + k["checksum"]["uzanti"],
                        checksum_algoritmasi=k["checksum"]["algoritma"],
                        etiketler={"kaynak": "kucoin", "piyasa": piyasa,
                                   "sembol": sem, "zaman_dilimi": zd,
                                   "birim": "gunluk", "donem": g.isoformat()},
                    ))
    return isler


def gateio_isleri(k: dict, ham_kok: Path, son_ay: str,
                  zaman_dilimleri: list[str] | None = None) -> list[Indirilecek]:
    """Gate.io aylık csv.gz. CHECKSUM SUNMUYOR — bu bilerek None bırakılıyor."""
    zdler = zaman_dilimleri or k["zaman_dilimleri"]
    isler: list[Indirilecek] = []
    taban = k["taban_url"].rstrip("/")

    bilinen_eksik = k.get("bilinen_eksik_aylar", {})
    for piyasa, p in k["piyasalar"].items():
        eksikler = set(bilinen_eksik.get(piyasa, []))
        for sem in k["semboller"]:
            for zd in zdler:
                # Başlangıç zaman dilimine göre değişir; yoksa piyasa tabanına düş.
                bas = (p.get("zaman_dilimi_baslangici") or {}).get(
                    zd, p["fiili_baslangic"])
                for ay in _aylar(bas, son_ay):
                    ay_kompakt = ay.replace("-", "")
                    if ay_kompakt in eksikler:
                        # Kaynakta yok — iş listesine hiç girmez. Bu bir
                        # "başarısız indirme" değil, belgelenmiş bir boşluktur.
                        continue
                    ad = f"{sem}-{ay_kompakt}.csv.gz"
                    url = (f"{taban}/{p['yol']}/candlesticks_{zd}"
                           f"/{ay_kompakt}/{ad}")
                    isler.append(Indirilecek(
                        anahtar=f"gateio|{piyasa}|{sem}|{zd}|aylik|{ay_kompakt}",
                        url=url,
                        hedef=ham_kok / "gateio" / piyasa / sem / zd / ad,
                        checksum_url=None,          # K1: yok, "doğrulandı" denmeyecek
                        checksum_algoritmasi=None,
                        etiketler={"kaynak": "gateio", "piyasa": piyasa,
                                   "sembol": sem, "zaman_dilimi": zd,
                                   "birim": "aylik", "donem": ay_kompakt},
                    ))
    return isler


def tum_isler(cfg, son_ay: str, son_gun: str,
              kaynak_suzgeci: list[str] | None = None,
              zd_suzgeci: list[str] | None = None) -> list[Indirilecek]:
    """Yapılandırmadaki tüm kaynaklar için iş listesi.

    `zd_suzgeci` önceliklendirme içindir: 1h/1d önce indirilip dönüştürülsün,
    1m arkada tamamlansın diye.
    """
    ham = cfg.yol("ham_veri")
    kaynaklar = {k["id"]: k for k in cfg.al("veri.kaynaklar")}
    isler: list[Indirilecek] = []

    def zd_ler(k):
        if zd_suzgeci is None:
            return k["zaman_dilimleri"]
        return [z for z in k["zaman_dilimleri"] if z in zd_suzgeci]

    for kid, uretici in (("binance", None), ("kucoin", None), ("gateio", None)):
        if kaynak_suzgeci and kid not in kaynak_suzgeci:
            continue
        k = kaynaklar.get(kid)
        if not k:
            continue
        z = zd_ler(k)
        if not z:
            continue
        if kid == "binance":
            isler += binance_isleri(k, ham, son_ay, son_gun, z)
        elif kid == "kucoin":
            isler += kucoin_isleri(k, ham, son_gun, z)
        elif kid == "gateio":
            isler += gateio_isleri(k, ham, son_ay, z)
    return isler
