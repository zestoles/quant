"""FAZ 2 — kointegrasyon göreli değer rotasyonu (aile #2) KEŞİF turu.

Doğrulama değil, keşif. Faz 3 dili (geçti/kaldı) kullanılmaz.

---------------------------------------------------------------------------
GEÇEN TURUN DÜZELTMESİ
---------------------------------------------------------------------------
Aile #1'de kıyas ölçütü rapor aşamasında eklenmiş, bu yüzden sıklaştırma
**ham Sharpe'a göre seçilmiş** bir merkezin çevresinde yapılmıştı (K8).
Bu turda sıralama ölçütü baştan sabit: **fazla Sharpe** = strateji Sharpe −
eşit ağırlıklı al-tut Sharpe'ı; hem tabloların sıralaması hem sıklaştırma
merkezi buna göre.

---------------------------------------------------------------------------
KIYAS (kullanıcı onaylı, 2026-08-20)
---------------------------------------------------------------------------
Birincil: **BTC+ETH eşit ağırlıklı al-tut, yeniden dengelemesiz.**
Gerekçe (K8): bu varyant piyasa nötr DEĞİL — çoğu zaman kripto uzunu.
"Sıfır getiri" ile kıyaslamak onu haksız yere parlatırdı.
İkincil (sıralamaya girmez, raporlanır): tek tek her varlığın al-tut'u.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\21_kointegrasyon_kesif.py
    .venv\\Scripts\\python.exe scripts\\21_kointegrasyon_kesif.py --sadece-rapor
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
from quant.strateji.aileler import kointegrasyon as ko
from quant.strateji.tanim import CiftSerisi

SCRIPT_ADI = "21_kointegrasyon_kesif"

KOMISYON_ORAN = 0.001          # Binance spot VIP 0 taker — Faz 0 ölçümü
TEMEL_KAYMA_BPS = 5.0
AYLIK_ISLEM_BAYRAK_ESIGI = 40.0   # Faz 0: ayda 20 tur = 40 işlem ≈ yılda %38

CIFT = ("BTCUSDT", "ETHUSDT")


def _ciftler(log) -> dict[str, CiftSerisi]:
    ciftler = {}
    for zd in veri_erisimi.CALISMA_ALANI["zaman_dilimleri"]:
        a = veri_erisimi.yukle(CIFT[0], zd)
        b = veri_erisimi.yukle(CIFT[1], zd)
        cift = CiftSerisi.hizala(a, b)
        ciftler[cift.veri_anahtari()] = cift
        log.info("  %s: %d bar · hizalama %s", cift.veri_anahtari(),
                 len(cift), cift.hizalama_raporu)
    return ciftler


def _izgara(ciftler) -> list[tuple[str, dict[str, Any], str]]:
    return [(ko.ROTASYON.ad, par, anahtar)
            for par in ko.ROTASYON.uzay.izgara()
            for anahtar in ciftler]


def _degerlendir(cift: CiftSerisi, par: dict[str, Any], jeton) -> dict[str, Any]:
    olcut.jetonu_dogrula(jeton)
    poz_a, poz_b = ko.ROTASYON.pozisyon(cift, par)
    get_a, get_b = cift.a.getiriler(), cift.b.getiriler()

    sonuc = olcut.ozet_cift(poz_a, poz_b, get_a, get_b, cift.zaman_dilimi,
                            KOMISYON_ORAN, TEMEL_KAYMA_BPS)
    sonuc["kayma_duyarliligi"] = {
        f"{bps:g}bps": olcut.sharpe(
            olcut.maliyet_uygula_cift(poz_a, poz_b, get_a, get_b,
                                      KOMISYON_ORAN, bps), cift.zaman_dilimi)
        for bps in (0.0, 5.0, 20.0)
    }
    sonuc["iki_kat_maliyette_sharpe"] = olcut.sharpe(
        olcut.maliyet_uygula_cift(poz_a, poz_b, get_a, get_b,
                                  KOMISYON_ORAN * 2, TEMEL_KAYMA_BPS * 2),
        cift.zaman_dilimi)

    # İlişki niteliği — eleme değil, görünürlük (iş paketi madde 5)
    z = ko.z_skoru(cift, par["pencere"], par["yeniden_tahmin"])
    sonuc["yari_omur_bar"] = ko.yari_omur(z)
    sonuc["kirilma"] = ko.geri_donmeyen_bolum(
        z, float(par["giris_esigi"]), float(par["cikis_esigi"]))
    return sonuc


def _tara(defter, isler, ciftler, log) -> None:
    toplam = len(isler)
    taban = defter.bu_oturumda_calisan   # bu AŞAMAdan önce koşulanlar
    for _varyant, par, anahtar, jeton in defter.dene(isler):
        sonuc = _degerlendir(ciftler[anahtar], par, jeton)
        defter.sonucu_yaz(ko.ROTASYON.ad, par, anahtar, sonuc)
        n = defter.bu_oturumda_calisan - taban
        if n % 10 == 0 or n == toplam:
            log.info("  ilerleme: %d/%d (toplam tamamlanan: %d)",
                     n, toplam, defter.tamamlanan_sayisi)


def _kiyaslar(ciftler) -> dict[str, dict[str, Any]]:
    out = {}
    for anahtar, cift in ciftler.items():
        ga, gb = cift.a.getiriler(), cift.b.getiriler()
        portfoy = olcut.esit_agirlikli_al_tut(ga, gb)
        out[anahtar] = {
            "birincil_sharpe": olcut.sharpe(portfoy, cift.zaman_dilimi),
            "birincil_dd": olcut.maks_dusus(portfoy),
            "birincil_getiri": olcut.toplam_getiri(portfoy),
            "a_sharpe": olcut.sharpe(ga, cift.zaman_dilimi),
            "b_sharpe": olcut.sharpe(gb, cift.zaman_dilimi),
            "a_getiri": olcut.toplam_getiri(ga),
            "b_getiri": olcut.toplam_getiri(gb),
        }
    return out


def _sirala(kayitlar, kiyas, veri_sayisi: int):
    def fazla(k):
        s = k["sonuc"].get("sharpe")
        b = kiyas[k["veri"]]["birincil_sharpe"]
        return None if (s is None or b is None) else float(s) - float(b)

    gruplar: dict[str, list[dict]] = {}
    for k in kayitlar:
        gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                           []).append(k)
    sirali = []
    for imza, grup in gruplar.items():
        if len(grup) < veri_sayisi:
            continue
        fazlalar = [fazla(g) for g in grup]
        if any(f is None for f in fazlalar):
            continue
        sirali.append((min(fazlalar), json.loads(imza), grup, fazlalar))
    sirali.sort(key=lambda x: x[0], reverse=True)
    return sirali, fazla


def _siklastir(defter, kiyas, veri_sayisi, log):
    """Sıklaştırma merkezi FAZLA Sharpe'a göre — geçen turun düzeltmesi."""
    import dataclasses

    from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    sirali, _ = _sirala(kayitlar, kiyas, veri_sayisi)
    if not sirali:
        log.info("  sıklaştırılacak bölge yok")
        return [], None, {}
    merkez = sirali[0][1]
    log.info("  sıklaştırma merkezi (FAZLA Sharpe ölçütüyle): %s · en kötü %+.3f",
             merkez, sirali[0][0])

    yeni_eksenler = []
    for eksen in ko.ROTASYON.uzay.eksenler:
        mevcut = merkez[eksen.ad]
        degerler = sorted(eksen.degerler)
        genis = set(degerler)
        if len(degerler) >= 2:
            i = degerler.index(mevcut)
            if i > 0:
                ara = (degerler[i - 1] + mevcut) / 2
                genis.add(int(round(ara)) if isinstance(mevcut, int) else round(ara, 3))
            if i < len(degerler) - 1:
                ara = (mevcut + degerler[i + 1]) / 2
                genis.add(int(round(ara)) if isinstance(mevcut, int) else round(ara, 3))
        yeni_eksenler.append(
            ParametreEkseni(eksen.ad, tuple(sorted(genis)), eksen.aciklama))

    genis_uzay = ParametreUzayi(yeni_eksenler, kisit=ko.ROTASYON.uzay.kisit,
                                kisit_aciklama=ko.ROTASYON.uzay.kisit_aciklama)
    genis_varyant = dataclasses.replace(ko.ROTASYON, uzay=genis_uzay)

    eski = {e.ad: set(e.degerler) for e in ko.ROTASYON.uzay.eksenler}
    noktalar = []
    for p in genis_uzay.izgara():
        if p == merkez:
            continue
        yeni_sayi = sum(1 for ad, v in p.items() if v not in eski[ad])
        merkez_sayi = sum(1 for ad, v in p.items() if v == merkez[ad])
        if yeni_sayi >= 1 and yeni_sayi + merkez_sayi == len(p):
            noktalar.append(p)
    tanim = {"merkez": merkez, "genisletilmis_uzay": genis_uzay.tanim(),
             "yeni_nokta": len(noktalar), "olcut": "fazla Sharpe (K8)"}
    return noktalar, genis_varyant, tanim


