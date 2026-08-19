"""KABUL KRİTERİ — indirme kesintiye dayanıklı mı?

`docs/tasarim_kisitlari.md` **TK-1 madde 6**: ölmeye dayanıklılık iddia değil,
test edilir.

Bu test gerçek bir indirme sürecini **rastgele bir noktada öldürür**, yeniden
başlatır ve üç şeyi kanıtlar:

  1. **Veri bozulmadı** — her dosya diskte tam ve checksum'ı doğru.
  2. **Mükerrer iş yok** — ilk turda tamamlanan dosyalar İKİNCİ turda yeniden
     indirilmedi. Kanıt: manifestteki `indirildi_utc` damgası değişmedi.
  3. **Sonuç kesintisiz koşuyla AYNI** — kesintisiz indirilen bir kontrol
     kümesiyle bayt bayt karşılaştırılır.

Ayrıca sınanır:
  4. Artık `.part` dosyası kalmıyor.
  5. Mutabakat, elle bozulan bir dosyayı yakalıyor (manifest 'tamam' diyor ama
     disk uyuşmuyor).

Öldürme noktası rastgeledir ancak **tohum sabittir**, böylece test
tekrarlanabilir.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\10_indirme_kesinti_testi.py
Çıkış 0 = indirici kesintiye dayanıklı. Çıkış 1 = KULLANMA.
"""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

from quant import config as konfig
from quant import indirici as ind
from quant import is_listesi, logging_setup, provenance, sonda
from quant.dogrulama import Dogrulayici

SCRIPT_ADI = "10_indirme_kesinti_testi"

# Test kümesi: küçük ama gerçek dosyalar. 1h Binance spot BTCUSDT ~40 KB/ay.
TEST_IS_SAYISI = 14
TOHUM = 20260819

# Alt süreçte çalışacak indirici: ana süreç bunu bilerek öldürür.
ALT_SUREC = """
import sys, json
sys.path.insert(0, r"{src}")
from pathlib import Path
import logging
logging.basicConfig(level=logging.CRITICAL)
from quant import config as konfig, indirici as ind, is_listesi, sonda

cfg = konfig.yukle()
isler = is_listesi.binance_isleri(
    {{k["id"]: k for k in cfg.al("veri.kaynaklar")}}["binance"],
    Path(r"{ham}"), "{son_ay}", "{son_gun}", ["1h"])
isler = [i for i in isler if i.etiketler["piyasa"] == "spot"
         and i.etiketler["sembol"] == "BTCUSDT"
         and i.etiketler["birim"] == "aylik"][:{n}]

log = logging.getLogger("alt")
m = ind.Manifest(Path(r"{manifest}"))
o = sonda.oturum_olustur()
d = ind.Indirici(m, cfg["indirme"], o, log)
d.calistir(isler, ilerleme_her=1000)
"""


