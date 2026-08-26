"""V2 — Testnet mirror hazırlık denetimi ve devreye alma.

Neden gerekli
-------------
Donmuş kapıların üç eşiği (`cost_calibration_max_mult_of_base`,
`max_model_vs_forward_deviation_pp`, `recon_tol_per_event_frac` /
`recon_abs_error_tol_per_event`) **gerçek fill** ister. Shadow modu bunları
üretemez; bu yüzden sistem bugün yapısal olarak PASS veremez, yalnızca
`FAIL` ya da `INSUFFICIENT_EVIDENCE`.

Tek meşru açma yolu: `99_testnet_mirror.py`'ye gerçek **testnet** kimlik
bilgisi verip ona zamanlanmış görev kurmak. Bu script o yolu tek komuta
indirir ve önce her şeyin hazır olduğunu FİİLEN doğrular.

Kimlik bilgileri
----------------
Yalnızca ortam değişkeninden okunur, hiçbir yere yazılmaz, loglanmaz:

    BINANCE_TESTNET_KEY
    BINANCE_TESTNET_SECRET

Bunlar **testnet** anahtarlarıdır (testnet.binance.vision). Mainnet anahtarı
KULLANILMAZ; bu script mainnet'e hiçbir koşulda bağlanmaz.

Kullanım
--------
    python 110_testnet_hazirlik.py            # yalnızca denetim
    python 110_testnet_hazirlik.py --kur      # hazırsa saatlik görevi kur
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

KOK = r"C:\quant"
PY = os.path.join(KOK, ".venv", "Scripts", "python.exe")
MIRROR = os.path.join(KOK, "scripts", "99_testnet_mirror.py")
LED = os.path.join(KOK, "measurements", "testnet_mirror",
                   "execution_ledger.jsonl")
RAPOR = os.path.join(KOK, "measurements", "testnet_hazirlik.json")
GOREV = "QuantV2-TestnetMirror"


def kontrol(ad, ok, detay=""):
    return {"ad": ad, "ok": bool(ok), "detay": detay}


def denetle() -> dict:
    ks = []

    key = os.environ.get("BINANCE_TESTNET_KEY")
    sec = os.environ.get("BINANCE_TESTNET_SECRET")
    ks.append(kontrol("kimlik_bilgisi_var", bool(key and sec),
                      "ortam degiskeni BINANCE_TESTNET_KEY/_SECRET"))

    ks.append(kontrol("mirror_scripti_var", os.path.exists(MIRROR), MIRROR))

    # mainnet kilidi hala kapali mi (bu script onu ASLA acmaz)
    try:
        import yaml
        cfg = yaml.safe_load(open(os.path.join(KOK, "config", "config.yaml"),
                                  encoding="utf-8"))
        testnet = _derin_bul(cfg, "testnet")
        ks.append(kontrol("mainnet_kilitli", testnet is True,
                          f"config testnet={testnet}"))
    except Exception as e:
        ks.append(kontrol("mainnet_kilitli", False, f"okunamadi: {e}"))

    # ccxt sandbox'a fiilen baglanabiliyor muyuz
    if key and sec:
        try:
            import ccxt
            ex = ccxt.binance({"apiKey": key, "secret": sec,
                               "enableRateLimit": True})
            ex.set_sandbox_mode(True)
            bakiye = ex.fetch_balance()
            usdt = (bakiye.get("total") or {}).get("USDT")
            ks.append(kontrol("testnet_baglanti", True,
                              f"sandbox bakiye USDT={usdt}"))
        except Exception as e:
            ks.append(kontrol("testnet_baglanti", False,
                              f"{type(e).__name__}: {str(e)[:100]}"))
    else:
        ks.append(kontrol("testnet_baglanti", False,
                          "kimlik bilgisi yok -> DRY_RUN"))

    # ledger durumu
    n = 0
    if os.path.exists(LED):
        n = sum(1 for l in open(LED, encoding="utf-8") if l.strip())
    ks.append(kontrol("ledger_erisilebilir", True, f"{n} satir"))

    # gorev kayitli mi
    r = subprocess.run(["schtasks", "/Query", "/TN", GOREV],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    ks.append(kontrol("gorev_kayitli", r.returncode == 0, GOREV))

    hazir = all(k["ok"] for k in ks
                if k["ad"] in ("kimlik_bilgisi_var", "mirror_scripti_var",
                               "mainnet_kilitli", "testnet_baglanti"))
    return {"utc": datetime.now(timezone.utc).isoformat(),
            "hazir": hazir, "kontroller": ks, "ledger_satir": n}


def _derin_bul(d, anahtar):
    if isinstance(d, dict):
        if anahtar in d:
            return d[anahtar]
        for v in d.values():
            s = _derin_bul(v, anahtar)
            if s is not None:
                return s
    return None


def kur() -> int:
    r = subprocess.run(
        ["schtasks", "/Create", "/F", "/TN", GOREV, "/SC", "HOURLY", "/MO", "1",
         "/ST", "00:37", "/TR", f'"{PY}" "{MIRROR}"'],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("GOREV KURULAMADI:", (r.stderr or r.stdout or "").strip()[:200])
        return 1
    print(f"GOREV KURULDU: {GOREV} (saatlik :37)")
    sag = subprocess.run(
        ["powershell", "-NonInteractive", "-File",
         os.path.join(KOK, "scripts", "107_gorev_saglamlastir.ps1")],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("saglamlastirma:", (sag.stdout or "").strip().splitlines()[-1:])
    return 0


def main(argv) -> int:
    d = denetle()
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    with open(RAPOR, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())

    for k in d["kontroller"]:
        print(f"  [{'OK ' if k['ok'] else 'YOK'}] {k['ad']:22} {k['detay']}")
    print()
    if not d["hazir"]:
        print("HAZIR DEGIL. Yapilmasi gereken:")
        if not os.environ.get("BINANCE_TESTNET_KEY"):
            print("  1) testnet.binance.vision uzerinden API anahtari uret")
            print("  2) ortam degiskenlerini tanimla (kalici olmasi icin")
            print("     kullanici duzeyinde setx kullan):")
            print('       setx BINANCE_TESTNET_KEY    "<anahtar>"')
            print('       setx BINANCE_TESTNET_SECRET "<gizli>"')
            print("  3) yeni bir terminal ac ve bu scripti tekrar calistir")
        print()
        print("Bu adimlar yapilmadan kapilarin uc esigi OLCULEMEZ ve sistem")
        print("yapisal olarak PASS veremez (bkz. docs/GECERLI_DURUM.md §4).")
        return 2

    print("HAZIR.")
    if "--kur" in argv:
        return kur()
    print("Gorevi kurmak icin: python 110_testnet_hazirlik.py --kur")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
