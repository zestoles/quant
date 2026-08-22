"""AİLE #3 ÖN KOŞULU — kesitsel momentum, kointegrasyondan farklı bir hipotez mi?

İki aile art arda elendi (trend takibi, kointegrasyon rotasyonu). Aile #3'e
tam güçle girmeden önce şu soru cevaplanır:

    Kesitsel momentum sinyali ile kointegrasyon spread'i, çoğunlukla AYNI
    zamanlarda AYNI varlığı mı işaret ediyor?

Öyleyse aynı mekanizmayı iki kez test ediyoruz demektir ve beklenti düşük
tutulmalıdır. Değilse gerçekten farklı bir hipotezdir ve tam güçle sınanır.

---------------------------------------------------------------------------
İKİ ÖLÇÜT, ÇÜNKÜ KORELASYON TEK BAŞINA YETMEZ
---------------------------------------------------------------------------
İki büyüklük ayrı ayrı ölçülmeli, çünkü aynı şeyi söylemiyorlar:

  * **Ham korelasyon** iki SİNYALİN birlikte hareketini ölçer. Bu neredeyse
    mekanik olarak POZİTİFTİR: spread bir göreli-fiyat, momentum bir
    göreli-getiri ölçüsüdür; A, B'den iyi performans gösterdiğinde ikisi de
    yükselir. Korelasyonun pozitif olması bağımsızlık ya da bağımlılık
    kanıtı DEĞİLDİR.
  * **Mutabakat oranı** iki stratejinin AYNI VARLIĞI seçip seçmediğini
    ölçer. Ticaret yönleri zıttır (kointegrasyon ucuzu, momentum kazananı
    tutar), bu yüzden pozitif sinyal korelasyonu düşük mutabakata karşılık
    gelir.

Kullanıcının sorusu ("aynı varlığı mı işaret ediyorlar") yalnızca ikinci
ölçütle cevaplanır:

  * **mutabakat oranı** — iki sinyalin aynı varlığı seçtiği barların oranı.
    %50 = bağımsız (yazı-tura). %100 = aynı sinyal. %0 = tam zıt sinyal.
    İkisi de "tek mekanizma" anlamına gelir; **%50'ye yakınlık** bağımsızlık
    kanıtıdır.

Çıktı:
    measurements/22_aile3_on_kosul.json
    reports/07_aile3_on_kosul.md
"""

from __future__ import annotations

import json

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import veri_erisimi
from quant.strateji import gostergeler as g
from quant.strateji.aileler import kointegrasyon as ko
from quant.strateji.tanim import CiftSerisi

SCRIPT_ADI = "22_aile3_on_kosul"

# Kointegrasyon tarafı: aile #2'nin en üst sıradaki noktası + iki komşu.
KOINT_AYARLARI = [
    {"pencere": 750, "yeniden_tahmin": 250},
    {"pencere": 1000, "yeniden_tahmin": 250},
    {"pencere": 500, "yeniden_tahmin": 50},
]
# Momentum tarafı: klasik geriye bakış pencereleri (bar cinsinden).
MOMENTUM_PENCERELERI = {"1d": (30, 60, 90, 180), "1h": (168, 720, 2160, 4320)}


def kesitsel_momentum(cift: CiftSerisi, pencere: int) -> np.ndarray:
    """Göreli momentum: A'nın son `pencere` bardaki log getirisi eksi B'nin.

    Pozitif -> A daha iyi performans gösterdi -> momentum A'yı seçer.
    `t` barının kapanışında bilinir (kaydırma pozisyona çevirirken yapılır).
    """
    la = np.log(np.asarray(cift.a.kapanis, dtype="float64"))
    lb = np.log(np.asarray(cift.b.kapanis, dtype="float64"))
    m = np.full(la.size, np.nan)
    if la.size > pencere:
        m[pencere:] = (la[pencere:] - la[:-pencere]) - (lb[pencere:] - lb[:-pencere])
    return m


