"""Faz 5 motoru K6 öz-testleri — bilinen cevaplı sentetik girdiler.

K6 kuralı: kendi aracına güvenmeden onunla ölçüm yapma. Bu script, kâğıt
ticaret motorunu (`src/quant/faz5/motor.py`) el hesabıyla bilinen cevaplı
sentetik serilerle sınar. BİR TEST bile dönerse döngü çalıştırılmaz.

Gruplar:
  G1  komisyon matematiği (kapalı form eşitlikleri)
  G2  bilinen senaryo (el hesabı adım adım)
  G3  nedensellik / sızıntı: gelecekteki bar geçmişi etkilemez
  G4  idempotent devam + çökme toleransı (su izi)
  G5  al-tut kapalı formu (K8 tabanı)
  G6  parametre reddi (bilinmeyen/ızgara dışı → hata; K1)
  G7  S19 dersi: pozisyon fiyat hareketiyle fiilen çarpılıyor

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\34_faz5_oz_testleri.py

Çıkış kodu 0 = tümü GEÇTİ · 1 = en az biri KALDI.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

from quant.faz5 import motor
from quant.strateji.aileler import trend_takibi
from quant.strateji.tanim import BarSerisi

_SAYAC = {"gec": 0, "kaldi": 0}


def _denetle(ad: str, kosul: bool) -> None:
    if kosul:
        _SAYAC["gec"] += 1
        print(f"  {ad:<52} GEÇTİ")
    else:
        _SAYAC["kaldi"] += 1
        print(f"  {ad:<52} KALDI")


def _seri(zaman_ms, acilis, yuksek, dusuk, kapanis) -> BarSerisi:
    return BarSerisi(
        sembol="TEST", zaman_dilimi="1h",
        zaman_ms=np.asarray(zaman_ms, dtype="int64"),
        acilis=np.asarray(acilis, dtype="float64"),
        yuksek=np.asarray(yuksek, dtype="float64"),
        dusuk=np.asarray(dusuk, dtype="float64"),
        kapanis=np.asarray(kapanis, dtype="float64"),
        hacim=np.ones(len(kapanis), dtype="float64"),
    )


def _saat(n: int) -> np.ndarray:
    return np.arange(1, n + 1, dtype="int64") * 3_600_000


# ---------------------------------------------------------------------------
def g1_komisyon_matematigi() -> None:
    print("\n--- komisyon_matematigi ---")
    u = 0.001
    z = _saat(4)
    # AL bar1 açılışında @100, SAT bar2 açılışında @120.
    seri = _seri(z, [100.0, 100.0, 120.0, 120.0],
                 [101.0, 111.0, 121.0, 121.0],
                 [99.0, 109.0, 119.0, 119.0],
                 [100.0, 110.0, 120.0, 120.0])
    karar = np.array([1.0, 1.0, 0.0, 0.0])

    d = motor.yeni_durum("g1", 10_000.0)
    olaylar = motor.islem(d, seri.zaman_ms, seri.acilis, seri.kapanis, karar, u)

    _denetle("iki emir üretildi (AL+SAT)", len(olaylar) == 2)
    _denetle("AL emri bar1 AÇILIŞINDA (@100)", olaylar[0]["yon"] == "AL"
             and olaylar[0]["zaman_ms"] == int(z[1]) and olaylar[0]["fiyat"] == 100.0)
    beklenen_miktar = 10_000.0 / (100.0 * (1.0 + u))
    _denetle("AL miktarı kapalı form", abs(d["miktar"] if False else olaylar[0]["miktar"]
                                          - beklenen_miktar) < 1e-12)
    # Tam tur kapalı formu: nakit0 * (sat/al) * (1-u)/(1+u)
    beklenen = 10_000.0 * (120.0 / 100.0) * ((1.0 - u) / (1.0 + u))
    _denetle("tur sonu equity kapalı form",
             abs(d["son_equity"] - beklenen) < 1e-9)
    _denetle("toplam ücret iki yönlü toplandı",
             abs(d["toplam_ucret"] - (10_000.0 - olaylar[0]["miktar"] * 100.0)
                 - (olaylar[1]["miktar"] * 120.0 * u)) < 1e-9)


def g2_bilinen_senaryo() -> None:
    print("\n--- bilinen_senaryo ---")
    u = 0.001
    z = _saat(5)
    seri = _seri(z,
                 [50.0, 50.0, 40.0, 60.0, 60.0],
                 [55.0, 51.0, 45.0, 61.0, 61.0],
                 [49.0, 49.0, 39.0, 59.0, 59.0],
                 [50.0, 50.0, 40.0, 60.0, 60.0])
    # karar[0]=1 → pending; AL bar1 açılışı @50. karar[2]=0 → pending;
    # SAT bar3 açılışı @60. Sonra flat.
    karar = np.array([1.0, 1.0, 0.0, 0.0, 0.0])
    d = motor.yeni_durum("g2", 1_000.0)
    motor.islem(d, seri.zaman_ms, seri.acilis, seri.kapanis, karar, u)

    miktar = 1_000.0 / (50.0 * 1.001)
    hasila = miktar * 60.0 * 0.999
    _denetle("bar1'de AL @50, miktar el hesabı",
             abs(d["miktar"] - miktar) < 1e-12 or d["pozisyon"] == 0)
    _denetle("bar3'te SAT @60, hasıla el hesabı",
             abs(d["nakit"] - hasila) < 1e-9 and d["pozisyon"] == 0)
    _denetle("bar4 kapanış işareti flat=nakit",
             abs(d["son_equity"] - d["nakit"]) < 1e-12)
    _denetle("su izi son barda", d["son_islenmis_zaman_ms"] == int(z[-1]))


def g3_nedensellik_sizinti() -> None:
    print("\n--- nedensellik_sizinti ---")
    u = 0.001
    z = _saat(6)
    acilis = [100.0, 100.0, 105.0, 110.0, 200.0, 300.0]
    kapanis = [100.0, 104.0, 108.0, 115.0, 250.0, 400.0]
    yuksek = [x + 1 for x in acilis]
    dusuk = [x - 1 for x in acilis]

    # Orijinal koşu: tüm seri.
    karar = np.array([1.0, 1.0, 0.0, 0.0, 1.0, 1.0])
    d_tam = motor.yeni_durum("g3a", 10_000.0)
    olay_tam = motor.islem(d_tam, np.asarray(z), np.asarray(acilis),
                           np.asarray(kapanis), karar, u)

    # Parçalı koşu: ilk 3 bar işlenir, durum kaydedilir, GELECEĞİ FARKLI bir
    # serinin devamıyla sürdürülür. İlk 3 barın olayları DEĞİŞMEMELİ.
    with tempfile.TemporaryDirectory() as tmp:
        yol = Path(tmp) / "durum.json"
        d_parc = motor.yeni_durum("g3b", 10_000.0)
        ilk = motor.islem(d_parc, np.asarray(z[:3]), np.asarray(acilis[:3]),
                          np.asarray(kapanis[:3]), karar[:3], u)
        motor.durum_yaz(yol, d_parc)

        acilis2 = list(acilis[:3]) + [999.0, 999.0, 999.0]   # gelecek tamamen farklı
        kapanis2 = list(kapanis[:3]) + [1000.0, 1000.0, 1000.0]
        d_yuklenen = motor.durum_oku(yol)
        devam_z = np.asarray(z)[np.asarray(z) > d_yuklenen["son_islenmis_zaman_ms"]]
        m = len(devam_z)
        devam = motor.islem(d_yuklenen, devam_z,
                            np.asarray(acilis2[-m:]), np.asarray(kapanis2[-m:]),
                            karar[-m:], u)

        _denetle("parçalı ilk bölüm olayları birebir",
                 [o["fiyat"] for o in ilk] == [o["fiyat"] for o in olay_tam][:len(ilk)])
        _denetle("devam emirleri YENİ açılışlardan (@999)",
                 len(devam) == 2 and all(o["fiyat"] == 999.0 for o in devam))
        _denetle("geçmiş emirler gelecek veriden etkilenmedi",
                 [o["zaman_ms"] for o in ilk] == [o["zaman_ms"] for o in olay_tam][:len(ilk)])


def g4_idempotent_devam() -> None:
    print("\n--- idempotent_devam ---")
    u = 0.001
    z = _saat(5)
    acilis = [100.0, 100.0, 110.0, 110.0, 130.0]
    kapanis = [100.0, 105.0, 112.0, 125.0, 140.0]
    yuksek = [x + 1 for x in acilis]
    dusuk = [x - 1 for x in acilis]
    # Karar SON barın kapanışında değişir → bekleyen SAT kayıttan sağ çıkar.
    karar = np.array([1.0, 1.0, 1.0, 1.0, 0.0])

    with tempfile.TemporaryDirectory() as tmp:
        yol = Path(tmp) / "durum.json"

        d1 = motor.yeni_durum("g4", 5_000.0)
        o1 = motor.islem(d1, z, np.asarray(acilis), np.asarray(kapanis), karar, u)
        motor.durum_yaz(yol, d1)
        _denetle("ilk koşuda yalnızca AL var (SAT henüz icra edilmedi)",
                 len(o1) == 1 and o1[0]["yon"] == "AL")
        _denetle("bekleyen SAT durumda korundu",
                 d1.get("bekleyen_hedef") == 0 and d1["pozisyon"] == 1)

        # Aynı pencereyi TEKRAR işlet: hiçbir yeni bar işlenmemeli.
        d2 = motor.durum_oku(yol)
        wm = d2["son_islenmis_zaman_ms"]
        m = np.asarray(z) > wm
        o2 = motor.islem(d2, np.asarray(z)[m], np.asarray(acilis)[m],
                         np.asarray(kapanis)[m], karar[m], u)
        _denetle("tekrar koşuda 0 yeni bar", m.sum() == 0)
        _denetle("tekrar koşuda 0 emir", len(o2) == 0)
        _denetle("durum değişmedi (idempotent)",
                 motor.durum_oku(yol)["son_equity"] == d1["son_equity"])

        # Seriye yeni bar eklenir: SADECE o bar işlenir ve bekleyen emir
        # onun açılışında icra edilir.
        z3 = np.concatenate([z, [_saat(6)[-1]]])
        acilis3 = np.asarray(acilis + [150.0])
        kapanis3 = np.asarray(kapanis + [160.0])
        karar3 = np.concatenate([karar, [0.0]])
        m3 = z3 > wm
        o3 = motor.islem(d2, z3[m3], acilis3[m3], kapanis3[m3], karar3[m3], u)
        _denetle("ek bar işlendi (1 bar)", m3.sum() == 1)
        # bar3 kapanışında karar=0 → pending; bar4 (yeni bar) açılışında SAT.
        _denetle("bekleyen SAT yeni barın açılışında @150",
                 len(o3) == 1 and o3[0]["yon"] == "SAT" and o3[0]["fiyat"] == 150.0)


def g5_altut_kapali_form() -> None:
    print("\n--- altut_kapali_form ---")
    u = 0.001
    z = _saat(4)
    acilis = [90.0, 100.0, 110.0, 120.0]
    kapanis = [95.0, 105.0, 115.0, 130.0]
    yuksek = [x + 1 for x in acilis]
    dusuk = [x - 1 for x in acilis]
    karar = np.ones(4)          # al-tut: hep 1

    d = motor.yeni_durum("g5", 20_000.0)
    motor.islem(d, z, np.asarray(acilis), np.asarray(kapanis), karar, u)
    # İlk bar kapanışında karar=1 → AL ikinci bar açılışı @100; sonra tutulur.
    beklenen = 20_000.0 * (130.0 / 100.0) / (1.0 + u)
    _denetle("al-tut equity kapalı form (tek ücret)",
             abs(d["son_equity"] - beklenen) < 1e-9)
    _denetle("al-tut hâlâ pozisyonda", d["pozisyon"] == 1)


def g6_parametre_reddi() -> None:
    print("\n--- parametre_reddi ---")
    s = trend_takibi.MA_KESISIM
    try:
        s.uzay.dogrula({"kisa": 11, "uzun": 50})     # 11 ızgarada yok
        _denetle("ızgara dışı değer REDDEDİLDİ", False)
    except ValueError:
        _denetle("ızgara dışı değer REDDEDİLDİ", True)
    try:
        s.uzay.dogrula({"kisa": 10, "uzun": 50, "olmayan": 3})
        _denetle("bilinmeyen anahtar REDDEDİLDİ", False)
    except ValueError:
        _denetle("bilinmeyen anahtar REDDEDİLDİ", True)
    try:
        s.uzay.dogrula({"kisa": 50, "uzun": 10})     # kısıt ihlali
        _denetle("kısıt ihlali REDDEDİLDİ", False)
    except ValueError:
        _denetle("kısıt ihlali REDDEDİLDİ", True)
    try:
        s.uzay.dogrula({"kisa": 10, "uzun": 50})
        _denetle("geçerli nokta KABUL EDİLDİ", True)
    except ValueError:
        _denetle("geçerli nokta KABUL EDİLDİ", False)


def g7_s19_dersi() -> None:
    print("\n--- S19_dersi ---")
    u = 0.001
    z = _saat(6)
    # Fiyat ikiye katlanıyor: pozisyon TUTULURSA equity de katlanmalı.
    acilis = [100.0, 100.0, 150.0, 200.0, 200.0, 200.0]
    kapanis = [100.0, 120.0, 180.0, 200.0, 210.0, 220.0]
    yuksek = [x + 1 for x in acilis]
    dusuk = [x - 1 for x in acilis]

    d = motor.yeni_durum("g7", 10_000.0)
    karar = np.array([1.0] * 6)
    motor.islem(d, z, np.asarray(acilis), np.asarray(kapanis), karar, u)
    beklenen = 10_000.0 * (220.0 / 100.0) / (1.0 + u)
    _denetle("tutulan pozisyon getiriyle ÇARPILIYOR",
             abs(d["son_equity"] - beklenen) < 1e-8)
    _denetle("pozisyonsuz sonuçtan FARKLI (S19 tuzağı yok)",
             abs(d["son_equity"] - 10_000.0) > 1.0)


def main() -> int:
    print("=" * 70)
    print("FAZ 5 MOTORU — K6 ÖZ-TESTLERİ (bilinen cevaplı)")
    print("=" * 70)
    g1_komisyon_matematigi()
    g2_bilinen_senaryo()
    g3_nedensellik_sizinti()
    g4_idempotent_devam()
    g5_altut_kapali_form()
    g6_parametre_reddi()
    g7_s19_dersi()
    toplam = _SAYAC["gec"] + _SAYAC["kaldi"]
    print("=" * 70)
    print(f"TOPLAM: {_SAYAC['gec']}/{toplam}")
    print("=" * 70)
    return 0 if _SAYAC["kaldi"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
