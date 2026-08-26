"""V2 — Zamanlanmış görevler için sessiz başlatıcı.

Sorun
-----
Görevler `python.exe <script>` olarak kayıtlıydı ve kullanıcının oturumunda
(`LogonType: Interactive`) koştuğu için her tetiklemede ekranda **konsol
penceresi açılıp kapanıyordu** — saatte birkaç kez.

Çözüm iki katmanlı:

1. Görevler `pythonw.exe` ile koşar — konsol penceresi hiç ayrılmaz.
2. Görev asıl (principal) tipi `S4U` yapılır — oturum açık olsun olmasın
   arka planda, etkileşimsiz oturumda koşar.

`pythonw.exe`'nin bedeli: `stdout`/`stderr` hiçbir yere gitmez. Yakalanmayan
bir traceback sessizce kaybolurdu — bu projede tam olarak yasak olan şey (K1).
Bu başlatıcı o bedeli ödemez: çıktıyı görev başına bir log dosyasına yazar,
yakalanmayan istisnayı da log'a düşürüp doğru çıkış kodunu döndürür.

Kullanım:
    pythonw.exe 111_sessiz.py <hedef_script.py> [argümanlar...]
"""

from __future__ import annotations

import io
import os
import runpy
import sys
import traceback
from datetime import datetime, timezone

KOK = r"C:\quant"
LOG_DIZIN = os.path.join(KOK, "logs", "gorevler")
MAKS_BAYT = 2_000_000          # ~2 MB sonrası döndür

# --- alt süreçler de sessiz olsun ------------------------------------------
# `pythonw` yalnızca BU süreci penceresiz yapar. Görevlerin çoğu alt süreç
# başlatıyor: Python çocukları `sys.executable` (yani pythonw) ile açıldığı
# için zaten sessiz, ama `schtasks` / `taskkill` / `tasklist` / `sc.exe` /
# `powershell` KONSOL uygulamalarıdır ve pencere açarlar. Günlük bakım zinciri
# (71) bunların onlarcasını çağırıyor.
#
# Bu yüzden `Popen` varsayılanına CREATE_NO_WINDOW eklenir. Yama yalnızca bu
# başlatıcı altında etkilidir; scriptler elle çalıştırıldığında davranış
# değişmez. Bilerek konsol isteyen çağrılar (CREATE_NEW_CONSOLE /
# DETACHED_PROCESS) dokunulmadan bırakılır — aksi halde bayraklar çakışır.
_CREATE_NO_WINDOW = 0x0800_0000
_CREATE_NEW_CONSOLE = 0x0000_0010
_DETACHED_PROCESS = 0x0000_0008

if os.name == "nt":                                  # pragma: no cover
    import subprocess as _sp

    _asil_init = _sp.Popen.__init__

    def _sessiz_init(self, *a, **kw):
        bayrak = kw.get("creationflags", 0)
        if not bayrak & (_CREATE_NEW_CONSOLE | _DETACHED_PROCESS):
            kw["creationflags"] = bayrak | _CREATE_NO_WINDOW
        return _asil_init(self, *a, **kw)

    _sp.Popen.__init__ = _sessiz_init


def _log_yolu(hedef: str, ekler: list[str]) -> str:
    ad = os.path.splitext(os.path.basename(hedef))[0]
    if ekler:
        ad += "_" + "_".join(a for a in ekler if a.isalnum())[:24]
    return os.path.join(LOG_DIZIN, f"{ad}.log")


def _dondur(yol: str) -> None:
    try:
        if os.path.exists(yol) and os.path.getsize(yol) > MAKS_BAYT:
            yedek = yol + ".1"
            if os.path.exists(yedek):
                os.remove(yedek)
            os.replace(yol, yedek)
    except OSError:
        pass


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        return 2
    hedef = argv[1]
    if not os.path.isabs(hedef):
        hedef = os.path.join(KOK, "scripts", hedef)
    ekler = argv[2:]

    os.makedirs(LOG_DIZIN, exist_ok=True)
    yol = _log_yolu(hedef, ekler)
    _dondur(yol)

    tampon = io.StringIO()
    eski_out, eski_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = tampon
    kod = 0
    try:
        sys.argv = [hedef] + ekler
        runpy.run_path(hedef, run_name="__main__")
    except SystemExit as e:
        kod = int(e.code) if isinstance(e.code, int) else (0 if not e.code else 1)
    except BaseException:
        # K1: sessiz kayıp YOK. Traceback log'a yazılır, çıkış kodu hatayı
        # bildirir; Task Scheduler LastTaskResult'ta görünür.
        traceback.print_exc(file=tampon)
        kod = 1
    finally:
        sys.stdout, sys.stderr = eski_out, eski_err
        try:
            with open(yol, "a", encoding="utf-8") as f:
                f.write(f"\n===== {datetime.now(timezone.utc).isoformat()} "
                        f"| {os.path.basename(hedef)} {' '.join(ekler)} "
                        f"| cikis={kod} =====\n")
                f.write(tampon.getvalue())
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            pass
    return kod


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
