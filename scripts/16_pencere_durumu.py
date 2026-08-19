"""72 saatlik dayanıklılık ölçüm penceresi doldu mu?

Tek komutluk durum kontrolü. Hangi oturumda olursak olalım, ölçümün nerede
olduğunu ve ne yapılması gerektiğini söyler.

Pencere dolduğunda verilecek karar `docs/DURUM.md` §6'da kayıtlı: sonda
Windows zamanlanmış görevine geçirilecek. Gerekçe TK-1 — kalıcı sistem de bu
makinede otomatik ayağa kalkmak zorunda; bu bir ölçüm kolaylığı değil, tasarım
gereksinimidir.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\16_pencere_durumu.py

Çıkış kodu 0 = pencere DOLDU (karar zamanı) · 1 = sürüyor · 2 = durum okunamadı
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from quant import config as konfig
from quant import kayit


def _sonda_calisiyor_mu(pid_dosyasi: Path) -> tuple[bool, str | None]:
    if not pid_dosyasi.is_file():
        return False, None
    pid = pid_dosyasi.read_text(encoding="ascii", errors="ignore").strip()
    if not pid.isdigit():
        return False, pid or None
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"],
                           capture_output=True, timeout=30)
        return (pid.encode() in r.stdout), pid
    except Exception:
        return False, pid


def main() -> int:
    cfg = konfig.yukle()
    olcum = cfg.yol("olcumler")
    durum_yolu = olcum / "03_dayaniklilik_durum.json"
    if not durum_yolu.is_file():
        print("Ölçüm durum dosyası yok — sonda hiç çalışmamış.")
        return 2

    d = json.loads(durum_yolu.read_text(encoding="utf-8"))
    bas = datetime.strptime(d["planlanan_baslangic_utc"],
                            "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    bit = datetime.strptime(d["planlanan_bitis_utc"],
                            "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    simdi = datetime.now(timezone.utc)
    doldu = simdi >= bit
    kalan = (bit - simdi).total_seconds() / 3600

    sonda_yolu = olcum / "03_dayaniklilik_sondalar.jsonl"
    satirlar = [s for s in kayit.oku(sonda_yolu)
                if not s.get("_bozuk_satir")] if sonda_yolu.is_file() else []
    zamanlar = sorted(s["zaman_utc"] for s in satirlar if "zaman_utc" in s)

    olay_yolu = olcum / "03_dayaniklilik_olaylar.jsonl"
    olaylar = [o for o in kayit.oku(olay_yolu)
               if not o.get("_bozuk_satir")] if olay_yolu.is_file() else []
    kesintiler = [o for o in olaylar if o.get("olay") == "kesinti_bitti"]

    calisiyor, pid = _sonda_calisiyor_mu(cfg.yol("loglar") / "03_pid.txt")

    print("=" * 70)
    print("72 SAATLİK DAYANIKLILIK ÖLÇÜM PENCERESİ")
    print("=" * 70)
    print(f"  başlangıç      : {d['planlanan_baslangic_utc']}")
    print(f"  planlanan bitiş: {d['planlanan_bitis_utc']}")
    print(f"  şu an          : {simdi.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    print(f"  DURUM          : {'DOLDU' if doldu else f'sürüyor — {kalan:.1f} saat kaldı'}")
    print()
    print(f"  sonda süreci   : {'ÇALIŞIYOR (PID ' + str(pid) + ')' if calisiyor else 'ÇALIŞMIYOR'}")
    print(f"  sonda oturumu  : {len(d.get('oturumlar', []))}")
    print(f"  kayıt satırı   : {len(satirlar):,}")
    if zamanlar:
        print(f"  ilk / son kayıt: {zamanlar[0]} / {zamanlar[-1]}")
    print(f"  ağ kesintisi   : {len(kesintiler)} adet")
    for o in kesintiler[:6]:
        print(f"      {o.get('baslangic_utc')} → {o.get('bitis_utc')}  "
              f"{o.get('sure_saniye')} sn")
    print()

    if doldu:
        print("  KARAR ZAMANI (docs/DURUM.md §6):")
        print("    Sonda Windows zamanlanmış görevine geçirilecek.")
        print("    Gerekçe TK-1 — kalıcı sistem de bu makinede otomatik ayağa")
        print("    kalkmak zorunda; bu bir ölçüm kolaylığı değil, tasarım")
        print("    gereksinimidir. Sistem ayarı değiştiğinden ONAY GEREKİR.")
        print()
        print("    Ölçüm raporunu güncellemek için:")
        print("      .venv\\Scripts\\python.exe scripts\\07_kesinti_adli_analiz.py")
    elif not calisiyor:
        print("  SONDA ÇALIŞMIYOR — pencere sürerken ölçüm kaydedilmiyor.")
        print("    Başlatmak için:")
        print("      .venv\\Scripts\\python.exe scripts\\03_dayaniklilik_sondasi.py")
        print("    (kaldığı yerden devam eder, veri kaybolmaz)")
    print("=" * 70)
    return 0 if doldu else 1


if __name__ == "__main__":
    raise SystemExit(main())
