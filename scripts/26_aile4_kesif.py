"""FAZ 2 — aile #4: düşük frekanslı ortalamaya dönüş · KEŞİF turu.

Keşif, doğrulama değil. Faz 3 dili kullanılmaz.

---------------------------------------------------------------------------
İKİ TANIMSAL KARAR — açıkça ilan edilir
---------------------------------------------------------------------------
1. **Yalnızca 1d.** İş paketinin açık kısıtı: gün içi/saatlik varyantlar
   Faz 2 kararı gereği elenmiştir (tersine dönüş etkisi kısa vadelidir =
   sık işlem = maliyet duvarı). Sonuç: veri kombinasyonu **2**, aile
   #1'deki 4 değil. "En kötü kombinasyon" ölçütü bu yüzden daha zayıf bir
   dayanıklılık kanıtıdır — rapora sınır olarak yazılır.

2. **Birincil kıyas: AYNI VARLIĞIN al-tut'u**, eşit ağırlıklı BTC+ETH
   değil. Gerekçe K8'in kendi metni: *"kıyas, stratejinin oynadığı aynı
   oyunun en basit hâli olmalıdır."* Bu aile **tek varlık** üzerinde
   uzun/nakit oynuyor; BTC-only bir stratejiyi BTC+ETH portföyüyle
   kıyaslamak, zamanlama becerisini BTC-ETH göreli performansıyla
   karıştırırdı — K8'in uyardığı hatanın ta kendisi. Eşit ağırlıklı kıyas
   **ikincil** olarak yine raporlanır.

§4.1 otomatik uygulanır: aylık işlem > 40 olan noktalar silinmez,
"ekonomik olarak geçersiz" etiketlenir, plato yargısından çıkarılır ama
deneme sayısına dahil kalır.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\26_aile4_kesif.py [--sadece-rapor]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
from typing import Any

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.strateji.aileler import ortalama_donus as od
from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

SCRIPT_ADI = "26_aile4_kesif"

KOMISYON = 0.001
KAYMA_BPS = 5.0
MALIYET_DUVARI_ISLEM = 40      # §4.1
SEMBOLLER = ("BTCUSDT", "ETHUSDT")
ZAMAN_DILIMI = "1d"            # bu aile yalnızca günlük


def _seriler(log):
    out = {}
    for s in SEMBOLLER:
        seri = veri_erisimi.yukle(s, ZAMAN_DILIMI)
        out[seri.veri_anahtari()] = seri
        log.info("  %s: %d bar", seri.veri_anahtari(), len(seri))
    return out


def _kiyaslar(seriler):
    """Birincil: aynı varlığın al-tut'u. İkincil: eşit ağırlıklı BTC+ETH."""
    ea = None
    if len(seriler) == 2:
        a, b = list(seriler.values())
        if len(a) == len(b):
            ea = olcut.esit_agirlikli_al_tut(a.getiriler(), b.getiriler())
    out = {}
    for anahtar, seri in seriler.items():
        g = seri.getiriler()
        out[anahtar] = {
            "birincil_sharpe": olcut.sharpe(g, seri.zaman_dilimi),
            "birincil_dd": olcut.maks_dusus(g),
            "birincil_getiri": olcut.toplam_getiri(g),
            "ikincil_ea_sharpe": (olcut.sharpe(ea, seri.zaman_dilimi)
                                  if ea is not None else None),
        }
    return out


def _degerlendir(seri, par, jeton, strateji) -> dict[str, Any]:
    olcut.jetonu_dogrula(jeton)
    poz = strateji.pozisyon(seri, par)
    g = seri.getiriler()
    sonuc = olcut.ozet(poz, g, seri.zaman_dilimi, KOMISYON, KAYMA_BPS)
    # Tek varlıkta "aylık işlem" = aylık tur x 2 (giriş + çıkış)
    sonuc["aylik_islem"] = sonuc["aylik_tur"] * 2
    sonuc["ekonomik_gecerli"] = bool(sonuc["aylik_islem"] <= MALIYET_DUVARI_ISLEM)
    sonuc["kayma_duyarliligi"] = {
        f"{b:g}bps": olcut.sharpe(
            olcut.maliyet_uygula(poz, g, KOMISYON, b), seri.zaman_dilimi)
        for b in (0.0, 5.0, 20.0)}
    sonuc["iki_kat_maliyette_sharpe"] = olcut.sharpe(
        olcut.maliyet_uygula(poz, g, KOMISYON * 2, KAYMA_BPS * 2),
        seri.zaman_dilimi)
    return sonuc


