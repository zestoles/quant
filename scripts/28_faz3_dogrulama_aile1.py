"""FAZ 3 — DOĞRULAMA HATTI · AİLE #1. Aday: `ma_kesisim`, `kisa=12 · uzun=70`.

Kullanıcı kararı (2026-08-20): dört ailenin de tükendiği turda, plato zayıf
olduğu BİLİNEREK (`docs/PROJE_KURALLARI.md` §3.4.1 — 82 geçerli noktanın
%13,4'ü pozitif, en iyi noktanın 4 komşusundan 2'si negatif) bu aday yine de
Faz 3'e gönderildi: "sonucu tahmin ederek değil ölçerek görmek istiyorum."

11 adım sırayla koşar. **Bir adım kalırsa bir sonrakine GEÇİLMEZ.**
Eşikler `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.

`scripts/25_faz3_dogrulama.py`nin (aile #3, ÇİFT/pair) TEKLİ VARLIK
karşılığıdır. Farklar:
  - Kıyas: al-tut ÇİFTİ (`esit_agirlikli_al_tut`) değil, kendi al-tut'u
    (`seri.getiriler()`) — tek varlık.
  - "İşlem" tanımı burada zaten net (aile #3'teki "bacak tutma bölümü"
    ikamesine gerek yok): `olcut.tur_sayisi` / `olcut.islemler` doğrudan
    kullanılır.
  - Adım 1 hem eşik #2 (≥100 işlem) HEM eşik #3'ü (<%25 tek işlem payı)
    açıkça kapılar — aile #3 scripti yalnızca #2'yi kapılıyordu (bacak
    tutma bölümü tanımıyla #3 orada raporlanıp gate edilmemişti). Bu script
    ayrı bir aile için yazıldığından, PROJE_KURALLARI §4'teki "eşiklerin
    HEPSİ sağlanmalı" kuralı burada tam uygulanır.
  - Adım 4/5 (PBO/DSR) deneme sayısı, aile #1'in KENDİ deftöründen
    (`measurements/19_kesif_journal.jsonl`) CANLI okunur — üç varyantın
    (ma_kesisim/donchian_kirilim/ma_atr_stop) TÜMÜ dahil, çünkü hepsi aynı
    seçim sürecinin parçasıydı (`PROJE_KURALLARI.md` §3.4.1: "468 — hepsi
    PBO/DSR'ye dahil"). Rapor dosyası değil doğrudan journal okunur: rapor
    S19 düzeltmesinden ÖNCE üretilmiş olabilir, journal ise tek doğruluk
    kaynağıdır.

Aday dört veri kombinasyonunda tanımlı (BTCUSDT/ETHUSDT × 1h/1d). Bir adım,
**hepsinde de** geçmediyse KALDI sayılır (aile #3'ün "en kötü kombinasyon"
disiplininin devamı).

Çıktı: reports/11_faz3_dogrulama_aile1.md · measurements/28_faz3_dogrulama_aile1.json
Çıkış 0 = aday tüm adımları geçti · 1 = bir adımda kaldı.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import numpy as np

from quant import config as konfig
from quant import kayit, logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.faz3 import istatistik as ist
from quant.strateji.aileler import trend_takibi as tt
from quant.strateji.tanim import ParametreEkseni, ParametreUzayi, Strateji

SCRIPT_ADI = "28_faz3_dogrulama_aile1"

ADAY_VARYANT = "ma_kesisim"
ADAY_PAR = {"kisa": 12, "uzun": 70}
KOMISYON = 0.001
KAYMA_BPS = 5.0
MALIYET_DUVARI_ISLEM = 40   # Faz 0 duvarı, §4.1

_BAR_PER_GUN = {"1h": 24, "1d": 1}

# Aday (kisa=12, uzun=70) ve Adım 2'nin yoğun ızgarası, `ma_kesisim`'in
# KANONİK parametre uzayında (kisa=(5,10,20,50), uzun=(50,100,150,200))
# yoktur — S19-sonrası yoğun sıklaştırmadan (`27_aile1_yogun_siklastirma.py`)
# gelirler. K1 gereği ("ara değerler gizlice geçirilmez — uzay açıkça
# genişletilir", bkz. `19_strateji_kesif.py` `_genislet`) burada da AÇIKÇA
# genişletilmiş bir uzay tanımlanır; sessizce bypass edilmez.
_KISA_BIRLESIK = tuple(sorted(set(tt.MA_KESISIM.uzay.eksenler[0].degerler)
                              | {8, 10, 12, 15, 18, 20, 25, 30}))
_UZUN_BIRLESIK = tuple(sorted(set(tt.MA_KESISIM.uzay.eksenler[1].degerler)
                              | {55, 60, 65, 70, 75, 80, 90, 100}))
_MA_KESISIM_GENIS = dataclasses.replace(tt.MA_KESISIM, uzay=ParametreUzayi(
    [ParametreEkseni("kisa", _KISA_BIRLESIK, "birleşik: kaba + yoğun sıklaştırma"),
     ParametreEkseni("uzun", _UZUN_BIRLESIK, "birleşik: kaba + yoğun sıklaştırma")],
    kisit=tt.MA_KESISIM.uzay.kisit, kisit_aciklama=tt.MA_KESISIM.uzay.kisit_aciklama))


def _genislet_uzay_gozlenen(canonical: Strateji, konfigler: list[dict]) -> Strateji:
    """Bir varyantın uzayını, journal'da FİİLEN görülen değerlerle genişletir.

    Faz 2'nin sıklaştırma aşaması (`19_strateji_kesif.py` `_genislet`) her
    varyant için kanonik ızgaranın DIŞINDA ara değerler üretti ve bunları
    kendi genişletilmiş uzayında koştu. Adım 4/5 (PBO/DSR) journal'daki TÜM
    konfigürasyonları yeniden değerlendirmek zorunda olduğundan, hangi
    değerlerin fiilen denendiğini journal'dan okuyup uzayı ona göre
    genişletmek gerekir — sabit bir tahminle değil.
    """
    eksen_degerleri = {e.ad: set(e.degerler) for e in canonical.uzay.eksenler}
    for par in konfigler:
        for ad, deger in par.items():
            eksen_degerleri[ad].add(deger)
    yeni_eksenler = [ParametreEkseni(e.ad, tuple(sorted(eksen_degerleri[e.ad])), e.aciklama)
                     for e in canonical.uzay.eksenler]
    genis_uzay = ParametreUzayi(yeni_eksenler, kisit=canonical.uzay.kisit,
                                kisit_aciklama=canonical.uzay.kisit_aciklama)
    return dataclasses.replace(canonical, uzay=genis_uzay)


# ---------------------------------------------------------------------------
#  Ortak yardımcılar
# ---------------------------------------------------------------------------

def _pozisyon(seri, varyant_ad=ADAY_VARYANT, par=None):
    par = par if par is not None else ADAY_PAR
    if varyant_ad == ADAY_VARYANT:
        return _MA_KESISIM_GENIS.pozisyon(seri, par)
    return tt.varyant(varyant_ad).pozisyon(seri, par)


def _net_getiri(seri, varyant_ad=ADAY_VARYANT, par=None):
    par = par if par is not None else ADAY_PAR
    poz = _pozisyon(seri, varyant_ad, par)
    g = seri.getiriler()
    return poz, olcut.maliyet_uygula(poz, g, KOMISYON, KAYMA_BPS)


def _kiyas_getiri(seri):
    return seri.getiriler()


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

def adim0_hijyen(seriler, kart) -> bool:
    """Uçtan uca hijyen: UTC, sızıntı, sinyal->sonraki bar."""
    tum_ok = True
    for anahtar, seri in seriler.items():
        utc_ok = bool(np.all(np.diff(seri.zaman_ms) > 0))
        pa, _net = _net_getiri(seri)

        sizinti_ok = True
        for indis in (len(seri) - 1, len(seri) // 2, len(seri) // 4):
            bozuk = dataclasses.replace(seri, kapanis=seri.kapanis.copy())
            bozuk.kapanis[indis] *= 1.4
            qa, _ = _net_getiri(bozuk)
            if not np.array_equal(qa[:indis + 1], pa[:indis + 1]):
                sizinti_ok = False

        durum = _MA_KESISIM_GENIS.durum(seri, ADAY_PAR)
        kaydirma_ok = bool(np.array_equal(pa[1:], durum[:-1]))

        ok = utc_ok and sizinti_ok and kaydirma_ok
        tum_ok = tum_ok and ok
    return kart.ekle("0", "Hijyen (UTC · sızıntı · kaydırma · maliyet)", tum_ok,
                     "3 bar noktasında uçtan uca sızıntı yok, kaydırma doğrulandı",
                     "hepsi geçmeli",
                     "Maliyet açıkça uygulanıyor: %0,1 taker + 5 bps kayma "
                     "(S19 düzeltmesi sonrası `maliyet_uygula`: pozisyon "
                     "getiriye çarpılıyor).")


def adim1_temel(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        pa, net = _net_getiri(seri)
        isl = olcut.islemler(pa, net)
        tur = olcut.tur_sayisi(pa)
        islem = tur * 2
        karlar = [x for x in isl if x > 0]
        pay = (max(karlar) / sum(karlar)) if karlar else None
        fazla = _fazla_sharpe(net, _kiyas_getiri(seri), seri.zaman_dilimi)
        esik2_ok = islem >= 100
        esik3_ok = (pay is None) or (pay < 0.25)
        detay[anahtar] = {"islem": islem, "tur": tur, "kapali_islem": len(isl),
                          "tek_islem_kar_payi": pay, "fazla_sharpe": fazla,
                          "esik2_gecti": esik2_ok, "esik3_gecti": esik3_ok}
        ok = ok and esik2_ok and esik3_ok
    olcumler["adim1"] = detay
    ozet = " · ".join(
        f"{a}: {d['islem']} işlem" +
        (f", en büyük tek işlem payı %{d['tek_islem_kar_payi']*100:.1f}"
         if d["tek_islem_kar_payi"] is not None else ", kâr yok")
        for a, d in detay.items())
    return kart.ekle(
        "1", "Temel backtest · örneklem (≥100 işlem) · pay <%25", ok, ozet,
        "≥100 işlem VE tek işlem payı <%25 (§4 eşik 2 ve 3, ikisi de)",
        "Tek varlık yolunda 'işlem' tanımı aile #3'teki gibi ikame "
        "gerektirmiyor: `olcut.tur_sayisi`/`olcut.islemler` doğrudan "
        "kullanıldı.")


def adim2_parametre_haritasi(seriler, kart, olcumler, log) -> bool:
    """OZEL ONCELIK - plato gercekten genis mi?

    `docs/PROJE_KURALLARI.md` §4.1: aylik islem > 40 olan noktalar
    ekonomik olarak GECERSIZ sayilir, plato yargisindan CIKARILIR (silinmez,
    PBO/DSR deneme sayisina dahil olmaya devam eder).

    Izgara, S19-sonrasi yogun siklastirmayla (`scripts/27_...py`) AYNI
    aralik: kisa=(8,10,12,15,18,20,25,30), uzun=(55,60,65,70,75,80,90,100).
    Bu keyfi bir yeniden secim degil - adayin cevresi zaten bu ızgarada
    tarandi (§3.4.1); ayni ızgarayi burada bagimsizca yeniden hesaplamak
    (journal'dan OKUMAK yerine) Faz 3 hattinin kendi olcum fonksiyonlarini
    kullandigindan emin olmanin yoludur (K6: bir onceki turun sayisina
    korukoru guvenilmez).
    """
    yogun_kisa = (8, 10, 12, 15, 18, 20, 25, 30)
    yogun_uzun = (55, 60, 65, 70, 75, 80, 90, 100)

    harita = {}
    for anahtar, seri in seriler.items():
        kiyas = _kiyas_getiri(seri)
        for ks in yogun_kisa:
            for uz in yogun_uzun:
                if ks >= uz:
                    continue
                par = {"kisa": ks, "uzun": uz}
                poz, net = _net_getiri(seri, par=par)
                brut = olcut.maliyet_uygula(poz, seri.getiriler(), 0.0, 0.0)
                tur = olcut.tur_sayisi(poz)
                aylik_islem = olcut.aylik_tur(tur, len(seri), seri.zaman_dilimi) * 2
                harita.setdefault(anahtar, {}).setdefault(ks, {})[uz] = {
                    "fazla_sharpe": _fazla_sharpe(net, kiyas, seri.zaman_dilimi),
                    "maliyetsiz_fazla_sharpe": _fazla_sharpe(brut, kiyas, seri.zaman_dilimi),
                    "aylik_islem": aylik_islem,
                }

    noktalar = {}
    for ks in yogun_kisa:
        for uz in yogun_uzun:
            if ks >= uz:
                continue
            hepsi_var = all(uz in harita.get(a, {}).get(ks, {}) for a in seriler)
            if not hepsi_var:
                continue
            fz = [harita[a][ks][uz]["fazla_sharpe"] for a in seriler]
            ai = [harita[a][ks][uz]["aylik_islem"] for a in seriler]
            mz = [harita[a][ks][uz]["maliyetsiz_fazla_sharpe"] for a in seriler]
            noktalar[(ks, uz)] = {
                "en_kotu_fazla": min(fz) if all(x is not None for x in fz) else None,
                "en_kotu_maliyetsiz": min(mz) if all(x is not None for x in mz) else None,
                "maks_aylik_islem": max(ai),
                "ekonomik_gecerli": bool(max(ai) <= MALIYET_DUVARI_ISLEM),
            }

    gecerli = {k: v for k, v in noktalar.items() if v["ekonomik_gecerli"]}
    gecersiz = {k: v for k, v in noktalar.items() if not v["ekonomik_gecerli"]}
    pozitif = {k: v for k, v in gecerli.items()
               if v["en_kotu_fazla"] is not None and v["en_kotu_fazla"] > 0}

    aday_ks, aday_uz = ADAY_PAR["kisa"], ADAY_PAR["uzun"]
    ks_sirali, uz_sirali = sorted(yogun_kisa), sorted(yogun_uzun)
    ki, ui = ks_sirali.index(aday_ks), uz_sirali.index(aday_uz)
    komsular = []
    for dk, du in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        j, i = ki + dk, ui + du
        if 0 <= j < len(ks_sirali) and 0 <= i < len(uz_sirali):
            anah = (ks_sirali[j], uz_sirali[i])
            if anah not in noktalar:
                continue
            v = noktalar[anah]
            komsular.append({"kisa": anah[0], "uzun": anah[1],
                             "en_kotu_fazla": v["en_kotu_fazla"],
                             "ekonomik_gecerli": v["ekonomik_gecerli"]})
    komsu_gecerli = [k for k in komsular if k["ekonomik_gecerli"]]
    komsu_pozitif = all(k["en_kotu_fazla"] is not None and k["en_kotu_fazla"] > 0
                        for k in komsu_gecerli) if komsu_gecerli else False

    gecerli_degerler = [v["en_kotu_fazla"] for v in gecerli.values()
                        if v["en_kotu_fazla"] is not None]
    aday_deger = noktalar.get((aday_ks, aday_uz), {}).get("en_kotu_fazla")
    medyan = float(np.median(gecerli_degerler)) if gecerli_degerler else None
    p90 = float(np.percentile(gecerli_degerler, 90)) if gecerli_degerler else None
    sivri = bool(aday_deger is not None and p90 is not None and aday_deger > p90 * 1.5)

    pozitif_oran = len(pozitif) / len(gecerli) if gecerli else 0.0
    plato_genis = pozitif_oran >= 0.70 and len(pozitif) >= 8

    olcumler["adim2"] = {
        "yogun_kisa": list(yogun_kisa), "yogun_uzun": list(yogun_uzun),
        "maliyet_duvari_islem": MALIYET_DUVARI_ISLEM,
        "nokta_ozetleri": {"kisa=%d|uzun=%d" % k: v for k, v in noktalar.items()},
        "ekonomik_gecersiz_noktalar": [
            {"kisa": k[0], "uzun": k[1], "aylik_islem": v["maks_aylik_islem"],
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
    log.info("      gecerli nokta: %d | pozitif: %d (%%%.1f)",
             len(gecerli), len(pozitif), pozitif_oran * 100)
    for k in komsular:
        log.info("        komsu kisa=%-3d uzun=%-4d %+.3f%s", k["kisa"], k["uzun"],
                 k["en_kotu_fazla"] if k["en_kotu_fazla"] is not None else float("nan"),
                 "" if k["ekonomik_gecerli"] else "  [EKONOMIK OLARAK GECERSIZ]")
    if aday_deger is not None and medyan is not None:
        log.info("      aday %+.3f vs gecerli medyan %+.3f / p90 %+.3f -> sivri uc: %s",
                 aday_deger, medyan, p90, sivri)

    gecti = plato_genis and komsu_pozitif and not sivri
    return kart.ekle(
        "2", "Parametre haritasi - genis plato", gecti,
        "gecerli %d noktanin %d'i pozitif (%%%.1f) - adayin gecerli "
        "komsularinin hepsi %s - sivri uc %s" % (
            len(gecerli), len(pozitif), pozitif_oran * 100,
            "pozitif" if komsu_pozitif else "POZITIF DEGIL",
            "VAR" if sivri else "yok"),
        ">=%70 pozitif VE >=8 nokta - komsular pozitif - sivri uc yok",
        "§4.1 uygulandi: aylik islem > %d olan %d nokta plato yargisindan "
        "CIKARILDI (silinmedi, PBO/DSR deneme sayisina dahil). Izgara "
        "`27_aile1_yogun_siklastirma.py` ile AYNI (adayin cevresi zaten bu "
        "aralikta tarandi, §3.4.1: %%13,4 pozitif, komsu isaret donmesi "
        "var - bu adim TAM OLARAK bunu reddetmek icin var)." % (
            MALIYET_DUVARI_ISLEM, len(gecersiz)))


def adim3_cpcv(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        _pa, net = _net_getiri(seri)
        kiyas = _kiyas_getiri(seri)
        embargo = ADAY_PAR["uzun"]     # en uzun gösterge penceresi, bar cinsinden
        fazlalar = []
        for _egitim, test in ist.cpcv_bolmeleri(len(seri), gruplar=8,
                                                test_grubu=2, embargo=embargo):
            f = _fazla_sharpe(net, kiyas, seri.zaman_dilimi, test)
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
                     f"Embargo = {ADAY_PAR['uzun']} bar (uzun SMA periyodu — "
                     "göstergenin bakış penceresi); test bloğunun her iki "
                     "yanından temizlendi.")


def _faz1_oku(cfg, seriler, log) -> dict[str, Any]:
    """Aile #1'in TÜM deftöründen (üç varyant) canlı okuma.

    Rapor dosyası (`reports/05_faz2_strateji_secimi.md`) DEĞİL journal
    okunur — rapor S19 düzeltmesinden önceki bir koşudan kalmış olabilir.
    Journal, `DenemeDefteri`'nin tek gerçek kaydı (TK-1: her deneme
    çalıştırılmadan önce yazılır).
    """
    journal = cfg.yol("olcumler") / "19_kesif_journal.jsonl"
    kayitlar = [k for k in kayit.oku(journal) if k.get("olay") == "tamamlandi"]
    if not kayitlar:
        raise RuntimeError("Aile #1 journal'ı boş — Adım 4/5 çalıştırılamaz.")

    konfigler, gorulen = [], set()
    for k in kayitlar:
        imza = json.dumps({"varyant": k["varyant"], "parametreler": k["parametreler"]},
                          sort_keys=True)
        if imza not in gorulen:
            gorulen.add(imza)
            konfigler.append({"varyant": k["varyant"], "parametreler": k["parametreler"]})

    sharpe_std = {}
    for anahtar in seriler:
        s = [k["sonuc"]["sharpe"] for k in kayitlar
             if k["veri"] == anahtar and k["sonuc"].get("sharpe") is not None]
        yil = olcut.yillik_periyot(seriler[anahtar].zaman_dilimi)
        sharpe_std[anahtar] = float(np.std(np.array(s) / np.sqrt(yil), ddof=1))

    varyant_basina = {}
    for k in kayitlar:
        varyant_basina[k["varyant"]] = varyant_basina.get(k["varyant"], 0) + 1
    log.info("  Aile #1 journal'ı CANLI okundu: %d deneme (%s)",
             len(kayitlar), varyant_basina)
    return {"toplam_deneme": len(kayitlar), "konfigurasyonlar": konfigler,
            "sharpe_std": sharpe_std, "varyant_basina": varyant_basina}


def _genis_stratejiler(konfigler: list[dict]) -> dict[str, Strateji]:
    """Journal'daki her varyant için, fiilen görülen değerlerle genişletilmiş
    strateji nesnesi. PBO/DSR journal'daki HER konfigürasyonu yeniden
    değerlendirmek zorunda; kanonik uzayın dışındaki sıklaştırma noktaları
    (bkz. `_genislet_uzay_gozlenen`) burada da geçerli olmalı."""
    varyant_par: dict[str, list[dict]] = {}
    for c in konfigler:
        varyant_par.setdefault(c["varyant"], []).append(c["parametreler"])
    return {ad: _genislet_uzay_gozlenen(tt.varyant(ad), parlar)
            for ad, parlar in varyant_par.items()}


def adim4_pbo(seriler, kart, olcumler, faz1, log) -> bool:
    konfigler = faz1["konfigurasyonlar"]
    genis_stratejiler = _genis_stratejiler(konfigler)
    detay = {}
    ok = True
    for anahtar, seri in seriler.items():
        g = seri.getiriler()
        sutunlar = []
        for c in konfigler:
            poz = genis_stratejiler[c["varyant"]].pozisyon(seri, c["parametreler"])
            sutunlar.append(olcut.maliyet_uygula(poz, g, KOMISYON, KAYMA_BPS))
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
                     f"{len(konfigler)} benzersiz konfigürasyon — aile #1'in ÜÇ "
                     "varyantının (ma_kesisim/donchian_kirilim/ma_atr_stop) "
                     "TÜMÜ; hepsi aynı seçim sürecinin parçasıydı "
                     "(`PROJE_KURALLARI.md` §3.4.1). Aile #2/#3 denemeleri "
                     "karıştırılmadı.")


def adim5_dsr(seriler, kart, olcumler, faz1, log) -> bool:
    n_deneme = faz1["toplam_deneme"]
    detay = {}
    ok = True
    for anahtar, seri in seriler.items():
        _pa, net = _net_getiri(seri)
        kiyas = _kiyas_getiri(seri)
        kb = float(np.mean(kiyas) / np.std(kiyas, ddof=1))
        sd = faz1["sharpe_std"][anahtar]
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
                     f"N={n_deneme} deneme journal'dan canlı sayıldı (üç "
                     f"varyant, tüm aşamalar). Hedef 3,0 "
                     f"{'sağlandı' if hedef_ok else 'SAĞLANMADI'}.")


def adim6_walk_forward(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        _pa, net = _net_getiri(seri)
        kiyas = _kiyas_getiri(seri)
        yil_bar = olcut.yillik_periyot(seri.zaman_dilimi)
        donem = max(30, yil_bar // 4)
        egitim = max(60, yil_bar)
        pencereler = ist.walk_forward_pencereleri(len(seri), donem, egitim)
        fazlalar = [_fazla_sharpe(net, kiyas, seri.zaman_dilimi, t)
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


def adim7_rejim(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        pa, net = _net_getiri(seri)
        kiyas = _kiyas_getiri(seri)
        pencere = olcut.yillik_periyot(seri.zaman_dilimi) // 4
        etiket = ist.rejim_etiketle(seri.kapanis, pencere)
        rejimler = {}
        for r in ("boga", "ayi", "yatay", "yuksek_vol"):
            idx = np.flatnonzero(np.array([x == r for x in etiket]))
            if idx.size < 50:
                continue
            f = _fazla_sharpe(net, kiyas, seri.zaman_dilimi, idx)
            s = olcut.sharpe(net[idx], seri.zaman_dilimi)
            dd = olcut.maks_dusus(net[idx])
            rejimler[r] = {"bar": int(idx.size), "fazla_sharpe": f, "sharpe": s,
                           "maks_dusus": dd,
                           "piyasada_kalma_orani": float(np.mean(pa[idx] > 0))}
        detay[anahtar] = rejimler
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
                        f"piyasada%{v['piyasada_kalma_orani']*100:.0f}")
    return kart.ekle("7", "Rejim ayrıştırması · felaket yok", ok,
                     " · ".join(ozet[:6]) + (" …" if len(ozet) > 6 else ""),
                     "hiçbir rejimde SR<-1 veya MaxDD>%95",
                     "Piyasada kalma oranı rejime göre raporlandı.")


def adim8_monte_carlo(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        pa, net = _net_getiri(seri)
        isl = olcut.islemler(pa, net)
        m = ist.monte_carlo_bolum(isl, tekrar=5000)
        detay[anahtar] = m
        ok = ok and m["pozitif_oran"] >= 0.95
    olcumler["adim8"] = detay
    return kart.ekle("8", "Monte Carlo · %95 senaryoda tolerans içinde", ok,
                     " · ".join(f"{a}: pozitif %{d['pozitif_oran']*100:.1f}"
                                for a, d in detay.items()),
                     "≥ %95 pozitif",
                     "İşlem SIRASI karıştırıldı (aile #3'teki 'bölüm' burada "
                     "gerçek kapalı işlem — tek varlıkta tanım zaten net).")


def adim9_zamanlama(seriler, kart, olcumler) -> bool:
    """Başlangıç günü kaydırıldığında sonuç ne kadar değişiyor?"""
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        kiyas = _kiyas_getiri(seri)
        gun_bar = _BAR_PER_GUN[seri.zaman_dilimi]
        _pa, net = _net_getiri(seri)
        fazlalar = []
        for kaydirma in range(0, 7):
            k = kaydirma * gun_bar
            if k >= len(seri) // 2:
                continue
            alt = slice(k, None)
            f = _fazla_sharpe(net[alt], kiyas[alt], seri.zaman_dilimi)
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
                     "Başlangıç günü 0-6 bar kaydırıldı.")


def adim10_maliyet(seriler, kart, olcumler) -> bool:
    ok = True
    detay = {}
    for anahtar, seri in seriler.items():
        pa = _pozisyon(seri)
        g = seri.getiriler()
        kiyas = _kiyas_getiri(seri)
        d = {}
        for etiket, kom, kay in (("1x", KOMISYON, KAYMA_BPS),
                                 ("2x", KOMISYON * 2, KAYMA_BPS * 2),
                                 ("3x", KOMISYON * 3, KAYMA_BPS * 3)):
            net = olcut.maliyet_uygula(pa, g, kom, kay)
            d[etiket] = _fazla_sharpe(net, kiyas, seri.zaman_dilimi)
        detay[anahtar] = d
        ok = ok and (d["2x"] is not None and d["2x"] > 0)
    olcumler["adim10"] = detay
    return kart.ekle("10", "Maliyet duyarlılığı · 2× maliyette pozitif", ok,
                     " · ".join(f"{a}: 2x={d['2x']:+.3f}" for a, d in detay.items()),
                     "2× maliyette fazla Sharpe > 0",
                     "3× de bilgi olarak raporlandı.")


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("FAZ 3 — DOĞRULAMA · AİLE #1 · aday: %s %s", ADAY_VARYANT, ADAY_PAR)
    log.info("Bir adım kalırsa BİR SONRAKİNE GEÇİLMEZ.")
    log.info("=" * 78)

    seriler = {}
    for sembol, zd in veri_erisimi.calisma_alani_kombinasyonlari():
        seri = veri_erisimi.yukle(sembol, zd)
        seriler[seri.veri_anahtari()] = seri
    log.info("Veri: %s", ", ".join(f"{a} ({len(s)} bar)" for a, s in seriler.items()))

    faz1 = _faz1_oku(cfg, seriler, log)
    kart = Kart(log)
    olcumler: dict[str, Any] = {}
    log.info("")

    adimlar = [
        ("0", lambda: adim0_hijyen(seriler, kart)),
        ("1", lambda: adim1_temel(seriler, kart, olcumler)),
        ("2", lambda: adim2_parametre_haritasi(seriler, kart, olcumler, log)),
        ("3", lambda: adim3_cpcv(seriler, kart, olcumler)),
        ("4", lambda: adim4_pbo(seriler, kart, olcumler, faz1, log)),
        ("5", lambda: adim5_dsr(seriler, kart, olcumler, faz1, log)),
        ("6", lambda: adim6_walk_forward(seriler, kart, olcumler)),
        ("7", lambda: adim7_rejim(seriler, kart, olcumler)),
        ("8", lambda: adim8_monte_carlo(seriler, kart, olcumler)),
        ("9", lambda: adim9_zamanlama(seriler, kart, olcumler)),
        ("10", lambda: adim10_maliyet(seriler, kart, olcumler)),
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
        "aday": {"varyant": ADAY_VARYANT, "parametreler": ADAY_PAR},
        "gecti": durdu is None,
        "durdugu_adim": durdu,
        "faz1_kaynak": {"toplam_deneme": faz1["toplam_deneme"],
                        "varyant_basina": faz1["varyant_basina"]},
        "gecme_karti": kart.satirlar,
        "olcumler": olcumler,
    }
    hedef = cfg.yol("olcumler") / "28_faz3_dogrulama_aile1.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False,
                                            indent=2, default=str).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 3 doğrulama hattı — aile #1",
        parametreler={"tam_config": cfg.ham,
                      "aday": {"varyant": ADAY_VARYANT, "parametreler": ADAY_PAR}},
        cikti=hedef))

    S = ["# FAZ 3 — DOĞRULAMA · AİLE #1 · GEÇME KARTI", "",
         f"**Üretim anı (UTC):** {provenance.simdi_utc()}",
         f"**Üreten:** `scripts/{SCRIPT_ADI}.py`",
         f"**Aday:** aile #1 trend takibi · `{ADAY_VARYANT}` · `{ADAY_PAR}`", "",
         "> **Karar bağlamı:** plato zayıf olduğu bilinerek gönderildi "
         "(`docs/PROJE_KURALLARI.md` §3.4.1) — sonucun ölçülerek, tahmin "
         "edilerek değil görülmesi istendi.",
         "",
         "> **Kural:** bir adım kalırsa bir sonrakine geçilmez. Eşikler",
         "> `docs/PROJE_KURALLARI.md` §4'ten gelir ve **gevşetilmez**.",
         "> Aday dört veri kombinasyonunda tanımlı; bir adım **hepsinde de**",
         "> geçmediyse KALDI sayılır.", "",
         f"**Aile #1 kaynağı:** {faz1['toplam_deneme']} deneme (canlı journal) · "
         f"varyant başına {faz1['varyant_basina']}",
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
              "durdu."]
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
    rapor = cfg.yol("raporlar") / "11_faz3_dogrulama_aile1.md"
    provenance.atomik_yaz(rapor, chr(10).join(S).encode("utf-8"))
    provenance.kunye_yaz(rapor, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 3 geçme kartı — aile #1",
        parametreler={"aday": {"varyant": ADAY_VARYANT, "parametreler": ADAY_PAR},
                      "faz1_deneme": faz1["toplam_deneme"]},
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
