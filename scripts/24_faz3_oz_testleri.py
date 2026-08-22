"""K6 — Faz 3 doğrulama istatistiklerinin bilinen cevaplı öz-testleri.

`sessiz_hata_kurallari.md` girişi: *"Faz 3'te bir doğrulama testi sessizce
yanlış çalışırsa, işe yaramayan bir stratejiye 'geçti' damgası basar."*
Bu script tam olarak onu önlemek için var — doğrulama hattının kendisi
doğrulanır.

Çıktı: measurements/24_faz3_oz_testleri.json
Çıkış 0 = doğrulama katmanı kullanılabilir · 1 = KULLANMA.
"""

from __future__ import annotations

import json
import math

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.dogrulama import Dogrulayici
from quant.faz3 import istatistik as ist

SCRIPT_ADI = "24_faz3_oz_testleri"


def test_normal(log) -> Dogrulayici:
    d = Dogrulayici("normal_dagilim", log)
    d.yaklasik("norm_cdf(0)", ist.norm_cdf(0.0), 0.5, 1e-12, "simetri")
    d.yaklasik("norm_cdf(1.96)", ist.norm_cdf(1.959963985), 0.975, 1e-9,
               "standart tablo değeri")
    d.yaklasik("norm_ppf(0.975)", ist.norm_ppf(0.975), 1.959963985, 1e-6,
               "standart tablo değeri — DSR bu fonksiyona dayanır")
    d.yaklasik("norm_ppf(0.5)", ist.norm_ppf(0.5), 0.0, 1e-9, "medyan")
    d.yaklasik("norm_ppf(0.99)", ist.norm_ppf(0.99), 2.326347874, 1e-6,
               "standart tablo değeri")
    d.yaklasik("norm_ppf(0.001) kuyruk", ist.norm_ppf(0.001), -3.090232306,
               1e-5, "alt kuyrukta da doğru olmalı")
    d.dogru("ppf ve cdf birbirinin tersi",
            abs(ist.norm_cdf(ist.norm_ppf(0.37)) - 0.37) < 1e-9,
            "iki fonksiyon tutarlı olmalı")
    d.hata_verir("ppf(0) RET", lambda: ist.norm_ppf(0.0), ValueError,
                 "tanım aralığı dışı sessizce kabul edilmemeli")
    d.hata_verir("ppf(1) RET", lambda: ist.norm_ppf(1.0), ValueError,
                 "tanım aralığı dışı sessizce kabul edilmemeli")
    return d


def test_bolum(log) -> Dogrulayici:
    d = Dogrulayici("bolum_getirileri", log)

    # A'da 2 bar (+%10, +%10), sonra B'de 2 bar (-%10, +%0)
    pa = np.array([1.0, 1.0, 0.0, 0.0])
    pb = np.array([0.0, 0.0, 1.0, 1.0])
    net = np.array([0.10, 0.10, -0.10, 0.0])
    b = ist.bolum_getirileri(pa, pb, net)
    d.esit("iki bacak = iki bölüm", len(b), 2, "her bacak geçişi bölüm bitirir")
    d.yaklasik("bölüm 1 bileşik", b[0], 0.21, 1e-12, "1,1*1,1-1")
    d.yaklasik("bölüm 2 bileşik", b[1], -0.10, 1e-12, "0,9*1,0-1")

    # Nakit araya girerse bölüm biter, nakit bölüm SAYILMAZ
    pa2 = np.array([1.0, 0.0, 1.0])
    pb2 = np.zeros(3)
    b2 = ist.bolum_getirileri(pa2, pb2, np.zeros(3))
    d.esit("nakit araya girince iki ayrı bölüm", len(b2), 2,
           "aynı bacağa geri dönmek yeni bir karardır")

    d.esit("hiç pozisyon yoksa bölüm yok",
           len(ist.bolum_getirileri(np.zeros(3), np.zeros(3), np.zeros(3))), 0,
           "K1: boş liste, sıfır getirili sahte bölüm değil")

    # Bacak durumu
    d.dogru("bacak durumu doğru kodlanıyor",
            bool(np.array_equal(ist.bacak_durumu(pa, pb),
                                np.array([1, 1, -1, -1]))),
            "+1 A · -1 B · 0 nakit")
    return d