def _tara(defter, isler, seriler, log, strateji=None) -> None:
    toplam = len(isler)
    taban = defter.bu_oturumda_calisan
    for _v, par, anahtar, jeton in defter.dene(isler):
        st = strateji or od.ORTALAMA_DONUS
        defter.sonucu_yaz(od.ORTALAMA_DONUS.ad, par, anahtar,
                          _degerlendir(seriler[anahtar], par, jeton, st))
        n = defter.bu_oturumda_calisan - taban
        if n % 10 == 0 or n == toplam:
            log.info("  ilerleme: %d/%d (toplam: %d)", n, toplam,
                     defter.tamamlanan_sayisi)


def _sirala(kayitlar, kiyas, veri_sayisi):
    """FAZLA Sharpe (birincil kıyasa göre), en kötü kombinasyon."""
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
        f = [fazla(g) for g in grup]
        if any(x is None for x in f):
            continue
        sirali.append((min(f), json.loads(imza), grup, f))
    sirali.sort(key=lambda x: x[0], reverse=True)
    return sirali


def _siklastir(defter, kiyas, seriler, log):
    """Sıklaştırma merkezi BAŞTAN fazla-Sharpe'a göre (K8)."""
    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    sirali = _sirala(kayitlar, kiyas, len(seriler))
    if not sirali:
        log.info("  sıklaştırılacak nokta yok")
        return [], None, {}
    merkez = sirali[0][1]
    log.info("  merkez (fazla Sharpe %+.3f): %s", sirali[0][0], merkez)

    yeni = []
    for eksen in od.ORTALAMA_DONUS.uzay.eksenler:
        mevcut = merkez[eksen.ad]
        if eksen.ad == "cikis":
            yeni.append(eksen)
            continue
        degerler = sorted(eksen.degerler)
        genis = set(degerler)
        if mevcut in degerler and len(degerler) >= 2:
            i = degerler.index(mevcut)
            if i > 0:
                a = (degerler[i - 1] + mevcut) / 2
                genis.add(int(round(a)) if isinstance(mevcut, int) else round(a, 4))
            if i < len(degerler) - 1:
                a = (mevcut + degerler[i + 1]) / 2
                genis.add(int(round(a)) if isinstance(mevcut, int) else round(a, 4))
        yeni.append(ParametreEkseni(eksen.ad, tuple(sorted(genis)), eksen.aciklama))

    genis_uzay = ParametreUzayi(yeni, kisit=od.ORTALAMA_DONUS.uzay.kisit,
                                kisit_aciklama=od.ORTALAMA_DONUS.uzay.kisit_aciklama)
    genis_varyant = dataclasses.replace(od.ORTALAMA_DONUS, uzay=genis_uzay)
    eski = {e.ad: set(e.degerler) for e in od.ORTALAMA_DONUS.uzay.eksenler}
    noktalar = []
    for p in genis_uzay.izgara():
        if p == merkez:
            continue
        yeni_sayi = sum(1 for ad, v in p.items() if v not in eski[ad])
        merkez_sayi = sum(1 for ad, v in p.items() if v == merkez[ad])
        if yeni_sayi >= 1 and yeni_sayi + merkez_sayi == len(p):
            noktalar.append(p)
    return noktalar, genis_varyant, {
        "merkez": merkez, "genisletilmis_uzay": genis_uzay.tanim(),
        "yeni_nokta": len(noktalar), "olcut": "fazla Sharpe (baştan sabit — K8)"}