def _rapor(defter, cfg, ciftler, log) -> Path:
    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    kiyas = _kiyaslar(ciftler)
    veri_sayisi = len(ciftler)
    sirali, fazla = _sirala(kayitlar, kiyas, veri_sayisi)

    S: list[str] = []
    e = S.append
    e("# FAZ 2 — KOİNTEGRASYON GÖRELİ DEĞER ROTASYONU (aile #2)")
    e("")
    e(f"**Üretim anı (UTC):** {provenance.simdi_utc()}")
    e(f"**Üreten:** `scripts/{SCRIPT_ADI}.py`")
    e("")
    e("> **Keşif turu, doğrulama değil.** Amaç Faz 3'e girmeye değer parametre")
    e("> bölgeleri önermektir. 'Geçti/kaldı' yok; Faz 3 eşikleri burada")
    e("> uygulanmaz.")
    e("")
    e("---")
    e("")
    e("## 1. Yapısal not — bu neden klasik çift ticareti DEĞİL")
    e("")
    e("Klasik çift ticareti bir bacağı **açığa satar**. Katalogda yalnızca spot")
    e("var ve Faz 2 kararı yalnızca uzun. Burada uygulanan **(A) göreli değer")
    e("rotasyonu**: spread'e göre göreli ucuz bacağı tut, eşik içinde nakde çık.")
    e("")
    e("Sonuç: strateji **piyasa nötr DEĞİLDİR**. Bu yüzden kıyas 'sıfır getiri'")
    e("değil, eşit ağırlıklı al-tut'tur (K8).")
    e("")
    e("Gerçek uzun/kısa versiyon (B) vadeli veri gerektirir ve ayrı bir Faz 1")
    e("genişletme kararıdır — şimdi açılmadı.")
    e("")
    e("## 2. Kıyas ölçütü")
    e("")
    e("**Birincil (sıralama bunun üzerinden):** BTC+ETH eşit ağırlıklı al-tut,")
    e("**yeniden dengelemesiz**.")
    e("")
    e("| Veri | Kıyas Sharpe | Kıyas MaxDD | Kıyas getiri | BTC tek | ETH tek |")
    e("|---|---|---|---|---|---|")
    for anahtar in sorted(kiyas):
        k = kiyas[anahtar]
        e(f"| `{anahtar}` | {k['birincil_sharpe']:.3f} | {k['birincil_dd']:.1%} | "
          f"{k['birincil_getiri']:.1f}× | {k['a_sharpe']:.3f} | {k['b_sharpe']:.3f} |")
    e("")
    e("**Fazla Sharpe** = strateji − birincil kıyas. Sıralama ve sıklaştırma")
    e("merkezi **baştan** bu ölçüte göre sabitlendi (aile #1'in düzeltmesi).")
    e("")
    e("## 3. Maliyet varsayımları")
    e("")
    e(f"- Komisyon **%{KOMISYON_ORAN*100:g}** taker (Binance spot VIP 0, Faz 0 ölçümü)")
    e(f"- Temel kayma **{TEMEL_KAYMA_BPS:g} bps**; 0/20 bps duyarlılık ayrıca")
    e("- **Bacak değişimi iki işlemdir** (birini sat, diğerini al) — maliyet")
    e("  iki bacağın devir hacmi toplamı üzerinden alınır.")
    e("")
    e("> **Neden 'tur' değil 'işlem' raporlanıyor:** rotasyonda `cikis_esigi=0`")
    e("> gibi bir ayarda strateji bir kez pozisyona girip nakde hiç dönmez")
    e("> (tur = 1) ama bacaklar arasında yüzlerce kez geçiş yapar. 'Aylık tur'")
    e("> bu durumda ~0 görünür ve okuyan 'neredeyse hiç işlem yok' sanır —")
    e("> maliyet doğru hesaplandığı hâlde. Maliyet duvarı karşılaştırması bu")
    e("> yüzden **aylık işlem** üzerinden yapılır (Faz 0'ın 20 tur eşiği =")
    e("> 40 işlem).")
    e("")
    e("## 4. Tarama uzayı ve deneme sayısı")
    e("")
    ozet = defter.kunye_ozeti()
    e(f"**Toplam deneme: {ozet['toplam_deneme']}** — Faz 3'ün PBO/DSR hesabına")
    e("devredilir.")
    e("")
    for ad, d2 in ko.ROTASYON.uzay.tanim()["eksenler"].items():
        e(f"- `{ad}`: {list(d2['degerler'])} — {d2['aciklama']}")
    e(f"- Kısıt: {ko.ROTASYON.uzay.kisit_aciklama}")
    e(f"- Veri kombinasyonu: **{veri_sayisi}** ({', '.join(sorted(ciftler))})")
    e("")
    e("> **Sınır:** aile #1'de 4 veri kombinasyonu vardı, burada 2 — çift,")
    e("> iki sembolü tek seriye indirgiyor. 'En kötü kombinasyon' ölçütü bu")
    e("> yüzden daha zayıf bir dayanıklılık kanıtıdır.")
    e("")
    e("## 5. Sonuçlar")
    e("")
    bayrakli: list[str] = []
    if not sirali:
        e("_Her iki veri kombinasyonunda ölçülebilir sonuç üreten nokta yok._")
    else:
        e("| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | "
          "ort. MaxDD | ort. aylık İŞLEM | piyasada | yarı ömür (bar) |")
        e("|---|---|---|---|---|---|---|---|")
        for enkotu, par, grup, fazlalar in sirali[:10]:
            om = lambda alan: float(np.mean([g["sonuc"][alan] for g in grup]))
            yo = [g["sonuc"].get("yari_omur_bar") for g in grup]
            yo_metin = (f"{float(np.mean([x for x in yo if x is not None])):.0f}"
                        if any(x is not None for x in yo) else "—")
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            e(f"| {pm} | {enkotu:+.3f} | {float(np.mean(fazlalar)):+.3f} | "
              f"{om('sharpe'):.3f} | {om('maks_dusus'):.1%} | "
              f"{om('aylik_islem'):.1f} | {om('piyasada_kalma_orani'):.0%} | "
              f"{yo_metin} |")
            if om("aylik_islem") > AYLIK_ISLEM_BAYRAK_ESIGI:
                bayrakli.append(f"{pm} · ayda {om('aylik_islem'):.1f} işlem")
        e("")
        enler = [s[0] for s in sirali]
        iyi = sum(1 for x in enler if x > 0)
        e(f"**Parametre duyarlılığı:** en kötü-fazla dağılımı "
          f"p25={float(np.percentile(enler,25)):+.3f}, "
          f"p75={float(np.percentile(enler,75)):+.3f}. "
          f"**{iyi}/{len(enler)}** nokta her iki kombinasyonda da kıyası geçiyor.")
        e("")

    # cikis_esigi=0 semantiği — okuyucu yanılmasın
    if sirali and all(s[1].get("cikis_esigi") == 0.0 for s in sirali[:3]):
        e("> **Dikkat — en üst sıradaki noktaların hepsinde `cikis_esigi=0.0`.**")
        e("> Bu, çıkış koşulunun (|z| <= 0) pratikte hiç tetiklenmediği anlamına")
        e("> gelir: strateji bir kez girip nakde dönmez, yalnızca bacak")
        e("> değiştirir. Yani bu konfigürasyonlar klasik 'ortalamaya dönüş turu'")
        e("> yapmıyor; yavaş bir **göreli değer eğilimi** taşıyor. §6'daki")
        e("> 'geri dönmeyen %100' değeri bunun ölçümüdür, bir kırılma kanıtı")
        e("> değil.")
        e("")
    e("## 6. İlişki niteliği — yapısal kırılma göstergesi")
    e("")
    e("Kointegrasyon ilişkisi zamanla bozulabilir. Aşağıdaki ölçüt bir **eleme")
    e("kriteri değildir**, görünürlük içindir: spread eşiği aştı ama çıkış")
    e("eşiğine geri dönmedi mi?")
    e("")
    if sirali:
        e("| Parametreler | bölüm | geri dönmeyen | en uzun açık (bar) |")
        e("|---|---|---|---|")
        for _en, par, grup, _f in sirali[:5]:
            kir = [g["sonuc"]["kirilma"] for g in grup]
            bol = int(np.mean([k["bolum_sayisi"] for k in kir]))
            oran = [k["geri_donmeyen_orani"] for k in kir if k["geri_donmeyen_orani"] is not None]
            uzun = int(max(k["en_uzun_acik_bar"] for k in kir))
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            e(f"| {pm} | {bol} | "
              f"{(f'{float(np.mean(oran)):.0%}' if oran else '—')} | {uzun} |")
        e("")

    e("## 7. Maliyet duvarı uyarısı")
    e("")
    if bayrakli:
        e(f"> **UYARI** — ayda {AYLIK_ISLEM_BAYRAK_ESIGI:g} işlemi aşan noktalar")
        e("> (Faz 0: ayda 20 tur = 40 işlem ≈ yılda %38 komisyon). Elenmedi,")
        e("> bayraklandı:")
        e(">")
        for b in bayrakli:
            e(f"> - {b}")
    else:
        e(f"Raporlanan hiçbir nokta ayda {AYLIK_ISLEM_BAYRAK_ESIGI:g} işlem "
          "eşiğini aşmıyor.")
    e("")

    e("## 8. Faz 3'e önerilen bölgeler")
    e("")
    e("**Öneridir, karar değildir** (`docs/PROJE_KURALLARI.md` §5).")
    e("")
    olumlu = [s for s in sirali if s[0] > 0]
    if not olumlu:
        e("> ### Önerilecek bölge YOK.")
        e(">")
        e("> Taranan hiçbir parametre noktası, her iki veri kombinasyonunda da")
        e("> eşit ağırlıklı al-tut'u geçemedi.")
        e(">")
        e("> **Başarısızlık değil, ölçüm sonucu** — yol haritası Bölüm G.")
        e("")
        if sirali:
            enkotu, par, grup, fazlalar = sirali[0]
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            e(f"En iyi nokta (kayıt için): `{pm}` · en kötü fazla "
              f"**{enkotu:+.3f}** · ortalama **{float(np.mean(fazlalar)):+.3f}**")
            e("")
    else:
        for i, (enkotu, par, grup, fazlalar) in enumerate(olumlu[:3], 1):
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            isl = float(np.mean([g["sonuc"]["aylik_islem"] for g in grup]))
            e(f"{i}. **{pm}**")
            e(f"   - Her iki kombinasyonda kıyasın üstünde; en kötüsü **{enkotu:+.3f}**.")
            e(f"   - Ayda **{isl:.1f} işlem** — maliyet duvarı açısından "
              f"{'DİKKAT' if isl > AYLIK_ISLEM_BAYRAK_ESIGI else 'rahat'}.")
            e("")

    e("---")
    e("")
    e("## 9. Bu turun bilinmeyenleri")
    e("")
    e("- **Formal kointegrasyon testi (ADF) yapılmadı.** Engle-Granger'ın")
    e("  yalnızca birinci aşaması (OLS hedge oranı) uygulandı; gerekçe")
    e("  `aileler/kointegrasyon.py` modül dokümanında. Faz 3'e taşınırsa")
    e("  formal test orada eklenmelidir.")
    e("- Sıralama seçilmiş en iyi noktanın sayılarıdır ve **yukarı yanlıdır**;")
    e("  aşırı uyum düzeltmesi yapılmadı (CPCV/PBO/DSR — Faz 3).")
    e("- Yalnızca **2** veri kombinasyonu var; dayanıklılık kanıtı zayıf.")
    e("- Kayma sabit bps; emir defteri derinliğine bağlı gerçekçi kayma Faz 4.")
    e("- Kısmi dolum ve dolmayan emirler modellenmedi.")
    e("- Rotasyon **piyasa nötr değildir**; düşüş rejiminde her iki bacak da")
    e("  düşerse nakde çıkış dışında koruma yoktur.")
    e("")

    hedef = cfg.yol("raporlar") / "06_faz2_kointegrasyon.md"
    provenance.atomik_yaz(hedef, "\n".join(S).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 2 kointegrasyon rotasyonu keşif turu",
        parametreler={"tam_config": cfg.ham, "deneme_defteri": ozet,
                      "kiyas": "esit_agirlikli_al_tut_dengelemesiz",
                      "komisyon_oran": KOMISYON_ORAN,
                      "temel_kayma_bps": TEMEL_KAYMA_BPS},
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
    log.info("FAZ 2 — KOİNTEGRASYON ROTASYONU (aile #2) · KEŞİF")
    log.info("=" * 78)

    ciftler = _ciftler(log)
    kiyas = _kiyaslar(ciftler)
    kaba = _izgara(ciftler)

    izgara_tanimi = {
        "asama_1_kaba": ko.ROTASYON.uzay.tanim(),
        "veri_kombinasyonlari": sorted(ciftler),
        "kaba_deneme_sayisi": len(kaba),
        "kiyas": "esit_agirlikli_al_tut_dengelemesiz",
        "siralama_olcutu": "fazla Sharpe (baştan sabit — K8)",
    }

    journal = cfg.yol("olcumler") / "21_koint_journal.jsonl"
    with olcut.DenemeDefteri(journal, izgara_tanimi) as defter:
        if not args.sadece_rapor:
            log.info("")
            log.info("--- AŞAMA 1: kaba ızgara (%d deneme) ---", len(kaba))
            _tara(defter, kaba, ciftler, log)

            log.info("")
            log.info("--- AŞAMA 2: sıklaştırma (fazla Sharpe merkezli) ---")
            noktalar, genis, tanim = _siklastir(defter, kiyas, len(ciftler), log)
            if noktalar:
                isler = [(ko.ROTASYON.ad, p, a) for p in noktalar for a in ciftler]
                log.info("  %d ek deneme", len(isler))
                defter.izgara_tanimini_guncelle("asama_2_siklastirma", tanim)
                eski = ko.ROTASYON
                try:
                    ko.ROTASYON = genis          # genişletilmiş uzay geçerli
                    _tara(defter, isler, ciftler, log)
                finally:
                    ko.ROTASYON = eski

        log.info("")
        log.info("Toplam deneme: %d (bu oturumda %d)",
                 defter.tamamlanan_sayisi, defter.bu_oturumda_calisan)
        _rapor(defter, cfg, ciftler, log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