def test_bolmeler(log) -> Dogrulayici:
    d = Dogrulayici("bolmeler", log)

    b = ist.purged_bolmeler(100, 5, embargo=0)
    d.esit("5 kat", len(b), 5, "istenen kat sayısı")
    d.esit("test blokları örtüşmüyor",
           len(np.unique(np.concatenate([t for _e, t in b]))), 100,
           "her bar tam olarak bir kez test edilmeli")

    # Embargo: test bloğunun komşuları eğitimden ÇIKARILMALI
    e0, t0 = ist.purged_bolmeler(100, 5, embargo=0)[2]
    e5, t5 = ist.purged_bolmeler(100, 5, embargo=5)[2]
    d.dogru("embargo eğitim kümesini küçültüyor", e5.size < e0.size,
            f"embargo=0 -> {e0.size} · embargo=5 -> {e5.size}; küçülmüyorsa "
            "temizleme fiilen uygulanmıyordur")
    d.dogru("embargo bölgesi eğitimde YOK",
            not any(x in set(e5.tolist())
                    for x in range(max(0, t5[0] - 5), t5[0])),
            "test bloğunun hemen öncesi eğitimde kalırsa sızıntı olur")
    d.dogru("eğitim ve test kesişmiyor",
            len(set(e5.tolist()) & set(t5.tolist())) == 0,
            "aynı bar hem eğitimde hem testte olamaz")
    d.hata_verir("k<2 RET", lambda: ist.purged_bolmeler(100, 1), ValueError,
                 "anlamsız kat sayısı reddedilmeli")

    # CPCV
    c = list(ist.cpcv_bolmeleri(120, gruplar=6, test_grubu=2, embargo=2))
    d.esit("CPCV kombinasyon sayısı", len(c), 15,
           "C(6,2) = 15 — tek bir kronolojik bölmenin şansına bağlı kalmamak için")
    d.dogru("CPCV'de eğitim/test kesişmiyor",
            all(len(set(e.tolist()) & set(t.tolist())) == 0 for e, t in c),
            "her kombinasyonda ayrım korunmalı")
    d.hata_verir("test_grubu >= gruplar RET",
                 lambda: list(ist.cpcv_bolmeleri(100, 4, 4)), ValueError,
                 "tüm bloklar test olamaz")
    return d


def test_pbo(log) -> Dogrulayici:
    d = Dogrulayici("pbo", log)
    rng = np.random.default_rng(11)
    t, n = 480, 12

    # BİLİNEN CEVAP 1: tüm konfigürasyonlar saf gürültü -> seçim değersiz
    # -> PBO 0,5 civarı olmalı.
    gurultu = rng.normal(0.0, 0.01, size=(t, n))
    p1 = ist.pbo_cscv(gurultu, s=8)
    d.dogru("saf gürültüde PBO ~0,5", 0.30 <= p1["pbo"] <= 0.70,
            f"PBO={p1['pbo']:.3f}; gürültüde seçim değersizdir, PBO şansa yakın "
            "çıkmalı — 0'a yakın çıksaydı test iyimser olurdu")

    # BİLİNEN CEVAP 2: bir konfigürasyon GERÇEKTEN üstün -> seçim işe yarar
    # -> PBO düşük olmalı.
    ustun = rng.normal(0.0, 0.01, size=(t, n))
    ustun[:, 3] += 0.004          # kalıcı üstünlük
    p2 = ist.pbo_cscv(ustun, s=8)
    d.dogru("gerçek üstünlükte PBO düşük", p2["pbo"] < 0.20,
            f"PBO={p2['pbo']:.3f}; gerçek bir edge varsa seçim OOS'ta da tutmalı")
    d.dogru("PBO gürültüde yüksek, edge'de düşük", p2["pbo"] < p1["pbo"],
            "ölçüt iki durumu AYIRT edebilmeli; edemezse hiçbir şey ölçmüyordur")

    d.esit("kombinasyon sayısı C(8,4)", p1["kombinasyon"], 70,
           "s=8 için IS/OOS kombinasyonları")
    d.hata_verir("tek konfigürasyon RET",
                 lambda: ist.pbo_cscv(np.zeros((100, 1))), ValueError,
                 "PBO bir seçim sürecini ölçer; seçenek yoksa tanımsızdır")
    d.hata_verir("tek sayı s RET",
                 lambda: ist.pbo_cscv(np.zeros((100, 4)), s=7), ValueError,
                 "IS/OOS eşit bölünemez")
    return d


