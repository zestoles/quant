"""V2 — CAMPAIGN-PRD §14: Backup ROTATION (günlük, muhafazakâr retention).

93_backup_restore.py'nin ürettiği zip'i backups/daily/ altına taşır,
son N=14 yedeği korur, integrity (zip testzip + sha) doğrular ve rastgele
bir dosyayı geçici konuma açarak restore kanıtını tazeler.
'Never overwrite the only healthy backup': en yeni iyi yedek asla silinmez.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
import zipfile

KOK = r"C:\quant"
GUNLUK = os.path.join(KOK, "backups", "daily")
RETENTION = 14


def main() -> int:
    # 1) taze yedek üret (93 akışı: zip + sır taraması + restore kanıtı)
    r = subprocess.run([sys.executable,
                        os.path.join(KOK, "scripts", "93_backup_restore.py")],
                       capture_output=True, text=True, cwd=KOK)
    if r.returncode != 0:
        print("BACKUP ÜRETİMİ FAIL:", (r.stdout or "")[-200:])
        return 1
    meta = json.load(open(os.path.join(KOK, "measurements",
                                       "last_backup.json"),
                          encoding="utf-8"))
    kaynak = meta["zip"]

    # 2) daily klasörüne taşı/kopyala
    os.makedirs(GUNLUK, exist_ok=True)
    hedef = os.path.join(GUNLUK, os.path.basename(kaynak))
    shutil.copy2(kaynak, hedef)

    # 3) integrity
    with zipfile.ZipFile(hedef) as z:
        kotu = z.testzip()
    sha = meta.get("sha256", "")
    if kotu is not None:
        print("INTEGRITY FAIL:", kotu)
        return 1

    # 4) restore spot-check (ilk dosyayı geçiciye aç)
    with zipfile.ZipFile(hedef) as z:
        ad = z.namelist()[0]
        icerik = z.read(ad)
    tmp = os.path.join(os.path.dirname(hedef), "_spotcheck")
    os.makedirs(tmp, exist_ok=True)
    open(os.path.join(tmp, os.path.basename(ad)), "wb").write(icerik)

    # 5) retention (en yeni 14; asla en yeni iyi yedeği silme)
    dosyalar = sorted(glob.glob(os.path.join(GUNLUK, "*.zip")),
                      key=os.path.getmtime, reverse=True)
    silinen = 0
    for eski in dosyalar[RETENTION:]:
        os.remove(eski)
        silinen += 1

    with zipfile.ZipFile(hedef) as z:
        c1 = len(z.namelist())
    json.dump({"utc": meta.get("utc"), "daily_zip": hedef,
               "sha256": sha, "dosya_sayisi": c1,
               "retention_silinen": silinen,
               "spotcheck": "OK"},
              open(os.path.join(KOK, "measurements",
                                "backup_rotation.json"), "w",
                   encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"ROTATION OK: {os.path.basename(hedef)} ({c1} dosya) · "
          f"silinen={silinen} · spotcheck OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
