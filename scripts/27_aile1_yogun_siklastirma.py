"""AİLE #1 — S19 sonrası YOĞUN sıklaştırma (`ma_kesisim` adayının çevresi).

Neden gerekli: S19 düzeltmesi aile #1'in sonucunu tersine çevirdi ama
mevcut sıklaştırma **S19-öncesi ölçüme göre merkezlenmişti** — yani adayın
(`kisa=15, uzun=75`) çevresi hiç yoğun taranmadı. Dört kombinasyonun
tamamında kıyası geçen nokta 58'de 1; bu darlığın **gerçek mi yoksa ızgara
seyrekliğinin artefaktı mı** olduğu bilinmiyor.

Bunu ucuz olan Faz 2 sıklaştırmasında öğrenmek, pahalı olan Faz 3 turunda
öğrenmekten iyidir (Adım 2 zaten geniş plato arar).

**Denemeler AYNI deftere yazılır** (`19_kesif_journal.jsonl`): bunlar
gerçek aramalardır ve Faz 3'ün PBO/DSR düzeltmesine dahil olmak
zorundadır. Deneme sayısını ayrı tutmak, aramayı olduğundan dar
göstermek olurdu.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\27_aile1_yogun_siklastirma.py
"""

from __future__ import annotations

import dataclasses
import json

import numpy as np

from quant import config as konfig
from quant import logging_setup
from quant.arastirma import olcut, veri_erisimi
from quant.strateji.aileler import trend_takibi as tt
from quant.strateji.tanim import ParametreEkseni, ParametreUzayi

SCRIPT_ADI = "27_aile1_yogun_siklastirma"

KOMISYON_ORAN = 0.001
TEMEL_KAYMA_BPS = 5.0
MALIYET_DUVARI_ISLEM = 40      # §4.1

