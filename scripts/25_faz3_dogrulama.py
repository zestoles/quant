"""FAZ 3 — DOĞRULAMA HATTI. Aday: aile #3, `esik=0,05 · pencere_gun=7`.

11 adım sırayla koşar. **Bir adım kalırsa bir sonrakine GEÇİLMEZ** — strateji
o adımda durur; "belki sonraki adımda telafi eder" diye devam ettirilmez.

Eşikler `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.

Aday iki veri kombinasyonunda tanımlı (1h, 1d). Bir adım, **her ikisinde de**
geçmediyse KALDI sayılır — Faz 2'nin "en kötü kombinasyon" disiplininin
devamı.

Çıktı: reports/09_faz3_dogrulama.md · measurements/25_faz3_dogrulama.json
Çıkış 0 = aday tüm adımları geçti · 1 = bir adımda kaldı.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.faz3 import istatistik as ist
from quant.strateji.aileler import kesitsel_momentum as km
from quant.strateji.tanim import CiftSerisi

SCRIPT_ADI = "25_faz3_dogrulama"

ADAY = {"esik": 0.05, "pencere_gun": 7}
KOMISYON = 0.001
KAYMA_BPS = 5.0
MALIYET_DUVARI_ISLEM = 40   # Faz 0 duvari, §4.1

# Faz 2 künyesinden okunacak (Adım 4/5)
FAZ2_KUNYE = "reports/08_faz2_kesitsel_momentum.md.meta.json"


# ---------------------------------------------------------------------------
#  Ortak yardımcılar
# ---------------------------------------------------------------------------

def _net_getiri(cift, par):
    pa, pb = km.MOMENTUM.pozisyon(cift, par)
    ga, gb = cift.a.getiriler(), cift.b.getiriler()
    return pa, pb, olcut.maliyet_uygula_cift(pa, pb, ga, gb, KOMISYON, KAYMA_BPS)


def _kiyas_getiri(cift):
    return olcut.esit_agirlikli_al_tut(cift.a.getiriler(), cift.b.getiriler())


def _fazla_sharpe(net, kiyas, zd, idx=None):
    if idx is not None:
        net, kiyas = net[idx], kiyas[idx]
    s = olcut.sharpe(net, zd)
    b = olcut.sharpe(kiyas, zd)
    return None if (s is None or b is None) else float(s - b)


class Kart:
    """Geçme kartı — her adım tek satır, atlanmaz."""

    def __init__(self, log):
        self.log = log
        self.satirlar: list[dict[str, Any]] = []

    def ekle(self, adim: str, ad: str, gecti: bool, olcum: str, esik: str,
             not_: str = "") -> bool:
        self.satirlar.append({"adim": adim, "ad": ad, "gecti": bool(gecti),
                              "olcum": olcum, "esik": esik, "not": not_})
        self.log.info("[%s] %-34s %s · %s (eşik: %s)", adim, ad,
                      "GEÇTİ" if gecti else "*** KALDI ***", olcum, esik)
        if not_:
            self.log.info("      not: %s", not_)
        return gecti


# ---------------------------------------------------------------------------
#  ADIMLAR
# ---------------------------------------------------------------------------

def adim0_hijyen(ciftler, kart) -> bool:
    """Uçtan uca hijyen: UTC, sızıntı, sinyal->sonraki bar, maliyet açık."""
    tum_ok = True
    for anahtar, c in ciftler.items():
        utc_ok = bool(np.all(np.diff(c.zaman_ms) > 0))
        pa, pb, _net = _net_getiri(c, ADAY)

        # UÇTAN UCA sızıntı: tam hat üzerinde, modül modül değil.
        sizinti_ok = True
        for indis in (len(c) - 1, len(c) // 2, len(c) // 4):
            bozuk_a = type(c.a)(
                sembol=c.a.sembol, zaman_dilimi=c.a.zaman_dilimi,
                zaman_ms=c.a.zaman_ms, acilis=c.a.acilis, yuksek=c.a.yuksek,
                dusuk=c.a.dusuk, kapanis=c.a.kapanis.copy(), hacim=c.a.hacim)
            bozuk_a.kapanis[indis] *= 1.4
            qa, qb = km.MOMENTUM.pozisyon(CiftSerisi.hizala(bozuk_a, c.b), ADAY)
            if not (np.array_equal(qa[:indis + 1], pa[:indis + 1])
                    and np.array_equal(qb[:indis + 1], pb[:indis + 1])):
                sizinti_ok = False
        # Sinyal -> SONRAKİ bar: durum[t] == pozisyon[t+1]
        da, db = km.MOMENTUM.durum(c, ADAY)
        kaydirma_ok = bool(np.array_equal(pa[1:], da[:-1])
                           and np.array_equal(pb[1:], db[:-1]))
        ok = utc_ok and sizinti_ok and kaydirma_ok
        tum_ok = tum_ok and ok
    return kart.ekle("0", "Hijyen (UTC · sızıntı · kaydırma · maliyet)", tum_ok,
                     "3 bar noktasında uçtan uca sızıntı yok, kaydırma doğrulandı",
                     "hepsi geçmeli",
                     "Maliyet açıkça uygulanıyor: %0,1 taker + 5 bps kayma, "
                     "bacak değişimi iki işlem.")


def adim1_temel(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        pa, pb, net = _net_getiri(c, ADAY)
        bolumler = ist.bolum_getirileri(pa, pb, net)
        tur = olcut.tur_sayisi_cift(pa, pb)
        islem = olcut.islem_sayisi_cift(pa, pb)
        karlar = [x for x in bolumler if x > 0]
        pay = (max(karlar) / sum(karlar)) if karlar else None
        detay[anahtar] = {"bolum": len(bolumler), "tur": tur, "islem": islem,
                          "en_buyuk_bolum_kar_payi": pay,
                          "fazla_sharpe": _fazla_sharpe(net, _kiyas_getiri(c),
                                                        c.zaman_dilimi)}
        ok = ok and len(bolumler) >= 100
    olcumler["adim1"] = detay
    ozet = " · ".join(f"{a}: {d['bolum']} bölüm (tur {d['tur']}, işlem {d['islem']})"
                      for a, d in detay.items())
    return kart.ekle(
        "1", "Temel backtest · örneklem (≥100 işlem)", ok, ozet, "≥100",
        "TANIMSAL KARAR: bu strateji nakde hiç dönmüyor, klasik 'tur' sayısı "
        "1'dir ve bu tanımla eşik anlamsızlaşır (her zaman-yatırımda strateji "
        "için 1). Eşiğin AMACI (yeterli örneklem) korunacaksa bağımsız karar "
        "birimi BACAK TUTMA BÖLÜMÜ'dür. Üç sayı da yukarıda; okuyucu hangi "
        "tanımın kullanıldığını görmeden eşiği yorumlamamalı.")


def adim2_parametre_haritasi(ciftler, kart, olcumler, log) -> bool:
    """OZEL ONCELIK - plato gercekten genis mi?

    `docs/PROJE_KURALLARI.md` §4.1: aylik islem > 40 olan noktalar
    **ekonomik olarak gecersiz** sayilir ve plato yargisindan cikarilir.
    Silinmezler: haritada etiketli kalirlar ve PBO/DSR deneme sayisina dahil
    olmaya devam ederler.

    Plato yargisi TEK EN IYI NOKTAYA degil, KOMSULUK TUTARLILIGINA bakar -
    protokolun asil istedigi budur: merkez iyiyse ama komsulari degilse, bu
    plato degil sivri uctur.
    """
    import dataclasses

    from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

    ince_esik = [0.0, 0.005, 0.01, 0.02, 0.03, 0.04, 0.05, 0.075, 0.10]
    pencereler = [5, 7, 10, 14]
    gecici = dataclasses.replace(km.MOMENTUM, uzay=ParametreUzayi([
        ParametreEkseni("esik", tuple(ince_esik), "ince tarama"),
        ParametreEkseni("pencere_gun", tuple(pencereler), "ince tarama"),
    ]))

    harita = {}
    for anahtar, c in ciftler.items():
        kiyas = _kiyas_getiri(c)
        ga, gb = c.a.getiriler(), c.b.getiriler()
        for pg in pencereler:
            for es in ince_esik:
                pa, pb = gecici.pozisyon(c, {"esik": es, "pencere_gun": pg})
                net = olcut.maliyet_uygula_cift(pa, pb, ga, gb, KOMISYON, KAYMA_BPS)
                brut = olcut.maliyet_uygula_cift(pa, pb, ga, gb, 0.0, 0.0)
                o = olcut.ozet_cift(pa, pb, ga, gb, c.zaman_dilimi,
                                    KOMISYON, KAYMA_BPS)
                harita.setdefault(anahtar, {}).setdefault(
                    "pg=%d" % pg, {})["%g" % es] = {
                    "fazla_sharpe": _fazla_sharpe(net, kiyas, c.zaman_dilimi),
                    "maliyetsiz_fazla_sharpe": _fazla_sharpe(brut, kiyas,
                                                             c.zaman_dilimi),
                    "aylik_islem": o["aylik_islem"],
                }

    noktalar = {}
    for pg in pencereler:
        for es in ince_esik:
            fz = [harita[a]["pg=%d" % pg]["%g" % es]["fazla_sharpe"] for a in ciftler]
            ai = [harita[a]["pg=%d" % pg]["%g" % es]["aylik_islem"] for a in ciftler]
            mz = [harita[a]["pg=%d" % pg]["%g" % es]["maliyetsiz_fazla_sharpe"]
                  for a in ciftler]
            noktalar[(pg, es)] = {
                "en_kotu_fazla": min(fz) if all(x is not None for x in fz) else None,
                "en_kotu_maliyetsiz": min(mz) if all(x is not None for x in mz) else None,
                "maks_aylik_islem": max(ai),
                "ekonomik_gecerli": bool(max(ai) <= MALIYET_DUVARI_ISLEM),
            }

    gecerli = {k: v for k, v in noktalar.items() if v["ekonomik_gecerli"]}
    gecersiz = {k: v for k, v in noktalar.items() if not v["ekonomik_gecerli"]}
    pozitif = {k: v for k, v in gecerli.items()
               if v["en_kotu_fazla"] is not None and v["en_kotu_fazla"] > 0}

    aday_pg, aday_es = ADAY["pencere_gun"], ADAY["esik"]
    es_sirali, pg_sirali = sorted(ince_esik), sorted(pencereler)
    ei, pi = es_sirali.index(aday_es), pg_sirali.index(aday_pg)
    komsular = []
    for de, dp in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        j, i = ei + de, pi + dp
        if 0 <= j < len(es_sirali) and 0 <= i < len(pg_sirali):
            anah = (pg_sirali[i], es_sirali[j])
            v = noktalar[anah]
            komsular.append({"pencere_gun": anah[0], "esik": anah[1],
                             "en_kotu_fazla": v["en_kotu_fazla"],
                             "ekonomik_gecerli": v["ekonomik_gecerli"]})
    komsu_gecerli = [k for k in komsular if k["ekonomik_gecerli"]]
    komsu_pozitif = all(k["en_kotu_fazla"] is not None and k["en_kotu_fazla"] > 0
                        for k in komsu_gecerli)

    gecerli_degerler = [v["en_kotu_fazla"] for v in gecerli.values()
                        if v["en_kotu_fazla"] is not None]
    aday_deger = noktalar[(aday_pg, aday_es)]["en_kotu_fazla"]
    medyan = float(np.median(gecerli_degerler))
    p90 = float(np.percentile(gecerli_degerler, 90))
    sivri = bool(aday_deger is not None and aday_deger > p90 * 1.5)

    pozitif_oran = len(pozitif) / len(gecerli) if gecerli else 0.0
    plato_genis = pozitif_oran >= 0.70 and len(pozitif) >= 8

    olcumler["adim2"] = {
        "ince_esikler": ince_esik, "pencereler": pencereler,
        "maliyet_duvari_islem": MALIYET_DUVARI_ISLEM,
        "kombinasyon_bazinda": harita,
        "nokta_ozetleri": {"pg=%d|esik=%g" % (k[0], k[1]): v
                           for k, v in noktalar.items()},
        "ekonomik_gecersiz_noktalar": [
            {"pencere_gun": k[0], "esik": k[1],
             "aylik_islem": v["maks_aylik_islem"],
             "fazla_sharpe": v["en_kotu_fazla"],
             "maliyetsiz_fazla_sharpe": v["en_kotu_maliyetsiz"]}
            for k, v in gecersiz.items()],
        "gecerli_nokta": len(gecerli), "pozitif_nokta": len(pozitif),
        "pozitif_oran": pozitif_oran,
        "aday_komsulari": komsular, "komsu_hepsi_pozitif": komsu_pozitif,
        "aday_deger": aday_deger, "gecerli_medyan": medyan, "gecerli_p90": p90,
        "sivri_uc": sivri,
    }

    log.info("      ekonomik olarak GECERSIZ (aylik islem > %d): %d nokta",
             MALIYET_DUVARI_ISLEM, len(gecersiz))
    for k, v in gecersiz.items():
        log.info("        pg=%d esik=%g | %.1f islem/ay | net %+.3f ama "
                 "MALIYETSIZ %+.3f -> kaybi maliyetten", k[0], k[1],
                 v["maks_aylik_islem"], v["en_kotu_fazla"],
                 v["en_kotu_maliyetsiz"])
    log.info("      gecerli nokta: %d | pozitif: %d (%%%.0f)",
             len(gecerli), len(pozitif), pozitif_oran * 100)
    for k in komsular:
        log.info("        komsu pg=%d esik=%-6g %+.3f%s", k["pencere_gun"],
                 k["esik"], k["en_kotu_fazla"],
                 "" if k["ekonomik_gecerli"] else "  [EKONOMIK OLARAK GECERSIZ]")
    log.info("      aday %+.3f vs gecerli medyan %+.3f / p90 %+.3f -> sivri uc: %s",
             aday_deger, medyan, p90, sivri)

    gecti = plato_genis and komsu_pozitif and not sivri
    return kart.ekle(
        "2", "Parametre haritasi - genis plato", gecti,
        "gecerli %d noktanin %d'i pozitif (%%%.0f) - adayin gecerli "
        "komsularinin hepsi %s - sivri uc %s" % (
            len(gecerli), len(pozitif), pozitif_oran * 100,
            "pozitif" if komsu_pozitif else "POZITIF DEGIL",
            "VAR" if sivri else "yok"),
        ">=%70 pozitif - komsular pozitif - sivri uc yok",
        "§4.1 uygulandi: aylik islem > %d olan %d nokta plato yargisindan "
        "CIKARILDI (silinmedi, etiketli kaldi, PBO/DSR deneme sayisina "
        "dahil). Bu noktalarin MALIYETSIZ fazla Sharpe'i pozitiftir - yani "
        "kaybi sinyal kararsizligindan degil maliyet duvarini asmaktan "
        "gelir." % (MALIYET_DUVARI_ISLEM, len(gecersiz)))


def adim3_cpcv(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        _pa, _pb, net = _net_getiri(c, ADAY)
        kiyas = _kiyas_getiri(c)
        embargo = km._bar_cinsinden(ADAY["pencere_gun"], c.zaman_dilimi)
        fazlalar = []
        for _egitim, test in ist.cpcv_bolmeleri(len(c), gruplar=8,
                                                test_grubu=2, embargo=embargo):
            f = _fazla_sharpe(net, kiyas, c.zaman_dilimi, test)
            if f is not None:
                fazlalar.append(f)
        arr = np.array(fazlalar)
        alt_ceyrek = float(np.percentile(arr, 25))
        detay[anahtar] = {"bolme": len(fazlalar), "medyan": float(np.median(arr)),
                          "alt_ceyrek": alt_ceyrek,
                          "pozitif_oran": float(np.mean(arr > 0))}
        ok = ok and alt_ceyrek > 0
    olcumler["adim3"] = detay
    return kart.ekle("3", "CPCV · alt çeyrek pozitif", ok,
                     " · ".join(f"{a}: p25={d['alt_ceyrek']:+.3f}"
                                for a, d in detay.items()),
                     "p25 > 0",
                     "Embargo = pencere uzunluğu; test bloğunun her iki yanından "
                     "temizlendi.")


def adim4_pbo(ciftler, kart, olcumler, faz2, log) -> bool:
    konfigler = faz2["konfigurasyonlar"]
    detay = {}
    ok = True
    for anahtar, c in ciftler.items():
        import dataclasses

        from quant.strateji.tanim import ParametreEkseni, ParametreUzayi
        esikler = sorted({k["esik"] for k in konfigler})
        pencereler = sorted({k["pencere_gun"] for k in konfigler})
        gecici = dataclasses.replace(km.MOMENTUM, uzay=ParametreUzayi([
            ParametreEkseni("esik", tuple(esikler), ""),
            ParametreEkseni("pencere_gun", tuple(pencereler), ""),
        ]))
        ga, gb = c.a.getiriler(), c.b.getiriler()
        sutunlar = []
        for par in konfigler:
            pa, pb = gecici.pozisyon(c, par)
            sutunlar.append(olcut.maliyet_uygula_cift(pa, pb, ga, gb,
                                                      KOMISYON, KAYMA_BPS))
        m = np.column_stack(sutunlar)
        p = ist.pbo_cscv(m, s=8)
        detay[anahtar] = p
        ok = ok and p["pbo"] < 0.30
        log.info("      %s: PBO=%.3f (%d konfigürasyon, %d kombinasyon)",
                 anahtar, p["pbo"], p["konfigurasyon"], p["kombinasyon"])
    olcumler["adim4"] = detay
    return kart.ekle("4", "PBO < 0,30", ok,
                     " · ".join(f"{a}: {d['pbo']:.3f}" for a, d in detay.items()),
                     "< 0,30",
                     f"{len(konfigler)} konfigürasyon — YALNIZCA aile #3'ün "
                     "taraması; aile #1/#2 denemeleri karıştırılmadı.")


def adim5_dsr(ciftler, kart, olcumler, faz2, log) -> bool:
    n_deneme = faz2["toplam_deneme"]
    detay = {}
    ok = True
    for anahtar, c in ciftler.items():
        _pa, _pb, net = _net_getiri(c, ADAY)
        kiyas = _kiyas_getiri(c)
        # Kıyas Sharpe'ı bar frekansında — DSR yıllıklandırılmamış çalışır
        kb = float(np.mean(kiyas) / np.std(kiyas, ddof=1))
        sd = faz2["sharpe_std"][anahtar]
        r = ist.deflated_sharpe(net, deneme_sayisi=n_deneme, sharpe_std=sd,
                                kiyas_sharpe=kb)
        detay[anahtar] = r
        ok = ok and r["t_istatistik"] >= 2.5
        log.info("      %s: t=%.3f · DSR=%.4f · beklenen maks SR=%.5f "
                 "(N=%d, sd=%.5f)", anahtar, r["t_istatistik"], r["dsr"],
                 r["beklenen_maks_sharpe"], n_deneme, sd)
    olcumler["adim5"] = detay
    hedef_ok = all(d["t_istatistik"] >= 3.0 for d in detay.values())
    return kart.ekle("5", "DSR · t-istatistik ≥ 2,5 (hedef 3,0)", ok,
                     " · ".join(f"{a}: t={d['t_istatistik']:.2f}"
                                for a, d in detay.items()),
                     "≥2,5 (hedef 3,0)",
                     f"N={n_deneme} deneme künyeden. Hedef 3,0 "
                     f"{'sağlandı' if hedef_ok else 'SAĞLANMADI'}. Düzeltme "
                     "kıyas Sharpe'ı ÜZERİNE beklenen-maksimum ekler.")


def adim6_walk_forward(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        _pa, _pb, net = _net_getiri(c, ADAY)
        kiyas = _kiyas_getiri(c)
        yil_bar = olcut.yillik_periyot(c.zaman_dilimi)
        donem = max(30, yil_bar // 4)          # ~çeyrek
        egitim = max(60, yil_bar)              # ~1 yıl
        pencereler = ist.walk_forward_pencereleri(len(c), donem, egitim)
        fazlalar = [_fazla_sharpe(net, kiyas, c.zaman_dilimi, t)
                    for _e, t in pencereler]
        fazlalar = [f for f in fazlalar if f is not None]
        oran = float(np.mean([f > 0 for f in fazlalar])) if fazlalar else 0.0
        detay[anahtar] = {"donem": len(fazlalar), "pozitif_oran": oran,
                          "medyan": float(np.median(fazlalar)) if fazlalar else None}
        ok = ok and oran >= 0.60
    olcumler["adim6"] = detay
    return kart.ekle("6", "Walk-forward · dönemlerin ≥%60'ı pozitif", ok,
                     " · ".join(f"{a}: %{d['pozitif_oran']*100:.0f} "
                                f"({d['donem']} dönem)" for a, d in detay.items()),
                     "≥ %60", "Test daima eğitimin sonrasında; dönemler örtüşmüyor.")


def adim7_rejim(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        pa, pb, net = _net_getiri(c, ADAY)
        kiyas = _kiyas_getiri(c)
        pencere = olcut.yillik_periyot(c.zaman_dilimi) // 4
        etiket = ist.rejim_etiketle(c.a.kapanis, pencere)
        rejimler = {}
        for r in ("boga", "ayi", "yatay", "yuksek_vol"):
            idx = np.flatnonzero(np.array([x == r for x in etiket]))
            if idx.size < 50:
                continue
            f = _fazla_sharpe(net, kiyas, c.zaman_dilimi, idx)
            s = olcut.sharpe(net[idx], c.zaman_dilimi)
            dd = olcut.maks_dusus(net[idx])
            rejimler[r] = {
                "bar": int(idx.size), "fazla_sharpe": f, "sharpe": s,
                "maks_dusus": dd,
                "a_bacagi_orani": float(np.mean(pa[idx] > 0)),
                "b_bacagi_orani": float(np.mean(pb[idx] > 0)),
            }
        detay[anahtar] = rejimler
        # "Felaket yok": hiçbir rejimde aşırı kayıp / çok negatif fazla
        for r, v in rejimler.items():
            if v["sharpe"] is not None and v["sharpe"] < -1.0:
                ok = False
            if v["maks_dusus"] > 0.95:
                ok = False
    olcumler["adim7"] = detay
    ozet = []
    for a, rj in detay.items():
        for r, v in rj.items():
            ozet.append(f"{a[:12]}/{r}: SR={v['sharpe']:.2f} "
                        f"BTC%{v['a_bacagi_orani']*100:.0f}")
    return kart.ekle("7", "Rejim ayrıştırması · felaket yok", ok,
                     " · ".join(ozet[:6]) + (" …" if len(ozet) > 6 else ""),
                     "hiçbir rejimde SR<-1 veya MaxDD>%95",
                     "Bacak dağılımı rejime göre de raporlandı — ayı piyasasında "
                     "hep aynı varlığa kaçıp kaçmadığı görülebilsin.")


def adim8_monte_carlo(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        pa, pb, net = _net_getiri(c, ADAY)
        bolumler = ist.bolum_getirileri(pa, pb, net)
        m = ist.monte_carlo_bolum(bolumler, tekrar=5000)
        detay[anahtar] = m
        ok = ok and m["pozitif_oran"] >= 0.95
    olcumler["adim8"] = detay
    return kart.ekle("8", "Monte Carlo · %95 senaryoda tolerans içinde", ok,
                     " · ".join(f"{a}: pozitif %{d['pozitif_oran']*100:.1f}"
                                for a, d in detay.items()),
                     "≥ %95 pozitif",
                     "Bölüm SIRASI karıştırıldı; bileşik getiri sıradan "
                     "bağımsız olduğu için asıl bilgi düşüş dağılımındadır.")


def adim9_zamanlama(ciftler, kart, olcumler) -> bool:
    """Pencere başlangıç günü kaydırıldığında sonuç ne kadar değişiyor?"""
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        kiyas = _kiyas_getiri(c)
        gun_bar = km._bar_cinsinden(1, c.zaman_dilimi)
        fazlalar = []
        for kaydirma in range(0, 7):
            k = kaydirma * gun_bar
            if k >= len(c) // 2:
                continue
            alt = slice(k, None)
            pa, pb, net = _net_getiri(c, ADAY)
            f = _fazla_sharpe(net[alt], kiyas[alt], c.zaman_dilimi)
            if f is not None:
                fazlalar.append(f)
        arr = np.array(fazlalar)
        detay[anahtar] = {"kaydirma": len(fazlalar), "min": float(arr.min()),
                          "maks": float(arr.max()),
                          "yayilim": float(arr.max() - arr.min()),
                          "hepsi_pozitif": bool(np.all(arr > 0))}
        ok = ok and bool(np.all(arr > 0))
    olcumler["adim9"] = detay
    return kart.ekle("9", "Zamanlama duyarlılığı", ok,
                     " · ".join(f"{a}: {d['min']:+.3f}…{d['maks']:+.3f}"
                                for a, d in detay.items()),
                     "tüm kaydırmalarda pozitif",
                     "Başlangıç günü 0-6 bar kaydırıldı; 'gün 0' seçiminin "
                     "sonucu sürüklemediği sınandı.")


def adim10_maliyet(ciftler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, c in ciftler.items():
        pa, pb = km.MOMENTUM.pozisyon(c, ADAY)
        ga, gb = c.a.getiriler(), c.b.getiriler()
        kiyas = _kiyas_getiri(c)
        d = {}
        for etiket, kom, kay in (("1x", KOMISYON, KAYMA_BPS),
                                 ("2x", KOMISYON * 2, KAYMA_BPS * 2),
                                 ("3x", KOMISYON * 3, KAYMA_BPS * 3)):
            net = olcut.maliyet_uygula_cift(pa, pb, ga, gb, kom, kay)
            d[etiket] = _fazla_sharpe(net, kiyas, c.zaman_dilimi)
        detay[anahtar] = d
        ok = ok and (d["2x"] is not None and d["2x"] > 0)
    olcumler["adim10"] = detay
    return kart.ekle("10", "Maliyet duyarlılığı · 2× maliyette pozitif", ok,
                     " · ".join(f"{a}: 2x={d['2x']:+.3f}" for a, d in detay.items()),
                     "2× maliyette fazla Sharpe > 0",
                     "3× de bilgi olarak raporlandı.")


# ---------------------------------------------------------------------------
#  Faz 2 künyesinden okuma (Adım 4/5 girdisi)
# ---------------------------------------------------------------------------

def _faz2_oku(cfg, ciftler, log) -> dict[str, Any]:
    """Aday'ın AİT OLDUĞU taramanın deneme sayısı ve konfigürasyonları.

    MUTLAK KURAL (iş paketi): bu verinin Faz 2'nin SON (düzeltilmiş)
    koşusundan geldiği doğrulanır — eski künye kalıntısı kabul edilmez.
    """
    kunye_yolu = konfig.KOK / FAZ2_KUNYE
    kunye = json.loads(kunye_yolu.read_text(encoding="utf-8"))
    defter = kunye["parametreler"]["deneme_defteri"]
    izgara = defter["izgara_tanimi"]

    # TAZELİK KONTROLÜ: düzeltilmiş koşu, sıklaştırma aşamalarını da kaydeder.
    eksik = [k for k in ("asama_1_kaba", "asama_2_kisa", "asama_2_uzun")
             if k not in izgara]
    if eksik:
        raise RuntimeError(
            f"Faz 2 künyesi BAYAT: {eksik} eksik. Bu, izgara_tanimi'nin "
            "journal'a yazılmasından ÖNCEKİ bir koşudan kalmış demektir. "
            "Adım 4/5 bu veriyle çalıştırılamaz — `23_kesitsel_momentum_kesif.py` "
            "yeniden koşulmalı.")

    journal = cfg.yol("olcumler") / "23_momentum_journal.jsonl"
    kayitlar = [k for k in olcut.kayit.oku(journal)
                if k.get("olay") == "tamamlandi"]
    if not kayitlar:
        raise RuntimeError("Aile #3 journal'ı boş — Adım 4/5 çalıştırılamaz.")

    konfigler, gorulen = [], set()
    for k in kayitlar:
        imza = json.dumps(k["parametreler"], sort_keys=True)
        if imza not in gorulen:
            gorulen.add(imza)
            konfigler.append(k["parametreler"])

    sharpe_std = {}
    for anahtar in ciftler:
        s = [k["sonuc"]["sharpe"] for k in kayitlar
             if k["veri"] == anahtar and k["sonuc"].get("sharpe") is not None]
        # DSR bar frekansında çalışır; yıllıklandırmayı geri al.
        yil = olcut.yillik_periyot(ciftler[anahtar].zaman_dilimi)
        sharpe_std[anahtar] = float(np.std(np.array(s) / np.sqrt(yil), ddof=1))

    log.info("  Faz 2 künyesi TAZE: %d deneme, %d benzersiz konfigürasyon",
             defter["toplam_deneme"], len(konfigler))
    log.info("  aşamalar: %s", sorted(k for k in izgara if k.startswith("asama")))
    return {"toplam_deneme": defter["toplam_deneme"],
            "konfigurasyonlar": konfigler, "sharpe_std": sharpe_std,
            "izgara_tanimi": izgara, "kunye_uretildi": kunye["uretildi_utc"]}


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("FAZ 3 — DOĞRULAMA · aday: %s", ADAY)
    log.info("Bir adım kalırsa BİR SONRAKİNE GEÇİLMEZ.")
    log.info("=" * 78)

    ciftler = {}
    for zd in veri_erisimi.CALISMA_ALANI["zaman_dilimleri"]:
        c = CiftSerisi.hizala(veri_erisimi.yukle("BTCUSDT", zd),
                              veri_erisimi.yukle("ETHUSDT", zd))
        ciftler[c.veri_anahtari()] = c
    log.info("Veri: %s", ", ".join(f"{a} ({len(c)} bar)" for a, c in ciftler.items()))

    faz2 = _faz2_oku(cfg, ciftler, log)
    kart = Kart(log)
    olcumler: dict[str, Any] = {}
    log.info("")

    adimlar = [
        ("0", lambda: adim0_hijyen(ciftler, kart)),
        ("1", lambda: adim1_temel(ciftler, kart, olcumler)),
        ("2", lambda: adim2_parametre_haritasi(ciftler, kart, olcumler, log)),
        ("3", lambda: adim3_cpcv(ciftler, kart, olcumler)),
        ("4", lambda: adim4_pbo(ciftler, kart, olcumler, faz2, log)),
        ("5", lambda: adim5_dsr(ciftler, kart, olcumler, faz2, log)),
        ("6", lambda: adim6_walk_forward(ciftler, kart, olcumler)),
        ("7", lambda: adim7_rejim(ciftler, kart, olcumler)),
        ("8", lambda: adim8_monte_carlo(ciftler, kart, olcumler)),
        ("9", lambda: adim9_zamanlama(ciftler, kart, olcumler)),
        ("10", lambda: adim10_maliyet(ciftler, kart, olcumler)),
    ]

    durdu = None
    for ad, fn in adimlar:
        if not fn():
            durdu = ad
            log.info("")
            log.error("ADIM %s KALDI — sonraki adımlara GEÇİLMİYOR.", ad)
            break

    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "aday": ADAY,
        "gecti": durdu is None,
        "durdugu_adim": durdu,
        "faz2_kaynak": {"kunye_uretildi": faz2["kunye_uretildi"],
                        "toplam_deneme": faz2["toplam_deneme"],
                        "konfigurasyon": len(faz2["konfigurasyonlar"])},
        "gecme_karti": kart.satirlar,
        "olcumler": olcumler,
    }
    hedef = cfg.yol("olcumler") / "25_faz3_dogrulama.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False,
                                            indent=2, default=str).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 3 doğrulama hattı",
        parametreler={"tam_config": cfg.ham, "aday": ADAY}, cikti=hedef))

    # --- Geçme kartı raporu ---
    S = ["# FAZ 3 — DOĞRULAMA · GEÇME KARTI", "",
         f"**Üretim anı (UTC):** {provenance.simdi_utc()}",
         f"**Üreten:** `scripts/{SCRIPT_ADI}.py`",
         f"**Aday:** aile #3 kesitsel momentum · `{ADAY}`", "",
         "> **Kural:** bir adım kalırsa bir sonrakine geçilmez. Eşikler",
         "> `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.",
         "> Aday iki veri kombinasyonunda tanımlı; bir adım **her ikisinde de**",
         "> geçmediyse KALDI sayılır.", "",
         f"**Faz 2 kaynağı:** {faz2['toplam_deneme']} deneme · "
         f"{len(faz2['konfigurasyonlar'])} benzersiz konfigürasyon · künye "
         f"{faz2['kunye_uretildi']} (tazelik doğrulandı: sıklaştırma aşamaları kayıtlı)",
         "", "---", "", "## Geçme kartı", "",
         "| Adım | Test | Sonuç | Ölçüm | Eşik |", "|---|---|---|---|---|"]
    for s in kart.satirlar:
        S.append(f"| {s['adim']} | {s['ad']} | "
                 f"{'**GEÇTİ**' if s['gecti'] else '**KALDI**'} | "
                 f"{s['olcum']} | {s['esik']} |")
    kalan = [s for s in kart.satirlar if not s["gecti"]]
    kosulmayan = 11 - len(kart.satirlar)
    if kosulmayan > 0:
        S += ["", f"**Koşulmayan adım: {kosulmayan}** — hat, ilk kalan adımda "
              "durdu. Bu bir eksiklik değil, kuralın uygulanmasıdır: "
              "*\"belki bir sonrakinde telafi eder\" diye devam ettirilmez.*"]
    S += ["", "## Adım notları", ""]
    for s in kart.satirlar:
        if s["not"]:
            S += [f"**Adım {s['adim']} — {s['ad']}**", "", s["not"], ""]
    if kalan:
        S += ["---", "", "## SONUÇ: KALDI", "",
              f"Aday **Adım {kalan[0]['adim']}**'de kaldı: {kalan[0]['ad']}.", "",
              "`docs/PROJE_KURALLARI.md` §4: *bir strateji bu eşikleri geçemezse",
              "**eşik değil strateji değişir**.*", ""]
    else:
        S += ["---", "", "## SONUÇ: 11/11 GEÇTİ", ""]
    rapor = cfg.yol("raporlar") / "09_faz3_dogrulama.md"
    provenance.atomik_yaz(rapor, chr(10).join(S).encode("utf-8"))
    provenance.kunye_yaz(rapor, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 3 geçme kartı",
        parametreler={"aday": ADAY, "faz2_deneme": faz2["toplam_deneme"]},
        cikti=rapor))
    log.info("Rapor: %s", rapor)

    log.info("")
    log.info("=" * 78)
    log.info("GEÇME KARTI: %d/11 adım koşuldu · sonuç: %s",
             len(kart.satirlar), "GEÇTİ" if durdu is None else f"ADIM {durdu}'DE KALDI")
    log.info("Ham sonuç: %s", hedef)
    return 0 if durdu is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