def _test_isleri(cfg, ham: Path, son_ay: str, son_gun: str):
    k = {x["id"]: x for x in cfg.al("veri.kaynaklar")}["binance"]
    isler = is_listesi.binance_isleri(k, ham, son_ay, son_gun, ["1h"])
    return [i for i in isler if i.etiketler["piyasa"] == "spot"
            and i.etiketler["sembol"] == "BTCUSDT"
            and i.etiketler["birim"] == "aylik"][:TEST_IS_SAYISI]


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    d = Dogrulayici("indirme_kesinti_dayanikliligi", log)
    rnd = random.Random(TOHUM)

    calisma = cfg.yol("olcumler") / "indirme_kesinti_testi"
    if calisma.exists():
        shutil.rmtree(calisma)
    kesintili = calisma / "kesintili"
    kontrol = calisma / "kontrol"
    kesintili.mkdir(parents=True)
    kontrol.mkdir(parents=True)

    son_ay = "2018-06"      # sabit, küçük ve değişmeyen bir aralık
    son_gun = "2018-06-01"
    isler_k = _test_isleri(cfg, kesintili, son_ay, son_gun)
    log.info("Test kümesi: %d dosya (Binance spot BTCUSDT 1h aylık)", len(isler_k))
    log.info("Öldürme tohumu: %d", TOHUM)

    # ---------------------------------------------------------------
    # A. KONTROL KOŞUSU — kesintisiz indirme
    # ---------------------------------------------------------------
    log.info("")
    log.info("--- A. Kontrol koşusu (kesintisiz) ---")
    isler_c = _test_isleri(cfg, kontrol, son_ay, son_gun)
    m_c = ind.Manifest(kontrol / "manifest.json")
    o = sonda.oturum_olustur()
    sayac_c = ind.Indirici(m_c, cfg["indirme"], o, log).calistir(
        isler_c, ilerleme_her=1000)
    o.close()
    m_c.kapat()
    d.esit("kontrol koşusu tüm dosyaları indirdi",
           sayac_c["indirilen"], len(isler_c),
           "kesintisiz koşuda her dosya bir kez indirilmeli")
    d.esit("kontrol koşusunda başarısız yok", sayac_c["basarisiz"], 0,
           "referans küme temiz olmalı")

    kontrol_ozet = {i.hedef.name: provenance.sha256_dosya(i.hedef)
                    for i in isler_c if i.hedef.is_file()}
    d.esit("kontrol dosya sayısı", len(kontrol_ozet), len(isler_c),
           "hepsi diskte olmalı")

    # ---------------------------------------------------------------
    # B. KESİNTİLİ KOŞU — rastgele noktada öldür
    # ---------------------------------------------------------------
    log.info("")
    log.info("--- B. Kesintili koşu ---")
    manifest_yolu = kesintili / "manifest.json"
    kod = ALT_SUREC.format(src=str(konfig.KOK / "src"), ham=str(kesintili),
                           son_ay=son_ay, son_gun=son_gun, n=TEST_IS_SAYISI,
                           manifest=str(manifest_yolu))

    tur = 0
    oldurme_noktalari = []
    while True:
        tur += 1
        p = subprocess.Popen([sys.executable, "-c", kod],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Rastgele bir noktada öldür: 0.8–3.0 sn arası
        bekle = rnd.uniform(0.8, 3.0)
        time.sleep(bekle)
        if p.poll() is None:
            p.kill()
            p.wait(timeout=10)
            oldurme_noktalari.append(round(bekle, 2))
            log.info("  tur %d: %.2f sn sonra ÖLDÜRÜLDÜ", tur, bekle)
        else:
            log.info("  tur %d: süreç kendi bitti (%.2f sn)", tur, bekle)
            break
        if tur >= 12:
            log.warning("  12 turda bitmedi, son turu kesintisiz tamamla")
            p2 = subprocess.Popen([sys.executable, "-c", kod],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            p2.wait(timeout=300)
            break

    d.sifirdan_buyuk("en az bir kez gerçekten öldürüldü", oldurme_noktalari,
                     "test anlamlı olması için süreç gerçekten kesilmeli")
    log.info("  toplam %d tur, %d öldürme: %s", tur, len(oldurme_noktalari),
             oldurme_noktalari)

    # ---------------------------------------------------------------
    # C. DOĞRULAMA
    # ---------------------------------------------------------------
    log.info("")
    log.info("--- C. Doğrulama ---")
    man = json.loads(manifest_yolu.read_text(encoding="utf-8"))
    kayitlar = man["kayitlar"]

    tamam = [a for a, k in kayitlar.items() if k.get("durum") == "tamam"]
    d.esit("tüm dosyalar tamamlandı", len(tamam), len(isler_k),
           "kesintilere rağmen hepsi indirilmiş olmalı")

    # 1. Veri bozulmadı — checksum
    bozuk = []
    for i in isler_k:
        if not i.hedef.is_file():
            bozuk.append((i.hedef.name, "dosya yok"))
            continue
        k = kayitlar.get(i.anahtar, {})
        dv = k.get("dogrulama", {})
        if dv.get("yontem") and dv.get("ozet"):
            gercek = provenance.sha256_dosya(i.hedef) if dv["yontem"] == "sha256" \
                else None
            if gercek and gercek != dv["ozet"]:
                bozuk.append((i.hedef.name, "diskteki özet manifesttekiyle uyuşmuyor"))
        if not dv.get("dogrulandi"):
            bozuk.append((i.hedef.name, "checksum doğrulanmamış"))
    d.esit("bozuk/doğrulanmamış dosya yok", len(bozuk), 0,
           f"kesinti sonrası bütünlük bozulmamalı; bulunan: {bozuk[:3]}")

    # 2. Sonuç kontrol koşusuyla AYNI
    kesintili_ozet = {i.hedef.name: provenance.sha256_dosya(i.hedef)
                      for i in isler_k if i.hedef.is_file()}
    d.esit("dosya kümeleri aynı", sorted(kesintili_ozet), sorted(kontrol_ozet),
           "kesintili koşu kontrol koşusuyla aynı dosyaları üretmeli")
    farkli = [ad for ad in kontrol_ozet
              if kesintili_ozet.get(ad) != kontrol_ozet[ad]]
    d.esit("içerikler bayt bayt aynı", len(farkli), 0,
           f"kesinti içeriği değiştirmemeli; farklı: {farkli[:3]}")

    # 3. Artık .part yok
    part = list(kesintili.rglob("*.part"))
    d.esit("artık .part dosyası yok", len(part), 0,
           f"yarım dosya bırakılmamalı; bulunan: {[p.name for p in part][:3]}")

    # 4. MÜKERRER İŞ YOK — indirme damgaları korunuyor mu
    damgalar_once = {a: kayitlar[a].get("indirildi_utc") for a in tamam}
    log.info("  mükerrer iş kontrolü: indirici yeniden çalıştırılıyor...")
    m2 = ind.Manifest(manifest_yolu)
    o2 = sonda.oturum_olustur()
    sayac2 = ind.Indirici(m2, cfg["indirme"], o2, log).calistir(
        isler_k, ilerleme_her=1000)
    o2.close()
    m2.kapat()
    d.esit("yeniden çalıştırmada hiç indirme yok", sayac2["indirilen"], 0,
           "tamamlanmış dosyalar bir daha indirilmemeli — MÜKERRER İŞ YOK")
    d.esit("hepsi atlandı", sayac2["atlanan"], len(isler_k),
           "her iş 'zaten tamam' diye atlanmalı")

    man2 = json.loads(manifest_yolu.read_text(encoding="utf-8"))
    degisen = [a for a in tamam
               if man2["kayitlar"][a].get("indirildi_utc") != damgalar_once[a]]
    d.esit("indirme damgaları değişmedi", len(degisen), 0,
           "damga değiştiyse dosya yeniden indirilmiş demektir")

    # 5. Mutabakat bozulmayı yakalıyor mu
    log.info("  mutabakat kontrolü: bir dosya bilerek bozuluyor...")
    kurban = isler_k[len(isler_k) // 2]
    with open(kurban.hedef, "ab") as f:
        f.write(b"BOZUK")
    m3 = ind.Manifest(manifest_yolu)
    mut = m3.mutabakat(isler_k, log)
    d.dogru("mutabakat boyut uyuşmazlığını yakaladı",
            kurban.anahtar in mut["duzeltilen"],
            "manifest 'tamam' diyor ama disk farklı — sessizce kabul edilmemeli")

    # ve yeniden indirilip düzeltilmeli
    o3 = sonda.oturum_olustur()
    sayac3 = ind.Indirici(m3, cfg["indirme"], o3, log).calistir(
        isler_k, ilerleme_her=1000)
    o3.close()
    m3.kapat()
    d.esit("bozuk dosya yeniden indirildi", sayac3["indirilen"], 1,
           "mutabakatta işaretlenen tek dosya yeniden indirilmeli")
    d.esit("düzeltilen dosya kontrolle aynı",
           provenance.sha256_dosya(kurban.hedef), kontrol_ozet[kurban.hedef.name],
           "yeniden indirme doğru içeriği geri getirmeli")

    # ---------------------------------------------------------------
    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kural": "TK-1 madde 6 — ölmeye dayanıklılık test edilir",
        "test_is_sayisi": len(isler_k),
        "tohum": TOHUM,
        "tur_sayisi": tur,
        "oldurme_noktalari_saniye": oldurme_noktalari,
        "kontrol_kosusu_sayac": sayac_c,
        "yeniden_calistirma_sayac": sayac2,
        "mutabakat_sonrasi_sayac": sayac3,
        **d.ozet(),
    }
    hedef = cfg.yol("olcumler") / "10_indirme_kesinti_testi.json"
    provenance.atomik_yaz(hedef, json.dumps(ozet, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="İndirme kesinti dayanıklılığı kabul testi",
        parametreler={"test_is_sayisi": len(isler_k), "tohum": TOHUM,
                      "tam_config": cfg.ham}, cikti=hedef))

    log.info("")
    log.info("=" * 78)
    log.info("SONUÇ: %d/%d · %d turda %d öldürme",
             d.gecen, d.toplam, tur, len(oldurme_noktalari))
    if d.hepsi_gecti:
        log.info("KABUL KRİTERİ SAĞLANDI — indirici kesintiye dayanıklı.")
    else:
        log.error("KABUL KRİTERİ SAĞLANMADI — bu indiriciyle veri çekme.")
    log.info("Ham sonuç: %s", hedef)
    return 0 if d.hepsi_gecti else 1


if __name__ == "__main__":
    raise SystemExit(main())