# Adayın çevresi — mevcut ızgarada 15 ve 75 tek başına duruyordu.
YOGUN_KISA = (8, 10, 12, 15, 18, 20, 25, 30)
YOGUN_UZUN = (55, 60, 65, 70, 75, 80, 90, 100)


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("AİLE #1 — YOĞUN SIKLAŞTIRMA (S19 sonrası, aday çevresi)")
    log.info("=" * 78)

    seriler = {}
    for sembol, zd in veri_erisimi.calisma_alani_kombinasyonlari():
        seriler[f"{sembol}|{zd}"] = veri_erisimi.yukle(sembol, zd)
    kiyas = {a: olcut.sharpe(s.getiriler(), s.zaman_dilimi)
             for a, s in seriler.items()}

    genis_uzay = ParametreUzayi(
        [ParametreEkseni("kisa", YOGUN_KISA, "yoğun sıklaştırma"),
         ParametreEkseni("uzun", YOGUN_UZUN, "yoğun sıklaştırma")],
        kisit=lambda p: None if p["kisa"] < p["uzun"] else "kisa < uzun olmalı",
        kisit_aciklama="kisa < uzun")
    genis = dataclasses.replace(tt.MA_KESISIM, uzay=genis_uzay)
    noktalar = list(genis_uzay.izgara())
    isler = [(tt.MA_KESISIM.ad, p, a) for p in noktalar for a in seriler]
    log.info("Yoğun ızgara: %d nokta × %d veri = %d deneme (tekrarlar defterde "
             "atlanır)", len(noktalar), len(seriler), len(isler))

    journal = cfg.yol("olcumler") / "19_kesif_journal.jsonl"
    with olcut.DenemeDefteri(journal, {}) as defter:
        onceki = defter.tamamlanan_sayisi
        defter.izgara_tanimini_guncelle("asama_3_yogun_siklastirma", {
            "gerekce": "S19 düzeltmesi sonrası aday çevresi yoğun tarandı; "
                       "önceki sıklaştırma S19-öncesi ölçüme göre "
                       "merkezlenmişti",
            "genisletilmis_uzay": genis_uzay.tanim(),
            "olcut": "fazla Sharpe (baştan sabit — K8)"})
        taban = defter.bu_oturumda_calisan
        for _v, par, anahtar, jeton in defter.dene(isler):
            olcut.jetonu_dogrula(jeton)
            seri = seriler[anahtar]
            poz = genis.pozisyon(seri, par)
            g = seri.getiriler()
            sonuc = olcut.ozet(poz, g, seri.zaman_dilimi,
                               KOMISYON_ORAN, TEMEL_KAYMA_BPS)
            sonuc["aylik_islem"] = sonuc["aylik_tur"] * 2
            sonuc["ekonomik_gecerli"] = bool(
                sonuc["aylik_islem"] <= MALIYET_DUVARI_ISLEM)
            sonuc["kayma_duyarliligi"] = {
                f"{b:g}bps": olcut.sharpe(
                    olcut.maliyet_uygula(poz, g, KOMISYON_ORAN, b),
                    seri.zaman_dilimi) for b in (0.0, 5.0, 20.0)}
            sonuc["iki_kat_maliyette_sharpe"] = olcut.sharpe(
                olcut.maliyet_uygula(poz, g, KOMISYON_ORAN * 2,
                                     TEMEL_KAYMA_BPS * 2), seri.zaman_dilimi)
            defter.sonucu_yaz(tt.MA_KESISIM.ad, par, anahtar, sonuc)
            n = defter.bu_oturumda_calisan - taban
            if n % 40 == 0:
                log.info("  ilerleme: %d/%d", n, len(isler))

        log.info("Yeni deneme: %d · defter toplamı: %d",
                 defter.tamamlanan_sayisi - onceki, defter.tamamlanan_sayisi)

        # --- Plato analizi: darlık gerçek mi, ızgara seyrekliği mi? ---
        kayitlar = [k for k in olcut.kayit.oku(journal)
                    if k.get("olay") == "tamamlandi"
                    and k["varyant"] == "ma_kesisim"]
        gruplar: dict[str, list[dict]] = {}
        for k in kayitlar:
            gruplar.setdefault(json.dumps(k["parametreler"], sort_keys=True),
                               []).append(k)
        sirali = []
        for imza, grup in gruplar.items():
            if len(grup) < len(seriler):
                continue
            f = [g["sonuc"]["sharpe"] - kiyas[g["veri"]] for g in grup
                 if g["sonuc"].get("sharpe") is not None]
            if len(f) < len(seriler):
                continue
            gecerli = all(g["sonuc"].get("ekonomik_gecerli", True) for g in grup)
            sirali.append((min(f), json.loads(imza), float(np.mean(f)), gecerli))
        sirali.sort(key=lambda x: x[0], reverse=True)

        gecerli_noktalar = [s for s in sirali if s[3]]
        pozitif = [s for s in gecerli_noktalar if s[0] > 0]
        log.info("")
        log.info("=" * 78)
        log.info("PLATO ANALİZİ (ma_kesisim, §4.1 uygulanmış)")
        log.info("  ekonomik olarak geçerli nokta : %d", len(gecerli_noktalar))
        log.info("  dört kombinasyonda da pozitif : %d (%%%.1f)",
                 len(pozitif),
                 100 * len(pozitif) / max(1, len(gecerli_noktalar)))
        log.info("")
        log.info("  En iyi 12 nokta:")
        for enkotu, par, ort, _ge in sirali[:12]:
            log.info("    kisa=%-3d uzun=%-4d  en kötü %+.3f  ort %+.3f",
                     par["kisa"], par["uzun"], enkotu, ort)

        # Komşuluk: pozitif noktalar bitişik mi yoksa dağınık mı?
        poz_koord = {(s[1]["kisa"], s[1]["uzun"]) for s in pozitif}
        bitisik = 0
        for (k1, u1) in poz_koord:
            for (k2, u2) in poz_koord:
                if (k1, u1) != (k2, u2) and abs(k1 - k2) <= 3 and abs(u1 - u2) <= 6:
                    bitisik += 1
                    break
        log.info("")
        log.info("  Pozitif noktaların komşuluğu: %d/%d'i en az bir yakın "
                 "komşuya sahip", bitisik, len(poz_koord))
        log.info("=" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
