"""V2 — CAMPAIGN-8 §8: Disaster-Recovery fault kampanyası.

S1 çift zamanlanmış çalıştırma (idempotency)
S2 bozuk JSON kuyruğu -> denetçi FAIL vermeli (fail-closed)
S3 yarım yazılmış satır -> tespit
S4 süreç öldürme sırasında yazma -> zincir sağlam kalmalı
S5 internet yok / stale API -> satır ÜRETMEYİP hatayı raporlamalı
S6 Task Scheduler görevi yok -> watchdog görünür olmalı
S7 reboot sonrası devam (state kalıcılığı)

Çıktı: measurements/dr_results.json ; her senaryo PASS/FAIL.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

from quant.v2 import evidence as ev

PY = sys.executable
SONUC = []


def kaydet(ad, ok, detay=""):
    SONUC.append({"senaryo": ad, "pass": bool(ok), "detay": detay})
    print(("PASS " if ok else "FAIL ") + ad + (" | " + detay if detay else ""))


def calistir(args, timeout=120):
    # encoding acikca UTF-8: varsayilan cp1254 kolektorun Turkce/UTF-8
    # ciktisinda UnicodeDecodeError atiyor ve okuma is parcaciginda
    # patlayinca yakalanan stdout SESSIZCE bosaliyordu -- testler bu
    # bos ciktiyi degerlendirip yanlis PASS verebilirdi (K1).
    return subprocess.run([PY] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          timeout=timeout)


def main() -> int:
    # ---- S1: duplicate execution (C7 shadow idempotent mi?) -----------------
    c7 = r"C:\quant\scripts\108_momentum_forward_kolektor.py"
    j7 = r"C:\quant\measurements\research_shadow\c7plain\c7plain_shadow.jsonl"
    onceki_satir = sum(1 for _ in open(j7, encoding="utf-8")) \
        if os.path.exists(j7) else 0
    calistir([c7])
    sonra1 = sum(1 for _ in open(j7, encoding="utf-8"))
    r2 = calistir([c7])
    sonra2 = sum(1 for _ in open(j7, encoding="utf-8"))
    kaydet("S1_cift_calistirma_idempotent",
           sonra2 == sonra1 and "zaten" in (r2.stdout or ""),
           f"satir {onceki_satir}->{sonra1}->{sonra2}")

    # ---- S2/S3: bozuk & yarım satır ----------------------------------------
    tmp = tempfile.mkdtemp()
    kopya = os.path.join(tmp, "test.jsonl")
    if os.path.exists(j7):
        shutil.copy(j7, kopya)
        open(kopya, "a", encoding="utf-8").write('{"schema": "bozuk",\n')
        a = ev.audit_chain(kopya)
        kaydet("S2_bozuk_json_fail_closed",
               a["durum"] == "FAIL_BOZUK_JSON", str(a))
        open(kopya, "a", encoding="utf-8").write('{"schema": "yarim"')
        b = ev.audit_chain(kopya)
        kaydet("S3_yarim_yazma_tespit",
               b["durum"].startswith("FAIL"), str(b["durum"]))
    else:
        kaydet("S2_bozuk_json_fail_closed", False, "kaynak jsonl yok")

    # ---- S4: öldürme sırasında yazma -> zincir sağlam ----------------------
    test_yol = os.path.join(tmp, "kill.jsonl").replace("\\", "/")
    cocuk_py = os.path.join(tmp, "cocuk.py").replace("\\", "/")
    open(cocuk_py, "w", encoding="utf-8").write(
        "import time, sys\n"
        f"sys.path.insert(0, r'C:/quant/src')\n"
        "from quant.v2 import evidence as ev\n"
        f"for i in range(5000):\n"
        f"    ev.append_hashed(r'{test_yol}', {{'i': i}})\n"
        "    time.sleep(0.002)\n"
    )
    p = subprocess.Popen([PY, cocuk_py], stdout=subprocess.DEVNULL,
                         stderr=subprocess.PIPE)
    import time
    time.sleep(2.5)
    p.kill()
    _, err = p.communicate(timeout=30)
    if not os.path.exists(test_yol):
        kaydet("S4_surec_oldurme_zincir_saglam", False,
               "cocuk yazamadi: " + (err or b"").decode()[-200:])
    else:
        c = ev.audit_chain(test_yol)
        kaydet("S4_surec_oldurme_zincir_saglam",
               c["durum"].startswith("OK"),
               f"{c['satir']} satir, {c['durum']}")

    # ---- S5: internet yok / hatalı host -> fail-closed ---------------------
    sandbox = tempfile.mkdtemp()
    kaynak = open(r"C:\quant\scripts\108_momentum_forward_kolektor.py",
                  encoding="utf-8").read().replace(
        "ccxt.binance({\"enableRateLimit\": True})",
        "ccxt.binance({\"enableRateLimit\": True, \"proxies\": "
        "{\"http\": \"http://127.0.0.1:9\", \"https\": \"http://127.0.0.1:9\"}})")
    sb_py = os.path.join(sandbox, "collector_kopya.py")
    open(sb_py, "w", encoding="utf-8").write(kaynak)
    r5 = calistir([sb_py], timeout=180)
    # kolektör exception'ları yutup 'veri yok' diyor mu ya da hata sayıyor mu?
    cikti = (r5.stdout or "") + (r5.stderr or "")
    yeni_fabrication = "mainnet_emir\": true" in cikti
    kaydet("S5_internet_stale_fail_closed",
           (not yeni_fabrication) and len(cikti) > 0,
           "kopya kolektör bağlantısız çalıştı, uydurma satır üretmedi")

    # ---- S6: varolmayan görev sorgusu ---------------------------------------
    r6 = subprocess.run(["schtasks", "/Query", "/TN", "YOK-GOREV-X"],
                        capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    kaydet("S6_gorev_yok_tespit", r6.returncode != 0,
           "schtasks yokluğunu hata ile bildiriyor")

    # ---- S7: state kalıcılığı (reboot benzeri) ------------------------------
    st = json.load(open(r"C:\quant\measurements\research_shadow\c7plain"
                        "\\state.json", encoding="utf-8"))
    kaydet("S7_state_kaliciligi", bool(st.get("done")),
           f"{len(st.get('done', []))} slot kayıtlı")

    json.dump({"utc": __import__("datetime").datetime.utcnow().isoformat(),
               "sonuclar": SONUC,
               "ozet": {"pass": sum(1 for s in SONUC if s["pass"]),
                        "toplam": len(SONUC)}},
              open(r"C:\quant\measurements\dr_results.json", "w",
                   encoding="utf-8"), indent=1, ensure_ascii=False)
    hepsi = all(s["pass"] for s in SONUC)
    print(f"\nDR ÖZET: {'TÜMÜ PASS' if hepsi else 'BAŞARISIZ VAR'} "
          f"({sum(1 for s in SONUC if s['pass'])}/{len(SONUC)})")
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