def _oz_test(log) -> None:
    """K6: korelasyon ve mutabakat ölçütleri bilinen cevaplı sınanır."""
    x = np.array([1.0, -2.0, 3.0, -4.0, 5.0])
    assert abs(float(np.corrcoef(x, x)[0, 1]) - 1.0) < 1e-12
    assert abs(float(np.corrcoef(x, -x)[0, 1]) + 1.0) < 1e-12
    # Mutabakat: momentum A der (m>0), kointegrasyon A der (z<0) -> aynı seçim
    m = np.array([1.0, 1.0, -1.0, -1.0])
    z = np.array([-1.0, 1.0, 1.0, -1.0])
    ayni = (m > 0) == (z < 0)
    assert ayni.tolist() == [True, False, True, False]
    log.info("  öz-test: korelasyon ve mutabakat ölçütleri doğrulandı (4/4)")


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("AİLE #3 ÖN KOŞULU — momentum ile kointegrasyon aynı şeyi mi ölçüyor?")
    log.info("=" * 78)
    _oz_test(log)

    sonuclar = []
    for zd in veri_erisimi.CALISMA_ALANI["zaman_dilimleri"]:
        cift = CiftSerisi.hizala(veri_erisimi.yukle("BTCUSDT", zd),
                                 veri_erisimi.yukle("ETHUSDT", zd))
        log.info("")
        log.info("--- %s (%d bar) ---", cift.veri_anahtari(), len(cift))
        for ayar in KOINT_AYARLARI:
            z = ko.z_skoru(cift, ayar["pencere"], ayar["yeniden_tahmin"])
            for mp in MOMENTUM_PENCERELERI[zd]:
                m = kesitsel_momentum(cift, mp)
                gecerli = np.isfinite(z) & np.isfinite(m)
                n = int(gecerli.sum())
                if n < 100:
                    continue
                zg, mg = z[gecerli], m[gecerli]
                kor = float(np.corrcoef(mg, zg)[0, 1])
                # Momentum A'yı seçer: m > 0 · Kointegrasyon A'yı seçer: z < 0
                mutabakat = float(np.mean((mg > 0) == (zg < 0)))
                sonuclar.append({
                    "veri": cift.veri_anahtari(),
                    "koint_pencere": ayar["pencere"],
                    "koint_yeniden_tahmin": ayar["yeniden_tahmin"],
                    "momentum_penceresi": mp,
                    "bar": n,
                    "korelasyon": kor,
                    "mutabakat_orani": mutabakat,
                })
                log.info("  koint(%4d/%3d) × momentum(%4d): korelasyon %+.3f · "
                         "mutabakat %.1f%% (%d bar)",
                         ayar["pencere"], ayar["yeniden_tahmin"], mp, kor,
                         mutabakat * 100, n)

    korlar = np.array([s["korelasyon"] for s in sonuclar])
    mutlar = np.array([s["mutabakat_orani"] for s in sonuclar])
    ozet = {
        "kombinasyon_sayisi": len(sonuclar),
        "korelasyon_medyan": float(np.median(korlar)),
        "korelasyon_min": float(korlar.min()),
        "korelasyon_maks": float(korlar.max()),
        "mutlak_korelasyon_medyan": float(np.median(np.abs(korlar))),
        "mutabakat_medyan": float(np.median(mutlar)),
        "mutabakat_min": float(mutlar.min()),
        "mutabakat_maks": float(mutlar.max()),
        # 0,5'ten uzaklık: 0 = tam bağımsız, 0,5 = tek mekanizma
        "mutabakatin_bagimsizliktan_sapmasi": float(np.median(np.abs(mutlar - 0.5))),
    }

    # Yorum — eşik değil, okuma kılavuzu.
    sapma = ozet["mutabakatin_bagimsizliktan_sapmasi"]
    mutlak_kor = ozet["mutlak_korelasyon_medyan"]
    if sapma > 0.20 or mutlak_kor > 0.60:
        karar = "AYNI MEKANİZMA — beklenti düşük tutulmalı"
    elif sapma > 0.10 or mutlak_kor > 0.35:
        karar = "KISMEN ÖRTÜŞÜYOR — bağımsızlık sınırlı"
    else:
        karar = "FARKLI HİPOTEZ — tam güçle test edilebilir"
    ozet["okuma"] = karar

    log.info("")
    log.info("=" * 78)
    log.info("Medyan |korelasyon| = %.3f · medyan mutabakat = %.1f%% "
             "(bağımsızlıktan sapma %.3f)",
             mutlak_kor, ozet["mutabakat_medyan"] * 100, sapma)
    log.info("OKUMA: %s", karar)
    log.info("=" * 78)

    hedef = cfg.yol("olcumler") / "22_aile3_on_kosul.json"
    provenance.atomik_yaz(hedef, json.dumps(
        {"calistirildi_utc": provenance.simdi_utc(), "ozet": ozet,
         "kombinasyonlar": sonuclar},
        ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Aile #3 ön koşulu: momentum ↔ kointegrasyon örtüşmesi",
        parametreler={"tam_config": cfg.ham,
                      "koint_ayarlari": KOINT_AYARLARI,
                      "momentum_pencereleri": MOMENTUM_PENCERELERI},
        cikti=hedef))

    S = ["# AİLE #3 ÖN KOŞULU — momentum ile kointegrasyon aynı mekanizma mı?",
         "",
         f"**Üretim anı (UTC):** {provenance.simdi_utc()}",
         f"**Üreten:** `scripts/{SCRIPT_ADI}.py` · ham sonuç: `measurements/22_aile3_on_kosul.json`",
         "",
         "## Soru",
         "",
         "İki aile art arda elendi. Aile #3'e (kesitsel momentum) tam güçle",
         "girmeden önce: bu sinyal, aile #2'nin kointegrasyon spread'iyle",
         "çoğunlukla **aynı zamanlarda aynı varlığı** mı işaret ediyor?",
         "",
         "## Neden iki ölçüt",
         "",
         "**Ham korelasyon bu soruyu cevaplamaz.** Spread bir göreli-fiyat,",
         "momentum bir göreli-getiri ölçüsüdür; A, B'den iyi performans",
         "gösterdiğinde ikisi de yükselir — korelasyonun pozitif çıkması",
         "neredeyse mekaniktir ve bağımlılık kanıtı değildir.",
         "",
         "Asıl ölçüt **mutabakat oranı**: iki stratejinin aynı varlığı seçtiği",
         "barların oranı. Ticaret yönleri zıttır (kointegrasyon **ucuzu**,",
         "momentum **kazananı** tutar), bu yüzden pozitif sinyal korelasyonu",
         "düşük mutabakata karşılık gelir. **%50 = bağımsız**; %100 veya %0 =",
         "tek mekanizma (ikincisi ters işaretlisi).",
         "",
         "## Sonuç",
         "",
         f"- Medyan korelasyon: **{ozet['korelasyon_medyan']:+.3f}** "
         f"(aralık {ozet['korelasyon_min']:+.3f} … {ozet['korelasyon_maks']:+.3f})",
         f"- Medyan |korelasyon|: **{mutlak_kor:.3f}**",
         f"- Medyan mutabakat: **{ozet['mutabakat_medyan']:.1%}** "
         f"(aralık {ozet['mutabakat_min']:.1%} … {ozet['mutabakat_maks']:.1%})",
         f"- Bağımsızlıktan (%50) sapma: **{sapma:.3f}**",
         "",
         f"### Okuma: {karar}",
         "",
         "| Veri | koint (pencere/tazeleme) | momentum penceresi | korelasyon | mutabakat |",
         "|---|---|---|---|---|"]
    for s in sonuclar:
        S.append(f"| `{s['veri']}` | {s['koint_pencere']}/{s['koint_yeniden_tahmin']} | "
                 f"{s['momentum_penceresi']} | {s['korelasyon']:+.3f} | "
                 f"{s['mutabakat_orani']:.1%} |")
    S += ["",
          "## Sınırlar",
          "",
          "- Bu ölçüm **sinyallerin örtüşmesini** ölçer, getirilerini değil. Düşük",
          "  örtüşme, aile #3'ün kazanacağı anlamına gelmez — yalnızca farklı bir",
          "  şey sorduğu anlamına gelir.",
          "- Yalnızca iki varlıklı evrende ölçüldü. Kesitsel momentum asıl olarak",
          "  geniş evrenlerde anlamlıdır; iki varlıkta 'kesit' bir ikili seçime",
          "  indirgenir ve ailenin literatürdeki hâlini tam temsil etmez.",
          "- Mutabakat oranı barları eşit ağırlıklandırır; sinyalin güçlü olduğu",
          "  anlar ayrıca ağırlıklandırılmadı.",
          ""]
    rapor = cfg.yol("raporlar") / "07_aile3_on_kosul.md"
    provenance.atomik_yaz(rapor, "\n".join(S).encode("utf-8"))
    provenance.kunye_yaz(rapor, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Aile #3 ön koşul raporu",
        parametreler={"tam_config": cfg.ham}, cikti=rapor))
    log.info("Rapor: %s", rapor)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
