"""Sonda bekçisi — ölçüm sürecinin canlı ve SAĞLIKLI olmasını sağlar.

Zamanlanmış görevle saatte bir çalışır (TK-1: makine medyan saatlerde
ölüyor; bu görev öldüğünde geri kaldırır). Karar mantığı:

  1. Pencere dolduysa            → hiçbir şey yapma (sonda zaten çıkmıştır).
  2. PID dosyasındaki süreç      → SADECE görüntü adı `python.exe` ise sonda
    canlı bir python VE son kayıt   sayılır. Bayat bir PID dosyası işletim
    90 dakikadan yeniyse →          sistemi tarafından başka bir sürece
    hiçbir şey yapma.               (PID YENİDEN KULLANILABİLİR — 2026-08-22
                                    bulunmuştur: pid dosyasındaki numara
                                    OpenCode.exe'ye aitti. Kör kill YASAK.)
  3. Aksi hâlde                  → bayat/eski süreci (python ise) öldür,
                                    sonda'yı AYNI pencerede yeniden başlat
                                    (--yeniden-basla DEĞİL; özgün bitiş
                                    korunur), yeni PID'i yaz.

Çıkış kodu: 0 = sorun yok veya onarıldı · 2 = onarılamadı.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from quant import config as konfig

MAKS_KAYIT_YASI_DAKIKA = 90


def _pid_sureci(pid: int) -> str | None:
    """PID'in görüntü adı — PENCERESİZ (tasklist konsol açıyordu)."""
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return None


def _son_kayit_yasi_dakika(yol: Path) -> float | None:
    if not yol.is_file():
        return None
    son_satir = ""
    with open(yol, "r", encoding="utf-8", errors="ignore") as f:
        for son_satir in f:
            pass
    try:
        kayit = json.loads(son_satir.strip())
        zaman = kayit["zaman_utc"]
    except Exception:
        return None
    sonra = datetime.strptime(zaman, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - sonra).total_seconds() / 60


def _panel_calisiyor_mu() -> bool:
    """Panel sunucusu 127.0.0.1:8765'te dinliyor mu? (yeniden başlatma sonrası
    panel kalıyordu — artık bekçi onu da ayağa kaldırır)."""
    import socket
    s = socket.socket()
    s.settimeout(1.5)
    try:
        return s.connect_ex(("127.0.0.1", 8765)) == 0
    finally:
        s.close()


def _panel_esitle(cfg) -> None:
    if _panel_calisiyor_mu():
        return
    print("ONARIM: panel sunucusu kapalı → yeniden başlatılıyor")
    subprocess.Popen(
        [str(cfg.kok / ".venv" / "Scripts" / "pythonw.exe"),
         "scripts/41_faz5_panel_sunucu.py"],
        cwd=str(cfg.kok),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def main() -> int:
    cfg = konfig.yukle()
    _panel_esitle(cfg)            # ölçüm penceresinden bağımsız — her zaman
    olcum = cfg.yol("olcumler")
    durum_yolu = olcum / "03_dayaniklilik_durum.json"
    if not durum_yolu.is_file():
        print("durum yok — sonda hiç kurulmamış; dokunma")
        return 0
    d = json.loads(durum_yolu.read_text(encoding="utf-8"))
    bitis = datetime.strptime(d["planlanan_bitis_utc"],
                              "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    simdi = datetime.now(timezone.utc)
    if simdi >= bitis:
        print(f"pencere dolu ({d['planlanan_bitis_utc']}) — işlem yok")
        return 0

    pid_yolu = cfg.kok / "logs" / "03_pid.txt"
    pid = int(pid_yolu.read_text(encoding="ascii", errors="ignore").strip() or 0)
    goruntu = _pid_sureci(pid) if pid else None
    yas = _son_kayit_yasi_dakika(olcum / "03_dayaniklilik_sondalar.jsonl")

    saglikli = (goruntu == "python.exe"
                and yas is not None and yas < MAKS_KAYIT_YASI_DAKIKA)
    if saglikli:
        print(f"sonda sağlıklı (pid={pid}, son kayıt {yas:.0f} dk önce)")
        return 0

    print(f"ONARIM: pid={pid} görüntü={goruntu!r} kayıt yaşı="
          f"{f'{yas:.0f} dk' if yas is not None else 'yok'}")

    # Sadece gerçekten python olan bayat süreci öldür (PID yeniden kullanımı!
    if goruntu == "python.exe":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                       capture_output=True, timeout=30)

    p = subprocess.Popen(
        [str(cfg.kok / ".venv" / "Scripts" / "python.exe"),
         "scripts/03_dayaniklilik_sondasi.py"],
        cwd=str(cfg.kok),
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    pid_yolu.parent.mkdir(parents=True, exist_ok=True)
    pid_yolu.write_text(str(p.pid), encoding="ascii")
    print(f"yeni sonda başlatıldı: pid={p.pid} "
          f"(pencere bitişi korunuyor: {d['planlanan_bitis_utc']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
