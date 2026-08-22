"""AŞAMA B — Kesitsel momentum GENİŞ EVREN keşif taraması.

`docs/PROJE_KURALLARI.md` §3.7 (2026-08-20). Bu bir DOĞRULAMA turu DEĞİLDİR —
`19_strateji_kesif.py`/`23_kesitsel_momentum_kesif.py` ile aynı disiplin: amaç
Faz 3'e girmeye değer 1-3 parametre bölgesi önermek, eşik uygulamak değil.

Parametre uzayı: N_tut ∈ {3,5,10} × denge_gun ∈ {7,30} (haftalık/aylık) ×
pencere_gun ∈ {30,60,90,180} = 24 nokta. Kıyas (K8, BAŞTAN sabit): evrenin
eşit ağırlıklı al-tut'u (dengelenmeden) — BTC tek başına ikincil/bilgi amaçlı.

§4.1 (`docs/PROJE_KURALLARI.md`): aylık işlem > 40 olan noktalar "ekonomik
olarak geçersiz" etiketlenir, plato yargısından çıkar ama deneme sayısına
dahil kalır — noktalar SİLİNMEZ.

Çıktı:
    measurements/31_kesitsel_momentum_genis_journal.jsonl (deneme defteri)
    reports/14_kesitsel_momentum_genis.md
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from quant import config as konfig
from quant import kayit, logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.strateji.aileler import kesitsel_momentum_genis as kmg

SCRIPT_ADI = "31_kesitsel_momentum_genis_kesif"

KOMISYON = 0.001
KAYMA_BPS = 5.0
MALIYET_DUVARI_ISLEM = 40

N_TUT = (3, 5, 10)
DENGE_GUN = (7, 30)
PENCERE_GUN = (30, 60, 90, 180)


def _izgara() -> list[dict[str, Any]]:
    return [{"n_tut": n, "denge_gun": dg, "pencere_gun": pg}
            for n in N_TUT for dg in DENGE_GUN for pg in PENCERE_GUN]


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("KESİTSEL MOMENTUM — GENİŞ EVREN KEŞİF TURU (doğrulama DEĞİL)")
    log.info("=" * 78)

    seriler = {}
    for sembol, zd in veri_erisimi.genis_evren_kombinasyonlari():
        seri = veri_erisimi.yukle(sembol, zd)
        seriler[sembol] = seri
    log.info("Evren: %d sembol, %s", len(seriler),
             ", ".join(f"{s}({len(sr)} bar)" for s, sr in list(seriler.items())[:5]) + " ...")

    zaman_k, getiri_k = kmg.evren_esit_agirlik_al_tut(seriler)
    kiyas_sr_toplam = float(np.prod(1.0 + getiri_k) - 1.0)
    log.info("Kıyas (evren eşit ağırlık al-tut, dengelenmeden): toplam getiri %+.1f%%",
             kiyas_sr_toplam * 100)

    izgara = _izgara()
    journal = cfg.yol("olcumler") / "31_kesitsel_momentum_genis_journal.jsonl"
    sonuclar = []
    with olcut.DenemeDefteri(journal, {
        "gerekce": "Kesitsel momentum geniş evren keşif turu — §3.7",
        "izgara_tanimi": {"n_tut": list(N_TUT), "denge_gun": list(DENGE_GUN),
                          "pencere_gun": list(PENCERE_GUN)},
        "evren": sorted(seriler), "komisyon_oran": KOMISYON, "kayma_bps": KAYMA_BPS,
    }) as defter:
        isler = [("kesitsel_momentum_genis", p, "GENIS_EVREN") for p in izgara]
        for _v, par, _a, jeton in defter.dene(isler):
            olcut.jetonu_dogrula(jeton)
            donemler = kmg.simule_et(seriler, par)
            net = kmg.maliyet_uygula(donemler, KOMISYON, KAYMA_BPS)
            sr = kmg.sharpe(net, par["denge_gun"])
            kiyas_par = kmg.kiyas_donem_getirisi
            kiyas_donemleri = np.array([
                kiyas_par(zaman_k, getiri_k, d["t0_ms"], d["t1_ms"]) for d in donemler])
            kiyas_sr = kmg.sharpe(kiyas_donemleri, par["denge_gun"])
            fazla = None if (sr is None or kiyas_sr is None) else float(sr - kiyas_sr)
            aylik = kmg.aylik_islem(donemler, par["denge_gun"])
            sonuc = {
                "sharpe": sr, "kiyas_sharpe": kiyas_sr, "fazla_sharpe": fazla,
                "maks_dusus": kmg.maks_dusus(net),
                "toplam_getiri": kmg.toplam_getiri(net),
                "aylik_islem": aylik,
                "ekonomik_gecerli": bool(aylik <= MALIYET_DUVARI_ISLEM),
                "donem_sayisi": len(donemler),
                "ort_uygun_sembol": float(np.mean([dd["uygun_sayisi"] for dd in donemler])),
            }
            defter.sonucu_yaz("kesitsel_momentum_genis", par, "GENIS_EVREN", sonuc)
            sonuclar.append((par, sonuc))
            log.info("  n=%-2d denge=%-2dg pencere=%-3dg: Sharpe=%s kıyas=%s fazla=%s "
                     "aylık_işlem=%.1f %s", par["n_tut"], par["denge_gun"], par["pencere_gun"],
                     f"{sr:.3f}" if sr is not None else "—",
                     f"{kiyas_sr:.3f}" if kiyas_sr is not None else "—",
                     f"{fazla:+.3f}" if fazla is not None else "—",
                     aylik, "" if sonuc["ekonomik_gecerli"] else "[EKONOMİK OLARAK GEÇERSİZ]")

        ozet_defter = defter.kunye_ozeti()

    # --- Rapor ---
    gecerli = [(p, s) for p, s in sonuclar if s["ekonomik_gecerli"] and s["fazla_sharpe"] is not None]
    gecersiz = [(p, s) for p, s in sonuclar if not s["ekonomik_gecerli"]]
    pozitif = [(p, s) for p, s in gecerli if s["fazla_sharpe"] > 0]

    S = ["# KESİTSEL MOMENTUM — GENİŞ EVREN KEŞİF TURU", "",
         f"**Üretim anı (UTC):** {provenance.simdi_utc()}",
         f"**Üreten:** `scripts/{SCRIPT_ADI}.py`", "",
         "> Bu bir **keşif** turudur, doğrulama değil. Faz 3 dili "
         "(geçti/kaldı) burada kullanılmaz.", "",
         f"**Evren:** {len(seriler)} sembol (bkz. `reports/13_genis_evren_veri.md`)",
         f"**Kıyas (K8, baştan sabit):** evrenin eşit ağırlıklı al-tut'u, "
         f"dengelenmeden — dönem başlangıcında ({provenance.simdi_utc()[:4]} öncesi "
         f"mevcut semboller) eşit dolar, toplam getiri {kiyas_sr_toplam:+.1%}",
         f"**Toplam deneme: {ozet_defter['toplam_deneme']}**", "",
         "---", "", "## Tüm ızgara sonuçları", "",
         "| n_tut | denge_gün | pencere_gün | Sharpe | kıyas Sharpe | fazla Sharpe | "
         "aylık işlem | ekonomik geçerli |", "|---|---|---|---|---|---|---|---|"]
    for p, s in sorted(sonuclar, key=lambda x: (x[1]["fazla_sharpe"] is None,
                                                -(x[1]["fazla_sharpe"] or -99))):
        S.append(f"| {p['n_tut']} | {p['denge_gun']} | {p['pencere_gun']} | "
                 f"{s['sharpe']:.3f} | {s['kiyas_sharpe']:.3f} | "
                 f"{s['fazla_sharpe']:+.3f} | {s['aylik_islem']:.1f} | "
                 f"{'evet' if s['ekonomik_gecerli'] else '**HAYIR**'} |")

    S += ["", "## Özet", "",
         f"- Ekonomik olarak geçerli nokta: {len(gecerli)}/{len(sonuclar)}",
         f"- Geçerli noktaların pozitif (kıyası geçen) sayısı: {len(pozitif)}/{len(gecerli) if gecerli else 0}",
         f"- Ekonomik olarak GEÇERSİZ (aylık işlem >{MALIYET_DUVARI_ISLEM}) nokta: {len(gecersiz)}"]
    if gecerli:
        oran = len(pozitif) / len(gecerli)
        S.append(f"- Pozitif oran: %{oran*100:.1f}")

    hedef = cfg.yol("raporlar") / "14_kesitsel_momentum_genis.md"
    provenance.atomik_yaz(hedef, "\n".join(S).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Kesitsel momentum geniş evren keşif turu",
        parametreler={"tam_config": cfg.ham, "deneme_defteri": ozet_defter,
                      "komisyon_oran": KOMISYON, "kayma_bps": KAYMA_BPS},
        cikti=hedef))
    log.info("Rapor: %s", hedef)

    hedef_json = cfg.yol("olcumler") / "31_kesitsel_momentum_genis_kesif.json"
    provenance.atomik_yaz(hedef_json, json.dumps({
        "sonuclar": [{"par": p, "sonuc": s} for p, s in sonuclar],
        "gecerli_nokta": len(gecerli), "pozitif_nokta": len(pozitif),
        "toplam_deneme": ozet_defter["toplam_deneme"],
    }, ensure_ascii=False, indent=2, default=str).encode("utf-8"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
