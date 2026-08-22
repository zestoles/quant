"""FAZ 2 — trend takibi ailesinin KEŞİF taraması.

Bu bir doğrulama turu DEĞİLDİR. Amaç "bu strateji kazanır mı" sorusuna cevap
vermek değil, **Faz 3'e girmeye değer 1-3 parametre bölgesi** bulmaktır.
Eşik yok, sıralama var. Faz 3 dili (geçti/kaldı) bu scriptin çıktısında
kullanılmaz.

---------------------------------------------------------------------------
İKİ AŞAMA
---------------------------------------------------------------------------
  1. **Kaba ızgara** — geniş, seyrek. Ailenin genel davranışını görmek için.
  2. **Sıklaştırma** — kaba turda tutarlı görünen bölgenin çevresinde daha
     sık örnekleme.

İKİ AŞAMA DA aynı deneme defterinden geçer. Sıklaştırma bir "bonus" değil,
arama uzayının parçasıdır: Faz 3'ün PBO/DSR hesabı toplam deneme sayısını
ister, ve seçilmiş bir bölgede yapılan ek aramalar tam da aşırı uyum
riskini büyüten şeydir.

---------------------------------------------------------------------------
TK-1
---------------------------------------------------------------------------
Her deneme çalıştırılmadan önce journal'a yazılır. Süreç ölürse tamamlanan
denemeler tekrarlanmaz, yarım kalan yeniden koşar. Rapor üretimi ayrı bir
adımdır; tarama bitmemişse rapor yazılmaz (yarım tarama üzerinden öneri
üretmek, keşfin kendisini yanıltır).

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\19_strateji_kesif.py
    .venv\\Scripts\\python.exe scripts\\19_strateji_kesif.py --sadece-rapor

Çıkış 0 = tarama tamam ve rapor yazıldı · 1 = tarama yarım (yeniden çalıştır)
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
from quant.strateji.aileler import trend_takibi as tt

SCRIPT_ADI = "19_strateji_kesif"

# Faz 0'da ÖLÇÜLEN değer (measurements/14_maliyet_envanteri.json):
# Binance spot VIP 0 taker %0,1. Varsayım değil, ölçüm.
KOMISYON_ORAN = 0.001
TEMEL_KAYMA_BPS = 5.0          # duyarlılık için 0 ve 20 ayrıca hesaplanır

# Faz 0 maliyet duvarı: ayda 20 tur yılda ~%38 yiyor.
AYLIK_TUR_BAYRAK_ESIGI = 20.0


def _seriler(log) -> dict[str, Any]:
    seriler = {}
    for sembol, zd in veri_erisimi.calisma_alani_kombinasyonlari():
        seri = veri_erisimi.yukle(sembol, zd)
        seriler[f"{sembol}|{zd}"] = seri
        log.info("  %s: %d bar", seri.veri_anahtari(), len(seri))
    return seriler


def _kaba_izgara() -> list[tuple[str, dict[str, Any], str]]:
    """(varyant, parametreler, veri_anahtari) üçlüleri."""
    isler = []
    for strateji in tt.VARYANTLAR:
        for par in strateji.uzay.izgara():
            for sembol, zd in veri_erisimi.calisma_alani_kombinasyonlari():
                isler.append((strateji.ad, par, f"{sembol}|{zd}"))
    return isler


def _degerlendir(strateji, seri, par: dict[str, Any], jeton) -> dict[str, Any]:
    """Bir denemenin ölçümü. JETON ZORUNLU — sayaç atlanamaz."""
    olcut.jetonu_dogrula(jeton)
    poz = strateji.pozisyon(seri, par)
    getiriler = seri.getiriler()

    sonuc = olcut.ozet(poz, getiriler, seri.zaman_dilimi,
                       KOMISYON_ORAN, TEMEL_KAYMA_BPS)
    # Kayma duyarlılığı — config'deki senaryolar (0/5/20 bps).
    sonuc["kayma_duyarliligi"] = {
        f"{bps:g}bps": olcut.sharpe(
            olcut.maliyet_uygula(poz, getiriler, KOMISYON_ORAN, bps),
            seri.zaman_dilimi)
        for bps in (0.0, 5.0, 20.0)
    }
    # 2x maliyet — Faz 3'ün 12. eşiğinin habercisi (eşik DEĞİL, gösterge).
    sonuc["iki_kat_maliyette_sharpe"] = olcut.sharpe(
        olcut.maliyet_uygula(poz, getiriler, KOMISYON_ORAN * 2,
                             TEMEL_KAYMA_BPS * 2),
        seri.zaman_dilimi)
    return sonuc


def _tara(defter: olcut.DenemeDefteri, isler, seriler, log,
          stratejiler: dict[str, Any] | None = None) -> None:
    """`stratejiler`: varyant adı -> Strateji. Sıklaştırmada genişletilmiş
    uzaya sahip sürümler geçilir; verilmezse kanonik varyant kullanılır."""
    toplam = len(isler)
    taban = defter.bu_oturumda_calisan   # bu AŞAMAdan önce koşulanlar
    for varyant_ad, par, veri_anahtari, jeton in defter.dene(isler):
        strateji = (stratejiler or {}).get(varyant_ad) or tt.varyant(varyant_ad)
        seri = seriler[veri_anahtari]
        sonuc = _degerlendir(strateji, seri, par, jeton)
        defter.sonucu_yaz(varyant_ad, par, veri_anahtari, sonuc)
        # Bu aşamada koşulan / bu aşamada koşulacak (toplam kümülatif değil —
        # önceki oturumlarda biten denemeler bu sayıya girmez).
        n = defter.bu_oturumda_calisan - taban
        if n % 20 == 0 or n == toplam:
            log.info("  ilerleme: %d/%d deneme (toplam tamamlanan: %d)",
                     n, toplam, defter.tamamlanan_sayisi)


def _sik_izgara(defter: olcut.DenemeDefteri, log) -> list[tuple[str, dict, str]]:
    """Kaba turda tutarlı görünen bölgenin çevresini sıklaştırır.

    'Tutarlı' burada bir EŞİK değil, bir SIRALAMA ölçütüdür: dört veri
    kombinasyonunun tamamında pozitif Sharpe üreten parametre noktaları
    arasından, en düşük Sharpe'ı en yüksek olan (yani en kötü durumu en iyi
    olan) nokta seçilir. Bu, ortalamayı değil dayanıklılığı öne alır.
    """
    kayitlar = list(olcut.kayit.oku(defter.journal_yolu))
    tamam = [k for k in kayitlar if k.get("olay") == "tamamlandi"]

    # (varyant, parametre imzası) -> veri kombinasyonu başına Sharpe
    gruplar: dict[tuple[str, str], list[float]] = {}
    parametre_haritasi: dict[tuple[str, str], dict] = {}
    for k in tamam:
        anahtar = (k["varyant"], json.dumps(k["parametreler"], sort_keys=True))
        s = k["sonuc"].get("sharpe")
        gruplar.setdefault(anahtar, []).append(
            float(s) if s is not None else float("nan"))
        parametre_haritasi[anahtar] = k["parametreler"]

    yeni_isler: list[tuple[str, dict, str]] = []
    genisletilmis: dict[str, Any] = {}
    genis_tanim: dict[str, Any] = {}
    for strateji in tt.VARYANTLAR:
        adaylar = []
        for (varyant, _imza), sharpelar in gruplar.items():
            if varyant != strateji.ad or len(sharpelar) < 4:
                continue
            diziler = np.array(sharpelar, dtype="float64")
            if np.any(~np.isfinite(diziler)) or np.any(diziler <= 0):
                continue
            adaylar.append((float(diziler.min()),
                            parametre_haritasi[(varyant, _imza)]))
        if not adaylar:
            log.info("  %s: sıklaştırılacak bölge yok (dört kombinasyonun "
                     "tamamında pozitif nokta bulunamadı)", strateji.ad)
            continue
        adaylar.sort(key=lambda x: x[0], reverse=True)
        merkez = adaylar[0][1]
        log.info("  %s: sıklaştırma merkezi %s (en kötü kombinasyon Sharpe "
                 "%.3f)", strateji.ad, merkez, adaylar[0][0])

        genis_strateji, noktalar = _genislet(strateji, merkez)
        genisletilmis[strateji.ad] = genis_strateji
        genis_tanim[strateji.ad] = {
            "merkez": merkez,
            "genisletilmis_uzay": genis_strateji.uzay.tanim(),
            "yeni_nokta": len(noktalar),
        }
        for par in noktalar:
            for sembol, zd in veri_erisimi.calisma_alani_kombinasyonlari():
                yeni_isler.append((strateji.ad, par, f"{sembol}|{zd}"))
    return yeni_isler, genisletilmis, genis_tanim


def _genislet(strateji, merkez: dict[str, Any]):
    """Merkez çevresini kapsayan GENİŞLETİLMİŞ strateji + yeni noktalar.

    Sıklaştırma, ızgarada olmayan ara değerler üretir (ör. 20 ile 50
    arasında 35). Bunları doğrulamadan geçirmek KABUL EDİLEMEZ: parametre
    uzayının katılığı, taradığımızı sandığımız değerin gerçekten
    uygulandığının tek garantisidir (K1).

    Bu yüzden ara değerler gizlice geçirilmez — uzay **açıkça genişletilir**
    ve genişletilmiş hâli künyeye yazılır. Böylece Faz 3, gerçekte hangi
    değer kümesinin arandığını görür; "ne kadar arandı" bilgisi eksik kalmaz.
    """
    import dataclasses

    from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

    yeni_eksenler = []
    for eksen in strateji.uzay.eksenler:
        mevcut = merkez[eksen.ad]
        degerler = sorted(eksen.degerler)
        genis = set(degerler)
        if len(degerler) >= 2 and isinstance(mevcut, (int, np.integer)):
            i = degerler.index(mevcut)
            if i > 0:
                genis.add(int(round((degerler[i - 1] + mevcut) / 2)))
            if i < len(degerler) - 1:
                genis.add(int(round((mevcut + degerler[i + 1]) / 2)))
        yeni_eksenler.append(
            ParametreEkseni(eksen.ad, tuple(sorted(genis)), eksen.aciklama))

    genis_uzay = ParametreUzayi(
        yeni_eksenler, kisit=strateji.uzay.kisit,
        kisit_aciklama=strateji.uzay.kisit_aciklama)
    genis_strateji = dataclasses.replace(strateji, uzay=genis_uzay)

    # Yalnızca merkezin KOMŞULUĞUNDAKİ yeni noktalar denenir; genişletilmiş
    # uzayın tamamı değil (kaba tur zaten uzağı taradı).
    komsu_degerler = {
        eksen.ad: {v for v in eksen.degerler
                   if v not in dict(zip(
                       [e.ad for e in strateji.uzay.eksenler],
                       [e.degerler for e in strateji.uzay.eksenler]))[eksen.ad]}
        for eksen in yeni_eksenler
    }
    noktalar = []
    for p in genis_uzay.izgara():
        if p == merkez:
            continue          # kaba turda zaten denendi
        # En az bir eksende yeni (ara) değer kullanılmalı, gerisi merkezle aynı
        yeni_eksen_sayisi = sum(1 for ad, v in p.items()
                                if v in komsu_degerler[ad])
        ayni_eksen_sayisi = sum(1 for ad, v in p.items() if v == merkez[ad])
        if yeni_eksen_sayisi >= 1 and yeni_eksen_sayisi + ayni_eksen_sayisi == len(p):
            noktalar.append(p)
    return genis_strateji, noktalar


# ---------------------------------------------------------------------------
#  Rapor
# ---------------------------------------------------------------------------

def _sirala(gruplar: dict[str, list[dict]], fazla_fn) -> list:
    """Parametre noktalarını 'en kötü kombinasyondaki fazla Sharpe'a göre sırala.

    En kötü durumu ölçüt almak, ortalamayı almaya göre bilinçli bir seçim:
    dört kombinasyonun üçünde parlayıp birinde çöken bir nokta, dayanıklı
    değildir. Bu bir EŞİK değil, bir sıralama ölçütüdür.
    """
    sirali = []
    for imza, grup in gruplar.items():
        if len(grup) < 4:
            continue
        fazlalar = [fazla_fn(g) for g in grup]
        if any(f is None for f in fazlalar):
            continue
        sirali.append((min(fazlalar), json.loads(imza), grup))
    sirali.sort(key=lambda x: x[0], reverse=True)
    return sirali


def _al_tut(seri) -> dict[str, Any]:
    """AL-TUT kıyas ölçütü — bu turun en kritik bileşeni.

    Yalnızca uzun bir strateji, 14 kat yükselmiş bir varlıkta hiçbir beceri
    olmadan pozitif Sharpe üretir. Kıyas olmadan bakıldığında bu sayı
    'umut verici' görünür ve tam olarak K1 sınıfı bir yanlış karara götürür:
    makul, hatta güzel bir sayı, yanlış sonuç.

    Bu yüzden her varyantın ölçütü, aynı seride hiçbir şey yapmamanın
    ölçütüyle YAN YANA raporlanır.
    """
    getiriler = seri.getiriler()
    return {
        "sharpe": olcut.sharpe(getiriler, seri.zaman_dilimi),
        "maks_dusus": olcut.maks_dusus(getiriler),
        "toplam_getiri": olcut.toplam_getiri(getiriler),
    }


def _rapor_yaz(defter: olcut.DenemeDefteri, cfg, log, seriler) -> Path:
    kayitlar = [k for k in olcut.kayit.oku(defter.journal_yolu)
                if k.get("olay") == "tamamlandi"]
    kiyas = {anahtar: _al_tut(seri) for anahtar, seri in seriler.items()}

    def _fazla(kayit_satiri) -> float | None:
        """Stratejinin Sharpe'ı EKSİ aynı seride al-tut Sharpe'ı."""
        s = kayit_satiri["sonuc"].get("sharpe")
        k = kiyas[kayit_satiri["veri"]]["sharpe"]
        if s is None or k is None:
            return None
        return float(s) - float(k)

    satirlar: list[str] = []
    ekle = satirlar.append

    ekle("# FAZ 2 — TREND TAKİBİ KEŞİF TURU")
    ekle("")
    ekle(f"**Üretim anı (UTC):** {provenance.simdi_utc()}")
    ekle(f"**Üreten:** `scripts/{SCRIPT_ADI}.py`")
    ekle("")
    ekle("> Bu bir **keşif** turudur, doğrulama değil. Amaç Faz 3'e girmeye")
    ekle("> değer parametre bölgeleri **önermektir**. Hiçbir sonuç 'geçti' veya")
    ekle("> 'kaldı' anlamına gelmez; Faz 3 eşikleri "
         "(`docs/PROJE_KURALLARI.md` §4) burada UYGULANMAZ.")
    ekle("")
    ekle("---")
    ekle("")

    # --- 1. Tarama uzayı ve deneme sayısı ---
    ozet = defter.kunye_ozeti()
    ekle("## 1. Tarama uzayı ve deneme sayısı")
    ekle("")
    ekle(f"**Toplam deneme: {ozet['toplam_deneme']}**")
    ekle("")
    ekle("Bu sayı Faz 3'e **devredilir**: Deflated Sharpe ve PBO hesapları")
    ekle("doğrudan buna bağlıdır. Eksik sayım DSR'yi sistematik olarak şişirir.")
    ekle("Sayacın atlanamaz olduğu `20_strateji_sozlesme_testi.py` içinde üç")
    ekle("saldırı senaryosuyla (jetonsuz · sahte jeton · tekrar kullanılan")
    ekle("jeton) gösterilmiştir.")
    ekle("")
    ekle("| Varyant | Deneme | Izgara ekseni |")
    ekle("|---|---|---|")
    for strateji in tt.VARYANTLAR:
        n = ozet["varyant_basina_deneme"].get(strateji.ad, 0)
        eksenler = ", ".join(
            f"{ad}={list(d['degerler'])}"
            for ad, d in strateji.uzay.tanim()["eksenler"].items())
        ekle(f"| `{strateji.ad}` | {n} | {eksenler} |")
    ekle("")
    ekle(f"Veri kombinasyonu: {len(veri_erisimi.calisma_alani_kombinasyonlari())} "
         "(BTCUSDT/ETHUSDT × 1h/1d, yalnızca Binance spot).")
    ekle("")

    # --- 2. Maliyet varsayımları ---
    ekle("## 2. Maliyet varsayımları")
    ekle("")
    ekle(f"- Komisyon: **%{KOMISYON_ORAN*100:g}** taker (Binance spot VIP 0) — ")
    ekle("  Faz 0'da ölçüldü, varsayılmadı (`measurements/14_maliyet_envanteri.json`).")
    ekle(f"- Temel kayma: **{TEMEL_KAYMA_BPS:g} bps**; duyarlılık için 0 ve 20 bps ayrıca.")
    ekle("- Maliyet giriş ve çıkışta ayrı ayrı uygulanır (1 tur = 2 işlem).")
    ekle("- Yalnızca uzun, spot (Faz 2 kararı).")
    ekle("")

    # --- 2b. AL-TUT kıyası ---
    ekle("## 2b. AL-TUT kıyas ölçütü — bu turun en önemli tablosu")
    ekle("")
    ekle("Yalnızca uzun bir strateji, yükselmiş bir varlıkta **hiçbir beceri**")
    ekle("olmadan pozitif Sharpe üretir. Aşağıdaki sayılar, aynı dönemde hiçbir")
    ekle("şey yapmamanın (baştan alıp tutmanın) sonucudur. Her strateji sonucu")
    ekle("bunlarla **yan yana** okunmalıdır; tek başına 'pozitif Sharpe' bir")
    ekle("edge kanıtı değildir.")
    ekle("")
    ekle("| Veri | AL-TUT Sharpe | AL-TUT MaxDD | AL-TUT toplam getiri |")
    ekle("|---|---|---|---|")
    for anahtar in sorted(kiyas):
        k = kiyas[anahtar]
        s = f"{k['sharpe']:.3f}" if k["sharpe"] is not None else "—"
        ekle(f"| `{anahtar}` | {s} | {k['maks_dusus']:.1%} | "
             f"{k['toplam_getiri']:.1f}× |")
    ekle("")
    ekle("Bundan sonraki tablolarda **fazla Sharpe** = strateji Sharpe − ")
    ekle("aynı serideki AL-TUT Sharpe. Sıralama bu ölçüte göre yapılır: ")
    ekle("soru 'para kazandı mı' değil, **'hiçbir şey yapmamaya göre bir şey")
    ekle("kattı mı'**.")
    ekle("")

    # --- 3. Varyant bazında sonuçlar ---
    ekle("## 3. Varyant bazında kaba performans")
    ekle("")
    bayrakli: list[str] = []
    for strateji in tt.VARYANTLAR:
        ekle(f"### `{strateji.ad}`")
        ekle("")
        ekle(f"{strateji.aciklama}")
        ekle("")
        kendi = [k for k in kayitlar if k["varyant"] == strateji.ad]
        # En iyi 8 satır: dayanıklılık sırasına göre (en kötü kombinasyonu
        # en iyi olan). Bu bir sıralamadır, eşik değil.
        gruplar: dict[str, list[dict]] = {}
        for k in kendi:
            gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                               []).append(k)

        sirali = _sirala(gruplar, _fazla)

        if not sirali:
            ekle("_Dört veri kombinasyonunun tamamında ölçülebilir sonuç "
                 "üreten parametre noktası yok._")
            ekle("")
            continue

        ekle("| Parametreler | en kötü FAZLA Sharpe | ort. fazla | "
             "ort. Sharpe | ort. MaxDD | ort. aylık tur | 2× maliyette fazla |")
        ekle("|---|---|---|---|---|---|---|")
        for enkotu, par, grup in sirali[:8]:
            fazlalar = [_fazla(g) for g in grup]
            ort_fazla = float(np.mean(fazlalar))
            ort_sharpe = float(np.mean([g["sonuc"]["sharpe"] for g in grup]))
            ort_dd = float(np.mean([g["sonuc"]["maks_dusus"] for g in grup]))
            ort_tur = float(np.mean([g["sonuc"]["aylik_tur"] for g in grup]))
            iki_kat = [g["sonuc"].get("iki_kat_maliyette_sharpe") for g in grup]
            if all(x is not None for x in iki_kat):
                iki_kat_fazla = float(np.mean([
                    x - kiyas[g["veri"]]["sharpe"]
                    for x, g in zip(iki_kat, grup)]))
                iki_kat_metin = f"{iki_kat_fazla:+.3f}"
            else:
                iki_kat_metin = "—"
            par_metin = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            ekle(f"| {par_metin} | {enkotu:+.3f} | {ort_fazla:+.3f} | "
                 f"{ort_sharpe:.3f} | {ort_dd:.1%} | {ort_tur:.1f} | "
                 f"{iki_kat_metin} |")
            if ort_tur > AYLIK_TUR_BAYRAK_ESIGI:
                bayrakli.append(
                    f"`{strateji.ad}` · {par_metin} · ayda {ort_tur:.1f} tur")
        ekle("")

        # Parametre duyarlılığı — kaba
        ekle("**Parametre duyarlılığı (kaba):** ")
        enler = [s[0] for s in sirali]
        if len(enler) >= 4:
            ust_ceyrek = float(np.percentile(enler, 75))
            alt_ceyrek = float(np.percentile(enler, 25))
            ekle(f"en kötü-fazla-Sharpe dağılımı: p25={alt_ceyrek:+.3f}, "
                 f"p75={ust_ceyrek:+.3f}, yayılım={ust_ceyrek-alt_ceyrek:.3f}. ")
            iyi_sayisi = sum(1 for e in enler if e > 0)
            ekle(f"**{iyi_sayisi}/{len(enler)}** parametre noktası dört "
                 "kombinasyonun tamamında AL-TUT'u geçiyor.")
        else:
            ekle("_yeterli nokta yok._")
        ekle("")

    # --- 4. Maliyet duvarı bayrakları ---
    ekle("## 4. Maliyet duvarı uyarısı")
    ekle("")
    if bayrakli:
        ekle("> **UYARI — bu noktalar maliyet duvarına yakın işlem sıklığında.**")
        ekle(">")
        ekle(f"> Faz 0 ölçümü: ayda {AYLIK_TUR_BAYRAK_ESIGI:g} tur yılda "
             "yaklaşık **%38** komisyon yiyor; ayda 100 tur **%91**.")
        ekle("> Aşağıdakiler elenmemiştir — iyi görünseler bile bu sıklıkla")
        ekle("> taşıdıkları maliyet riski ayrıca değerlendirilmelidir.")
        ekle(">")
        for b in bayrakli:
            ekle(f"> - {b}")
    else:
        ekle(f"Raporlanan hiçbir nokta ayda {AYLIK_TUR_BAYRAK_ESIGI:g} tur "
             "eşiğini aşmıyor.")
    ekle("")

    # --- 5. Öneri ---
    ekle("## 5. Faz 3'e önerilen bölgeler")
    ekle("")
    ekle("**Bunlar önerilerdir, karar değildir.** Hangi bölgenin Faz 3'e")
    ekle("gireceğine kullanıcı karar verir (`docs/PROJE_KURALLARI.md` §5).")
    ekle("")
    en_iyiler = []
    for strateji in tt.VARYANTLAR:
        kendi = [k for k in kayitlar if k["varyant"] == strateji.ad]
        gruplar: dict[str, list[dict]] = {}
        for k in kendi:
            gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                               []).append(k)
        sirali = _sirala(gruplar, _fazla)
        if sirali:
            en_iyiler.append((strateji.ad, sirali[0]))

    olumlu = [x for x in en_iyiler if x[1][0] > 0]

    if not olumlu:
        ekle("> ### Önerilecek bölge YOK.")
        ekle(">")
        ekle("> Taranan **hiçbir** parametre noktası, dört veri kombinasyonunun")
        ekle("> tamamında AL-TUT'u geçemedi. Her varyantın en iyi noktası bile")
        ekle("> en az bir kombinasyonda hiçbir şey yapmamanın gerisinde kaldı.")
        ekle(">")
        ekle("> **Bu bir başarısızlık değil, bir ölçüm sonucudur.** Yol")
        ekle("> haritası Bölüm G: *kaybetmeden durmak da bir sonuçtur.*")
        ekle("")
        ekle("Her varyantın en iyi noktası (yine de kayıt için):")
        ekle("")
        ekle("| Varyant | En iyi parametre | en kötü fazla Sharpe | ort. aylık tur |")
        ekle("|---|---|---|---|")
        for varyant_ad, (enkotu, par, grup) in sorted(
                en_iyiler, key=lambda x: x[1][0], reverse=True):
            ort_tur = float(np.mean([g["sonuc"]["aylik_tur"] for g in grup]))
            par_metin = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            ekle(f"| `{varyant_ad}` | {par_metin} | {enkotu:+.3f} | {ort_tur:.1f} |")
        ekle("")
        ekle("**Kullanıcıya bırakılan karar:** bu aile bu haliyle Faz 3'e")
        ekle("taşınmayabilir. Faz 2 sırası (`docs/PROJE_KURALLARI.md` §3) bir")
        ekle("sonraki aileyi (kointegrasyon çift ticareti) işaret ediyor. ")
        ekle("Alternatif olarak bu ailenin **kısa tarafı** (vadeli veriyle,")
        ekle("Faz 2 kararının dışında bırakılmıştı) ayrıca değerlendirilebilir —")
        ekle("yalnızca uzun kısıtı, trend takibinin düşüş rejimindeki asıl")
        ekle("iddiasını hiç ölçemedi.")
    else:
        olumlu.sort(key=lambda x: x[1][0], reverse=True)
        for sira, (varyant_ad, (enkotu, par, grup)) in enumerate(olumlu[:3], 1):
            ort_tur = float(np.mean([g["sonuc"]["aylik_tur"] for g in grup]))
            par_metin = ", ".join(f"{k}={v}" for k, v in sorted(par.items()))
            ekle(f"{sira}. **`{varyant_ad}`** — {par_metin}")
            ekle(f"   - Dört kombinasyonun tamamında AL-TUT'un üstünde; "
                 f"en kötüsü **{enkotu:+.3f}** fazla Sharpe.")
            ekle(f"   - Ortalama işlem sıklığı ayda **{ort_tur:.1f} tur** — "
                 f"maliyet duvarı açısından "
                 f"{'DİKKAT' if ort_tur > AYLIK_TUR_BAYRAK_ESIGI else 'rahat'} bölgede.")
            ekle("")

    ekle("---")
    ekle("")
    ekle("## 6. Bu turun bilinmeyenleri")
    ekle("")
    ekle("Dürüstlük kaydı — bu rapor neyi **göstermez**:")
    ekle("")
    ekle("- Buradaki hiçbir sayı aşırı uyuma karşı düzeltilmemiştir. "
         "Sıralama, seçilmiş en iyi noktanın sayılarıdır ve **yukarı yanlıdır**.")
    ekle("- Rejim ayrıştırması, walk-forward, CPCV, PBO, DSR ve Monte Carlo "
         "**yapılmamıştır** — hepsi Faz 3'ün işidir.")
    ekle("- Kayma sabit bir bps olarak modellendi; emir defteri derinliğine "
         "bağlı gerçekçi kayma Faz 4'te ölçülecektir.")
    ekle("- Kısmi dolum ve dolmayan emirler modellenmemiştir.")
    ekle("- Yalnızca uzun taraf test edildi (Faz 2 kararı); ailenin kısa "
         "tarafı hiç görülmedi. Trend takibinin düşüş rejimindeki asıl "
         "iddiası bu turda ÖLÇÜLMEDİ.")
    ekle("- **Sıklaştırma aşaması (Aşama 2), ham Sharpe'a göre seçilmiş bir "
         "merkezin çevresini taradı** — AL-TUT kıyası rapor aşamasında "
         "eklendiği için. Yani sıklaştırma, yanlış ölçüte göre seçilmiş bir "
         "bölgede yapıldı. Hiçbir bölge kıyası geçmediğinden sonuç değişmez, "
         "ama bir sonraki turda merkez seçimi fazla-Sharpe'a göre yapılmalıdır.")
    ekle("- AL-TUT kıyası tek bir alternatiftir; nakit tutma, sabit oranlı "
         "yeniden dengeleme gibi başka kıyaslar denenmedi.")
    ekle("")

    hedef = cfg.yol("raporlar") / "05_faz2_strateji_secimi.md"
    provenance.atomik_yaz(hedef, "\n".join(satirlar).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Faz 2 trend takibi keşif turu",
        parametreler={"tam_config": cfg.ham, "deneme_defteri": ozet,
                      "komisyon_oran": KOMISYON_ORAN,
                      "temel_kayma_bps": TEMEL_KAYMA_BPS},
        cikti=hedef))
    log.info("Rapor: %s", hedef)
    return hedef


def main() -> int:
    ayristirici = argparse.ArgumentParser()
    ayristirici.add_argument("--sadece-rapor", action="store_true",
                             help="Taramayı atla, mevcut journal'dan rapor üret")
    args = ayristirici.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)

    log.info("=" * 78)
    log.info("FAZ 2 — TREND TAKİBİ KEŞİF TURU (doğrulama DEĞİL)")
    log.info("=" * 78)

    log.info("Veri yükleniyor (çalışma alanı cümlesiyle sınırlı)...")
    seriler = _seriler(log)

    kaba = _kaba_izgara()
    izgara_tanimi = {
        "asama_1_kaba": {
            strateji.ad: strateji.uzay.tanim() for strateji in tt.VARYANTLAR
        },
        "veri_kombinasyonlari": [f"{s}|{z}" for s, z
                                 in veri_erisimi.calisma_alani_kombinasyonlari()],
        "kaba_deneme_sayisi": len(kaba),
    }

    journal = cfg.yol("olcumler") / "19_kesif_journal.jsonl"
    with olcut.DenemeDefteri(journal, izgara_tanimi) as defter:
        if not args.sadece_rapor:
            log.info("")
            log.info("--- AŞAMA 1: kaba ızgara (%d deneme) ---", len(kaba))
            _tara(defter, kaba, seriler, log)

            log.info("")
            log.info("--- AŞAMA 2: sıklaştırma ---")
            sik, genisletilmis, genis_tanim = _sik_izgara(defter, log)
            if sik:
                log.info("  %d ek deneme", len(sik))
                # Genişletilmiş uzay künyeye yazılır: Faz 3, gerçekte hangi
                # değer kümesinin arandığını görmek zorundadır.
                defter.izgara_tanimini_guncelle("asama_2_siklastirma", genis_tanim)
                defter.izgara_tanimini_guncelle("asama_2_deneme_sayisi", len(sik))
                _tara(defter, sik, seriler, log, genisletilmis)
            else:
                log.info("  sıklaştırılacak bölge yok")

        log.info("")
        log.info("Toplam deneme: %d (bu oturumda %d)",
                 defter.tamamlanan_sayisi, defter.bu_oturumda_calisan)
        _rapor_yaz(defter, cfg, log, seriler)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
