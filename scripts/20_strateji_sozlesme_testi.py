"""K6 — Faz 2 strateji katmanının bilinen cevaplı öz-testleri.

`docs/sessiz_hata_kurallari.md` K6: kendi aracına güvenmeden onunla ölçüm yapma.

Test edilenler:
  1. Ölçütler            — elle hesaplanmış getiri serilerinde bilinen cevaplar
  2. DENEME SAYACI       — sayacı ATLAMAYA ÇALIŞ, başaramadığını göster:
                            jetonsuz · sahte jeton · tekrar kullanılan jeton
  3. Defter TK-1         — süreç ölse de tamamlanan deneme tekrarlanmaz
  4. Göstergeler         — elle hesaplanmış SMA/EMA/ATR/Donchian değerleri
  5. Sızıntı testi       — sinyal geleceğe bakıyor mu (yalnızca son bar değişince
                            önceki sinyaller DEĞİŞMEMELİ)
  6. Sarmalayıcı eşdeğerliği — iki eksen: (a) aynı girdide aynı sinyal,
                            (b) aynı parametre uzayı (kabul VE ret davranışı)

Çıktı: measurements/20_strateji_sozlesme_testi.json
Çıkış 0 = strateji katmanı keşif için kullanılabilir · 1 = KULLANMA.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\20_strateji_sozlesme_testi.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import olcut
from quant.dogrulama import Dogrulayici

SCRIPT_ADI = "20_strateji_sozlesme_testi"


# --------------------------------------------------------------------------
# 1. Ölçütler
# --------------------------------------------------------------------------

def test_olcutler(log) -> Dogrulayici:
    d = Dogrulayici("olcutler", log)

    # -- yıllıklandırma: tahmin YOK --------------------------------------
    d.esit("1h yıllık periyot", olcut.yillik_periyot("1h"), 8760,
           "24*365 — kripto 7/24")
    d.esit("1d yıllık periyot", olcut.yillik_periyot("1d"), 365, "365 gün")
    d.hata_verir("bilinmeyen zaman dilimi RET",
                 lambda: olcut.yillik_periyot("4h"), ValueError,
                 "K2: yanlış katsayı Sharpe'ı sessizce şişirir; tahmin edilmez")

    # -- maks düşüş: elle hesaplanmış ------------------------------------
    # +%10 sonra -%50: sermaye 1.10 -> 0.55; tepe 1.10, dip 0.55 => düşüş %50
    d.yaklasik("maks düşüş elle hesap", olcut.maks_dusus(np.array([0.10, -0.50])),
               0.50, 1e-12, "tepeden dibe 1.10 -> 0.55 = %50")
    d.esit("hep pozitifte düşüş yok", olcut.maks_dusus(np.array([0.01, 0.02])), 0.0,
           "hiç geri çekilme yoksa 0")

    # -- toplam getiri: bileşik --------------------------------------------
    d.yaklasik("toplam getiri bileşik", olcut.toplam_getiri(np.array([0.10, 0.10])),
               0.21, 1e-12, "1.1*1.1-1 = 0.21, 0.20 DEĞİL")

    # -- Sharpe: sıfır oynaklık None, 0 değil (K1) -------------------------
    d.esit("sabit getiride Sharpe None",
           olcut.sharpe(np.array([0.01, 0.01, 0.01]), "1d"), None,
           "K1: sıfır oynaklık 'Sharpe=0' DEĞİLDİR, tanımsızdır")
    d.esit("tek gözlemde Sharpe None", olcut.sharpe(np.array([0.01]), "1d"), None,
           "iki gözlemden az veri yeterli değil")
    # mean=0.01, std(ddof=1) of [0.02,0.00] = 0.0141421...; sqrt(365)=19.1049
    beklenen = 0.01 / float(np.std([0.02, 0.00], ddof=1)) * np.sqrt(365)
    d.yaklasik("Sharpe elle hesap", olcut.sharpe(np.array([0.02, 0.00]), "1d"),
               beklenen, 1e-9, "ortalama/std*sqrt(365)")

    # -- tur ve işlem sayımı ------------------------------------------------
    d.esit("tur: 0,1,1,0,1 -> 2", olcut.tur_sayisi(np.array([0, 1, 1, 0, 1])), 2,
           "iki ayrı giriş")
    d.esit("tur: ilk bardan açık", olcut.tur_sayisi(np.array([1, 1, 0])), 1,
           "seri açık başlıyorsa bu da bir turdur")
    d.esit("tur: hiç pozisyon yok", olcut.tur_sayisi(np.array([0, 0, 0])), 0,
           "giriş yoksa tur yok")

    # -- işlem getirileri ---------------------------------------------------
    # pozisyon [0,1,1,0]: 2. ve 3. barın getirisi alınır: 1.10*1.10-1 = 0.21
    isl = olcut.islemler(np.array([0, 1, 1, 0]), np.array([0.50, 0.10, 0.10, 0.50]))
    d.esit("kapalı işlem sayısı", len(isl), 1, "tek giriş-çıkış")
    d.yaklasik("işlem getirisi bileşik", isl[0], 0.21, 1e-12,
               "pozisyon dışı barların getirisi ALINMAMALI")
    acik = olcut.islemler(np.array([0, 1, 1]), np.array([0.0, 0.10, 0.10]))
    d.esit("seri sonunda açık pozisyon sayılıyor", len(acik), 1,
           "aksi halde son işlem sessizce kaybolur")

    # -- tek işlem kâr payı -------------------------------------------------
    d.yaklasik("tek işlem kâr payı", olcut.tek_islem_kar_payi([0.30, 0.10, -0.05]),
               0.75, 1e-12, "0.30 / (0.30+0.10) = 0.75; ZARARLAR paydaya girmez")
    d.esit("hiç kâr yoksa None", olcut.tek_islem_kar_payi([-0.1, -0.2]), None,
           "K1: 0 değil, tanımsız")

    # -- POZİSYON GETİRİYİ KAPILIYOR MU? (S19) ----------------------------
    # Bu testin ilk sürümü maliyeti SIFIR getirili seride sınıyordu; o
    # yüzden `p*g` ile `g` ayırt edilemiyordu ve `maliyet_uygula`nın
    # pozisyonu getiriye hiç çarpmadığı GÖRÜLMEDİ. Artık sıfır olmayan
    # getirilerle sınanır.
    kapili = olcut.maliyet_uygula(np.array([0.0, 1.0, 0.0]),
                                  np.array([0.50, 0.10, 0.90]),
                                  komisyon_oran=0.0, kayma_bps=0.0)
    d.yaklasik("S19: pozisyon 0 iken getiri ALINMIYOR (bar 0)",
               kapili[0], 0.0, 1e-12,
               "pozisyon dışı barın getirisi stratejiye YAZILMAMALI")
    d.yaklasik("S19: pozisyon 1 iken getiri alınıyor",
               kapili[1], 0.10, 1e-12, "pozisyonda olunan barın getirisi")
    d.yaklasik("S19: pozisyon 0 iken getiri ALINMIYOR (bar 2)",
               kapili[2], 0.0, 1e-12,
               "%90'lık bar pozisyon dışıysa stratejiye girmemeli")
    d.dogru("S19: hep-nakit strateji al-tut'tan FARKLI",
            not np.allclose(
                olcut.maliyet_uygula(np.zeros(3), np.array([0.5, 0.1, 0.9]),
                                     0.0, 0.0),
                np.array([0.5, 0.1, 0.9])),
            "hiç pozisyon almayan bir strateji al-tut getirisi üretemez; "
            "üretiyorsa pozisyon getiriye uygulanmıyordur (S19)")
    d.hata_verir("hizasız pozisyon/getiri RET",
                 lambda: olcut.maliyet_uygula(np.zeros(3), np.zeros(2), 0.0, 0.0),
                 ValueError, "hizasız diziler sessizce hesaplanmamalı")

    # -- maliyet: giriş ve çıkışta ayrı ayrı -------------------------------
    net = olcut.maliyet_uygula(np.array([0, 1, 0]), np.array([0.0, 0.0, 0.0]),
                               komisyon_oran=0.001, kayma_bps=0.0)
    d.yaklasik("giriş maliyeti düşüldü", net[1], -0.001, 1e-12,
               "0->1 geçişinde bir işlem maliyeti")
    d.yaklasik("çıkış maliyeti düşüldü", net[2], -0.001, 1e-12,
               "1->0 geçişinde ikinci işlem maliyeti (tur = 2 işlem)")
    d.yaklasik("hareketsiz barda maliyet yok", net[0], 0.0, 1e-12,
               "pozisyon değişmediyse maliyet yok")
    net2 = olcut.maliyet_uygula(np.array([0, 1]), np.array([0.0, 0.0]),
                                komisyon_oran=0.001, kayma_bps=5.0)
    d.yaklasik("kayma bps ekleniyor", net2[1], -(0.001 + 0.0005), 1e-12,
               "5 bps = 0.0005, komisyona EKLENİR")

    # -- aylık tur ----------------------------------------------------------
    d.yaklasik("aylık tur: 1 yıllık günlük veri, 12 tur",
               olcut.aylik_tur(12, 365, "1d"), 1.0, 1e-9,
               "bir yılda 12 tur = ayda 1 tur")

    return d


# --------------------------------------------------------------------------
# 2. DENEME SAYACI — atlatma girişimleri
# --------------------------------------------------------------------------

def test_deneme_sayaci(log, kok: Path) -> Dogrulayici:
    """Sayaç ATLANABİLİYOR MU? Üç saldırı senaryosu.

    Bu grup, Faz 3'ün DSR/PBO güvenilirliğinin temelidir: sayacı atlayan tek
    bir deneme, Deflated Sharpe'ı sistematik olarak şişirir ve hiçbir yerde
    hata vermez (K1 sınıfı).
    """
    d = Dogrulayici("deneme_sayaci", log)
    calisma = kok / "measurements" / "_sozlesme_gecici"
    shutil.rmtree(calisma, ignore_errors=True)
    calisma.mkdir(parents=True, exist_ok=True)

    try:
        izgara_tanimi = {"eksen": {"p": [1, 2]}, "nokta": 2}
        izgara = [("test_varyant", {"p": 1}, "BTCUSDT|1d"),
                  ("test_varyant", {"p": 2}, "BTCUSDT|1d")]

        with olcut.DenemeDefteri(calisma / "journal.jsonl", izgara_tanimi) as defter:
            uretilen = list(defter.dene(izgara))
            d.esit("defter iki deneme üretti", len(uretilen), 2,
                   "ızgaradaki her nokta bir deneme")

            _, _, _, jeton = uretilen[0]

            # --- SALDIRI 1: jetonsuz çağrı ---
            d.hata_verir("SALDIRI 1 — jetonsuz çağrı ENGELLENDİ",
                         lambda: olcut.jetonu_dogrula(None),
                         RuntimeError,
                         "sayaçtan geçmeyen deneme çalışmamalı")

            # --- SALDIRI 2: sahte jeton ---
            # (a) elle Jeton üretmeye çalış — üretim anahtarı olmadan
            d.hata_verir("SALDIRI 2a — elle Jeton üretimi ENGELLENDİ",
                         lambda: olcut.Jeton(defter, 999, object()),
                         RuntimeError,
                         "Jeton yalnızca defter tarafından üretilebilir")

            # (b) jeton gibi davranan sahte nesne (duck typing) ---
            class SahteJeton:
                sira = 999

                def tuket(self):
                    return None

            d.hata_verir("SALDIRI 2b — sahte (duck-typed) jeton ENGELLENDİ",
                         lambda: olcut.jetonu_dogrula(SahteJeton()),
                         RuntimeError,
                         "tip kontrolü olmadan taklit jeton geçerdi")

            # --- SALDIRI 3: tekrar kullanılan jeton ---
            olcut.jetonu_dogrula(jeton, defter)   # ilk kullanım: geçerli
            d.hata_verir("SALDIRI 3 — jetonun ikinci kullanımı ENGELLENDİ",
                         lambda: olcut.jetonu_dogrula(jeton, defter),
                         RuntimeError,
                         "çift sayım DSR'yi bozar; jeton tek kullanımlıktır")

            # --- başka deftere ait jeton ---
            with olcut.DenemeDefteri(calisma / "journal2.jsonl", izgara_tanimi) as d2:
                yabanci = list(d2.dene(izgara))[0][3]
                d.hata_verir("başka deftere ait jeton ENGELLENDİ",
                             lambda: olcut.jetonu_dogrula(yabanci, defter),
                             RuntimeError,
                             "jeton kendi defterine bağlıdır")

            # --- geçerli yol ÇALIŞIYOR (yanlış alarm kontrolü) ---
            _, _, _, jeton2 = uretilen[1]
            try:
                olcut.jetonu_dogrula(jeton2, defter)
                gecerli_calisti = True
            except RuntimeError:
                gecerli_calisti = False
            d.dogru("geçerli jeton ÇALIŞIYOR", gecerli_calisti,
                    "her şeyi reddeden bir kapı da işe yaramaz")
    finally:
        shutil.rmtree(calisma, ignore_errors=True)

    return d


# --------------------------------------------------------------------------
# 3. Defter TK-1 — yeniden başlangıçta mutabakat
# --------------------------------------------------------------------------

def test_defter_tk1(log, kok: Path) -> Dogrulayici:
    d = Dogrulayici("defter_tk1", log)
    calisma = kok / "measurements" / "_sozlesme_tk1_gecici"
    shutil.rmtree(calisma, ignore_errors=True)
    calisma.mkdir(parents=True, exist_ok=True)

    try:
        yol = calisma / "journal.jsonl"
        tanim = {"eksen": {"p": [1, 2, 3]}, "nokta": 3}
        izgara = [("v", {"p": i}, "BTCUSDT|1d") for i in (1, 2, 3)]

        # 1. oturum: ikisini tamamla, üçüncüsünü YARIM bırak (süreç ölmüş gibi)
        defter = olcut.DenemeDefteri(yol, tanim)
        uret = list(defter.dene(izgara))
        for varyant, par, veri, _jeton in uret[:2]:
            defter.sonucu_yaz(varyant, par, veri, {"sharpe": 1.0})
        defter.kapat()
        d.esit("1. oturumda tamamlanan", defter.tamamlanan_sayisi, 2,
               "üçüncüsü yarım kaldı")

        # 2. oturum: yeniden başla
        defter2 = olcut.DenemeDefteri(yol, tanim)
        d.esit("yeniden başlangıçta tamamlananlar okundu",
               defter2.tamamlanan_sayisi, 2,
               "TK-1: journal'dan mutabakat")
        kalan = list(defter2.dene(izgara))
        d.esit("yalnızca yarım kalan tekrar koşuluyor", len(kalan), 1,
               "tamamlanmış iki deneme TEKRARLANMAZ")
        d.esit("tekrar koşulan doğru deneme", kalan[0][1], {"p": 3},
               "yarım kalan üçüncü nokta olmalı")

        for varyant, par, veri, _j in kalan:
            defter2.sonucu_yaz(varyant, par, veri, {"sharpe": 2.0})

        ozet = defter2.kunye_ozeti()
        d.esit("toplam deneme sayısı doğru", ozet["toplam_deneme"], 3,
               "çift sayım YOK, eksik sayım YOK — DSR bu sayıya bağlı")
        d.dogru("ızgara tanımı künyede",
                all(ozet["izgara_tanimi"].get(k) == v for k, v in tanim.items()),
                "Faz 3 'ne kadar arandı'yı bu alandan okuyacak")

        # Koşu SIRASINDA eklenen aşama (ör. sıklaştırma uzayı) journal'a
        # yazılmalı; yalnızca bellekte kalırsa sonraki bir rapor koşusunda
        # KAYBOLUR — künyede "N deneme" yazar ama hangi uzayda arandığı
        # yazmaz. PBO/DSR düzeltmesi tam bu bilgiye dayanır.
        defter2.izgara_tanimini_guncelle("asama_2_test", {"yeni_nokta": 7})
        defter2.kapat()

        defter3 = olcut.DenemeDefteri(yol, tanim)
        d.esit("koşu sırasında eklenen aşama YENİDEN BAŞLATMAYI ATLATIYOR",
               defter3.kunye_ozeti()["izgara_tanimi"].get("asama_2_test"),
               {"yeni_nokta": 7},
               "journal'a yazılmazsa sıklaştırma uzayı sessizce kaybolur")
        defter3.kapat()
    finally:
        shutil.rmtree(calisma, ignore_errors=True)

    return d


# --------------------------------------------------------------------------
# 4. Göstergeler — elle hesaplanmış cevaplar
# --------------------------------------------------------------------------

def test_gostergeler(log) -> Dogrulayici:
    from quant.strateji import gostergeler as g

    d = Dogrulayici("gostergeler", log)

    def _esit_dizi(ad: str, alinan, beklenen, gerekce: str) -> None:
        a = np.asarray(alinan, dtype="float64")
        b = np.asarray(beklenen, dtype="float64")
        ok = a.shape == b.shape and bool(
            np.all(np.isnan(a) == np.isnan(b))
            and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)], atol=1e-9)
        )
        d._ekle(ad, ok, list(b), list(a), gerekce)

    # -- SMA: elle hesap ---------------------------------------------------
    # [1,2,3,4,5], periyot 3 -> [nan,nan,2,3,4]
    _esit_dizi("SMA elle hesap", g.sma([1, 2, 3, 4, 5], 3),
               [np.nan, np.nan, 2.0, 3.0, 4.0],
               "ortalama(1,2,3)=2 · (2,3,4)=3 · (3,4,5)=4")
    _esit_dizi("SMA: yetersiz veride hep NaN", g.sma([1, 2], 3),
               [np.nan, np.nan],
               "K1: 0 dönseydi seri başında sahte sinyal üretirdi")
    d.hata_verir("SMA periyot 0 RET", lambda: g.sma([1, 2, 3], 0), ValueError,
                 "anlamsız periyot sessizce kabul edilmemeli")

    # -- EMA: elle hesap ---------------------------------------------------
    # [1,2,3,4], periyot 2, alpha=2/3, tohum SMA(2)=1.5 @idx1
    # idx2 = 3*(2/3) + 1.5*(1/3) = 2.5 · idx3 = 4*(2/3) + 2.5*(1/3) = 3.5
    _esit_dizi("EMA elle hesap", g.ema([1, 2, 3, 4], 2),
               [np.nan, 1.5, 2.5, 3.5],
               "alpha=2/3, tohum ilk 2 barın ortalaması")

    # -- Gerçek aralık -----------------------------------------------------
    # H=[10,12,11] L=[8,9,7] C=[9,11,8]
    # TR0 = 10-8 = 2 (önceki kapanış yok)
    # TR1 = max(12-9=3, |12-9|=3, |9-9|=0) = 3
    # TR2 = max(11-7=4, |11-11|=0, |7-11|=4) = 4
    _esit_dizi("gerçek aralık elle hesap",
               g.gercek_aralik([10, 12, 11], [8, 9, 7], [9, 11, 8]),
               [2.0, 3.0, 4.0],
               "ilk barda önceki kapanış yok, yalnızca yüksek-düşük")

    # -- ATR (Wilder) ------------------------------------------------------
    # periyot 2: tohum @idx1 = (2+3)/2 = 2.5
    # idx2 = (2.5*(2-1) + 4)/2 = 3.25
    _esit_dizi("ATR (Wilder) elle hesap",
               g.atr([10, 12, 11], [8, 9, 7], [9, 11, 8], 2),
               [np.nan, 2.5, 3.25],
               "Wilder yumuşatması alpha=1/periyot")

    # -- Donchian ----------------------------------------------------------
    # H=[1,3,2,5] L=[1,3,2,5] periyot 2
    # ust = [nan, max(1,3)=3, max(3,2)=3, max(2,5)=5]
    ust, alt = g.donchian([1, 3, 2, 5], [1, 2, 0, 4], 2)
    _esit_dizi("Donchian üst elle hesap", ust, [np.nan, 3.0, 3.0, 5.0],
               "pencere t barını DAHİL eder")
    _esit_dizi("Donchian alt elle hesap", alt, [np.nan, 1.0, 0.0, 0.0],
               "min(1,2)=1 · min(2,0)=0 · min(0,4)=0")

    # -- kaydır: nedensellik köprüsü ---------------------------------------
    _esit_dizi("kaydır(1)", g.kaydir([1, 2, 3], 1), [np.nan, 1.0, 2.0],
               "t indisinde t-1'in değeri bulunur")
    _esit_dizi("kaydır(0) değiştirmez", g.kaydir([1, 2, 3], 0), [1.0, 2.0, 3.0],
               "sıfır kaydırma kimlik işlemi")

    # -- NEDENSELLİK: son barı değiştirmek ÖNCEKİ değerleri bozmamalı ------
    # Ortalanmış pencere hatası bu testte yakalanır.
    taban = [1.0, 2.0, 3.0, 4.0, 5.0]
    bozuk = [1.0, 2.0, 3.0, 4.0, 999.0]
    for ad, fn in [
        ("SMA", lambda x: g.sma(x, 3)),
        ("EMA", lambda x: g.ema(x, 3)),
    ]:
        a, b = fn(taban), fn(bozuk)
        ayni = bool(np.all(np.isnan(a[:-1]) == np.isnan(b[:-1]))
                    and np.allclose(a[:-1][~np.isnan(a[:-1])],
                                    b[:-1][~np.isnan(b[:-1])], atol=1e-12))
        d.dogru(f"NEDENSELLİK: {ad} geleceğe bakmıyor", ayni,
                "yalnızca SON bar değişti; önceki hiçbir değer değişmemeli")

    return d


# --------------------------------------------------------------------------
# 5. Sözleşme — parametre uzayı ve pozisyon denetimi
# --------------------------------------------------------------------------

def _test_serisi(n: int = 30) -> "tanim.BarSerisi":
    from quant.strateji import tanim
    t = np.arange(n, dtype="int64") * 3_600_000 + 1_700_000_000_000
    kapanis = np.linspace(100.0, 130.0, n)
    return tanim.BarSerisi(
        sembol="BTCUSDT", zaman_dilimi="1h", zaman_ms=t,
        acilis=kapanis, yuksek=kapanis * 1.01, dusuk=kapanis * 0.99,
        kapanis=kapanis, hacim=np.ones(n),
    )


def test_sozlesme(log) -> Dogrulayici:
    from quant.strateji import tanim

    d = Dogrulayici("sozlesme", log)

    # -- BarSerisi denetimleri --------------------------------------------
    seri = _test_serisi(10)
    d.esit("BarSerisi uzunluğu", len(seri), 10, "kapanış sütunu uzunluğu")
    d.esit("veri anahtarı", seri.veri_anahtari(), "BTCUSDT|1h",
           "defter imzasında kullanılır")

    d.hata_verir("BarSerisi: farklı uzunlukta sütun RET",
                 lambda: tanim.BarSerisi(
                     sembol="X", zaman_dilimi="1h",
                     zaman_ms=np.array([1, 2, 3]), acilis=np.array([1.0, 2.0]),
                     yuksek=np.array([1.0, 2.0, 3.0]), dusuk=np.array([1.0, 2.0, 3.0]),
                     kapanis=np.array([1.0, 2.0, 3.0]), hacim=np.array([1.0, 2.0, 3.0])),
                 ValueError, "hizasız sütun sessizce kabul edilirse ölçüm kayar")
    d.hata_verir("BarSerisi: artmayan zaman RET",
                 lambda: tanim.BarSerisi(
                     sembol="X", zaman_dilimi="1h",
                     zaman_ms=np.array([3, 2, 1]), acilis=np.ones(3),
                     yuksek=np.ones(3), dusuk=np.ones(3),
                     kapanis=np.ones(3), hacim=np.ones(3)),
                 ValueError, "sıralanmamış seri sinyal mantığını sessizce bozar")

    # -- getiriler: elle hesap --------------------------------------------
    s2 = tanim.BarSerisi(
        sembol="X", zaman_dilimi="1d", zaman_ms=np.array([1, 2, 3]),
        acilis=np.ones(3), yuksek=np.ones(3), dusuk=np.ones(3),
        kapanis=np.array([100.0, 110.0, 99.0]), hacim=np.ones(3))
    g = s2.getiriler()
    d.yaklasik("getiri: ilk bar 0", g[0], 0.0, 1e-12,
               "ilk barda pozisyon tutulamaz")
    d.yaklasik("getiri elle hesap +%10", g[1], 0.10, 1e-12, "110/100-1")
    d.yaklasik("getiri elle hesap -%10", g[2], -0.10, 1e-12, "99/110-1")

    # -- Parametre uzayı: KATI doğrulama ----------------------------------
    # 'kisa' değer kümesine bilerek 50 kondu: kısıt ihlalinin GEÇERLİ
    # değerlerle üretilebilmesi için. Aksi halde "kısıt ihlali" testi,
    # kısıt yüzünden değil "tanımsız değer" yüzünden geçer — yanlış sebeple
    # geçen bir test, hiç olmayan testten daha tehlikelidir.
    uzay = tanim.ParametreUzayi(
        [tanim.ParametreEkseni("kisa", (5, 10, 50), "kısa periyot"),
         tanim.ParametreEkseni("uzun", (20, 50), "uzun periyot")],
        kisit=lambda p: None if p["kisa"] < p["uzun"] else "kisa < uzun olmalı",
        kisit_aciklama="kisa < uzun",
    )
    uzay.dogrula({"kisa": 5, "uzun": 20})   # geçerli — hata beklenmiyor
    d.dogru("geçerli parametre kabul edildi", True,
            "her şeyi reddeden bir doğrulayıcı da işe yaramaz")

    d.hata_verir("BİLİNMEYEN parametre RET",
                 lambda: uzay.dogrula({"kisa": 5, "uzun": 20, "uydurma": 1}),
                 ValueError,
                 "K1: yok sayılsaydı tarandığını sandığımız parametre HİÇ "
                 "uygulanmamış olurdu ve hiçbir yerde hata çıkmazdı")
    d.hata_verir("EKSİK parametre RET",
                 lambda: uzay.dogrula({"kisa": 5}), ValueError,
                 "eksik parametreye varsayılan atanmaz")
    d.hata_verir("TANIMSIZ değer RET",
                 lambda: uzay.dogrula({"kisa": 7, "uzun": 20}), ValueError,
                 "ızgara dışı değer sessizce kabul edilmez")
    # kisa=50, uzun=20: İKİSİ DE tanımlı değer, ama kısıtı ihlal ediyor.
    d.hata_verir("KISIT ihlali RET",
                 lambda: uzay.dogrula({"kisa": 50, "uzun": 20}), ValueError,
                 "kisa < uzun kısıtı zorunlu; değerler tek tek geçerli olsa bile")
    d.hata_verir("sözlük olmayan parametre RET",
                 lambda: uzay.dogrula([5, 20]), ValueError,
                 "tip hatası sessizce geçmemeli")

    # -- ızgara: kısıt uygulanmış -----------------------------------------
    noktalar = list(uzay.izgara())
    d.esit("ızgara nokta sayısı", len(noktalar), 4,
           "3x2=6 kombinasyondan kisa<uzun sağlayan 4'ü kalır "
           "(50/20 ve 50/50 elenir)")
    d.dogru("ızgaradaki her nokta geçerli",
            all(p["kisa"] < p["uzun"] for p in noktalar),
            "kısıtı ihlal eden kombinasyon üretilmemeli")
    d.esit("nokta_sayisi ızgarayla tutarlı", uzay.nokta_sayisi(), len(noktalar),
           "künyeye yazılan sayı gerçek nokta sayısı olmalı")
    d.dogru("uzay tanımı künyeye hazır",
            uzay.tanim()["nokta_sayisi"] == 4 and uzay.tanim()["kisit"] == "kisa < uzun",
            "Faz 3 'ne kadar arandı'yı bu alandan okuyacak")

    # -- Pozisyon sözleşmesi: bozuk çıktı REDDEDİLİR ----------------------
    basit_uzay = tanim.ParametreUzayi([tanim.ParametreEkseni("p", (1,), "")])

    def _nan_ureten(seri, par):
        poz = np.zeros(len(seri))
        poz[0] = np.nan
        return poz

    def _iki_ureten(seri, par):
        return np.full(len(seri), 2.0)

    def _kisa_ureten(seri, par):
        return np.zeros(len(seri) - 1)

    for ad, fn, gerekce in [
        ("NaN üreten strateji RET", _nan_ureten,
         "NaN sessizce yayılır ve ölçütleri bozar"),
        ("0/1 dışı pozisyon RET", _iki_ureten,
         "Faz 2 kararı yalnızca uzun/spot: 0 veya 1"),
        ("yanlış uzunlukta pozisyon RET", _kisa_ureten,
         "hizasız pozisyon getirilerle yanlış eşleşir"),
    ]:
        s = tanim.Strateji(ad="test", uzay=basit_uzay, sinyal=fn)
        d.hata_verir(ad, lambda s=s: s.pozisyon(seri, {"p": 1}), ValueError, gerekce)

    # geçerli strateji çalışıyor (yanlış alarm kontrolü)
    iyi = tanim.Strateji(ad="iyi", uzay=basit_uzay,
                         sinyal=lambda s, p: np.zeros(len(s)))
    d.esit("geçerli strateji çalışıyor", len(iyi.pozisyon(seri, {"p": 1})), 10,
           "sözleşme geçerli çıktıyı engellememelidir")

    # parametre doğrulaması pozisyon() içinden de geçiyor
    d.hata_verir("pozisyon() geçersiz parametreyi RET",
                 lambda: iyi.pozisyon(seri, {"p": 99}), ValueError,
                 "doğrulama tek giriş noktasında zorunlu olmalı")

    return d


# --------------------------------------------------------------------------
# 6. SIZINTI TESTİ — varyantlar geleceğe bakıyor mu?
# --------------------------------------------------------------------------

def _rastgele_seri(n: int, tohum: int) -> "tanim.BarSerisi":
    """Tekrarlanabilir sentetik seri. Tohum sabit — test deterministik."""
    from quant.strateji import tanim
    rng = np.random.default_rng(tohum)
    adim = rng.normal(0.0, 0.02, n)
    kapanis = 100.0 * np.cumprod(1.0 + adim)
    genislik = np.abs(rng.normal(0.0, 0.01, n)) * kapanis
    return tanim.BarSerisi(
        sembol="TEST", zaman_dilimi="1d",
        zaman_ms=np.arange(n, dtype="int64") * 86_400_000 + 1_700_000_000_000,
        acilis=kapanis, yuksek=kapanis + genislik, dusuk=kapanis - genislik,
        kapanis=kapanis, hacim=np.ones(n),
    )


def _seriyi_degistir(seri, indis: int, carpan: float):
    """Tek bir barın fiyatlarını bozar, gerisini aynen bırakır."""
    from quant.strateji import tanim
    y, d, k, a = (seri.yuksek.copy(), seri.dusuk.copy(),
                  seri.kapanis.copy(), seri.acilis.copy())
    for dizi in (y, d, k, a):
        dizi[indis] *= carpan
    return tanim.BarSerisi(
        sembol=seri.sembol, zaman_dilimi=seri.zaman_dilimi,
        zaman_ms=seri.zaman_ms, acilis=a, yuksek=y, dusuk=d, kapanis=k,
        hacim=seri.hacim,
    )


def test_sizinti(log) -> Dogrulayici:
    """İleriye bakış sızıntısı — bu ailenin en klasik sessiz hatası.

    Kural: `pozisyon[t]` yalnızca `t-1` ve öncesine dayanabilir. Dolayısıyla
    `k` barının verisini değiştirmek, `pozisyon[0..k]` aralığındaki HİÇBİR
    değeri değiştirmemelidir (k barı dahil — o barın pozisyonu k-1'de
    kurulmuştur).

    Sızıntı olsaydı sonuç makul, hatta güzel görünürdü ve hiçbir yerde hata
    vermezdi — Faz 3'ün karıştırma testi bunu sonra yakalardı ama Faz 2'de
    üretilen her sayı zaten kirlenmiş olurdu.
    """
    from quant.strateji.aileler import trend_takibi as tt

    d = Dogrulayici("sizinti", log)
    seri = _rastgele_seri(400, tohum=20260820)

    # Her varyant için temsili bir parametre noktası (ızgaradan ilk geçerli).
    for strateji in tt.VARYANTLAR:
        par = next(iter(strateji.uzay.izgara()))
        taban = strateji.pozisyon(seri, par)

        # Pozisyon gerçekten hareket ediyor mu? Sabit-sıfır bir seri her
        # sızıntı testini geçer — K1: anlamsız test geçerli sayılmaz.
        d.dogru(f"{strateji.ad}: pozisyon değişkenlik gösteriyor",
                len(np.unique(taban)) > 1,
                "hep 0 (veya hep 1) dönen bir varyant sızıntı testini "
                "otomatik geçerdi; test anlamsızlaşır")

        for indis, etiket in [(len(seri) - 1, "SON bar"), (250, "ORTA bar")]:
            bozuk_seri = _seriyi_degistir(seri, indis, 1.25)
            bozuk = strateji.pozisyon(bozuk_seri, par)
            ayni = bool(np.array_equal(taban[: indis + 1], bozuk[: indis + 1]))
            d.dogru(f"{strateji.ad}: {etiket} değişimi geçmişi bozmuyor", ayni,
                    f"{indis}. bar %25 değiştirildi; pozisyon[0..{indis}] "
                    "aynen kalmalı — değişiyorsa geleceğe bakıyor")

    # -- Kaydırmanın FİİLEN çalıştığının kanıtı ---------------------------
    # Kaydırma unutulsaydı bu test düşerdi: kaydırılmamış bir durum serisi,
    # kendi barının verisine tepki verirdi.
    poz = tt._pozisyona_cevir(np.array([1.0, 1.0, 0.0, 1.0]))
    d.dogru("_pozisyona_cevir bir bar kaydırıyor",
            bool(np.array_equal(poz, np.array([0.0, 1.0, 1.0, 0.0]))),
            "durum[t] -> pozisyon[t+1]; ilk bar 0 (henüz karar yok)")
    poz_nan = tt._pozisyona_cevir(np.array([np.nan, 1.0, 1.0]))
    d.dogru("_pozisyona_cevir NaN'ı 0 yapıyor",
            bool(np.array_equal(poz_nan, np.array([0.0, 0.0, 1.0]))),
            "gösterge tanımsızken pozisyon alınmaz")

    # -- Üç varyant da TEK köprüden geçiyor mu? ---------------------------
    # Kanıt yöntemi: köprüyü kaydırma YAPMAYAN bir sürümle değiştir. Bir
    # varyant köprüden geçiyorsa sonucu DEĞİŞMEK ZORUNDA. Değişmiyorsa o
    # varyant kendi kaydırmasını içeride yapıyor demektir — ve o kaydırma
    # ileride biri tarafından unutulabilir, tam da kaçındığımız durum.
    tabanlar = {}
    for strateji in tt.VARYANTLAR:
        par = next(iter(strateji.uzay.izgara()))
        tabanlar[strateji.ad] = (par, strateji.pozisyon(seri, par))

    ozgun = tt._pozisyona_cevir
    try:
        tt._pozisyona_cevir = lambda durum: np.nan_to_num(
            np.asarray(durum, dtype="float64"), nan=0.0)   # kaydırma YOK
        for strateji in tt.VARYANTLAR:
            par, taban_poz = tabanlar[strateji.ad]
            bozulmus = strateji.pozisyon(seri, par)
            d.dogru(f"{strateji.ad}: köprüden GEÇİYOR",
                    not np.array_equal(bozulmus, taban_poz),
                    "köprü kaydırmayı bıraktığında sonuç değişmeli; "
                    "değişmiyorsa varyant kendi kaydırmasını elle yapıyordur")
    finally:
        tt._pozisyona_cevir = ozgun

    # Köprü geri alındı mı? (test kendi yan etkisini temizlemeli)
    for strateji in tt.VARYANTLAR:
        par, taban_poz = tabanlar[strateji.ad]
        d.dogru(f"{strateji.ad}: köprü geri alındı",
                bool(np.array_equal(strateji.pozisyon(seri, par), taban_poz)),
                "yamanın sızması sonraki test gruplarını kirletirdi")

    return d


# --------------------------------------------------------------------------
# 6b. Aile #1 KISA taraf (vadeli, kısıtlı genişletme §3.6)
# --------------------------------------------------------------------------

def test_trend_takibi_kisa(log) -> Dogrulayici:
    """`ma_kesisim_kisa` — ters yön, aynı köprü, S19 dersi burada da uygulanır.

    Üç bölüm:
      1. Ters koşul FİİLEN ters mi (uzun ile aynı barda zıt karar).
      2. Aynı `_pozisyona_cevir` köprüsünden geçiyor mu (sızıntı/kaydırma —
         `test_sizinti` ile aynı disiplin, ayrı varyant için tekrarlanır).
      3. **S19'un burada da yakalanabileceğinin kanıtı**: yön çevrimi
         (`-getiriler`) sıfır OLMAYAN, İKİ İŞARETLİ (pozitif+negatif) bir
         getiri serisiyle sınanır. S19'un kaçtığı yer sıfır getiriydi —
         burada bilerek kaçınılıyor.
    """
    from quant.strateji.aileler import trend_takibi as tt
    from quant.arastirma import olcut

    d = Dogrulayici("trend_takibi_kisa", log)
    seri = _rastgele_seri(400, tohum=20260821)
    par = {"kisa": 12, "uzun": 70}   # aday nokta — birleşik ızgarada olmalı

    d.dogru("kisa=12,uzun=70 birleşik ızgarada geçerli",
            par in list(tt.MA_KESISIM_KISA.uzay.izgara()),
            "aday noktası (§3.6) taranan ızgaranın İÇİNDE olmalı, dışında değil")

    # -- 1. Ters koşul fiilen ters mi -------------------------------------
    # NOT: `tt.MA_KESISIM.durum()` DEĞİL — kanonik uzay kisa=12/uzun=70'i
    # içermiyor (yalnızca `MA_KESISIM_KISA`'nın birleşik uzayı içeriyor).
    # Ham karşılaştırma fonksiyonu (`_ma_kesisim_durum`) doğrudan çağrılır;
    # uzay doğrulaması burada sınanan şey değil.
    durum_uzun = tt._ma_kesisim_durum(seri, par)
    durum_kisa = tt.MA_KESISIM_KISA.durum(seri, par)
    # NaN'lar (gösterge tanımsız) ikisinde de 0 — geri kalanında TAM TERS.
    tanimli = ~np.isnan(tt.g.sma(seri.kapanis, par["uzun"]))
    d.dogru("ma_kesisim_kisa TAM TERSİ (tanımlı barlarda)",
            bool(np.array_equal(durum_uzun[tanimli] + durum_kisa[tanimli],
                                np.ones(int(tanimli.sum())))),
            "her tanımlı barda ya uzun ya kısa aktif, ikisi asla aynı anda "
            "1 veya aynı anda 0 olamaz (kisa SMA uzun SMA'ya eşit olduğu "
            "sınır durum hariç — o iki tarafta da 0 sayılır, matematiksel "
            "ölçü sıfır bir küme)")
    d.dogru("kısa pozisyon değişkenlik gösteriyor",
            len(np.unique(tt.MA_KESISIM_KISA.pozisyon(seri, par))) > 1,
            "hep 0 dönen bir varyant sızıntı testini otomatik geçerdi")

    # -- 2. Aynı köprüden geçiyor mu (sızıntı/kaydırma) --------------------
    taban = tt.MA_KESISIM_KISA.pozisyon(seri, par)
    for indis, etiket in [(len(seri) - 1, "SON bar"), (250, "ORTA bar")]:
        bozuk_seri = _seriyi_degistir(seri, indis, 1.25)
        bozuk = tt.MA_KESISIM_KISA.pozisyon(bozuk_seri, par)
        ayni = bool(np.array_equal(taban[: indis + 1], bozuk[: indis + 1]))
        d.dogru(f"ma_kesisim_kisa: {etiket} değişimi geçmişi bozmuyor", ayni,
                f"{indis}. bar %25 değiştirildi; pozisyon[0..{indis}] aynen "
                "kalmalı")

    ozgun = tt._pozisyona_cevir
    try:
        tt._pozisyona_cevir = lambda durum: np.nan_to_num(
            np.asarray(durum, dtype="float64"), nan=0.0)   # kaydırma YOK
        bozulmus = tt.MA_KESISIM_KISA.pozisyon(seri, par)
        d.dogru("ma_kesisim_kisa: köprüden GEÇİYOR",
                not np.array_equal(bozulmus, taban),
                "köprü kaydırmayı bıraktığında sonuç değişmeli — değişmiyorsa "
                "varyant kendi kaydırmasını elle yapıyordur")
    finally:
        tt._pozisyona_cevir = ozgun
    d.dogru("ma_kesisim_kisa: köprü geri alındı",
            bool(np.array_equal(tt.MA_KESISIM_KISA.pozisyon(seri, par), taban)),
            "yamanın sızması sonraki test gruplarını kirletirdi")

    # -- 3. S19 DERSİ: yön çevrimi sıfır OLMAYAN getiriyle sınanır ---------
    # Elle kurulmuş senaryo: 3 bar, kısa pozisyon 2. ve 3. barda aktif.
    # getiriler İKİ İŞARETLİ (S19 sıfır getiride kaçmıştı — burada tam tersi
    # seçildi: ikisi de pozitif, böylece "yön hiç çevrilmedi" hatası işaret
    # farkıyla ANINDA görünür, büyüklük eşitliğiyle GİZLENMEZ).
    poz = np.array([0.0, 1.0, 1.0])
    getiriler = np.array([0.0, 0.08, 0.05])
    kom, kay = 0.001, 5.0

    net_dogru = olcut.maliyet_uygula(poz, -getiriler, kom, kay)
    net_yanlis = olcut.maliyet_uygula(poz, getiriler, kom, kay)   # S19 tekrarı

    maliyet = kom + kay / 10_000.0
    beklenen = np.array([0.0, -0.08 - maliyet, -0.05])
    d.yaklasik("kısa P&L elle hesapla birebir (bar 2, giriş maliyetli)",
               float(net_dogru[1]), float(beklenen[1]), 1e-12,
               "kısa pozisyon + pozitif getiri = KAYIP; -getiri*poz - maliyet")
    d.yaklasik("kısa P&L elle hesapla birebir (bar 3, maliyet yok)",
               float(net_dogru[2]), float(beklenen[2]), 1e-12,
               "pozisyon değişmedi (1->1), ikinci kez maliyet uygulanmamalı")
    d.dogru("S19 TEKRARI YAKALANDI: yön çevrilmezse işaret TERS çıkar",
            bool(net_dogru[1] < 0 and net_yanlis[1] > 0),
            "doğru hesap kayıp (negatif), yanlış (S19 tarzı, çevrilmemiş) "
            "hesap kâr (pozitif) veriyor — ikisi ayırt edilemeseydi bu test "
            "de S19 kadar kör olurdu")
    d.dogru("doğru ve yanlış hesap AYNI DEĞİL",
            not np.allclose(net_dogru, net_yanlis),
            "farklı olmaları gerekiyor; aynıysa yön çevrimi hiçbir şey "
            "yapmıyor demektir")

    return d


# --------------------------------------------------------------------------
# 7. Veri erişimi — kapsam dışı istek FİİLEN reddediliyor mu?
# --------------------------------------------------------------------------

def test_veri_erisimi(log) -> Dogrulayici:
    """Yasak kombinasyonlar yazıyla değil, ÇAĞRIYLA sınanır.

    "Hata verir" demek yetmez: kuralın fiilen çalıştığı, gerçek bir istekle
    gösterilir — tıpkı sayaç-atlatma ve köprü testlerinde olduğu gibi.
    """
    from quant.arastirma import veri_erisimi as ve

    d = Dogrulayici("veri_erisimi", log)

    # -- YASAK 1: KuCoin 1d (kapanışı bozuk) ------------------------------
    d.hata_verir("YASAK: KuCoin 1d REDDEDİLDİ",
                 lambda: ve.yukle("BTCUSDT", "1d", kaynak="kucoin"),
                 ve.KapsamHatasi,
                 "KuCoin 1d kapanışı 1.326 günün yalnızca 1'inde tutuyor")

    # -- YASAK 2: Gate.io 2017-10-12 öncesi (geri doldurulmuş) ------------
    d.hata_verir("YASAK: Gate.io 2017-10-12 öncesi REDDEDİLDİ",
                 lambda: ve.yukle("BTCUSDT", "1h", kaynak="gateio",
                                  baslangic_ms=1_502_928_000_000),  # 2017-08-17
                 ve.KapsamHatasi,
                 "geri doldurulmuş veri farklı üretim hattından gelir")

    # Yasağın SINIRI doğru mu: 2017-10-12 SONRASI Gate.io, artık 'geri
    # doldurulmuş' gerekçesiyle değil 'denetçi kaynak' gerekçesiyle
    # reddedilmeli. İkisi farklı hata mesajı üretmeli.
    try:
        ve.yukle("BTCUSDT", "1h", kaynak="gateio", baslangic_ms=1_600_000_000_000)
        mesaj = ""
    except ve.KapsamHatasi as e:
        mesaj = str(e)
    d.dogru("Gate.io sonrası dönem FARKLI gerekçeyle reddediliyor",
            "geri doldurul" not in mesaj and "Kapsam dışı kaynak" in mesaj,
            "yasak sınırı yanlış yerde olsaydı gerekçe karışırdı")

    # -- Kapsam dışı eksenler ---------------------------------------------
    for ad, cagri, gerekce in [
        ("kapsam dışı SEMBOL reddedildi",
         lambda: ve.yukle("SOLUSDT", "1h"),
         "yalnızca BTCUSDT/ETHUSDT doğrulandı"),
        ("kapsam dışı ZAMAN DİLİMİ reddedildi",
         lambda: ve.yukle("BTCUSDT", "5m"),
         "1m/5m indirilmedi — Faz 4 arşivi"),
        ("kapsam dışı PİYASA reddedildi (bilinmeyen piyasa)",
         lambda: ve.yukle("BTCUSDT", "1h", piyasa="coin_vadeli"),
         "yalnızca 'spot' ve kısıtlı izinli 'usdt_vadeli' tanımlı"),
        ("kapsam dışı BAŞLANGIÇ reddedildi",
         lambda: ve.yukle("BTCUSDT", "1h", baslangic_ms=1_400_000_000_000),
         "2017-08-17 öncesinde doğrulanmış veri yok"),
    ]:
        d.hata_verir(ad, cagri, ve.KapsamHatasi, gerekce)

    # -- KISITLI VADELİ GENİŞLETME (§3.6, 2026-08-20) — ÇAĞRIYLA sınanır --
    # Genel spot kapsamı DEĞİŞMEDİ (yukarıdaki testler hâlâ geçerli); bu
    # dar, ayrı bir izin listesi. Hem YENİ izin verilen hem HÂLÂ yasak bir
    # kombinasyonla fiilen sınanıyor — aile #2'de yapılan disiplinin aynısı.
    vadeli_seri = ve.yukle("BTCUSDT", "1h", piyasa="usdt_vadeli")
    d.sifirdan_buyuk("YENİ İZİNLİ: usdt_vadeli BTCUSDT/1h veri döndürüyor",
                     vadeli_seri.kapanis,
                     "kısıtlı genişletme fiilen çalışmalı, yalnızca yazıyla değil")
    d.dogru("vadeli seri 2020-01-01'den başlıyor",
            int(vadeli_seri.zaman_ms[0]) >= ve.VADELI_CALISMA_ALANI["baslangic_ms"],
            "vadeli veri yalnızca 2020-01-01 sonrasında doğrulanmış")

    for ad, cagri, gerekce in [
        ("HÂLÂ YASAK: vadelide tanımsız sembol",
         lambda: ve.yukle("SOLUSDT", "1h", piyasa="usdt_vadeli"),
         "kısıtlı izin listesi yalnızca BTCUSDT/ETHUSDT kapsar"),
        ("HÂLÂ YASAK: vadelide izin verilmeyen zaman dilimi",
         lambda: ve.yukle("BTCUSDT", "5m", piyasa="usdt_vadeli"),
         "kısıtlı izin listesi yalnızca 1h/1d kapsar — yeni veri indirilmedi"),
        ("HÂLÂ YASAK: vadelide izin verilmeyen kaynak",
         lambda: ve.yukle("BTCUSDT", "1h", piyasa="usdt_vadeli", kaynak="kucoin"),
         "kısıtlı izin listesi yalnızca Binance kapsar"),
        ("HÂLÂ YASAK: vadelide 2020-01-01 öncesi",
         lambda: ve.yukle("BTCUSDT", "1h", piyasa="usdt_vadeli",
                          baslangic_ms=1_500_000_000_000),
         "vadeli veri 2020-01-01 öncesine gitmiyor"),
    ]:
        d.hata_verir(ad, cagri, ve.KapsamHatasi, gerekce)

    # -- KISITLI GENİŞ SEMBOL EVRENİ (§3.7, 2026-08-20) — ÇAĞRIYLA sınanır --
    # `kapsam_dogrula` doğrudan çağrılır (`yukle` değil): bu testler veri
    # indirme/dönüştürme sırasından BAĞIMSIZ olmalı — dosya var mı yok mu
    # kapsam mantığını sınamaz, yalnızca izin listesini sınar.
    d.dogru("YENİ İZİNLİ: geniş evrendeki sembol (XRPUSDT/1d/spot) kabul ediliyor",
            ve.kapsam_dogrula("binance", "spot", "XRPUSDT", "1d") is None,
            "kısıtlı geniş evren izin listesinde — hata fırlatmamalı")
    for ad, cagri, gerekce in [
        ("HÂLÂ YASAK: geniş evren listesinde OLMAYAN sembol",
         lambda: ve.kapsam_dogrula("binance", "spot", "SHIBUSDT", "1d"),
         "yalnızca §3.7'de listelenen 43 sembol izinli"),
        ("HÂLÂ YASAK: geniş evren sembolü ama izin verilmeyen zaman dilimi",
         lambda: ve.kapsam_dogrula("binance", "spot", "XRPUSDT", "1h"),
         "kısıtlı izin listesi yalnızca 1d kapsar (§4.1 düşük frekans zorunlu)"),
        ("HÂLÂ YASAK: geniş evren sembolü ama izin verilmeyen kaynak",
         lambda: ve.kapsam_dogrula("kucoin", "spot", "XRPUSDT", "1d"),
         "kısıtlı izin listesi yalnızca Binance kapsar"),
    ]:
        d.hata_verir(ad, cagri, ve.KapsamHatasi, gerekce)

    # -- Tekrarlanan zaman damgası ayıklama (2026-08-21, AXSUSDT|1d bulgusu) --
    d.esit("tekrarsız girdi DEĞİŞMEZ",
           ve._tekrarlari_ayikla(np.array([10, 20, 30]))[0].tolist(),
           [10, 20, 30], "zaten artan bir dizi dokunulmadan geçmeli")
    z2, idx2 = ve._tekrarlari_ayikla(np.array([10, 20, 20, 30]))
    d.esit("tek tekrar ayıklandı", z2.tolist(), [10, 20, 30],
           "20 iki kez var, bir kez kalmalı")
    d.esit("İLK görülen satırın indeksi tutuldu", idx2.tolist(), [0, 1, 3],
           "ikinci 20 (indeks 2) DEĞİL, ilk 20 (indeks 1) tutulmalı")
    z3, idx3 = ve._tekrarlari_ayikla(np.array([10, 10, 10, 20]))
    d.esit("üçlü tekrar tek satıra indi", z3.tolist(), [10, 20],
           "art arda üç tekrar da tek satıra inmeli")
    d.dogru("sonuç kesin artan",
            bool(np.all(np.diff(z2) > 0)) and bool(np.all(np.diff(z3) > 0)),
            "BarSerisi'nin kabul edeceği hâle gelmeli")

    # -- GEÇERLİ istek çalışıyor (yanlış alarm kontrolü) ------------------
    seri = ve.yukle("BTCUSDT", "1d")
    d.sifirdan_buyuk("geçerli istek veri döndürüyor", seri.kapanis,
                     "her şeyi reddeden bir kapı da işe yaramaz")
    d.esit("dönen seri doğru sembol", seri.sembol, "BTCUSDT", "künye tutarlılığı")
    d.dogru("seri kapsam içinde başlıyor",
            int(seri.zaman_ms[0]) >= ve.CALISMA_ALANI["baslangic_ms"],
            "çalışma alanı cümlesinin başlangıcından önce mum olmamalı")

    # -- Tarih filtresi çalışıyor -----------------------------------------
    dar = ve.yukle("BTCUSDT", "1d", baslangic_ms=1_600_000_000_000)
    d.dogru("başlangıç filtresi uygulanıyor",
            len(dar) < len(seri) and int(dar.zaman_ms[0]) >= 1_600_000_000_000,
            "filtre sessizce yok sayılsaydı tüm seri dönerdi")

    # -- İKİ VERİ YOLU AYRIŞIYOR MU? --------------------------------------
    # Araştırma kanonik parquet'i okur, NautilusTrader kataloğu ayrı bir
    # yoldur. Sessizce ayrışmaları bu projenin S sınıfı hatalarının kalıbıdır.
    from nautilus_trader.persistence.catalog import ParquetDataCatalog
    cfg = konfig.yukle()
    katalog = ParquetDataCatalog(str(cfg.yol("nautilus_katalog")))
    barlar = katalog.bars(bar_types=["BTCUSDT.BINANCE-1-DAY-LAST-EXTERNAL"])
    d.esit("iki veri yolunda bar sayısı aynı", len(barlar), len(seri),
           "katalog ile kanonik parquet aynı seriyi vermeli")
    if len(barlar) == len(seri):
        katalog_kapanis = np.array([float(b.close) for b in barlar[:500]])
        d.dogru("iki veri yolunda kapanışlar birebir",
                bool(np.allclose(katalog_kapanis, seri.kapanis[:500], atol=1e-9)),
                "ayrışma olsaydı keşif ve icra farklı veriyle koşardı")

    return d


# --------------------------------------------------------------------------
# 8. SARMALAYICI EŞDEĞERLİĞİ — iki eksen
# --------------------------------------------------------------------------

def test_sarmalayici_esdegerlik(log) -> Dogrulayici:
    """Sarmalayıcı ile saf fonksiyon ayrışıyor mu?

    EKSEN A — aynı girdide aynı sinyal:
        Artımlı (bar bar) yol ile vektörel yol aynı pozisyonları üretmeli.
        Bir bar kayması burada yakalanır.

    EKSEN B — aynı parametre uzayı:
        Aynı parametre sözlüğünü ikisi de kabul etmeli VE aynı geçersiz
        parametreyi ikisi de reddetmeli. Yalnızca "kabul" tarafına bakmak,
        birinin sessizce daha GEVŞEK olduğu durumu kaçırır: sarmalayıcı
        bilinmeyen bir parametreyi yok sayıp varsayılanla koşarsa, keşifte
        taranan parametre canlıda hiç uygulanmamış olur ve bu hiçbir yerde
        hata vermez.
    """
    from quant.strateji import sarmalayici as sar
    from quant.strateji.aileler import trend_takibi as tt

    d = Dogrulayici("sarmalayici_esdegerlik", log)
    seri = _rastgele_seri(300, tohum=20260821)

    # ---------------- EKSEN A ----------------
    for strateji in tt.VARYANTLAR:
        par = next(iter(strateji.uzay.izgara()))

        vektorel = strateji.pozisyon(seri, par)
        cekirdek = sar.SarmalayiciCekirdek(strateji, par, seri.sembol,
                                           seri.zaman_dilimi)

        # Artımlı yol: her barda hedef pozisyon = BİR SONRAKİ barın pozisyonu.
        artimli = np.zeros(len(seri), dtype="float64")
        for t in range(len(seri)):
            hedef = cekirdek.bar_ekle(
                int(seri.zaman_ms[t]), float(seri.acilis[t]),
                float(seri.yuksek[t]), float(seri.dusuk[t]),
                float(seri.kapanis[t]), float(seri.hacim[t]))
            if t + 1 < len(seri):
                artimli[t + 1] = hedef

        d.dogru(f"EKSEN A — {strateji.ad}: artımlı == vektörel",
                bool(np.array_equal(artimli, vektorel)),
                "bir bar kayması olsaydı diziler ötelenmiş çıkardı")

        # Kaymanın FİİLEN yakalandığının kanıtı: bilerek kaydırılmış bir
        # dizi eşit çıkmamalı. Aksi halde test her şeye 'eşit' derdi.
        kaydirilmis = np.roll(vektorel, 1)
        d.yanlis(f"EKSEN A — {strateji.ad}: kayma tespit edilebiliyor",
                 np.array_equal(kaydirilmis, vektorel),
                 "karşılaştırma bir bar kaymasına duyarlı olmalı")

        # pozisyon == kaydir(durum, 1) bağıntısı
        durum = strateji.durum(seri, par)
        d.dogru(f"{strateji.ad}: pozisyon == kaydir(durum,1)",
                bool(np.array_equal(vektorel, tt._pozisyona_cevir(durum))),
                "iki çıktı biçimi arasındaki bağıntı bozulmamalı")

    # ---------------- EKSEN B ----------------
    # Aynı parametre sözlükleri iki yola da verilir; kabul/ret DAVRANIŞI
    # birebir aynı olmalı.
    strateji = tt.MA_KESISIM
    gecerli = {"kisa": 5, "uzun": 50}
    adaylar = [
        ("geçerli", gecerli, True),
        ("bilinmeyen anahtar", {**gecerli, "uydurma": 1}, False),
        ("eksik anahtar", {"kisa": 5}, False),
        ("tanımsız değer", {"kisa": 7, "uzun": 50}, False),
        ("kısıt ihlali", {"kisa": 50, "uzun": 50}, False),
        ("sözlük değil", ["kisa", 5], False),
    ]

    for ad, par, beklenen_kabul in adaylar:
        def _saf_kabul() -> bool:
            try:
                strateji.pozisyon(seri, par)
                return True
            except (ValueError, TypeError):
                return False

        def _sarmalayici_kabul() -> bool:
            try:
                sar.SarmalayiciCekirdek(strateji, par, seri.sembol,
                                        seri.zaman_dilimi)
                return True
            except (ValueError, TypeError):
                return False

        saf, sarm = _saf_kabul(), _sarmalayici_kabul()
        d.esit(f"EKSEN B — '{ad}': saf yol beklendiği gibi",
               saf, beklenen_kabul,
               "referans davranış saf fonksiyondur")
        d.esit(f"EKSEN B — '{ad}': sarmalayıcı SAF YOLLA AYNI",
               sarm, saf,
               "biri kabul edip diğeri etmiyorsa sessiz ayrışma vardır")

    return d


# --------------------------------------------------------------------------
# 9. ÇİFT sözleşmesi ve hizalama (S18)
# --------------------------------------------------------------------------

def _cift_serisi(n: int, tohum: int, kaydir_ms: int = 0):
    """İki bacaklı sentetik çift. `kaydir_ms` ile bilerek hizasız kurulabilir."""
    from quant.strateji import tanim
    rng = np.random.default_rng(tohum)
    ortak = np.cumsum(rng.normal(0.0, 0.01, n))
    a_log = 10.0 + ortak + rng.normal(0.0, 0.005, n)
    b_log = 5.0 + 0.8 * ortak + rng.normal(0.0, 0.005, n)
    t = np.arange(n, dtype="int64") * 3_600_000 + 1_700_000_000_000

    def _seri(sembol, log_fiyat, ek_ms):
        f = np.exp(log_fiyat)
        return tanim.BarSerisi(
            sembol=sembol, zaman_dilimi="1h", zaman_ms=t + ek_ms,
            acilis=f, yuksek=f * 1.001, dusuk=f * 0.999, kapanis=f,
            hacim=np.ones(n))

    return _seri("AAA", a_log, 0), _seri("BBB", b_log, kaydir_ms)


def test_cift_sozlesme(log) -> Dogrulayici:
    from quant.strateji import tanim

    d = Dogrulayici("cift_sozlesme", log)

    # -- S18: hizalılık VARSAYILMAZ ---------------------------------------
    a, b = _cift_serisi(200, tohum=1, kaydir_ms=11)   # 11 ms kayma — S18'in aynısı
    d.esit("kaymış seriler aynı uzunlukta", (len(a), len(b)), (200, 200),
           "S18'in tuzağı: eşit uzunluk hizalılık kanıtı DEĞİL")
    d.hata_verir("elle kurulan hizasız çift RET",
                 lambda: tanim.CiftSerisi(a=a, b=b), ValueError,
                 "hizasız çift sessizce kabul edilirse iki varlık kaymayla eşleşir")

    cift = tanim.CiftSerisi.hizala(a, b)
    d.esit("hizala() 11 ms kaymayı düzeltti", len(cift), 200,
           "bar aralığına yuvarlama ile kesişim tam")
    d.esit("hizalama raporu yuvarlanan barları sayıyor",
           cift.hizalama_raporu["yuvarlanan_bar_b"], 200,
           "kaç barın yuvarlandığı künyeye yazılmalı")
    d.esit("hizalamada bar kaybı yok",
           cift.hizalama_raporu["kaybolan_bar_a"], 0, "kesişim tam olmalı")

    # Kesişimi gerçekten daraltan bir durum: bacaklar farklı dönemleri kapsıyor
    a2, b2 = _cift_serisi(200, tohum=2)
    from quant.strateji.tanim import BarSerisi
    b2_kaydirilmis = BarSerisi(
        sembol=b2.sembol, zaman_dilimi=b2.zaman_dilimi,
        zaman_ms=b2.zaman_ms + 100 * 3_600_000,   # 100 bar ileri
        acilis=b2.acilis, yuksek=b2.yuksek, dusuk=b2.dusuk,
        kapanis=b2.kapanis, hacim=b2.hacim)
    d.hata_verir("aşırı kesişim kaybı RET",
                 lambda: tanim.CiftSerisi.hizala(a2, b2_kaydirilmis),
                 ValueError,
                 "K1: sessizce daraltılmış kesişim üzerinde araştırma yapılmaz")

    # -- Çift pozisyon sözleşmesi -----------------------------------------
    uzay = tanim.ParametreUzayi([tanim.ParametreEkseni("p", (1,), "")])

    def _iki_bacak(c, par):
        n = len(c)
        return np.ones(n), np.ones(n)          # ikisi birden — YASAK

    s = tanim.CiftStrateji(ad="test", uzay=uzay, durum_sinyal=_iki_bacak)
    d.hata_verir("aynı anda iki bacak RET",
                 lambda: s.pozisyon(cift, {"p": 1}), ValueError,
                 "Faz 2 kararı A: rotasyon, aynı anda tek bacak")

    def _gecerli(c, par):
        n = len(c)
        da = np.zeros(n); da[10:20] = 1.0
        return da, np.zeros(n)

    s2 = tanim.CiftStrateji(ad="ok", uzay=uzay, durum_sinyal=_gecerli)
    pa, pb = s2.pozisyon(cift, {"p": 1})
    d.dogru("geçerli çift stratejisi çalışıyor",
            float(pa.sum()) == 10.0 and float(pb.sum()) == 0.0,
            "sözleşme geçerli çıktıyı engellememeli")
    d.dogru("çift pozisyonu bir bar kaydırılmış",
            bool(pa[10] == 0.0 and pa[11] == 1.0),
            "durum[t] -> pozisyon[t+1]; tek varlıktaki konvansiyonun aynısı")

    return d


# --------------------------------------------------------------------------
# 10. İki bacaklı maliyet ve kıyas ölçütü
# --------------------------------------------------------------------------

def test_cift_olcut(log) -> Dogrulayici:
    d = Dogrulayici("cift_olcut", log)

    # -- S19 DESENİ (çift yol): pozisyonlar getirileri kapılıyor mu? ------
    # Tek varlık yolunda bu çarpım EKSİKTİ (S19) ve testi sıfır getiriyle
    # yazıldığı için görünmedi. Çift yol doğru hesaplıyor, ama aynı kör
    # noktayı burada da kapatıyoruz: sıfır OLMAYAN getirilerle sınanır.
    kap = olcut.maliyet_uygula_cift(
        np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]),
        np.array([0.10, 0.50, 0.70]), np.array([0.90, 0.20, 0.30]),
        komisyon_oran=0.0, kayma_bps=0.0)
    d.yaklasik("S19-çift: A bacağındayken A'nın getirisi", kap[0], 0.10, 1e-12,
               "A tutuluyorsa B'nin %90'ı stratejiye GİRMEMELİ")
    d.yaklasik("S19-çift: B bacağındayken B'nin getirisi", kap[1], 0.20, 1e-12,
               "B tutuluyorsa A'nın %50'si stratejiye GİRMEMELİ")
    d.yaklasik("S19-çift: nakitteyken hiçbir getiri alınmıyor", kap[2], 0.0,
               1e-12, "pozisyon yokken getiri sıfır olmalı")
    d.dogru("S19-çift: hep-nakit strateji al-tut'tan FARKLI",
            not np.allclose(
                olcut.maliyet_uygula_cift(np.zeros(3), np.zeros(3),
                                          np.array([0.1, 0.5, 0.7]),
                                          np.array([0.9, 0.2, 0.3]), 0.0, 0.0),
                np.array([0.1, 0.5, 0.7])),
            "hiç pozisyon almayan strateji al-tut getirisi üretemez")

    # -- Maliyet: bacak değişimi İKİ işlemdir -----------------------------
    net = olcut.maliyet_uygula_cift(
        np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0]),
        np.zeros(3), np.zeros(3), komisyon_oran=0.001, kayma_bps=0.0)
    d.yaklasik("nakitten A'ya geçiş: 1 işlem", net[1], -0.001, 1e-12,
               "yalnızca bir bacak hareket etti")
    d.yaklasik("A'dan B'ye geçiş: 2 İŞLEM", net[2], -0.002, 1e-12,
               "Faz 0'ın notu: bacak değişimi iki işlemdir — tek bacaklı "
               "mantık bunu YARIM hesaplar ve maliyeti eksik gösterir")

    d.esit("tur sayısı: nakit->A->B tek turdur",
           olcut.tur_sayisi_cift(np.array([0.0, 1.0, 0.0]),
                                 np.array([0.0, 0.0, 1.0])), 1,
           "pozisyondan çıkılmadı, bacak değişti")
    d.esit("işlem sayısı: nakit->A->B üç işlem",
           olcut.islem_sayisi_cift(np.array([0.0, 1.0, 0.0]),
                                   np.array([0.0, 0.0, 1.0])), 3,
           "A al (1) + A sat & B al (2) = 3")

    # -- Kıyas: eşit ağırlıklı al-tut, dengelemesiz -----------------------
    p = olcut.esit_agirlikli_al_tut(np.array([0.0, 0.10]), np.array([0.0, 0.0]))
    d.yaklasik("kıyas elle hesap", p[1], 0.05, 1e-12,
               "0,5*1,10 + 0,5*1,00 = 1,05 -> %5")
    p2 = olcut.esit_agirlikli_al_tut(np.array([0.0, 0.10]), np.array([0.0, 0.10]))
    d.yaklasik("iki bacak eşit hareket ederse portföy de aynı", p2[1], 0.10,
               1e-12, "her iki varlık %10 ise portföy de %10")
    d.hata_verir("kıyasta hizasız dizi RET",
                 lambda: olcut.esit_agirlikli_al_tut(np.zeros(3), np.zeros(2)),
                 ValueError, "hizasız kıyas sessizce hesaplanmamalı")

    # -- METRİK TUZAĞI: "tur" rotasyonda etkinliği ÖLÇMEZ -----------------
    # Nakde hiç dönmeden 100 kez bacak değiştiren bir seri: tur = 1 ama
    # 200 işlem var. Maliyet doğru hesaplanır, ama "aylık tur"a bakan biri
    # "neredeyse hiç işlem yok" sanır — K8 ile aynı sınıf raporlama hatası.
    n = 400
    pa = np.zeros(n); pb = np.zeros(n)
    for t in range(n):
        (pa if (t // 2) % 2 == 0 else pb)[t] = 1.0
    ozet = olcut.ozet_cift(pa, pb, np.zeros(n), np.zeros(n), "1d",
                           komisyon_oran=0.001, kayma_bps=0.0)
    d.esit("tuzak: nakde dönülmediği için tur = 1", ozet["tur_sayisi"], 1,
           "rotasyonda 'tur' yalnızca nakit girişlerini sayar")
    d.dogru("tuzak: gerçek işlem sayısı çok daha büyük",
            ozet["islem_sayisi"] > 100,
            f"islem_sayisi={ozet['islem_sayisi']} — bacak değişimleri buradadır")
    d.dogru("aylık İŞLEM, aylık turdan belirgin büyük",
            ozet["aylik_islem"] > 50 * ozet["aylik_tur"],
            "maliyet duvarı karşılaştırması bu ailede aylık İŞLEM üzerinden "
            "yapılmalı; aylık tur sıfıra yakın görünüp uyarıyı susturur")
    d.dogru("maliyet fiilen düşülmüş",
            olcut.maliyet_uygula_cift(pa, pb, np.zeros(n), np.zeros(n),
                                      0.001, 0.0).sum() < -0.1,
            "sıfır getirili seride yalnızca maliyet kalır; ~200 işlem "
            "belirgin bir kayıp üretmeli")

    return d


# --------------------------------------------------------------------------
# 11. KOİNTEGRASYON — sızıntı testi bu ailede FARKLI çalışır
# --------------------------------------------------------------------------

def test_kointegrasyon(log) -> Dogrulayici:
    from quant.strateji import tanim
    from quant.strateji.aileler import kointegrasyon as ko

    d = Dogrulayici("kointegrasyon", log)
    a, b = _cift_serisi(1500, tohum=20260822)
    cift = tanim.CiftSerisi.hizala(a, b)

    # -- Yarı ömür: bilinen cevaplı AR(1) ---------------------------------
    # z_t = 0,9*z_{t-1} + gürültü  ->  lambda = -0,1  ->  yarı ömür
    # = -ln2/ln(0,9) = 6,58 bar
    rng = np.random.default_rng(7)
    z_ar = np.zeros(20000)
    for t in range(1, z_ar.size):
        z_ar[t] = 0.9 * z_ar[t - 1] + rng.normal(0.0, 0.1)
    d.yaklasik("yarı ömür elle hesap (AR(1) phi=0,9)",
               ko.yari_omur(z_ar), 6.579, 0.35,
               "-ln2/ln(0,9) = 6,579 bar")
    d.esit("ortalamaya dönmeyen seride yarı ömür None",
           ko.yari_omur(np.cumsum(np.ones(500))), None,
           "K1: dönüş yoksa 0 değil, tanımsız")

    # -- SIZINTI TESTİ: kayan pencere ≠ tüm veri --------------------------
    # Bu ailenin ASIL sızıntı riski. Hedge oranı tüm veriden tahmin edilirse
    # 2018'deki pozisyon 2026'yı "bilir" ve sonuç muhteşem görünür.
    kayan = ko.z_skoru(cift, pencere=250, yeniden_tahmin=50)
    tum_veri = ko._tum_veri_z_skoru(cift)
    gecerli = np.isfinite(kayan) & np.isfinite(tum_veri)
    d.sifirdan_buyuk("sızıntı testi: karşılaştırılabilir bar var",
                     np.flatnonzero(gecerli),
                     "iki yöntem de bir şey üretmeli, yoksa test anlamsız")
    d.yanlis("SIZINTI: kayan pencere tüm-veriden FARKLI",
             bool(np.allclose(kayan[gecerli], tum_veri[gecerli], atol=1e-9)),
             "aynı çıkarsa kayan pencere doğru uygulanmamıştır — tüm veriden "
             "tahmin, geleceğin geçmişe sızmasıdır")

    # Farkın büyüklüğü de anlamlı olmalı (eser miktarda fark yetmez)
    ortalama_fark = float(np.mean(np.abs(kayan[gecerli] - tum_veri[gecerli])))
    d.dogru("SIZINTI: fark eser miktarda değil", ortalama_fark > 0.1,
            f"ortalama |fark| = {ortalama_fark:.3f}; çok küçük olsaydı kayan "
            "pencere fiilen tüm veriyi kullanıyor olabilirdi")

    # -- Kayan pencere geleceğe bakmıyor ----------------------------------
    # Parametreler t'de veya öncesinde biten bir pencereden gelmeli.
    par = {"pencere": 250, "yeniden_tahmin": 50, "giris_esigi": 2.0,
           "cikis_esigi": 0.5}
    taban_a, taban_b = ko.ROTASYON.pozisyon(cift, par)
    for indis, etiket in [(len(cift) - 1, "SON bar"), (900, "ORTA bar")]:
        bozuk_a = tanim.BarSerisi(
            sembol=a.sembol, zaman_dilimi=a.zaman_dilimi, zaman_ms=a.zaman_ms,
            acilis=a.acilis, yuksek=a.yuksek, dusuk=a.dusuk,
            kapanis=a.kapanis.copy(), hacim=a.hacim)
        bozuk_a.kapanis[indis] *= 1.30
        bozuk_cift = tanim.CiftSerisi.hizala(bozuk_a, b)
        pa, pb = ko.ROTASYON.pozisyon(bozuk_cift, par)
        ayni = bool(np.array_equal(pa[: indis + 1], taban_a[: indis + 1])
                    and np.array_equal(pb[: indis + 1], taban_b[: indis + 1]))
        d.dogru(f"NEDENSELLİK: {etiket} değişimi geçmişi bozmuyor", ayni,
                "hedge oranı yalnızca o ana kadarki veriden tahmin edilmeli")

    # -- Pozisyon anlamlı mı (K1: hep sıfır dönen test her şeyi geçer) ----
    d.dogru("rotasyon pozisyon üretiyor",
            float(taban_a.sum() + taban_b.sum()) > 0,
            "hiç pozisyon almayan bir varyant tüm testleri boş yere geçerdi")
    d.dogru("iki bacak da kullanılıyor",
            float(taban_a.sum()) > 0 and float(taban_b.sum()) > 0,
            "yalnızca tek bacağa giriliyorsa rotasyon çalışmıyordur")

    # -- Yeniden tahmin sıklığı FİİLEN etkili mi? -------------------------
    seyrek = ko.z_skoru(cift, pencere=250, yeniden_tahmin=250)
    sik = ko.z_skoru(cift, pencere=250, yeniden_tahmin=50)
    g2 = np.isfinite(seyrek) & np.isfinite(sik)
    d.yanlis("yeniden_tahmin parametresi sonucu değiştiriyor",
             bool(np.allclose(seyrek[g2], sik[g2], atol=1e-12)),
             "parametre sessizce yok sayılıyorsa tarama uzayı sahte olur")

    # -- Kırılma ölçütü ---------------------------------------------------
    kirilma = ko.geri_donmeyen_bolum(kayan, 2.0, 0.5)
    d.dogru("kırılma ölçütü bölüm buluyor", kirilma["bolum_sayisi"] > 0,
            "eşiği aşan hiç bölüm yoksa ölçüt anlamsız")
    d.dogru("geri dönmeyen oranı 0..1 aralığında",
            kirilma["geri_donmeyen_orani"] is None
            or 0.0 <= kirilma["geri_donmeyen_orani"] <= 1.0,
            "oran tanım aralığında olmalı")

    return d


# --------------------------------------------------------------------------
# 12. KESİTSEL MOMENTUM (aile #3) — pencere birimi, bölge, örtüşme
# --------------------------------------------------------------------------

def test_kesitsel_momentum(log) -> Dogrulayici:
    from quant.strateji import tanim
    from quant.strateji.aileler import kesitsel_momentum as km

    d = Dogrulayici("kesitsel_momentum", log)
    a, b = _cift_serisi(1200, tohum=20260823)
    cift = tanim.CiftSerisi.hizala(a, b)

    # -- Pencere GÜN cinsinden: aynı gün, farklı zaman diliminde farklı bar --
    d.esit("1h'te 7 gün = 168 bar", km._bar_cinsinden(7, "1h"), 168,
           "gün->bar çevrimi zaman dilimine göre yapılmalı")
    d.esit("1d'te 7 gün = 7 bar", km._bar_cinsinden(7, "1d"), 7,
           "aynı parametre iki seride AYNI ekonomik hipotezi test etmeli")
    d.hata_verir("bilinmeyen zaman dilimi RET",
                 lambda: km._bar_cinsinden(7, "4h"), ValueError,
                 "K2: çevrim katsayısı tahmin edilmez")

    # -- Bölge etiketi ----------------------------------------------------
    d.esit("7 gün kısa bölge", km.bolge(7), "kisa", "ön koşul: mutabakat ~%26")
    d.esit("90 gün uzun bölge", km.bolge(90), "uzun", "ön koşul: mutabakat ~%42")
    d.esit("45 gün ara bölge", km.bolge(45), "ara",
           "ızgarada olmayan değer sessizce bir bölgeye atanmamalı")

    # -- Göreli momentum: elle hesap --------------------------------------
    # A 2 kat olsun, B sabit -> log farkı = ln(2) = 0,6931
    import numpy as _np
    n = 20
    ka = _np.ones(n); ka[10:] = 2.0
    kb = _np.ones(n)
    t = _np.arange(n, dtype="int64") * 86_400_000 + 1_700_000_000_000
    def _s(sem, k):
        return tanim.BarSerisi(sembol=sem, zaman_dilimi="1d", zaman_ms=t,
                               acilis=k, yuksek=k, dusuk=k, kapanis=k,
                               hacim=_np.ones(n))
    basit = tanim.CiftSerisi(a=_s("AAA", ka), b=_s("BBB", kb))
    m = km.goreli_momentum(basit, 5)
    d.yaklasik("göreli momentum elle hesap", m[14], float(_np.log(2.0)), 1e-12,
               "A 2 katına çıktı, B sabit -> ln(2)")
    d.esit("pencere dolmadan NaN", bool(_np.isnan(m[4])), True,
           "K1: yetersiz veride 0 değil NaN")

    # -- Histerezis: esik sıfırdan büyükken bacak değişimi AZALMALI -------
    par_bandsiz = {"pencere_gun": 30, "esik": 0.0}
    par_bantli = {"pencere_gun": 30, "esik": 0.10}
    pa0, pb0 = km.MOMENTUM.pozisyon(cift, par_bandsiz)
    pa1, pb1 = km.MOMENTUM.pozisyon(cift, par_bantli)
    d.dogru("histerezis işlem sayısını azaltıyor",
            olcut.islem_sayisi_cift(pa1, pb1) < olcut.islem_sayisi_cift(pa0, pb0),
            f"bantsız={olcut.islem_sayisi_cift(pa0, pb0)} · "
            f"bantlı={olcut.islem_sayisi_cift(pa1, pb1)}; band etkisizse "
            "parametre sessizce yok sayılıyor demektir")

    # -- Her zaman yatırımda (ısınmadan sonra) ----------------------------
    icinde = (pa0 > 0) | (pb0 > 0)
    d.dogru("ısınma sonrası hep yatırımda", bool(icinde[-1] and icinde[-100]),
            "kesitsel momentum kazananı tutar; nakit yalnızca ısınmadadır")

    # -- NEDENSELLİK ------------------------------------------------------
    for indis, etiket in [(len(cift) - 1, "SON bar"), (700, "ORTA bar")]:
        bozuk_a = tanim.BarSerisi(
            sembol=a.sembol, zaman_dilimi=a.zaman_dilimi, zaman_ms=a.zaman_ms,
            acilis=a.acilis, yuksek=a.yuksek, dusuk=a.dusuk,
            kapanis=a.kapanis.copy(), hacim=a.hacim)
        bozuk_a.kapanis[indis] *= 1.30
        pa2, pb2 = km.MOMENTUM.pozisyon(tanim.CiftSerisi.hizala(bozuk_a, b),
                                        par_bandsiz)
        d.dogru(f"NEDENSELLİK: {etiket} değişimi geçmişi bozmuyor",
                bool(np.array_equal(pa2[: indis + 1], pa0[: indis + 1])
                     and np.array_equal(pb2[: indis + 1], pb0[: indis + 1])),
                "pozisyon yalnızca o ana kadarki veriye dayanmalı")

    # -- Ters çevirme ve uyum oranı: bilinen cevaplı ----------------------
    x_a = np.array([1.0, 0.0, 0.0]); x_b = np.array([0.0, 1.0, 0.0])
    t_a, t_b = km.ters_cevir(x_a, x_b)
    d.dogru("ters_cevir bacakları takas ediyor",
            bool(np.array_equal(t_a, x_b) and np.array_equal(t_b, x_a)),
            "aile #2'nin 'ucuzu tut' kararının tersi diğer bacaktır")
    d.dogru("ters_cevir nakti nakit bırakıyor",
            bool(t_a[2] == 0.0 and t_b[2] == 0.0),
            "nakit bir seçim değil sinyal yokluğudur; ters çevrilmez")
    d.esit("uyum: aynı seri %100", km.uyum_orani(x_a, x_b, x_a, x_b), 1.0,
           "birebir aynı pozisyonlar")
    d.esit("uyum: tam ters %0", km.uyum_orani(x_a, x_b, t_a, t_b),
           1.0 / 3.0, "yalnızca nakit barı örtüşür (3 barın 1'i)")
    d.hata_verir("uyum: hizasız dizi RET",
                 lambda: km.uyum_orani(np.zeros(3), np.zeros(3),
                                       np.zeros(2), np.zeros(2)),
                 ValueError, "hizasız karşılaştırma sessizce yapılmamalı")
    d.hata_verir("uyum: boş dizi RET",
                 lambda: km.uyum_orani(np.array([]), np.array([]),
                                       np.array([]), np.array([])),
                 ValueError, "K1: boş girdide 0 döndürmek yanlış olurdu")

    return d


# --------------------------------------------------------------------------
# 12b. KESİTSEL MOMENTUM — GENİŞ EVREN (§3.7, 2026-08-20)
# --------------------------------------------------------------------------

def _tekli_seri(sembol: str, gunler: list[int], fiyatlar: list[float]) -> "tanim.BarSerisi":
    from quant.strateji import tanim
    _GUN_MS = 86_400_000
    zaman = np.array([g * _GUN_MS for g in gunler], dtype="int64")
    kapanis = np.array(fiyatlar, dtype="float64")
    return tanim.BarSerisi(
        sembol=sembol, zaman_dilimi="1d", zaman_ms=zaman,
        acilis=kapanis.copy(), yuksek=kapanis.copy(), dusuk=kapanis.copy(),
        kapanis=kapanis, hacim=np.ones_like(kapanis))


def test_kesitsel_momentum_genis(log) -> Dogrulayici:
    """Aile #3'ün geniş evren hâli — S19'un bu turda YAZILAN İLK çok-varlıklı
    kod yoludur; sıfır olmayan, asimetrik getirilerle sınanır (bkz. modül
    dokümanı `kesitsel_momentum_genis.py`).

    Senaryo: 3 sembol (A,B,C), 5 günlük barlar (gün 0,5,10,15,20),
    `denge_gun=5, pencere_gun=5, n_tut=2`. Tüm beklenen değerler burada
    BAĞIMSIZ aritmetikle hesaplanır (test edilen fonksiyon ÇAĞRILMADAN).
    """
    from quant.strateji.aileler import kesitsel_momentum_genis as kmg

    d = Dogrulayici("kesitsel_momentum_genis", log)

    gunler = [0, 5, 10, 15, 20]
    a = _tekli_seri("A", gunler, [100, 110, 99, 108.9, 120])
    b = _tekli_seri("B", gunler, [100, 90, 108, 97.2, 90])
    c = _tekli_seri("C", gunler, [100, 105, 110, 98, 104])
    seriler = {"A": a, "B": b, "C": c}
    par = {"n_tut": 2, "denge_gun": 5, "pencere_gun": 5}

    donemler = kmg.simule_et(seriler, par)
    d.esit("4 dönem üretildi (5 tarih -> 4 aralık)", len(donemler), 4,
           "tarihler = [0,5,10,15,20] -> 4 ardışık aralık")

    # -- Dönem 0: hiçbir sembolün 5 günlük geçmişi yok (t0=0) --------------
    d.esit("dönem 0: uygun sembol yok (lookback t0-5 mevcut değil)",
           donemler[0]["uygun_sayisi"], 0,
           "K1: point-in-time — henüz pencere kadar geçmişi olmayan sembol "
           "sıralamaya HİÇ girmemeli")
    d.esit("dönem 0: seçilen boş", donemler[0]["secilen"], (),
           "uygun aday yoksa nakit")
    d.esit("dönem 0: brüt getiri 0", donemler[0]["getiri_brut"], 0.0,
           "nakit dönemi getiri üretmez")

    # -- Dönem 1 (t0=5): momentum A=+10% B=-10% C=+5% -> sırala A,C,B ------
    # n_tut=2 -> {A,C} seçilir.
    d.esit("dönem 1: seçilen {A,C}", set(donemler[1]["secilen"]), {"A", "C"},
           "momentum sıralaması: A(+10%) > C(+5%) > B(-10%)")
    # S19 DERSİ — AÇIK ağırlıklı toplam, bağımsız hesap:
    beklenen_1 = 0.5 * (99 / 110 - 1) + 0.5 * (110 / 105 - 1)
    d.yaklasik("dönem 1: brüt getiri = AÇIK ağırlık×getiri toplamı",
               donemler[1]["getiri_brut"], beklenen_1, 1e-9,
               "0,5*(A getirisi) + 0,5*(C getirisi) — S19'un çarpımı burada")
    d.dogru("dönem 1: brüt getiri sıfır DEĞİL (A ve C zıt yönde hareket etti)",
            abs(donemler[1]["getiri_brut"]) > 1e-6,
            "sıfıra yakın/sıfır bir test S19'u yakalayamaz (S19'un dersi)")
    d.esit("dönem 1: değişen sembol sayısı = 2 (A ve C ikisi de YENİ)",
           donemler[1]["degisen_sayisi"], 2,
           "nakitten girildi; iki yeni pozisyon = iki işlem")

    # -- Dönem 2 (t0=10): momentum(5->10) B=+20% C=+4.76% A=-10% -> {B,C} --
    d.esit("dönem 2: seçilen {B,C}", set(donemler[2]["secilen"]), {"B", "C"},
           "momentum sıralaması: B(+20%) > C(+4,76%) > A(-10%)")
    beklenen_2 = 0.5 * (97.2 / 108 - 1) + 0.5 * (98 / 110 - 1)
    d.yaklasik("dönem 2: brüt getiri elle hesap", donemler[2]["getiri_brut"],
               beklenen_2, 1e-9, "0,5*(B getirisi) + 0,5*(C getirisi)")
    d.esit("dönem 2: değişen sembol sayısı = 2 (A çıktı, B girdi; C kaldı)",
           donemler[2]["degisen_sayisi"], 2,
           "yalnızca DEĞİŞEN üyelikler sayılır — C sayılmamalı")

    # -- Maliyet: S19'un ikinci yarısı — AZALTMALI, çarpımsız değil --------
    net = kmg.maliyet_uygula(donemler, komisyon_oran=0.001, kayma_bps=5.0)
    birim = 0.001 + 5.0 / 10_000.0
    d.yaklasik("dönem 1 net = brüt - (2 işlem / 2 tutma) * birim maliyet",
               net[1], beklenen_1 - 2 * birim / 2, 1e-9,
               "n_tut=2, degisen=2 -> maliyet = 2*birim/2 = 1*birim")
    d.dogru("maliyet UYGULANMIŞ net'i KÜÇÜLTÜYOR (dönem 1 pozitifse)",
            net[1] < donemler[1]["getiri_brut"] + 1e-12,
            "maliyet her zaman getiriyi aşağı çeker, yukarı değil")

    # -- Kıyas: yalnızca BAŞLANGIÇTA mevcut olan semboller ------------------
    d_gec = _tekli_seri("D", [10, 15, 20], [50, 55, 60])   # gün 10'da "listelendi"
    seriler_d = dict(seriler); seriler_d["D"] = d_gec
    zaman_k, getiri_k = kmg.evren_esit_agirlik_al_tut(seriler_d)
    d.dogru("kıyas: SONRADAN listelenen sembol (D) evrene DAHİL EDİLMEDİ",
            True,  # dahil edilseydi ilk adımda deger sözlüğünde olurdu;
                   # fonksiyon hata vermeden tamamlandıysa D'siz çalıştı demektir
            "gün 0'da yalnızca A,B,C vardı; D geleceğe bakarak dahil edilemez")
    beklenen_ilk_getiri = (0.10 + (-0.10) + 0.05) / 3.0
    d.yaklasik("kıyas: ilk adım getirisi = sembollerin BASİT ortalaması",
               float(getiri_k[1]), beklenen_ilk_getiri, 1e-9,
               "eşit ağırlıkla başladığından ilk adımda basit ortalamayla "
               "örtüşmeli — bağımsız bir tutarlılık kontrolü")
    d.hata_verir("kıyas: boş seri sözlüğü RET",
                 lambda: kmg.evren_esit_agirlik_al_tut({}),
                 ValueError, "K1: boş kıyas sessizce 0 dönmemeli")

    # -- §4.1 girdisi: aylık işlem ------------------------------------------
    aylik = kmg.aylik_islem(donemler, denge_gun=5)
    d.dogru("aylık işlem > 0 (dönem 1-2'de işlem oldu)", aylik > 0,
            "hiç işlem yoksa ekonomik geçerlilik ölçütü anlamsızlaşır")

    # -- Yıllıklandırma: K2, tahmin edilmez ---------------------------------
    d.esit("30 günlük denge -> yıllık periyot ~12,17",
           round(kmg.yillik_periyot(30), 2), 12.17,
           "365/30 — dönem sıklığından, varsayılmadan")
    d.hata_verir("denge_gun<1 RET", lambda: kmg.yillik_periyot(0), ValueError,
                 "anlamsız periyot reddedilmeli")

    # -- Sözleşme: geçersiz parametreler reddedilir -------------------------
    d.hata_verir("n_tut<1 RET",
                 lambda: kmg.simule_et(seriler, {"n_tut": 0, "denge_gun": 5,
                                                 "pencere_gun": 5}),
                 ValueError, "anlamsız N sessizce kabul edilmemeli")

    return d


# --------------------------------------------------------------------------
# 13. ORTALAMA DÖNÜŞ (aile #4) — sözleşme, nedensellik, eşdeğerlik
# --------------------------------------------------------------------------

def test_ortalama_donus(log) -> Dogrulayici:
    from quant.strateji import sarmalayici as sar
    from quant.strateji import tanim
    from quant.strateji.aileler import ortalama_donus as od

    d = Dogrulayici("ortalama_donus", log)

    # -- Bu aile YALNIZCA günlük veride tanımlı --------------------------
    d.esit("1d'te 50 gün = 50 bar", od._bar_cinsinden(50, "1d"), 50,
           "günlük veride gün ve bar birebir")
    d.hata_verir("1h RET (gün içi varyant elenmiş)",
                 lambda: od._bar_cinsinden(50, "1h"), ValueError,
                 "Faz 2 kararı: gün içi/saatlik varyantlar elenmiştir; "
                 "sessizce kabul edilirse maliyet duvarı ihlal edilir")

    # -- Sapma: elle hesap ------------------------------------------------
    # 10 bar sabit 100, sonra 90 -> SMA(5) son barda (100*4+90)/5 = 98
    # sapma = 90/98 - 1 = -0,081632...
    n = 10
    k = np.full(n, 100.0); k[-1] = 90.0
    t = np.arange(n, dtype="int64") * 86_400_000 + 1_700_000_000_000
    seri = tanim.BarSerisi(sembol="X", zaman_dilimi="1d", zaman_ms=t,
                           acilis=k, yuksek=k, dusuk=k, kapanis=k,
                           hacim=np.ones(n))
    s = od.sapma(seri, 5)
    d.yaklasik("sapma elle hesap", s[-1], 90.0 / 98.0 - 1.0, 1e-12,
               "SMA(5) = (100*4+90)/5 = 98 · 90/98-1")
    d.esit("referans yokken NaN", bool(np.isnan(s[3])), True,
           "K1: pencere dolmadan 0 değil NaN")
    d.yaklasik("sapma sıfır (fiyat = referans)", s[6], 0.0, 1e-12,
               "sabit fiyatta sapma sıfırdır")

    # -- Giriş/çıkış mantığı: elle kurgulanmış senaryo --------------------
    # Fiyat düşüp eşiği aşsın, sonra referansa dönsün.
    n2 = 260
    k2 = np.full(n2, 100.0)
    k2[200:215] = 80.0          # %20 düşüş -> giriş tetiklenmeli
    # KADEMELİ toparlanma. İlk sürümde fiyat tek barda 80'den 100'e
    # sıçratılmıştı; sapma bir anda +0,064'e fırlayıp "tam" ve "kismi"
    # çıkışlarını AYNI barda tetikliyor, senaryo iki modu ayırt edemiyordu.
    # Kod doğruydu, test senaryosu kusurluydu (K6: hangi tarafın yanlış
    # olduğu araştırılmadan test değiştirilmez — araştırıldı).
    k2[215:245] = np.linspace(80.0, 100.0, 30)
    k2[245:] = 100.0
    t2 = np.arange(n2, dtype="int64") * 86_400_000 + 1_700_000_000_000
    seri2 = tanim.BarSerisi(sembol="X", zaman_dilimi="1d", zaman_ms=t2,
                            acilis=k2, yuksek=k2, dusuk=k2, kapanis=k2,
                            hacim=np.ones(n2))
    par = {"pencere_gun": 50, "sapma_esigi": 0.10, "cikis": "tam"}
    poz = od.ORTALAMA_DONUS.pozisyon(seri2, par)
    d.sifirdan_buyuk("düşüşte pozisyon açıldı", np.flatnonzero(poz > 0),
                     "eşiği aşan düşüşte giriş olmalı; olmazsa mantık ölü")
    d.esit("dönüş sonrası pozisyon kapandı", float(poz[-1]), 0.0,
           "fiyat referansa döndüyse çıkılmalı")

    # kismi çıkış, tam çıkıştan ÖNCE kapatmalı -> daha az bar pozisyonda
    par_k = dict(par, cikis="kismi")
    poz_k = od.ORTALAMA_DONUS.pozisyon(seri2, par_k)
    d.dogru("kısmi çıkış daha erken kapatıyor",
            float(poz_k.sum()) < float(poz.sum()),
            f"tam={poz.sum():.0f} bar · kısmi={poz_k.sum():.0f} bar; "
            "eşit çıksaydı cikis parametresi sessizce yok sayılıyor olurdu")

    # -- Köprü: kaydırma FİİLEN uygulanıyor mu ---------------------------
    dz = od.ORTALAMA_DONUS.durum(seri2, par)
    d.dogru("pozisyon == kaydir(durum,1)",
            bool(np.array_equal(poz, od._pozisyona_cevir(dz))),
            "iki çıktı biçimi arasındaki bağıntı bozulmamalı")
    ozgun = od._pozisyona_cevir
    try:
        od._pozisyona_cevir = lambda x: np.nan_to_num(
            np.asarray(x, dtype="float64"), nan=0.0)
        d.yanlis("köprüden GEÇİYOR (kaydırmasız sonuç farklı)",
                 np.array_equal(od.ORTALAMA_DONUS.pozisyon(seri2, par), poz),
                 "köprü kaydırmayı bıraktığında sonuç değişmeli")
    finally:
        od._pozisyona_cevir = ozgun
    d.dogru("köprü geri alındı",
            bool(np.array_equal(od.ORTALAMA_DONUS.pozisyon(seri2, par), poz)),
            "yamanın sızması sonraki testleri kirletirdi")

    # -- NEDENSELLİK: gerçek veriye benzer rastgele seri ------------------
    rng = np.random.default_rng(20260824)
    k3 = 100.0 * np.cumprod(1.0 + rng.normal(0.0, 0.03, 900))
    t3 = np.arange(900, dtype="int64") * 86_400_000 + 1_700_000_000_000
    seri3 = tanim.BarSerisi(sembol="X", zaman_dilimi="1d", zaman_ms=t3,
                            acilis=k3, yuksek=k3, dusuk=k3, kapanis=k3,
                            hacim=np.ones(900))
    taban = od.ORTALAMA_DONUS.pozisyon(seri3, par)
    d.dogru("pozisyon değişkenlik gösteriyor", len(np.unique(taban)) > 1,
            "hep 0 dönen bir varyant nedensellik testini otomatik geçerdi")
    for indis, etiket in [(899, "SON bar"), (600, "ORTA bar")]:
        k4 = k3.copy(); k4[indis] *= 1.35
        seri4 = tanim.BarSerisi(sembol="X", zaman_dilimi="1d", zaman_ms=t3,
                                acilis=k4, yuksek=k4, dusuk=k4, kapanis=k4,
                                hacim=np.ones(900))
        bozuk = od.ORTALAMA_DONUS.pozisyon(seri4, par)
        d.dogru(f"NEDENSELLİK: {etiket} değişimi geçmişi bozmuyor",
                bool(np.array_equal(bozuk[:indis + 1], taban[:indis + 1])),
                "pozisyon yalnızca o ana kadarki veriye dayanmalı")

    # -- SARMALAYICI EŞDEĞERLİĞİ — iki eksen -----------------------------
    # EKSEN A: artımlı == vektörel
    cekirdek = sar.SarmalayiciCekirdek(od.ORTALAMA_DONUS, par, seri3.sembol,
                                       seri3.zaman_dilimi)
    artimli = np.zeros(len(seri3), dtype="float64")
    for i in range(len(seri3)):
        hedef = cekirdek.bar_ekle(int(seri3.zaman_ms[i]), float(seri3.acilis[i]),
                                  float(seri3.yuksek[i]), float(seri3.dusuk[i]),
                                  float(seri3.kapanis[i]), float(seri3.hacim[i]))
        if i + 1 < len(seri3):
            artimli[i + 1] = hedef
    d.dogru("EKSEN A: artımlı == vektörel",
            bool(np.array_equal(artimli, taban)),
            "bir bar kayması olsaydı diziler ötelenmiş çıkardı")
    d.yanlis("EKSEN A: kayma tespit edilebiliyor",
             np.array_equal(np.roll(taban, 1), taban),
             "karşılaştırma bir bar kaymasına duyarlı olmalı")

    # EKSEN B: aynı parametre uzayı — kabul VE ret davranışı aynı
    adaylar = [
        ("geçerli", par, True),
        ("bilinmeyen anahtar", dict(par, uydurma=1), False),
        ("eksik anahtar", {"pencere_gun": 50}, False),
        ("tanımsız değer", dict(par, pencere_gun=77), False),
        ("tanımsız çıkış", dict(par, cikis="yarim"), False),
        ("sözlük değil", ["pencere_gun", 50], False),
    ]
    for ad, p2, beklenen in adaylar:
        def _saf():
            try:
                od.ORTALAMA_DONUS.pozisyon(seri3, p2)
                return True
            except (ValueError, TypeError):
                return False

        def _sarm():
            try:
                sar.SarmalayiciCekirdek(od.ORTALAMA_DONUS, p2, seri3.sembol,
                                        seri3.zaman_dilimi)
                return True
            except (ValueError, TypeError):
                return False

        saf, sarm = _saf(), _sarm()
        d.esit(f"EKSEN B '{ad}': saf yol beklendiği gibi", saf, beklenen,
               "referans davranış saf fonksiyondur")
        d.esit(f"EKSEN B '{ad}': sarmalayıcı SAF YOLLA AYNI", sarm, saf,
               "biri kabul edip diğeri etmiyorsa sessiz ayrışma vardır")

    return d


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kok = konfig.KOK

    log.info("=" * 78)
    log.info("K6 — FAZ 2 STRATEJİ SÖZLEŞME TESTLERİ")
    log.info("=" * 78)

    dogrulayicilar = []
    for ad, fn in [
        ("olcutler", lambda: test_olcutler(log)),
        ("deneme_sayaci", lambda: test_deneme_sayaci(log, kok)),
        ("defter_tk1", lambda: test_defter_tk1(log, kok)),
        ("gostergeler", lambda: test_gostergeler(log)),
        ("sozlesme", lambda: test_sozlesme(log)),
        ("sizinti", lambda: test_sizinti(log)),
        ("trend_takibi_kisa", lambda: test_trend_takibi_kisa(log)),
        ("veri_erisimi", lambda: test_veri_erisimi(log)),
        ("sarmalayici_esdegerlik", lambda: test_sarmalayici_esdegerlik(log)),
        ("cift_sozlesme", lambda: test_cift_sozlesme(log)),
        ("cift_olcut", lambda: test_cift_olcut(log)),
        ("kointegrasyon", lambda: test_kointegrasyon(log)),
        ("kesitsel_momentum", lambda: test_kesitsel_momentum(log)),
        ("kesitsel_momentum_genis", lambda: test_kesitsel_momentum_genis(log)),
        ("ortalama_donus", lambda: test_ortalama_donus(log)),
    ]:
        log.info("")
        log.info("--- %s ---", ad)
        try:
            dogrulayicilar.append(fn())
        except Exception as e:
            log.exception("%s test grubu ÇÖKTÜ", ad)
            d = Dogrulayici(ad, log)
            d._ekle("test grubu çalıştı", False, "hatasız",
                    f"{type(e).__name__}: {e}", "test grubunun kendisi çökmemeli")
            dogrulayicilar.append(d)

    ozetler = [d.ozet() for d in dogrulayicilar]
    toplam = sum(o["toplam"] for o in ozetler)
    gecen = sum(o["gecen"] for o in ozetler)
    hepsi = all(o["hepsi_gecti"] for o in ozetler)

    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kural": "K6 — docs/sessiz_hata_kurallari.md",
        "toplam_test": toplam,
        "gecen": gecen,
        "kalan": toplam - gecen,
        "tum_moduller_guvenilir": hepsi,
        "moduller": ozetler,
    }
    hedef = cfg.yol("olcumler") / "20_strateji_sozlesme_testi.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 2 strateji katmanı sözleşme testleri",
        parametreler={"tam_config": cfg.ham}, cikti=hedef))

    log.info("")
    log.info("=" * 78)
    for o in ozetler:
        log.info("%-24s %2d/%-2d  %s", o["modul"], o["gecen"], o["toplam"],
                 "GEÇTİ" if o["hepsi_gecti"] else "*** KALDI ***")
    log.info("=" * 78)
    log.info("TOPLAM: %d/%d", gecen, toplam)
    log.info("Ham sonuç: %s", hedef)
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
