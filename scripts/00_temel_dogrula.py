"""Adım 1 doğrulaması — temel gerçekten çalışıyor mu?

Kendi çıktına güvenme kuralı gereği, bu script altyapının iddia ettiği şeyleri
fiilen dener ve sonucu measurements/ altına yazar:

  1. Yapılandırma okunuyor mu, tüm yollar oluşuyor mu
  2. Loglama hem konsola hem dosyaya yazıyor mu, zaman damgaları UTC mi
  3. Künye (provenance) dosyası üretiliyor mu, içinde config kopyası var mı
  4. Atomik yazma yarım dosya bırakıyor mu
  5. JSONL kaydedici: alt süreç ÖLDÜRÜLDÜĞÜNDE yazılmış satırlar duruyor mu,
     yeniden başlatınca kaldığı yerden ekliyor mu   <-- kabul kriteri #2

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\00_temel_dogrula.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from quant import config as konfig
from quant import kayit, logging_setup, provenance

SCRIPT_ADI = "00_temel_dogrula"

# Alt süreçte çalıştırılacak yazıcı: sonsuza dek JSONL'e satır ekler.
# Ana süreç bunu bilerek öldürür ve dosyanın bütünlüğünü kontrol eder.
YAZICI_KODU = """
import sys, time
sys.path.insert(0, r"{src}")
from quant.kayit import JsonlKaydedici
k = JsonlKaydedici(r"{yol}")
i = 0
while True:
    i += 1
    k.yaz({{"tur": i, "t": time.time()}})
    time.sleep(0.02)