def test_dsr(log) -> Dogrulayici:
    d = Dogrulayici("dsr", log)

    # Beklenen maks Sharpe: tek denemede düzeltme YOK
    d.yaklasik("tek denemede beklenen maks 0",
               ist.beklenen_maks_sharpe(1, 0.5), 0.0, 1e-12,
               "tek deneme yapıldıysa 'en iyisini seçme' yanlılığı yoktur")
    d.dogru("deneme arttıkça beklenti büyüyor",
            ist.beklenen_maks_sharpe(100, 0.5)
            > ist.beklenen_maks_sharpe(10, 0.5),
            "daha çok denemeden şans eseri daha yüksek maksimum çıkar")
    d.dogru("sharpe dağılımı genişse beklenti büyüyor",
            ist.beklenen_maks_sharpe(50, 1.0)
            > ist.beklenen_maks_sharpe(50, 0.2),
            "konfigürasyonlar birbirinden çok farklıysa şans payı büyür")

    # Elle: N=56, std=0,3 -> formülün kendisiyle karşılaştır
    n, sd = 56, 0.3
    beklenen = sd * ((1 - 0.5772156649015329) * ist.norm_ppf(1 - 1 / n)
                     + 0.5772156649015329 * ist.norm_ppf(1 - 1 / (n * math.e)))
    d.yaklasik("beklenen maks (N=56, sd=0,3) elle hesap",
               ist.beklenen_maks_sharpe(n, sd), beklenen, 1e-12,
               "Bailey/López de Prado formülü")

    # DSR: düzeltme t-istatistiği KÜÇÜLTMELİ
    rng = np.random.default_rng(5)
    g = rng.normal(0.0008, 0.01, 3000)
    duzeltmesiz = ist.deflated_sharpe(g, deneme_sayisi=1)
    duzeltmeli = ist.deflated_sharpe(g, deneme_sayisi=56, sharpe_std=0.3)
    d.dogru("düzeltme t-istatistiği KÜÇÜLTÜYOR",
            duzeltmeli["t_istatistik"] < duzeltmesiz["t_istatistik"],
            "56 denemenin en iyisi seçildiyse ham t-istatistik şişkindir")
    d.dogru("DSR 0-1 aralığında", 0.0 <= duzeltmeli["dsr"] <= 1.0,
            "DSR bir olasılıktır")
    d.dogru("gözlem sayısı doğru", duzeltmesiz["gozlem"] == 3000,
            "T, t-istatistiğine sqrt(T-1) olarak girer")

    # Sıfır oynaklık ve yetersiz gözlem reddedilmeli
    d.hata_verir("sıfır oynaklık RET",
                 lambda: ist.deflated_sharpe(np.ones(100), 1), ValueError,
                 "Sharpe tanımsızken sayı üretilmemeli")
    d.hata_verir("yetersiz gözlem RET",
                 lambda: ist.deflated_sharpe(np.array([0.1, 0.2]), 1),
                 ValueError, "üç gözlemden az veriyle DSR anlamsız")
    return d


def test_monte_carlo(log) -> Dogrulayici:
    d = Dogrulayici("monte_carlo", log)
    bolumler = [0.10, -0.05, 0.20, -0.10, 0.15, 0.05, -0.02, 0.08]
    m = ist.monte_carlo_bolum(bolumler, tekrar=2000, tohum=1)

    # Bileşik getiri sıraya BAĞLI DEĞİLDİR — karıştırma toplamı değiştirmez.
    # Bu bir tuzak: Monte Carlo'nun getiri dağılımı dejenere olur, asıl
    # bilgi DÜŞÜŞ dağılımındadır.
    d.yaklasik("karıştırma bileşik getiriyi değiştirmiyor",
               m["medyan_getiri"], m["gercek_getiri"], 1e-9,
               "çarpım değişmeli değildir; bu yüzden Monte Carlo'nun asıl "
               "çıktısı DÜŞÜŞ dağılımıdır, getiri dağılımı değil")
    d.dogru("düşüş dağılımı bilgi taşıyor",
            m["p95_maks_dusus"] > m["medyan_maks_dusus"],
            "sıra düşüşü değiştirir; p95 medyandan büyük olmalı")
    d.esit("pozitif oran 1", m["pozitif_oran"], 1.0,
           "bu bölüm kümesi her sırada pozitif biter")
    d.hata_verir("tek bölümde RET",
                 lambda: ist.monte_carlo_bolum([0.1]), ValueError,
                 "karıştırılacak bir şey yoksa test anlamsızdır")
    return d


