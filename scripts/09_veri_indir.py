"""ADIM 3 — Toplu arşiv indirme.

`docs/tasarim_kisitlari.md` **TK-1** gereği her an öldürülebileceği varsayımıyla
çalışır: manifest her dosyadan sonra diske yazılır, indirme `.part` üzerinden
yapılır, başlangıçta mutabakat yapılır ve tamamlanmış iş tekrarlanmaz.

ÖNCELİK: 1h ve 1d önce indirilir (araştırma onlarla başlayacak), 1m ve 5m
sonra. `--zaman-dilimi` ile açıkça da seçilebilir.

Çalıştırma:
    # önce 1h + 1d
    .venv\\Scripts\\python.exe scripts\\09_veri_indir.py --zaman-dilimi 1h 1d
    # sonra kalanlar
    .venv\\Scripts\\python.exe scripts\\09_veri_indir.py
    # yalnızca bir kaynak
    .venv\\Scripts\\python.exe scripts\\09_veri_indir.py --kaynak binance
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

from quant import config as konfig
from quant import indirici as ind
from quant import is_listesi, logging_setup, provenance, sonda

SCRIPT_ADI = "09_veri_indir"

# Aylık arşivin kapsadığı son ay ve günlük dosyaların kapsadığı son gün.
# Binance aylık arşivi ayın ilk pazartesisi yayınlıyor; bu yüzden içinde
# bulunulan aydan bir önceki ay güvenli sınırdır.
def _sinirlar() -> tuple[str, str]:
    bugun = date.today()
    ilk = bugun.replace(day=1)
    son_ay = (ilk - timedelta(days=1)).strftime("%Y-%m")
    son_gun = (bugun - timedelta(days=2)).isoformat()   # dünkü dosya henüz olmayabilir
    return son_ay, son_gun


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", nargs="*", default=None,
                    help="binance kucoin gateio (varsayılan: hepsi)")
    ap.add_argument("--zaman-dilimi", nargs="*", default=None,
                    help="1h 1d 5m 1m (varsayılan: config'deki hepsi)")
    ap.add_argument("--sinir", type=int, default=None,
                    help="yalnızca ilk N iş (deneme amaçlı)")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    son_ay, son_gun = _sinirlar()

    isler = is_listesi.tum_isler(cfg, son_ay, son_gun,
                                 kaynak_suzgeci=args.kaynak,
                                 zd_suzgeci=args.zaman_dilimi)
    if args.sinir:
        isler = isler[:args.sinir]

    log.info("=" * 78)
    log.info("İNDİRME · %d iş", len(isler))
    log.info("Aylık arşiv son ayı: %s · günlük dosya son günü: %s", son_ay, son_gun)
    log.info("Kaynak süzgeci: %s · zaman dilimi süzgeci: %s",
             args.kaynak or "hepsi", args.zaman_dilimi or "hepsi")
    log.info("TK-1: süreç her an ölebilir; manifest her dosyadan sonra yazılır.")
    log.info("=" * 78)

    dagilim: dict[str, int] = {}
    for i in isler:
        a = f"{i.etiketler['kaynak']}|{i.etiketler['zaman_dilimi']}"
        dagilim[a] = dagilim.get(a, 0) + 1
    for a in sorted(dagilim):
        log.info("  %-18s %6d dosya", a, dagilim[a])

    manifest_yolu = cfg.yol("ham_veri") / "manifest.json"
    manifest = ind.Manifest(manifest_yolu)
    log.info("Manifest: %s (%d mevcut kayıt)", manifest_yolu, len(manifest.kayitlar))

    mut = manifest.mutabakat(isler, log)

    oturum = sonda.oturum_olustur()
    indirici = ind.Indirici(manifest, cfg["indirme"], oturum, log)

    try:
        sayac = indirici.calistir(isler)
    except KeyboardInterrupt:
        log.warning("Kullanıcı durdurdu; manifest kaydedildi, kaldığı yerden devam eder.")
        manifest.kapat()
        return 130
    finally:
        manifest.kapat()
        oturum.close()

    tamam = sum(1 for k in manifest.kayitlar.values() if k.get("durum") == "tamam")
    # Yalnızca GÜNCEL iş listesindeki anahtarların başarısızlığı çıkış kodunu
    # belirler. Manifest, geçmiş kampanyaların kayıtlarını da taşır (örn. S21
    # öncesi yanlış başlangıçtan denenen XRPUSDT 2017 ayları; kaynaktan
    # kaldırılmış FTTUSDT ayları) — bu anahtarlar artık üretilmiyor, sonsuza
    # dek "başarısız" kalmaları bu koşuyu kirletmemeli (K1: sayılır ama
    # ayrıştırılır).
    guncel = {i.anahtar for i in isler}
    basarisiz = [a for a, k in manifest.kayitlar.items()
                 if k.get("durum") == "basarisiz" and a in guncel]
    eski_kalinti = sum(1 for a, k in manifest.kayitlar.items()
                       if k.get("durum") == "basarisiz" and a not in guncel)
    dogrulanan = sum(1 for k in manifest.kayitlar.values()
                     if k.get("dogrulama", {}).get("dogrulandi"))
    dogrulanmayan = tamam - dogrulanan

    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "is_sayisi": len(isler),
        "mutabakat": mut,
        "sayac": sayac,
        "manifest_tamam": tamam,
        "checksum_dogrulanan": dogrulanan,
        "checksum_dogrulanmayan": dogrulanmayan,
        "basarisiz_anahtarlar": basarisiz[:200],
        "basarisiz_sayisi": len(basarisiz),
        "eski_kalinti_basarisiz": eski_kalinti,
        "son_ay": son_ay, "son_gun": son_gun,
    }
    hedef = cfg.yol("olcumler") / "09_indirme_ozeti.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Toplu arşiv indirme özeti",
        parametreler={"kaynak": args.kaynak, "zaman_dilimi": args.zaman_dilimi,
                      "son_ay": son_ay, "son_gun": son_gun, "tam_config": cfg.ham},
        cikti=hedef))

    log.info("=" * 78)
    log.info("indirilen=%d atlanan=%d başarısız=%d yeniden_denenen=%d · %.1f MB",
             sayac["indirilen"], sayac["atlanan"], sayac["basarisiz"],
             sayac["yeniden_denenen"], sayac["bayt"] / 1024 / 1024)
    log.info("manifest 'tamam' = %d · checksum doğrulanan = %d · "
             "checksum SUNULMAYAN = %d", tamam, dogrulanan, dogrulanmayan)
    if basarisiz:
        log.error("BAŞARISIZ %d dosya (güncel iş listesi). İlk 5: %s",
                  len(basarisiz), basarisiz[:5])
    log.info("Emekli anahtar kalıntısı (güncel listede yok, sayılmaz): %d",
             eski_kalinti)
    log.info("Özet: %s", hedef)
    return 0 if not basarisiz else 1


if __name__ == "__main__":
    raise SystemExit(main())