def _rapor(defter, cfg, seriler, log):
    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    kiyas = _kiyaslar(seriler)
    sirali = _sirala(kayitlar, kiyas, len(seriler))
    ozet = defter.kunye_ozeti()

    S: list[str] = []
    e = S.append
    e("# FAZ 2 — AİLE #4: DÜŞÜK FREKANSLI ORTALAMAYA DÖNÜŞ")
    e("")
    e(f"**Üretim anı (UTC):** {provenance.simdi_utc()}")
    e(f"**Üreten:** `scripts/{SCRIPT_ADI}.py`")
    e("")
    e("> **Keşif turu, doğrulama değil.** 'Geçti/kaldı' yok.")
    e("")
    e("---")
    e("")
    e("## 1. Bu aile neden farklı")
    e("")
    e("Önceki üç aile **'hangi varlığı tutayım'** sorusunu soruyordu")
    e("(rotasyon/seçim). Bu aile **'ne zaman piyasada olayım'** sorusunu")
    e("soruyor — tek varlık, uzun/nakit zamanlama.")
    e("")
    e("## 2. İki tanımsal karar")
    e("")
    e("**(a) Yalnızca 1d.** Gün içi/saatlik varyantlar Faz 2 kararı gereği")
    e("elenmiştir: literatürdeki tersine dönüş etkisi kısa vadelidir = sık")
    e("işlem = maliyet duvarı. Sonuç: veri kombinasyonu **2** (aile #1'de 4)")
    e("— *'en kötü kombinasyon' ölçütü bu yüzden daha zayıf bir dayanıklılık*")
    e("*kanıtıdır.*")
    e("")
    e("**(b) Birincil kıyas = AYNI VARLIĞIN al-tut'u**, eşit ağırlıklı")
    e("BTC+ETH değil. Gerekçe K8: *kıyas, stratejinin oynadığı aynı oyunun en*")
    e("*basit hâli olmalıdır.* Tek varlıkta uzun/nakit oynayan bir stratejiyi")
    e("iki varlıklı portföyle kıyaslamak, zamanlama becerisini BTC-ETH göreli")
    e("performansıyla karıştırırdı. Eşit ağırlıklı kıyas ikincil olarak verilir.")
    e("")
    e("| Veri | Al-tut Sharpe | Al-tut MaxDD | Al-tut getiri | (ikincil) EA Sharpe |")
    e("|---|---|---|---|---|")
    for a in sorted(kiyas):
        k = kiyas[a]
        ea = (f"{k['ikincil_ea_sharpe']:.3f}"
              if k["ikincil_ea_sharpe"] is not None else "—")
        e(f"| `{a}` | {k['birincil_sharpe']:.3f} | {k['birincil_dd']:.1%} | "
          f"{k['birincil_getiri']:.1f}× | {ea} |")
    e("")
    e("## 3. Tarama uzayı ve deneme sayısı")
    e("")
    e(f"**Toplam deneme: {ozet['toplam_deneme']}** — Faz 3'ün PBO/DSR hesabına")
    e("devredilir.")
    e("")
    for ad, d2 in od.ORTALAMA_DONUS.uzay.tanim()["eksenler"].items():
        e(f"- `{ad}`: {list(d2['degerler'])} — {d2['aciklama']}")
    e("")
    e("## 4. Maliyet")
    e("")
    e(f"- Komisyon **%{KOMISYON*100:g}** taker · temel kayma **{KAYMA_BPS:g} bps**")
    e("- Giriş ve çıkışta ayrı ayrı (1 tur = 2 işlem)")
    e(f"- **§4.1** otomatik: aylık işlem > {MALIYET_DUVARI_ISLEM} olan noktalar")
    e("  'ekonomik olarak geçersiz' etiketlenir, silinmez, deneme sayısında kalır")
    e("")
    gecersiz = [k for k in kayitlar if not k["sonuc"].get("ekonomik_gecerli", True)]
    if gecersiz:
        e(f"> **§4.1 etiketi:** {len(gecersiz)} deneme duvarı aştı.")
        for k in gecersiz[:8]:
            e(f"> - `{k['parametreler']}` · {k['veri']} · "
              f"{k['sonuc']['aylik_islem']:.1f} işlem/ay")
    else:
        e("Hiçbir nokta maliyet duvarını aşmadı — bu aile doğası gereği düşük")
        e("frekanslı; beklenen sonuç.")
    e("")
    e("## 5. Sonuçlar")
    e("")
    if not sirali:
        e("_Her iki kombinasyonda ölçülebilir sonuç üreten nokta yok._")
    else:
        e("| Parametreler | en kötü FAZLA | ort. fazla | ort. Sharpe | "
          "ort. MaxDD | ort. aylık İŞLEM | piyasada |")
        e("|---|---|---|---|---|---|---|")
        for enkotu, par, grup, f in sirali[:12]:
            om = lambda alan: float(np.mean([g["sonuc"][alan] for g in grup]))
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            e(f"| {pm} | {enkotu:+.3f} | {float(np.mean(f)):+.3f} | "
              f"{om('sharpe'):.3f} | {om('maks_dusus'):.1%} | "
              f"{om('aylik_islem'):.1f} | {om('piyasada_kalma_orani'):.0%} |")
        e("")
        enler = [s[0] for s in sirali]
        iyi = sum(1 for x in enler if x > 0)
        e(f"**{iyi}/{len(enler)}** nokta her iki kombinasyonda da kıyası geçiyor. "
          f"En kötü-fazla dağılımı p25={float(np.percentile(enler,25)):+.3f}, "
          f"p75={float(np.percentile(enler,75)):+.3f}.")
    e("")
    e("## 6. Faz 3'e öneri")
    e("")
    olumlu = [s for s in sirali if s[0] > 0]
    if not olumlu:
        e("> ### Önerilecek bölge YOK.")
        e(">")
        e("> Hiçbir nokta her iki kombinasyonda da al-tut'u geçemedi.")
        e(">")
        e("> **Başarısızlık değil, ölçüm sonucu** (yol haritası Bölüm G).")
        if sirali:
            enkotu, par, _g, f = sirali[0]
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            e("")
            e(f"En iyi nokta (kayıt için): `{pm}` · en kötü fazla "
              f"**{enkotu:+.3f}** · ortalama **{float(np.mean(f)):+.3f}**")
    else:
        e("Aşağıdaki bölgeler Faz 3'e **önerilir** (karar kullanıcıda):")
        e("")
        for i, (enkotu, par, grup, f) in enumerate(olumlu[:3], 1):
            pm = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            ai = float(np.mean([g["sonuc"]["aylik_islem"] for g in grup]))
            e(f"{i}. **{pm}** — en kötü fazla **{enkotu:+.3f}** · "
              f"ayda {ai:.1f} işlem")
    e("")
    e("---")
    e("")
    e("## 7. Bu turun bilinmeyenleri")
    e("")
    e("- Yalnızca **2** veri kombinasyonu (1d kısıtı) — dayanıklılık kanıtı")
    e("  önceki ailelerden **zayıf**.")
    e("- Sıralama seçilmiş en iyi noktanındır ve **yukarı yanlıdır**.")
    e("- Faz 2 dokümanının kendi değerlendirmesi: bu ailede **kanıt zayıf-orta**.")
    e("- Kayma sabit bps; kısmi dolum modellenmedi.")
    e("- Uzun/nakit; kısa taraf yok (Faz 2 kararı).")
    e("")

    hedef = cfg.yol("raporlar") / "10_aile4_kesif.md"
    provenance.atomik_yaz(hedef, chr(10).join(S).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 2 aile #4 keşif turu",
        parametreler={"tam_config": cfg.ham, "deneme_defteri": ozet,
                      "kiyas": "ayni_varligin_al_tutu",
                      "komisyon": KOMISYON, "kayma_bps": KAYMA_BPS},
        cikti=hedef))
    log.info("Rapor: %s", hedef)
    return sirali


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-rapor", action="store_true")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("FAZ 2 — AİLE #4: ORTALAMAYA DÖNÜŞ · KEŞİF")
    log.info("=" * 78)

    seriler = _seriler(log)
    kiyas = _kiyaslar(seriler)
    kaba = [(od.ORTALAMA_DONUS.ad, par, a)
            for par in od.ORTALAMA_DONUS.uzay.izgara() for a in seriler]

    journal = cfg.yol("olcumler") / "26_aile4_journal.jsonl"
    with olcut.DenemeDefteri(journal, {
            "asama_1_kaba": od.ORTALAMA_DONUS.uzay.tanim(),
            "veri_kombinasyonlari": sorted(seriler),
            "kaba_deneme_sayisi": len(kaba),
            "kiyas": "ayni_varligin_al_tutu (K8)",
            "siralama_olcutu": "fazla Sharpe (baştan sabit — K8)",
            "maliyet_duvari_islem": MALIYET_DUVARI_ISLEM}) as defter:
        if not args.sadece_rapor:
            log.info("")
            log.info("--- AŞAMA 1: kaba ızgara (%d deneme) ---", len(kaba))
            _tara(defter, kaba, seriler, log)
            log.info("")
            log.info("--- AŞAMA 2: sıklaştırma ---")
            noktalar, genis, tanim = _siklastir(defter, kiyas, seriler, log)
            if noktalar:
                isler = [(od.ORTALAMA_DONUS.ad, p, a)
                         for p in noktalar for a in seriler]
                log.info("  %d ek deneme", len(isler))
                defter.izgara_tanimini_guncelle("asama_2_siklastirma", tanim)
                _tara(defter, isler, seriler, log, genis)

        log.info("")
        log.info("Toplam deneme: %d", defter.tamamlanan_sayisi)
        sirali = _rapor(defter, cfg, seriler, log)

    olumlu = [s for s in sirali if s[0] > 0]
    log.info("")
    log.info("=" * 78)
    if olumlu:
        log.info("ADAY ÇIKTI: %s · en kötü fazla %+.3f", olumlu[0][1], olumlu[0][0])
        log.info("-> Faz 3'e otomatik geçiş yetkisi var.")
    else:
        log.info("ADAY YOK — hiçbir nokta kıyası geçemedi.")
        log.info("-> DÖRT AİLE DE TÜKENDİ. Kullanıcıya bildirilmeli.")
    log.info("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
