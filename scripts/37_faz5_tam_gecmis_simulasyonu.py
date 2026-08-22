"""Faz 5 motoru — TAM GEÇMİŞ simülasyonu (2017→bugün, komisyon dâhil).

Amaç: kâğıt ticaret turunun izlediği SABİT noktaları (al-tut, ma_kesisim
10/50, donchian 20/10) aynı motorla tüm doğrulanmış geçmişte koşturmak ve
K8 tabanıyla yan yana koymak.

DÜRÜSTLÜK ÇERÇEVESİ:
  * Bu bir KEŞİF DEĞİLDİR — parametreler turda sabitlenen noktalardır
    (§3.8). Yeni bir arama açılmaz; repo kilidi geçerli.
  * Sonuçlar Faz 2/3 eleme kararlarını DOĞRULAMA ihtimali yüksektir — bu
    bir başarısızlık sayılmaz, motorun bağımsız tutarlılık denetimidir
    (K6 ruhu: yeni araç, eski bilinen sonuçla karşılanır).
  * Simülasyonda slipaj YOKTUR, yalnızca taker ücreti vardır (tur ile aynı
    varsayım) → sonuçlar iyimser taraftadır; raporda kaydı yapılır.

Çıktı: measurements/faz5/tam_gecmis_simulasyonu.json (+ künye)
"""

from __future__ import annotations

import json

import numpy as np

from quant import config as konfig
from quant import logging_setup
from quant import provenance
from quant.arastirma import veri_erisimi
from quant.faz5 import motor
from quant.strateji.aileler import trend_takibi

SCRIPT_ADI = "37_faz5_tam_gecmis_simulasyonu"


def _maks_dusus(equity: np.ndarray) -> float:
    """Yüzde olarak maksimum düşüş (zirveden dibe)."""
    if len(equity) == 0:
        return 0.0
    zirveler = np.maximum.accumulate(equity)
    return float(((zirveler - equity) / zirveler).max() * 100.0)


def _yillik_getiri(baslangic_ms: int, bitis_ms: int, toplam_getiri: float) -> float:
    """Bileşik yıllıklandırma; süre < 1 yıl ise düz getiri döner."""
    yil = max((bitis_ms - baslangic_ms) / (365.25 * 86_400_000), 1e-9)
    if toplam_getiri <= -1:
        return -100.0
    return ((1.0 + toplam_getiri) ** (1.0 / yil) - 1.0) * 100.0


def _kosu(etiket: str, seri, strateji, params, ucret: float,
          sermaye: float) -> dict:
    karar = np.ones(len(seri), dtype="float64") if strateji is None \
        else np.asarray(strateji.durum(seri, params), dtype="float64")
    d = motor.yeni_durum(etiket, sermaye)
    izi: list[float] = []
    olaylar = motor.islem(d, seri.zaman_ms, seri.acilis, seri.kapanis,
                          karar, ucret, equity_izi=izi)
    equity = np.asarray(izi, dtype="float64")
    getiri = d["son_equity"] / sermaye - 1.0

    # K6 tutarlılık: al-tut kapalı formuyla birebir eşleşmeli.
    if strateji is None and len(seri) >= 2:
        beklenen = sermaye * (float(seri.kapanis[-1]) / float(seri.acilis[1])) \
            / (1.0 + ucret)
        assert abs(d["son_equity"] - beklenen) < 1e-6 * sermaye, "al-tut form bozuk"

    return {
        "etiket": etiket,
        "strateji": "al_tut" if strateji is None else strateji.ad,
        "parametreler": params or {},
        "ilk_bar_utc": provenance.simdi_utc() and str(
            __import__("datetime").datetime.fromtimestamp(
                int(seri.zaman_ms[0]) / 1000, tz=__import__("datetime").timezone.utc)),
        "son_bar_utc": str(__import__("datetime").datetime.fromtimestamp(
            int(seri.zaman_ms[-1]) / 1000, tz=__import__("datetime").timezone.utc)),
        "bar_sayisi": len(seri),
        "islem_sayisi": d["islem_sayisi"],
        "toplam_ucret": round(d["toplam_ucret"], 2),
        "son_equity": round(d["son_equity"], 2),
        "getiri_yuzde": round(getiri * 100, 2),
        "yillik_getiri_yuzde": round(_yillik_getiri(
            int(seri.zaman_ms[0]), int(seri.zaman_ms[-1]), getiri), 2),
        "maks_dusus_yuzde": round(_maks_dusus(equity), 2),
    }


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    f5 = cfg["faz5"]
    ucret = float(f5["taker_ucret_orani"])
    sermaye = float(f5["sanal_sermaye_usdt"])

    sabit_noktalar = [
        ("al_tut", None, None),
        ("ma_kesisim_10_50", trend_takibi.MA_KESISIM, {"kisa": 10, "uzun": 50}),
        ("donchian_20_10", trend_takibi.DONCHIAN_KIRILIM,
         {"giris": 20, "cikis": 10}),
    ]

    sonuclar = []
    for sembol in veri_erisimi.CALISMA_ALANI["semboller"]:
        for zd in ("1h", "1d"):
            seri = veri_erisimi.yukle(sembol, zd)
            log.info("%s|%s · %d bar (%s → %s)", sembol, zd, len(seri),
                     __import__("datetime").datetime.fromtimestamp(
                         int(seri.zaman_ms[0]) / 1000,
                         tz=__import__("datetime").timezone.utc).date(),
                     __import__("datetime").datetime.fromtimestamp(
                         int(seri.zaman_ms[-1]) / 1000,
                         tz=__import__("datetime").timezone.utc).date())
            taban = None
            for ad, s, p in sabit_noktalar:
                r = _kosu(f"{ad}_{sembol.lower()}_{zd}", seri, s, p, ucret, sermaye)
                r["sembol"], r["zaman_dilimi"] = sembol, zd
                if s is None:
                    taban = r["getiri_yuzde"]
                else:
                    r["vs_altut_puan"] = round(r["getiri_yuzde"] - taban, 2)
                sonuclar.append(r)

    hedef = cfg.yol("olcumler") / "faz5" / "tam_gecmis_simulasyonu.json"
    provenance.atomik_yaz(hedef, json.dumps(
        {"not": "slipaj yok; yalnızca taker ücreti (iyimser üst sınır)",
         "sonuclar": sonuclar}, ensure_ascii=False, indent=1).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI,
        aciklama="Sabit noktaların tam geçmiş simülasyonu (keşif değil)",
        parametreler={"ucret_orani": ucret, "sermaye": sermaye,
                      "noktalar": [n[0] for n in sabit_noktalar],
                      "tam_config": cfg.ham},
        cikti=hedef))

    baslik = (f"{'portföy':<30} {'getiri%':>9} {'yıllık%':>9} "
              f"{'maksDD%':>8} {'işlem':>6} {'vs altut':>9}")
    print("=" * len(baslik))
    print("TAM GEÇMİŞ SİMÜLASYONU · sabit noktalar · slipaj yok (iyimser)")
    print("=" * len(baslik))
    print(baslik)
    print("-" * len(baslik))
    for r in sonuclar:
        fark = f"{r.get('vs_altut_puan'):+.2f}" if "vs_altut_puan" in r else "taban"
        print(f"{r['etiket']:<30} {r['getiri_yuzde']:>9.2f} "
              f"{r['yillik_getiri_yuzde']:>9.2f} {r['maks_dusus_yuzde']:>8.2f} "
              f"{r['islem_sayisi']:>6} {fark:>9}")
    print("=" * len(baslik))
    print(f"JSON: {hedef}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
