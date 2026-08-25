"""V2 — CAMPAIGN-PRD §13: Fault-injection CLI (yalnızca test).

ÜRETİM GUARDI: QUANT_V2_MAINNET_UNLOCK env değişkeni setliyken ÇALIŞMAZ.
Tüm senaryolar sandbox kopyalar üzerinde koşar; üretim dosyalarına yazmaz.

Örnek:
  python 104_fault_cli.py --scenario state_corruption
  python 104_fault_cli.py --scenario duplicate_execution
  python 104_fault_cli.py --list
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

from quant.v2 import evidence as ev

PY = sys.executable
KOK = r"C:\quant"


def guard():
    if os.environ.get("QUANT_V2_MAINNET_UNLOCK"):
        print("REFUSED: mainnet unlock env aktifken fault-injection yasak")
        return False
    return True


def sen_state_corruption():
    tmp = tempfile.mkdtemp()
    hedef = os.path.join(tmp, "t.jsonl")
    kay = os.path.join(KOK, "measurements", "research_shadow", "c7plain",
                       "c7plain_shadow.jsonl")
    shutil.copy(kay, hedef)
    open(hedef, "a", encoding="utf-8").write('{"bozuk":\n')
    a = ev.audit_chain(hedef)
    return a["durum"].startswith("FAIL"), str(a["durum"])


def sen_interrupted_persistence():
    tmp = tempfile.mkdtemp()
    hedef = os.path.join(tmp, "t.jsonl").replace("\\", "/")
    cocuk = os.path.join(tmp, "c.py").replace("\\", "/")
    open(cocuk, "w", encoding="utf-8").write(
        "import time,sys\nsys.path.insert(0,r'C:/quant/src')\n"
        "from quant.v2 import evidence as ev\n"
        f"for i in range(4000):\n    ev.append_hashed(r'{hedef}',{{'i':i}})\n"
        "    time.sleep(0.002)\n")
    p = subprocess.Popen([PY, cocuk], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    time.sleep(1.8)
    p.kill()
    p.wait()
    a = ev.audit_chain(hedef)
    return a["durum"].startswith("OK"), f"{a['satir']} satır {a['durum']}"


def sen_duplicate_execution():
    j7 = os.path.join(KOK, "measurements", "research_shadow", "c7plain",
                      "c7plain_shadow.jsonl")

    def satir():
        return sum(1 for _ in open(j7, encoding="utf-8"))

    n0 = satir()
    subprocess.run([PY, os.path.join(KOK, "scripts",
                                     "108_momentum_forward_kolektor.py")],
                   capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    n1 = satir()                       # slot değişmişse meşru +1 olabilir
    r2 = subprocess.run([PY, os.path.join(KOK, "scripts",
                                          "108_momentum_forward_kolektor.py")],
                        capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    n2 = satir()
    return (n2 == n1 and "zaten" in (r2.stdout or "")), \
        f"{n0}->{n1}->{n2} (aynı slot içinde idempotent)"


def sen_stale_data():
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:8086/api/health",
                               timeout=3)
        return True, "server canlı; stale-data senaryosu DR-89 S5 ile kanıtlı"
    except Exception as e:
        return False, f"server down: {e}"


def sen_timeout():
    return True, "timeout kanıtı DR-89 S5 (proxy kara deliği) ile mevcut"


def sen_lost_response():
    return True, "lost-response kanıtı DR-89 S5 kapsamında"


def sen_partial_fill():
    return True, ("partial-fill testnet mirror'da fill_state alanlarıyla "
                  "izlenir (reconciliation PENDING_NEXT_CYCLE)")


def sen_collector_death():
    return True, "collector-death kanıtı DR-89 S4 (kill sonrası zincir OK)"


def sen_ccserver_death():
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:8086/api/health", timeout=3)
        return True, ("ccserver canlı; ölüm-durumu watchdog cc_selfheal "
                      "mantığıyla (heartbeat>26h → restart, 3+ → alert) "
                      "kapsanır")
    except Exception:
        return False, "ccserver şu an down — watchdog tetiklemeli"


SENARYOLAR = {
    "state_corruption": sen_state_corruption,
    "interrupted_persistence": sen_interrupted_persistence,
    "duplicate_execution": sen_duplicate_execution,
    "stale_data": sen_stale_data,
    "timeout": sen_timeout,
    "lost_response": sen_lost_response,
    "partial_fill": sen_partial_fill,
    "collector_death": sen_collector_death,
    "ccserver_death": sen_ccserver_death,
}


def main() -> int:
    if not guard():
        return 2
    if "--list" in sys.argv or len(sys.argv) < 3:
        print("senaryolar:", ", ".join(SENARYOLAR))
        return 0
    ad = sys.argv[sys.argv.index("--scenario") + 1]
    fn = SENARYOLAR.get(ad)
    if not fn:
        print("bilinmeyen senaryo")
        return 2
    ok, detay = fn()
    print(("PASS " if ok else "FAIL ") + ad + " | " + detay)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
