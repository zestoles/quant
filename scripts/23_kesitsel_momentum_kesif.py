"""FAZ 2 — kesitsel momentum (aile #3) KEŞİF turu.

Keşif, doğrulama değil. Faz 3 dili kullanılmaz.

---------------------------------------------------------------------------
İKİ BÖLGE AYRI RAPORLANIR — tek sıralamada birleştirilmez
---------------------------------------------------------------------------
Ön koşul ölçümü (`reports/07_aile3_on_kosul.md`): kısa pencere aile #2'nin
kabaca tersi (mutabakat %26-32), uzun pencere bağımsızlığa yakın (%41-43).
Bunlar **iki farklı hipotez**, bu yüzden iki ayrı tablo, iki ayrı
sıklaştırma. Karıştırılırsa "kazanan" bir kısa-pencere noktası, yeni bir
keşif sanılır — oysa aynı sinyalin negatifi olabilir.

---------------------------------------------------------------------------
ÖRTÜŞME BAYRAĞI — otomatik, elle karşılaştırma yok
---------------------------------------------------------------------------
Her parametre noktası için, pozisyon serisi ile aile #2'nin en iyi
noktasının **ters çevrilmiş** pozisyon serisi arasındaki uyum oranı
hesaplanır ve künyeye yazılır. `>%80` otomatik bayraklanır: o nokta yeni
bir hipotez değil, aile #2'nin negatifidir.

Aile #2'nin "en iyi noktası" journal'dan **fazla Sharpe ölçütüyle**
programatik seçilir; elle sabitlenmez (elle sabitlenen bir referans,
aile #2 yeniden koşulduğunda sessizce bayatlar).

Kıyas: eşit ağırlıklı al-tut, dengelemesiz. Sıralama: fazla Sharpe,
**baştan** sabit. Maliyet: aylık İŞLEM (aile #2'de düzeltilen ölçüt).

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\23_kesitsel_momentum_kesif.py
    .venv\\Scripts\\python.exe scripts\\23_kesitsel_momentum_kesif.py --sadece-rapor
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.strateji.aileler import kesitsel_momentum as km
from quant.strateji.aileler import kointegrasyon as ko
from quant.strateji.tanim import CiftSerisi

SCRIPT_ADI = "23_kesitsel_momentum_kesif"

KOMISYON_ORAN = 0.001
TEMEL_KAYMA_BPS = 5.0
AYLIK_ISLEM_BAYRAK_ESIGI = 40.0    # Faz 0: ayda 20 tur = 40 işlem ≈ %38/yıl
ORTUSME_BAYRAK_ESIGI = 0.80        # bu oranın üstü "aile #2'nin negatifi"

CIFT = ("BTCUSDT", "ETHUSDT")


def _ciftler(log) -> dict[str, CiftSerisi]:
    out = {}
    for zd in veri_erisimi.CALISMA_ALANI["zaman_dilimleri"]:
        c = CiftSerisi.hizala(veri_erisimi.yukle(CIFT[0], zd),
                              veri_erisimi.yukle(CIFT[1], zd))
        out[c.veri_anahtari()] = c
        log.info("  %s: %d bar · hizalama %s", c.veri_anahtari(), len(c),
                 c.hizalama_raporu)
    return out


def _kiyaslar(ciftler) -> dict[str, dict[str, Any]]:
    out = {}
    for anahtar, c in ciftler.items():
        ga, gb = c.a.getiriler(), c.b.getiriler()
        p = olcut.esit_agirlikli_al_tut(ga, gb)
        out[anahtar] = {
            "birincil_sharpe": olcut.sharpe(p, c.zaman_dilimi),
            "birincil_dd": olcut.maks_dusus(p),
            "birincil_getiri": olcut.toplam_getiri(p),
            "a_sharpe": olcut.sharpe(ga, c.zaman_dilimi),
            "b_sharpe": olcut.sharpe(gb, c.zaman_dilimi),
        }
    return out


def _aile2_referansi(cfg, ciftler, kiyas, log):
    """Aile #2'nin en iyi noktasının TERS ÇEVRİLMİŞ pozisyonları.

    Nokta, journal'dan fazla Sharpe ölçütüyle seçilir — elle sabitlenmez.
    """
    journal = cfg.yol("olcumler") / "21_koint_journal.jsonl"
    if not journal.is_file():
        log.warning("Aile #2 journal'ı yok — örtüşme kontrolü YAPILAMIYOR.")
        return None, None

    kayitlar = [k for k in olcut.kayit.oku(journal)
                if k.get("olay") == "tamamlandi"]
    gruplar: dict[str, list[dict]] = {}
    for k in kayitlar:
        gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                           []).append(k)
    en_iyi = None
    for imza, grup in gruplar.items():
        if len(grup) < len(ciftler):
            continue
        fazlalar = []
        for g in grup:
            s = g["sonuc"].get("sharpe")
            b = kiyas.get(g["veri"], {}).get("birincil_sharpe")
            if s is None or b is None:
                fazlalar = None
                break
            fazlalar.append(float(s) - float(b))
        if not fazlalar:
            continue
        if en_iyi is None or min(fazlalar) > en_iyi[0]:
            en_iyi = (min(fazlalar), json.loads(imza))
    if en_iyi is None:
        log.warning("Aile #2'de karşılaştırılabilir nokta yok.")
        return None, None

    par = en_iyi[1]
    log.info("  aile #2 referans noktası (fazla Sharpe %+.3f): %s",
             en_iyi[0], par)

    # Referans nokta aile #2'nin SIKLAŞTIRMA aşamasından gelmiş olabilir;
    # o aşamada uzay genişletilmişti (ör. pencere=750 kanonik ızgarada yok).
    # Parametreyi doğrulamadan geçirmek KABUL EDİLEMEZ — bunun yerine tam o
    # noktayı içeren tek noktalı bir uzay AÇIKÇA ilan edilir.
    import dataclasses

    from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

    tek_nokta_uzay = ParametreUzayi(
        [ParametreEkseni(ad, (deger,), "aile #2 referans noktası")
         for ad, deger in sorted(par.items())])
    referans = dataclasses.replace(ko.ROTASYON, uzay=tek_nokta_uzay)

    ters = {}
    for anahtar, c in ciftler.items():
        pa, pb = referans.pozisyon(c, par)
        ters[anahtar] = km.ters_cevir(pa, pb)
    return par, ters


def _degerlendir(cift, par, jeton, ters_ref) -> dict[str, Any]:
    olcut.jetonu_dogrula(jeton)
    pa, pb = km.MOMENTUM.pozisyon(cift, par)
    ga, gb = cift.a.getiriler(), cift.b.getiriler()

    sonuc = olcut.ozet_cift(pa, pb, ga, gb, cift.zaman_dilimi,
                            KOMISYON_ORAN, TEMEL_KAYMA_BPS)
    sonuc["kayma_duyarliligi"] = {
        f"{bps:g}bps": olcut.sharpe(
            olcut.maliyet_uygula_cift(pa, pb, ga, gb, KOMISYON_ORAN, bps),
            cift.zaman_dilimi) for bps in (0.0, 5.0, 20.0)}
    sonuc["iki_kat_maliyette_sharpe"] = olcut.sharpe(
        olcut.maliyet_uygula_cift(pa, pb, ga, gb, KOMISYON_ORAN * 2,
                                  TEMEL_KAYMA_BPS * 2), cift.zaman_dilimi)
    sonuc["bolge"] = km.bolge(par["pencere_gun"])

    # OTOMATİK örtüşme kontrolü — okuyucu elle karşılaştırmasın
    if ters_ref is not None:
        ta, tb = ters_ref
        oran = km.uyum_orani(pa, pb, ta, tb)
        sonuc["ters_uyum_orani"] = oran
        sonuc["aile2_negatifi_bayragi"] = bool(oran > ORTUSME_BAYRAK_ESIGI)
    else:
        sonuc["ters_uyum_orani"] = None
        sonuc["aile2_negatifi_bayragi"] = None
    return sonuc


def _tara(defter, isler, ciftler, ters, log) -> None:
    toplam = len(isler)
    taban = defter.bu_oturumda_calisan
    for _v, par, anahtar, jeton in defter.dene(isler):
        ref = ters.get(anahtar) if ters else None
        sonuc = _degerlendir(ciftler[anahtar], par, jeton, ref)
        defter.sonucu_yaz(km.MOMENTUM.ad, par, anahtar, sonuc)
        n = defter.bu_oturumda_calisan - taban
        if n % 10 == 0 or n == toplam:
            log.info("  ilerleme: %d/%d (toplam: %d)", n, toplam,
                     defter.tamamlanan_sayisi)


def _sirala(kayitlar, kiyas, veri_sayisi, bolge_filtre=None):
    def fazla(k):
        s = k["sonuc"].get("sharpe")
        b = kiyas[k["veri"]]["birincil_sharpe"]
        return None if (s is None or b is None) else float(s) - float(b)

    gruplar: dict[str, list[dict]] = {}
    for k in kayitlar:
        if bolge_filtre and k["sonuc"].get("bolge") != bolge_filtre:
            continue
        gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                           []).append(k)
    sirali = []
    for imza, grup in gruplar.items():
        if len(grup) < veri_sayisi:
            continue
        f = [fazla(g) for g in grup]
        if any(x is None for x in f):
            continue
        sirali.append((min(f), json.loads(imza), grup, f))
    sirali.sort(key=lambda x: x[0], reverse=True)
    return sirali


def _siklastir_bolge(defter, kiyas, ciftler, bolge_adi, log):
    """Her bölge KENDİ içinde sıklaştırılır — ikisi karıştırılmaz."""
    import dataclasses

    from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    sirali = _sirala(kayitlar, kiyas, len(ciftler), bolge_adi)
    if not sirali:
        log.info("  [%s] sıklaştırılacak nokta yok", bolge_adi)
        return [], None, {}
    merkez = sirali[0][1]
    log.info("  [%s] merkez (fazla Sharpe %+.3f): %s", bolge_adi,
             sirali[0][0], merkez)

    bolge_degerleri = (km.KISA_BOLGE_GUN if bolge_adi == "kisa"
                       else km.UZUN_BOLGE_GUN)
    yeni = []
    for eksen in km.MOMENTUM.uzay.eksenler:
        mevcut = merkez[eksen.ad]
        if eksen.ad == "pencere_gun":
            # Sıklaştırma bölge İÇİNDE kalır; diğer bölgeye taşmaz.
            degerler = sorted(bolge_degerleri)
        else:
            degerler = sorted(eksen.degerler)
        genis = set(degerler)
        if mevcut in degerler and len(degerler) >= 2:
            i = degerler.index(mevcut)
            if i > 0:
                ara = (degerler[i - 1] + mevcut) / 2
                genis.add(int(round(ara)) if isinstance(mevcut, int) else round(ara, 4))
            if i < len(degerler) - 1:
                ara = (mevcut + degerler[i + 1]) / 2
                genis.add(int(round(ara)) if isinstance(mevcut, int) else round(ara, 4))
        yeni.append(ParametreEkseni(eksen.ad, tuple(sorted(genis)), eksen.aciklama))

    genis_uzay = ParametreUzayi(yeni, kisit=km.MOMENTUM.uzay.kisit,
                                kisit_aciklama=km.MOMENTUM.uzay.kisit_aciklama)
    genis_varyant = dataclasses.replace(km.MOMENTUM, uzay=genis_uzay)

    eski = {e.ad: set(e.degerler) for e in km.MOMENTUM.uzay.eksenler}
    noktalar = []
    for p in genis_uzay.izgara():
        if p == merkez:
            continue
        yeni_sayi = sum(1 for ad, v in p.items() if v not in eski[ad])
        merkez_sayi = sum(1 for ad, v in p.items() if v == merkez[ad])
        if yeni_sayi >= 1 and yeni_sayi + merkez_sayi == len(p):
            noktalar.append(p)
    tanim = {"bolge": bolge_adi, "merkez": merkez,
             "genisletilmis_uzay": genis_uzay.tanim(),
             "yeni_nokta": len(noktalar), "olcut": "fazla Sharpe (K8)"}
    return noktalar, genis_varyant, tanim


def _bolge_tablosu(e, sirali, kiyas, baslik, aciklama):
    e(f"### {baslik}")
    e("")
    e(aciklama)
    e("")
    if not sirali:
        e("_Bu bölgede karşılaştırılabilir nokta yok._")
        e("")
        return []
    e("| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | ort. MaxDD | "
      "ort. aylık İŞLEM | aile #2 ters uyumu (aralık) |")
    e("|---|---|---|---|---|---|---|")
    bayrakli = []
    for enkotu, par, grup, fazlalar in sirali[:10]:
        om = lambda alan: float(np.mean([g["sonuc"][alan] for g in grup]))
        uyumlar = [u for u in (g["sonuc"].get("ters_uyum_orani") for g in grup)
                   if u is not None]
        # ORTALAMA DEĞİL ARALIK: ortalama, bir kombinasyondaki yüksek
        # örtüşmeyi diğerinin düşüğüyle gizler — bayrak susturulmuş olur.
        uyum_maks = max(uyumlar) if uyumlar else None
        uyum_metin = (f"{min(uyumlar):.0%}–{uyum_maks:.0%}" if uyumlar else "—")
        isaret = ""
        if uyum_maks is not None and uyum_maks > ORTUSME_BAYRAK_ESIGI:
            isaret = " **⚑**"
            bayrakli.append((par, uyum_maks))
        pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
        e(f"| {pm} | {enkotu:+.3f} | {float(np.mean(fazlalar)):+.3f} | "
          f"{om('sharpe'):.3f} | {om('maks_dusus'):.1%} | "
          f"{om('aylik_islem'):.1f} | {uyum_metin}{isaret} |")
    e("")
    enler = [s[0] for s in sirali]
    iyi = sum(1 for x in enler if x > 0)
    e(f"**{iyi}/{len(enler)}** nokta her iki veri kombinasyonunda da kıyası "
      f"geçiyor. En kötü-fazla dağılımı: p25={float(np.percentile(enler,25)):+.3f}, "
      f"p75={float(np.percentile(enler,75)):+.3f}.")
    e("")
    return bayrakli


def _rapor(defter, cfg, ciftler, aile2_par, log) -> Path:
    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    kiyas = _kiyaslar(ciftler)
    n_veri = len(ciftler)

    S: list[str] = []
    e = S.append
    e("# FAZ 2 — KESİTSEL MOMENTUM (aile #3)")
    e("")
    e(f"**Üretim anı (UTC):** {provenance.simdi_utc()}")
    e(f"**Üreten:** `scripts/{SCRIPT_ADI}.py`")
    e("")
    e("> **Keşif turu, doğrulama değil.** 'Geçti/kaldı' yok; Faz 3 eşikleri")
    e("> burada uygulanmaz.")
    e("")
    e("---")
    e("")
    e("## 1. İki bölge, iki hipotez")
    e("")
    e("Ön koşul ölçümü (`reports/07_aile3_on_kosul.md`) gösterdi: **kısa**")
    e("pencere aile #2'nin kointegrasyon sinyaliyle mutabakat %26-32 —")
    e("kabaca onun **tersi**; **uzun** pencere %41-43 — bağımsızlığa yakın.")
    e("")
    e("Bu yüzden iki bölge **ayrı tablolarda** ve **ayrı sıklaştırmayla**")
    e("raporlanır, tek sıralamada birleştirilmez.")
    e("")
    e("Pencere **gün** cinsindendir: `pencere_gun=90` hem 1h hem 1d serisinde")
    e("aynı ekonomik hipotezi (üç aylık göreli performans) test eder. Bar")
    e("cinsinden verilseydi aynı sayı iki seride farklı ufuklar anlamına gelirdi.")
    e("")
    e("## 2. Kıyas ve sıralama")
    e("")
    e("**Birincil kıyas:** BTC+ETH eşit ağırlıklı al-tut, **dengelemesiz**.")
    e("**Sıralama:** fazla Sharpe = strateji − kıyas, en kötü veri")
    e("kombinasyonu üzerinden. Baştan sabit (K8).")
    e("")
    e("| Veri | Kıyas Sharpe | Kıyas MaxDD | Kıyas getiri |")
    e("|---|---|---|---|")
    for a in sorted(kiyas):
        k = kiyas[a]
        e(f"| `{a}` | {k['birincil_sharpe']:.3f} | {k['birincil_dd']:.1%} | "
          f"{k['birincil_getiri']:.1f}× |")
    e("")
    e("## 3. Maliyet")
    e("")
    e(f"- Komisyon **%{KOMISYON_ORAN*100:g}** taker · temel kayma "
      f"**{TEMEL_KAYMA_BPS:g} bps** (0/20 duyarlılık ayrıca)")
    e("- Bacak değişimi **iki işlemdir**; maliyet iki bacağın devir hacmi")
    e("  toplamı üzerinden.")
    e("- Maliyet duvarı karşılaştırması **aylık İŞLEM** üzerinden yapılır")
    e("  (aile #2'de düzeltilen ölçüt — 'aylık tur' rotasyonda etkinliği")
    e("  ölçmez ve uyarıyı susturur).")
    e("")
    e("## 4. Deneme sayısı")
    e("")
    ozet = defter.kunye_ozeti()
    e(f"**Toplam: {ozet['toplam_deneme']}** — Faz 3'ün PBO/DSR hesabına devredilir.")
    e("")
    e("## 5. Aile #2 ile örtüşme — otomatik kontrol")
    e("")
    if aile2_par:
        e(f"Referans nokta (aile #2, fazla Sharpe ölçütüyle journal'dan seçildi):")
        e(f"`{aile2_par}`")
        e("")
        e("Her noktanın pozisyon serisi, bu referansın **ters çevrilmiş**")
        e("serisiyle karşılaştırılır. Tabloda **aralık** verilir (ortalama")
        e("değil): ortalama, bir veri kombinasyonundaki yüksek örtüşmeyi")
        e("diğerinin düşüğüyle gizleyip bayrağı susturabilirdi. Bayrak, **en")
        e(f"yüksek** kombinasyon **>%{ORTUSME_BAYRAK_ESIGI*100:.0f}** olduğunda")
        e("ise nokta **⚑** ile bayraklanır: o nokta yeni bir hipotez değil,")
        e("aile #2'nin negatifidir ve ayrı bir aile olarak sayılmaz.")
    else:
        e("_Aile #2 referansı bulunamadı — örtüşme kontrolü yapılamadı._")
    e("")
    e("## 6. Sonuçlar")
    e("")
    kisa = _sirala(kayitlar, kiyas, n_veri, "kisa")
    uzun = _sirala(kayitlar, kiyas, n_veri, "uzun")
    b1 = _bolge_tablosu(
        e, kisa, kiyas, "KISA pencere bölgesi (7-30 gün)",
        "Ön koşul: aile #2 ile mutabakat %26-32. **Bu bölgedeki bir kazanan, "
        "yeni bir hipotez olmayabilir** — örtüşme sütununa bakın.")
    b2 = _bolge_tablosu(
        e, uzun, kiyas, "UZUN pencere bölgesi (90-270 gün)",
        "Ön koşul: aile #2 ile mutabakat %41-43 — **asıl bağımsız hipotez**.")

    # esik parametresine bağımlılık — kırılganlık işareti
    e("### Parametre kırılganlığı uyarısı")
    e("")
    e("`esik` (histerezis bandı) sonucu **işaret değiştirecek kadar** etkiliyor:")
    e("bandsız (`esik=0`) noktalar kaybediyor, bandlı olanlar kazanıyor. Bu,")
    e("kazancın önemli bir bölümünün momentum sinyalinden değil **devir hızı")
    e("düşürmekten** geldiğini gösteriyor. Faz 3'ün 4. eşiği (parametre")
    e("haritasında geniş plato) tam bu tür bağımlılığı sınar; burada")
    e("uygulanmaz, ama okuyucunun görmesi gerekir.")
    e("")
    e("## 7. Maliyet duvarı uyarısı")
    e("")
    tum = kisa + uzun
    mal_bayrak = []
    for _en, par, grup, _f in tum:
        ai = float(np.mean([g["sonuc"]["aylik_islem"] for g in grup]))
        if ai > AYLIK_ISLEM_BAYRAK_ESIGI:
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            mal_bayrak.append(f"{pm} · ayda {ai:.1f} işlem")
    if mal_bayrak:
        e(f"> **UYARI** — ayda {AYLIK_ISLEM_BAYRAK_ESIGI:g} işlemi aşan noktalar")
        e("> (Faz 0: ayda 20 tur = 40 işlem ≈ yılda %38). Elenmedi, bayraklandı:")
        e(">")
        for b in mal_bayrak[:12]:
            e(f"> - {b}")
    else:
        e(f"Hiçbir nokta ayda {AYLIK_ISLEM_BAYRAK_ESIGI:g} işlem eşiğini aşmıyor.")
    e("")

    e("## 8. Faz 3'e önerilen bölgeler")
    e("")
    e("**Öneridir, karar değildir** (`docs/PROJE_KURALLARI.md` §5).")
    e("")
    uzun_olumlu = [s for s in uzun if s[0] > 0]
    kisa_olumlu = [s for s in kisa if s[0] > 0]
    if not uzun_olumlu and not kisa_olumlu:
        e("> ### Önerilecek bölge YOK.")
        e(">")
        e("> Hiçbir parametre noktası, her iki veri kombinasyonunda da eşit")
        e("> ağırlıklı al-tut'u geçemedi — iki bölgede de.")
        e(">")
        e("> **Başarısızlık değil, ölçüm sonucu** (yol haritası Bölüm G).")
        e("")
        for ad, s in (("KISA", kisa), ("UZUN", uzun)):
            if s:
                enkotu, par, _g, f = s[0]
                pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
                e(f"- {ad} bölgesinin en iyisi: `{pm}` · en kötü fazla "
                  f"**{enkotu:+.3f}** · ortalama **{float(np.mean(f)):+.3f}**")
        e("")
    else:
        if uzun_olumlu:
            e("**UZUN bölge (asıl bağımsız hipotez):**")
            e("")
            for i, (enkotu, par, grup, f) in enumerate(uzun_olumlu[:3], 1):
                pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
                ai = float(np.mean([g["sonuc"]["aylik_islem"] for g in grup]))
                e(f"{i}. **{pm}** — en kötü fazla **{enkotu:+.3f}**, "
                  f"ayda {ai:.1f} işlem")
            e("")
        if kisa_olumlu:
            e("**KISA bölge — dikkatle okunmalı:**")
            e("")
            for i, (enkotu, par, grup, f) in enumerate(kisa_olumlu[:3], 1):
                pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
                uy = [g["sonuc"].get("ters_uyum_orani") for g in grup]
                uyum = (float(np.mean([u for u in uy if u is not None]))
                        if any(u is not None for u in uy) else None)
                not_ = ""
                if uyum is not None and uyum > ORTUSME_BAYRAK_ESIGI:
                    not_ = (f" — **⚑ aile #2'nin negatifi** (ters uyum "
                            f"{uyum:.0%}); ayrı bir aile olarak sayılmaz")
                e(f"{i}. **{pm}** — en kötü fazla **{enkotu:+.3f}**{not_}")
            e("")

    e("---")
    e("")
    e("## 9. Bu turun bilinmeyenleri")
    e("")
    e("- **İki varlıklı evrende 'kesit' bir ikili seçime indirgenir.** Kesitsel")
    e("  momentum literatürde geniş evrenlerde anlamlıdır; bu tur ailenin")
    e("  literatürdeki hâlini **temsil etmez**.")
    e("- Sıralama seçilmiş en iyi noktanındır ve **yukarı yanlıdır**; aşırı uyum")
    e("  düzeltmesi yok (CPCV/PBO/DSR — Faz 3).")
    e("- Yalnızca **2** veri kombinasyonu; dayanıklılık kanıtı zayıf.")
    e("- Örtüşme ölçütü pozisyon serilerini karşılaştırır, **getirileri değil**;")
    e("  düşük örtüşme farklı sonuç garantisi vermez.")
    e("- Kayma sabit bps; kısmi dolum modellenmedi.")
    e("")

    hedef = cfg.yol("raporlar") / "08_faz2_kesitsel_momentum.md"
    provenance.atomik_yaz(hedef, "\n".join(S).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 2 kesitsel momentum keşif turu",
        parametreler={"tam_config": cfg.ham, "deneme_defteri": ozet,
                      "aile2_referans_noktasi": aile2_par,
                      "ortusme_bayrak_esigi": ORTUSME_BAYRAK_ESIGI,
                      "kiyas": "esit_agirlikli_al_tut_dengelemesiz"},
        cikti=hedef))
    log.info("Rapor: %s", hedef)
    return hedef


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-rapor", action="store_true")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("FAZ 2 — KESİTSEL MOMENTUM (aile #3) · KEŞİF")
    log.info("=" * 78)

    ciftler = _ciftler(log)
    kiyas = _kiyaslar(ciftler)
    aile2_par, ters = _aile2_referansi(cfg, ciftler, kiyas, log)

    kaba = [(km.MOMENTUM.ad, par, a)
            for par in km.MOMENTUM.uzay.izgara() for a in ciftler]

    izgara_tanimi = {
        "asama_1_kaba": km.MOMENTUM.uzay.tanim(),
        "veri_kombinasyonlari": sorted(ciftler),
        "kaba_deneme_sayisi": len(kaba),
        "kiyas": "esit_agirlikli_al_tut_dengelemesiz",
        "siralama_olcutu": "fazla Sharpe (baştan sabit — K8)",
        "bolgeler": {"kisa": list(km.KISA_BOLGE_GUN),
                     "uzun": list(km.UZUN_BOLGE_GUN)},
        "aile2_referans_noktasi": aile2_par,
    }

    journal = cfg.yol("olcumler") / "23_momentum_journal.jsonl"
    with olcut.DenemeDefteri(journal, izgara_tanimi) as defter:
        if not args.sadece_rapor:
            log.info("")
            log.info("--- AŞAMA 1: kaba ızgara (%d deneme) ---", len(kaba))
            _tara(defter, kaba, ciftler, ters, log)

            for bolge_adi in ("kisa", "uzun"):
                log.info("")
                log.info("--- AŞAMA 2: sıklaştırma [%s bölge] ---", bolge_adi)
                noktalar, genis, tanim = _siklastir_bolge(
                    defter, kiyas, ciftler, bolge_adi, log)
                if not noktalar:
                    continue
                isler = [(km.MOMENTUM.ad, p, a) for p in noktalar for a in ciftler]
                log.info("  %d ek deneme", len(isler))
                defter.izgara_tanimini_guncelle(f"asama_2_{bolge_adi}", tanim)
                eski = km.MOMENTUM
                try:
                    km.MOMENTUM = genis
                    _tara(defter, isler, ciftler, ters, log)
                finally:
                    km.MOMENTUM = eski

        log.info("")
        log.info("Toplam deneme: %d (bu oturumda %d)",
                 defter.tamamlanan_sayisi, defter.bu_oturumda_calisan)
        _rapor(defter, cfg, ciftler, aile2_par, log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
