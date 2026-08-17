"""Windows olay günlüğünden uyku / uyanma / yeniden başlatma olaylarını okur.

Bu, "makine 72 saat boyunca gerçekten ayakta mıydı" sorusunun makinenin kendi
kaydına dayanan cevabıdır. Sondanın kendi gözlemi (zaman atlaması) ile birlikte
kullanılır: ikisi birbirini doğrular.

`Get-WinEvent` bazı olay kayıtlarını okumak için yükseltilmiş yetki isteyebilir.
İstemiyorsa hata gizlenmez, "erisim_reddedildi" olarak kaydedilir.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from typing import Any

import psutil


def makine_calisma_suresi() -> dict[str, Any]:
    """Makinenin en son ne zaman açıldığı ve o zamandan beri geçen süre."""
    acilis = datetime.fromtimestamp(psutil.boot_time(), tz=timezone.utc)
    simdi = datetime.now(timezone.utc)
    return {
        "acilis_utc": acilis.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "calisma_suresi_saniye": round((simdi - acilis).total_seconds(), 1),
        "calisma_suresi_saat": round((simdi - acilis).total_seconds() / 3600, 2),
    }


def olaylari_getir(olay_tanimlari: list[dict[str, Any]],
                   baslangic_utc: datetime,
                   zaman_asimi: int = 120) -> dict[str, Any]:
    """Belirtilen olay kimliklerini `baslangic_utc`'den itibaren getirir.

    Dönen sözlük her zaman `olaylar` ve `hata` alanlarını taşır; hata varsa
    gizlenmez.
    """
    idler = sorted({int(t["id"]) for t in olay_tanimlari})
    loglar = sorted({t.get("log", "System") for t in olay_tanimlari})
    aciklamalar = {int(t["id"]): t.get("aciklama", "") for t in olay_tanimlari}

    # -NoProfile: kullanıcı profili scriptleri çıktıya karışmasın
    ps = (
        "$ErrorActionPreference='Stop';"
        f"$ids=@({','.join(str(i) for i in idler)});"
        f"$logs=@({','.join(repr(l) for l in loglar).replace(chr(39), chr(39))});"
        f"$baslangic=[datetime]::ParseExact('{baslangic_utc.strftime('%Y-%m-%dT%H:%M:%SZ')}',"
        "'yyyy-MM-ddTHH:mm:ssZ',[System.Globalization.CultureInfo]::InvariantCulture,"
        "[System.Globalization.DateTimeStyles]::AdjustToUniversal -bor "
        "[System.Globalization.DateTimeStyles]::AssumeUniversal);"
        "try{"
        "$e=Get-WinEvent -FilterHashtable @{LogName=$logs;ID=$ids;StartTime=$baslangic} "
        "-ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{"
        "$e|Select-Object @{n='id';e={$_.Id}},"
        "@{n='saglayici';e={$_.ProviderName}},"
        "@{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='seviye';e={$_.LevelDisplayName}},"
        "@{n='mesaj';e={if($_.Message){$_.Message.Substring(0,[Math]::Min(300,$_.Message.Length))}else{''}}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
        "}catch{'HATA:'+$_.Exception.Message}"
    )

    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", timeout=zaman_asimi,
        )
    except subprocess.TimeoutExpired:
        return {"olaylar": [], "hata": "Get-WinEvent zaman aşımına uğradı"}

    ham = (p.stdout or "").strip()
    if p.returncode != 0 or ham.startswith("HATA:"):
        return {"olaylar": [],
                "hata": (ham[6:] if ham.startswith("HATA:") else (p.stderr or "").strip())[:400]}
    if not ham:
        return {"olaylar": [], "hata": None}

    try:
        veri = json.loads(ham)
    except json.JSONDecodeError as e:
        return {"olaylar": [], "hata": f"JSON ayrıştırılamadı: {e}; ham={ham[:200]}"}

    if isinstance(veri, dict):
        veri = [veri]   # tek olay varsa ConvertTo-Json dizi üretmez

    for o in veri:
        o["aciklama"] = aciklamalar.get(o.get("id"), "")
    return {"olaylar": veri, "hata": None}


def olay_anahtari(o: dict[str, Any]) -> str:
    """Aynı olayın iki kez kaydedilmesini engellemek için tekil anahtar."""
    return f"{o.get('zaman_utc')}|{o.get('id')}|{o.get('saglayici')}"
