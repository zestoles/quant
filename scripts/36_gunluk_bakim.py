"""Faz 5 günlük bakım zinciri — TEK KOMUT.

Sırayla çalıştırır, her adımın çıkışını olduğu gibi geçirir:

  1. veri indir   : scripts/09_veri_indir.py  --zaman-dilimi 1h 1d
                    (süzgeç ZORUNLU: süzgeçsiz koşsa hiç indirilmemiş
                     1m/5m arşivlerini indirmeye kalkardı)
  2. dönüştür     : scripts/11_parquet_donustur.py --zaman-dilimi 1h 1d
  3. döngü        : scripts/33_faz5_dongusu.py   (yeni barları işle)
  4. durum raporu : scripts/35_faz5_durumu.py    ("bot ne yapıyor?")

Her adım idempotenttir; biri başarısız olsa bile zincir SÜRER ve sonunda
hangi adımın düştüğü raporlanır — yarın tekrar koşmak kalanını telafi eder.

Zamanlanmış görev önerisi (TK-1): bu script günde 1-2 kez.
Görev kaydı sistem ayarı değişikliğidir — ONAY GEREKİR (DURUM.md §6);
istek üzerine kurulur, kendiliğinden kurulmaz.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\36_gunluk_bakim.py
    .venv\\Scripts\\python.exe scripts\\36_gunluk_bakim.py --cevrimdisi   # indirmesiz

Çıkış kodu 0 = tüm adımlar başarılı · 1 = en az bir adım düştü.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

PYTHON = sys.executable


def _adim(kok, etiket: str, args: list[str]) -> int:
    baslangic = time.time()
    # Zamanlanmış görev CWD'si System32'dir (2026-08-24'te yakalandı):
    # göreli script yolu orada bulunamaz → zincir sessizce çökerdi.
    # Bu yüzden script yolu MUTLAK hale getirilir ve cwd=kok verilir.
    tam_yol = str(Path(kok) / args[0])
    yazdirilan = [tam_yol, *args[1:]]
    print(f"\n{'=' * 70}\n>>> {etiket}\n    $ {PYTHON.rsplit(chr(92), 1)[-1]} "
          f"{' '.join(yazdirilan)}\n{'-' * 70}", flush=True)
    try:
        tamamlandi = subprocess.run(
            [PYTHON, tam_yol, *args[1:]], cwd=str(kok))
        kod = tamamlandi.returncode
    except Exception as e:                      # çocuk hiç başlamazsa bile
        print(f"HATA: çocuk süreç başlatılamadı: {e}")
        kod = 9
    sure = time.time() - baslangic
    print(f"<<< {etiket}: {'OK' if kod == 0 else f'HATA (kod {kod})'} "
          f"[{sure:.0f} sn]")
    return kod


def main() -> int:
    aparat = argparse.ArgumentParser(description="Faz 5 günlük bakım zinciri")
    aparat.add_argument("--cevrimdisi", action="store_true",
                        help="indirme/dönüştürme adımlarını atla (yalnızca döngü + rapor)")
    args = aparat.parse_args()

    from quant import config as konfig
    kok = konfig.KOK

    print("FAZ 5 GÜNLÜK BAKIM · " + time.strftime("%Y-%m-%d %H:%M:%S"))

    sonuclar: list[tuple[str, int]] = []
    if not args.cevrimdisi:
        sonuclar.append(("veri_indir", _adim(
            kok, "1/4 VERİ İNDİR (yalnızca 1h+1d)",
            ["scripts/09_veri_indir.py", "--zaman-dilimi", "1h", "1d"])))
        sonuclar.append(("parquet_donustur", _adim(
            kok, "2/4 PARQUET DÖNÜŞTÜR",
            ["scripts/11_parquet_donustur.py", "--zaman-dilimi", "1h", "1d"])))
        # Katalog türetilmiş veridir; kanonik parquet tazelendiği için her
        # bakımda yeniden kurulur (17 artık idempotent — bar klasörünü sıfırlar).
        sonuclar.append(("nautilus_katalog", _adim(
            kok, "2b/4 NAUTILUS KATALOĞU YENİLE",
            ["scripts/17_nautilus_katalog_yukle.py"])))
    sonuclar.append(("faz5_dongusu", _adim(
        kok, "3/4 FAZ 5 DÖNGÜSÜ", ["scripts/33_faz5_dongusu.py"])))
    sonuclar.append(("durum_raporu", _adim(
        kok, "4/4 DURUM RAPORU", ["scripts/35_faz5_durumu.py"])))
    sonuclar.append(("panel", _adim(
        kok, "5/4 HTML PANEL", ["scripts/38_faz5_panel.py"])))

    dusenler = [a for a, k in sonuclar if k != 0]
    print("\n" + "=" * 70)
    for ad, kod in sonuclar:
        print(f"  {'OK  ' if kod == 0 else 'HATA'}  {ad}")
    print("=" * 70)
    if dusenler:
        print(f"Düşen adımlar: {', '.join(dusenler)}")
        print("Endişe yok: her adım idempotent — zinciri yeniden koşmak kalanı tamamlar.")
        return 1
    print("Bakım tamam.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