def test_rejim(log) -> Dogrulayici:
    d = Dogrulayici("rejim", log)
    n = 600
    # İlk yarı güçlü yükseliş, ikinci yarı güçlü düşüş
    k = np.concatenate([np.linspace(100, 300, n // 2),
                        np.linspace(300, 120, n // 2)])
    et = ist.rejim_etiketle(k, pencere=60)
    d.esit("ısınma etiketlenmiş", et[0], "isinma",
           "pencere dolmadan rejim belirlenemez")
    boga = sum(1 for x in et if x == "boga")
    ayi = sum(1 for x in et if x == "ayi")
    d.sifirdan_buyuk("boğa dönemi bulundu", [1] * boga,
                     "yükselen ilk yarı boğa olarak etiketlenmeli")
    d.sifirdan_buyuk("ayı dönemi bulundu", [1] * ayi,
                     "düşen ikinci yarı ayı olarak etiketlenmeli")
    d.dogru("etiket sayısı seri uzunluğuyla aynı", len(et) == n,
            "her bara bir etiket")

    # NEDENSELLİK: son barı değiştirmek geçmiş etiketleri bozmamalı
    k2 = k.copy(); k2[-1] *= 3.0
    et2 = ist.rejim_etiketle(k2, pencere=60)
    d.dogru("NEDENSELLİK: son bar geçmiş etiketleri bozmuyor",
            list(et[:-1]) == list(et2[:-1]),
            "ileriye bakan bir rejim etiketi sonucu sessizce iyileştirirdi")
    return d


def test_walk_forward(log) -> Dogrulayici:
    d = Dogrulayici("walk_forward", log)
    w = ist.walk_forward_pencereleri(1000, donem=100, egitim=300)
    d.esit("pencere sayısı", len(w), 7, "(1000-300)/100 = 7")
    d.dogru("test daima eğitimden SONRA",
            all(t[0] > e[-1] for e, t in w),
            "test eğitimden önce gelirse sızıntı olur")
    d.dogru("test pencereleri örtüşmüyor",
            all(w[i][1][-1] < w[i + 1][1][0] for i in range(len(w) - 1)),
            "örtüşen testler bağımsız değildir")
    d.hata_verir("donem<1 RET",
                 lambda: ist.walk_forward_pencereleri(100, 0, 10), ValueError,
                 "anlamsız pencere reddedilmeli")
    return d


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("K6 — FAZ 3 DOĞRULAMA KATMANI ÖZ-TESTLERİ")
    log.info("Doğrulama aracına güvenmeden doğrulama yapılmaz.")
    log.info("=" * 78)

    dogrulayicilar = []
    for ad, fn in [
        ("normal_dagilim", lambda: test_normal(log)),
        ("bolum_getirileri", lambda: test_bolum(log)),
        ("bolmeler", lambda: test_bolmeler(log)),
        ("pbo", lambda: test_pbo(log)),
        ("dsr", lambda: test_dsr(log)),
        ("monte_carlo", lambda: test_monte_carlo(log)),
        ("rejim", lambda: test_rejim(log)),
        ("walk_forward", lambda: test_walk_forward(log)),
    ]:
        log.info("")
        log.info("--- %s ---", ad)
        try:
            dogrulayicilar.append(fn())
        except Exception as ex:
            log.exception("%s ÇÖKTÜ", ad)
            dd = Dogrulayici(ad, log)
            dd._ekle("test grubu çalıştı", False, "hatasız",
                     f"{type(ex).__name__}: {ex}", "test grubu çökmemeli")
            dogrulayicilar.append(dd)

    ozetler = [x.ozet() for x in dogrulayicilar]
    toplam = sum(o["toplam"] for o in ozetler)
    gecen = sum(o["gecen"] for o in ozetler)
    hepsi = all(o["hepsi_gecti"] for o in ozetler)

    hedef = cfg.yol("olcumler") / "24_faz3_oz_testleri.json"
    provenance.atomik_yaz(hedef, json.dumps(
        {"calistirildi_utc": provenance.simdi_utc(), "toplam_test": toplam,
         "gecen": gecen, "tum_moduller_guvenilir": hepsi, "moduller": ozetler},
        ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 3 doğrulama katmanı öz-testleri",
        parametreler={"tam_config": cfg.ham}, cikti=hedef))

    log.info("")
    log.info("=" * 78)
    for o in ozetler:
        log.info("%-22s %2d/%-2d  %s", o["modul"], o["gecen"], o["toplam"],
                 "GEÇTİ" if o["hepsi_gecti"] else "*** KALDI ***")
    log.info("=" * 78)
    log.info("TOPLAM: %d/%d", gecen, toplam)
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
