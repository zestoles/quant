"""AŞAMA 1-2 — Aile #1 KISA taraf (vadeli, kısıtlı genişletme §3.6).

İş paketi: kullanıcının 2026-08-20 talimatı ("İŞ PAKETİ — KISITLI KAPSAM
GENİŞLETMESİ: AİLE #1 KISA TARAF"). Amaç yeni bir keşif DEĞİL: uzun tarafın
adayının (`ma_kesisim, kisa=12, uzun=70`) ve onun etrafındaki MEVCUT
ızgaranın (kaba + S19-sonrası yoğun sıklaştırma — `MA_KESISIM_KISA.uzay`,
`trend_takibi.py`) ters yönde ne yaptığını görmek.

Yalnızca `ma_kesisim_kisa`, yalnızca vadeli (BTCUSDT/ETHUSDT × 1h/1d),
yalnızca zaten indirilmiş/checksum doğrulanmış veri. Yeni sıklaştırma yok.

**FUNDING MALİYETİ BU ÖLÇÜMDE YOK** — bkz. `src/quant/nautilus_koprusu.py`
modül notu ve bu scriptin ürettiği rapor §"Bilinmeyenler". Bu, sonucu
İYİMSER yönde etkiler.

**Kıyas ölçütü BURADA UYGULANMAZ.** Kullanıcı talimatı gereği (K8: kıyas
sonuç görülmeden sabitlenir) bu script yalnızca HAM sayıları üretir; hangi
kıyasın kullanılacağı ayrı bir onay adımıdır (bkz. `AskUserQuestion` — bu
scriptin çalıştırılmasından SONRA, ayrı bir turda kullanıcıya soruldu).

Çıktı: measurements/29_aile1_kisa_journal.jsonl (deneme defteri)
       measurements/29_aile1_kisa_taraf.json (özet + aday tablosu)
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from quant import config as konfig
from quant import logging_setup, provenance
from quant.arastirma import olcut, veri_erisimi
from quant.strateji.aileler import trend_takibi as tt

SCRIPT_ADI = "29_aile1_kisa_taraf"

ADAY_PAR = {"kisa": 12, "uzun": 70}
# Ölçüldü: measurements/14_maliyet_envanteri.json (Binance USDT-M VIP 0 taker).
KOMISYON = 0.0005
# Uzun tarafla AYNI varsayım — vadeli için ayrı bir kayma ölçümü yapılmadı,
# bu turda yeni ölçüm kapsam dışı (iş paketi: "yalnızca zaten ölçülü/indirilmiş").
KAYMA_BPS = 5.0


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    log.info("=" * 78)
    log.info("AİLE #1 — KISA TARAF (vadeli, kısıtlı genişletme §3.6)")
    log.info("Aday: ma_kesisim_kisa %s · aynı ızgara (kaba+yoğun), yeni arama yok",
             ADAY_PAR)
    log.info("=" * 78)

    seriler = {}
    for sembol, zd in veri_erisimi.vadeli_kombinasyonlari():
        seri = veri_erisimi.yukle(sembol, zd, piyasa="usdt_vadeli")
        seriler[seri.veri_anahtari()] = seri
        log.info("  %s (%s): %d bar", seri.veri_anahtari(), "usdt_vadeli", len(seri))

    izgara = list(tt.MA_KESISIM_KISA.uzay.izgara())
    isler = [("ma_kesisim_kisa", p, a) for p in izgara for a in seriler]
    log.info("Izgara: %d nokta (kisa<uzun kısıtı uygulandı) × %d veri = %d deneme",
             len(izgara), len(seriler), len(isler))

    journal = cfg.yol("olcumler") / "29_aile1_kisa_journal.jsonl"
    with olcut.DenemeDefteri(journal, {
        "gerekce": "Aile #1 kısa taraf, kısıtlı kapsam genişletmesi (§3.6) — "
                   "uzun tarafın MEVCUT ızgarası ters yönde uygulandı, yeni "
                   "arama yapılmadı.",
        "izgara_tanimi": tt.MA_KESISIM_KISA.uzay.tanim(),
        "komisyon_oran": KOMISYON, "kayma_bps": KAYMA_BPS,
        "funding_dahil": False,
        "funding_notu": "Bu NautilusTrader sürümünde CryptoPerpetual'da "
                        "funding alanı yok; ayrı veri akışı gerekir, "
                        "indirilmedi. Sonuç İYİMSER yönde etkilenmiştir.",
    }) as defter:
        for varyant_ad, par, veri_anahtari, jeton in defter.dene(isler):
            olcut.jetonu_dogrula(jeton)
            seri = seriler[veri_anahtari]
            poz = tt.MA_KESISIM_KISA.pozisyon(seri, par)
            g = seri.getiriler()
            # YÖN ÇEVRİMİ BURADA: -g. Strateji katmanı yalnızca "kısa aktif
            # mi" kararını verir (bkz. trend_takibi.py modül notu, S19 dersi).
            net = olcut.maliyet_uygula(poz, -g, KOMISYON, KAYMA_BPS)
            tur = olcut.tur_sayisi(poz)
            sonuc = {
                "sharpe": olcut.sharpe(net, seri.zaman_dilimi),
                "maks_dusus": olcut.maks_dusus(net),
                "toplam_getiri": olcut.toplam_getiri(net),
                "tur_sayisi": tur,
                "islem_sayisi": tur * 2,
                "aylik_islem": olcut.aylik_tur(tur, len(seri), seri.zaman_dilimi) * 2,
                "piyasada_kalma_orani": float(np.mean(poz > 0)) if len(poz) else 0.0,
            }
            defter.sonucu_yaz(varyant_ad, par, veri_anahtari, sonuc)

        log.info("Toplam deneme: %d (bu oturumda %d)",
                 defter.tamamlanan_sayisi, defter.bu_oturumda_calisan)
        ozet_defter = defter.kunye_ozeti()

    # --- Aday satırı + tüm ızgara noktaları özet tablosu ---
    kayitlar = [k for k in olcut.kayit.oku(journal) if k.get("olay") == "tamamlandi"]
    by_par: dict[str, list[dict]] = {}
    for k in kayitlar:
        by_par.setdefault(json.dumps(k["parametreler"], sort_keys=True), []).append(k)

    aday_imza = json.dumps(ADAY_PAR, sort_keys=True)
    aday_grup = by_par.get(aday_imza, [])
    if len(aday_grup) != len(seriler):
        raise RuntimeError(
            f"Aday {ADAY_PAR} dört veri kombinasyonunun hepsinde ölçülmedi "
            f"({len(aday_grup)}/{len(seriler)}) — journal eksik/bozuk.")

    aday_ozet = {g["veri"]: g["sonuc"] for g in aday_grup}
    log.info("")
    log.info("=" * 78)
    log.info("ADAY (%s) — kısa taraf, funding HARİÇ, kıyas UYGULANMADI:", ADAY_PAR)
    for anahtar in sorted(aday_ozet):
        s = aday_ozet[anahtar]
        sr = s["sharpe"]
        log.info("  %-16s Sharpe=%s  MaxDD=%.1f%%  toplam=%+.1f%%  "
                 "işlem=%d  aylık_işlem=%.1f  piyasada=%%%.1f",
                 anahtar, f"{sr:.3f}" if sr is not None else "—",
                 s["maks_dusus"] * 100, s["toplam_getiri"] * 100,
                 s["islem_sayisi"], s["aylik_islem"],
                 s["piyasada_kalma_orani"] * 100)

    # Kıyas=0 getiri altında ("nakitte kalma") ÖNERİLEN (henüz ONAYLANMAMIŞ)
    # ölçüt: 0-getirili serinin Sharpe'ı TANIMSIZDIR (std=0), dolayısıyla
    # "fazla Sharpe" çıkarımı yerine ölçüt kendi Sharpe'ının pozitifliğine
    # indirgenir. Bu ayrım kullanıcıya sorulacak sorunun bir parçası.
    onerilen_gecen = {a: (s["sharpe"] is not None and s["sharpe"] > 0)
                      for a, s in aday_ozet.items()}
    log.info("")
    log.info("ÖNERİLEN kıyas (0 getiri) altında, kendi Sharpe'ı pozitif mi:")
    for a, ok in sorted(onerilen_gecen.items()):
        log.info("  %-16s %s", a, "EVET" if ok else "HAYIR")

    # Grid-genelinde kaç nokta kendi Sharpe'ı pozitif (dört kombinasyonda da)
    grid_pozitif = 0
    grid_gecerli = 0
    for imza, grup in by_par.items():
        if len(grup) != len(seriler):
            continue
        srlar = [g["sonuc"]["sharpe"] for g in grup]
        if any(s is None for s in srlar):
            continue
        grid_gecerli += 1
        if all(s > 0 for s in srlar):
            grid_pozitif += 1
    log.info("")
    log.info("Izgara genelinde (dört kombinasyonda da geçerli %d nokta): "
             "%d'i dört kombinasyonun TAMAMINDA kendi Sharpe'ı pozitif (%%%.1f)",
             grid_gecerli, grid_pozitif,
             100 * grid_pozitif / grid_gecerli if grid_gecerli else 0.0)

    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "aday": ADAY_PAR,
        "funding_dahil": False,
        "kiyas_uygulandi": False,
        "aday_sonuc": aday_ozet,
        "aday_onerilen_kiyas_0_gecti": onerilen_gecen,
        "izgara_nokta_sayisi": len(izgara),
        "izgara_gecerli_nokta": grid_gecerli,
        "izgara_kendi_sharpe_pozitif_nokta": grid_pozitif,
        "toplam_deneme": ozet_defter["toplam_deneme"],
    }
    hedef = cfg.yol("olcumler") / "29_aile1_kisa_taraf.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False,
                                            indent=2, default=str).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Aile #1 kısa taraf — ham ölçüm, kıyas uygulanmadı",
        parametreler={"tam_config": cfg.ham, "aday": ADAY_PAR,
                      "komisyon_oran": KOMISYON, "kayma_bps": KAYMA_BPS},
        cikti=hedef))
    log.info("")
    log.info("Ham sonuç: %s", hedef)
    log.info("Journal: %s", journal)
    log.info("KIYAS KARARI BEKLENİYOR — sonraki adım kullanıcı onayı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