"""


def _sonuc(ad: str, gecti: bool, detay: str) -> dict:
    return {"kontrol": ad, "gecti": gecti, "detay": detay}


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    sonuclar: list[dict] = []

    # --- 1. Yapılandırma ve yollar ---------------------------------------
    beklenen_yollar = list(cfg["yollar"].keys())
    olusan = {ad: cfg.yol(ad) for ad in beklenen_yollar}
    hepsi_var = all(p.is_dir() for p in olusan.values())
    sonuclar.append(_sonuc(
        "yapilandirma_ve_yollar",
        hepsi_var,
        f"{len(olusan)} yol çözüldü ve oluşturuldu: "
        + ", ".join(f"{a}={p}" for a, p in olusan.items()),
    ))
    log.info("Yol kontrolü: %s", "GEÇTİ" if hepsi_var else "KALDI")

    # --- 2. Loglama dosyaya yazıyor mu, UTC mi ---------------------------
    log_dosyasi = cfg.yol("loglar") / f"{SCRIPT_ADI}.log"
    imza = f"log-dosya-testi-{time.time_ns()}"
    log.info(imza)
    for h in __import__("logging").getLogger().handlers:
        h.flush()
    log_metni = log_dosyasi.read_text(encoding="utf-8") if log_dosyasi.is_file() else ""
    log_yaziyor = imza in log_metni
    # Log satırındaki saat gerçekten UTC mi: az önce yazılan satırın saatini
    # şu anki UTC saatiyle karşılaştır (en fazla birkaç saniye fark olmalı).
    utc_tutarli = False
    for satir in reversed(log_metni.splitlines()):
        if imza in satir:
            damga = satir.split(" | ")[0].rstrip("Z")
            try:
                t = datetime.strptime(damga, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
                fark = abs((datetime.now(timezone.utc) - t).total_seconds())
                utc_tutarli = fark < 120
            except ValueError:
                utc_tutarli = False
            break
    sonuclar.append(_sonuc(
        "loglama_dosyaya_ve_utc",
        log_yaziyor and utc_tutarli,
        f"dosyaya yazdı={log_yaziyor}, zaman damgası UTC ile tutarlı={utc_tutarli}, "
        f"dosya={log_dosyasi}",
    ))
    log.info("Loglama kontrolü: %s", "GEÇTİ" if (log_yaziyor and utc_tutarli) else "KALDI")

    # --- 3. Künye üretimi ------------------------------------------------
    olcum_klasoru = cfg.yol("olcumler")
    ornek_cikti = olcum_klasoru / "00_temel_dogrula_ornek.txt"
    provenance.atomik_yaz(ornek_cikti, b"kunye testi\n")
    k = provenance.kunye(
        script=SCRIPT_ADI,
        aciklama="Temel doğrulama örnek çıktısı",
        parametreler={"tam_config": cfg.ham},
        cikti=ornek_cikti,
    )
    meta_yolu = provenance.kunye_yaz(ornek_cikti, k)
    meta = json.loads(meta_yolu.read_text(encoding="utf-8"))
    kunye_tam = (
        "parametreler" in meta
        and "tam_config" in meta["parametreler"]
        and meta.get("cikti", {}).get("sha256")
        and "git" in meta
        and "uretildi_utc" in meta
    )
    sonuclar.append(_sonuc(
        "kunye_uretimi",
        bool(kunye_tam),
        f"meta dosyası={meta_yolu.name}, git.mevcut={meta['git'].get('mevcut')}, "
        f"config kopyası gömülü={'tam_config' in meta.get('parametreler', {})}",
    ))
    log.info("Künye kontrolü: %s", "GEÇTİ" if kunye_tam else "KALDI")

    # --- 4. Atomik yazma -------------------------------------------------
    with tempfile.TemporaryDirectory() as td:
        hedef = Path(td) / "atomik.bin"
        provenance.atomik_yaz(hedef, b"a" * 1000)
        provenance.atomik_yaz(hedef, b"b" * 2000)
        artik_tmp = list(Path(td).glob("*.tmp"))
        atomik_ok = hedef.read_bytes() == b"b" * 2000 and not artik_tmp
    sonuclar.append(_sonuc(
        "atomik_yazma",
        atomik_ok,
        f"üzerine yazma tam gerçekleşti, geride .tmp kalmadı (artık={len(artik_tmp)})",
    ))
    log.info("Atomik yazma kontrolü: %s", "GEÇTİ" if atomik_ok else "KALDI")

    # --- 5. Süreç öldürme / yeniden başlatma dayanıklılığı ---------------
    # KABUL KRİTERİ #2'nin fiili testi.
    jsonl_yolu = olcum_klasoru / "00_temel_dogrula_kill_testi.jsonl"
    if jsonl_yolu.exists():
        jsonl_yolu.unlink()

    src_dizini = str(konfig.KOK / "src")
    kod = YAZICI_KODU.format(src=src_dizini, yol=str(jsonl_yolu))

    turlar = []
    for tur_no in (1, 2):
        p = subprocess.Popen([sys.executable, "-c", kod])
        time.sleep(2.0)
        p.kill()          # SIGKILL karşılığı: temizlik yapma şansı YOK
        p.wait(timeout=10)
        satirlar = list(kayit.oku(jsonl_yolu))
        bozuk = [s for s in satirlar if s.get("_bozuk_satir")]
        turlar.append({
            "tur": tur_no,
            "oldurme_sonrasi_satir": len(satirlar),
            "bozuk_satir": len(bozuk),
            "oturum_sayisi": len({s.get("oturum_id") for s in satirlar if "oturum_id" in s}),
        })
        log.info("Kill testi turu %d: %s", tur_no, turlar[-1])

    # Beklenen: 2. tur 1. turun satırlarını korumuş, üstüne eklemiş,
    # hiç bozuk satır yok, iki ayrı oturum kimliği görünüyor.
    kill_ok = (
        turlar[0]["oldurme_sonrasi_satir"] > 0
        and turlar[1]["oldurme_sonrasi_satir"] > turlar[0]["oldurme_sonrasi_satir"]
        and turlar[0]["bozuk_satir"] == 0
        and turlar[1]["bozuk_satir"] == 0
        and turlar[1]["oturum_sayisi"] == 2
    )
    sonuclar.append(_sonuc(
        "surec_oldurme_dayanikliligi",
        kill_ok,
        f"tur1={turlar[0]}, tur2={turlar[1]} · "
        "beklenen: satırlar korunur, üstüne eklenir, bozuk satır yok, 2 oturum",
    ))
    log.info("Kill dayanıklılığı: %s", "GEÇTİ" if kill_ok else "KALDI")

    # --- Sonuçları yaz ---------------------------------------------------
    gecen = sum(1 for s in sonuclar if s["gecti"])
    ozet = {
        "calistirildi_utc": provenance.simdi_utc(),
        "toplam_kontrol": len(sonuclar),
        "gecen": gecen,
        "kalan": len(sonuclar) - gecen,
        "sonuclar": sonuclar,
        "kill_testi_ayrinti": turlar,
    }
    sonuc_dosyasi = olcum_klasoru / "00_temel_dogrula_sonuc.json"
    provenance.atomik_yaz(
        sonuc_dosyasi,
        json.dumps(ozet, ensure_ascii=False, indent=2).encode("utf-8"),
    )
    provenance.kunye_yaz(
        sonuc_dosyasi,
        provenance.kunye(
            script=SCRIPT_ADI,
            aciklama="Adım 1 temel doğrulama sonuçları",
            parametreler={"tam_config": cfg.ham},
            cikti=sonuc_dosyasi,
        ),
    )

    log.info("=" * 70)
    for s in sonuclar:
        log.info("%-32s %s", s["kontrol"], "GEÇTİ" if s["gecti"] else "*** KALDI ***")
    log.info("=" * 70)
    log.info("Sonuç dosyası: %s", sonuc_dosyasi)

    return 0 if gecen == len(sonuclar) else 1


if __name__ == "__main__":
    raise SystemExit(main())
