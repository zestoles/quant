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
        # DİKKAT: Get-WinEvent -FilterHashtable, StartTime/EndTime değerinin
        # DateTimeKind alanını YOK SAYAR ve duvar saatini YEREL kabul eder.
        # UTC bir DateTime verilirse pencere, yerel saat farkı kadar kayar ve
        # sorgu sessizce boş döner. Bu yüzden UTC'den yerele çevriliyor.
        f"$baslangic=([datetime]::ParseExact('{baslangic_utc.strftime('%Y-%m-%dT%H:%M:%SZ')}',"
        "'yyyy-MM-ddTHH:mm:ssZ',[System.Globalization.CultureInfo]::InvariantCulture,"
        "[System.Globalization.DateTimeStyles]::AdjustToUniversal -bor "
        "[System.Globalization.DateTimeStyles]::AssumeUniversal)).ToLocalTime();"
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

    # PowerShell varsayılan olarak sistem ANSI kod sayfasında yazar; Türkçe
    # olay metinleri UTF-8 olarak çözülemeyip okuma iş parçacığını çökertiyordu
    # ve fonksiyon SESSİZCE "hiç olay yok" döndürüyordu. Çıktı kodlaması
    # PowerShell tarafında UTF-8'e sabitlenir, çözme hataları da yutulmaz.
    ps = ("[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
          "$OutputEncoding=[System.Text.Encoding]::UTF8;" + ps)
    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, timeout=zaman_asimi,   # bayt olarak al, kendimiz çözelim
        )
    except subprocess.TimeoutExpired:
        return {"olaylar": [], "hata": "Get-WinEvent zaman aşımına uğradı"}

    try:
        cikti = p.stdout.decode("utf-8")
    except UnicodeDecodeError as e:
        # Çözülemeyen bayt varsa kaybetme: yerine koyarak çöz ve DURUMU BİLDİR.
        cikti = p.stdout.decode("utf-8", errors="replace")
        _bozuk_kodlama = f"UTF-8 çözme hatası ({e}); bozuk baytlar değiştirildi"
    else:
        _bozuk_kodlama = None

    ham = cikti.strip()

    # PowerShell hiç olay yoksa '[]' yazar. Tamamen boş çıktı + sıfır dönüş kodu
    # "olay yok" DEĞİL, "bir şeyler ters gitti" demektir; bunu gizleme.
    if not ham and p.returncode == 0:
        return {"olaylar": [],
                "hata": "PowerShell boş çıktı döndürdü (beklenen en az '[]'). "
                        "Olay günlüğü OKUNAMADI — 'olay yok' ile karıştırılmamalı. "
                        f"stderr={p.stderr.decode('utf-8', errors='replace')[:200]!r}"}
    if p.returncode != 0 or ham.startswith("HATA:"):
        stderr = p.stderr.decode("utf-8", errors="replace").strip()
        return {"olaylar": [],
                "hata": (ham[6:] if ham.startswith("HATA:") else stderr)[:400]}

    try:
        veri = json.loads(ham)
    except json.JSONDecodeError as e:
        return {"olaylar": [], "hata": f"JSON ayrıştırılamadı: {e}; ham={ham[:200]}"}

    if isinstance(veri, dict):
        veri = [veri]   # tek olay varsa ConvertTo-Json dizi üretmez

    for o in veri:
        o["aciklama"] = aciklamalar.get(o.get("id"), "")
    return {"olaylar": veri, "hata": _bozuk_kodlama}


def olay_anahtari(o: dict[str, Any]) -> str:
    """Aynı olayın iki kez kaydedilmesini engellemek için tekil anahtar."""
    return f"{o.get('zaman_utc')}|{o.get('id')}|{o.get('saglayici')}"

# ---------------------------------------------------------------------------
#  Genel PowerShell köprüsü
# ---------------------------------------------------------------------------

def ps_json(betik: str, zaman_asimi: int = 180) -> dict[str, Any]:
    """PowerShell betiği çalıştırır ve JSON çıktısını çözer.

    PROJE KURALI — BOŞ SONUÇ "SORUN YOK" DEĞİLDİR:
    Bu köprü, boş çıktıyı asla "veri yok" olarak yorumlamaz. Çağıran taraf
    hiçbir sonuç yokken bile betiğin açıkça '[]' yazmasını sağlamalıdır;
    tamamen boş çıktı HATA olarak döner. Bu kuralın nedeni, olay günlüğü
    okuyucusunun bir kodlama çökmesini "hiç yeniden başlatma olmadı" diye
    raporlamış olmasıdır — yanlış ama makul görünen bir cevap, en tehlikeli
    hata sınıfıdır.

    Dönüş: {"veri": <çözülmüş JSON veya None>, "hata": <str veya None>}
    """
    tam = ("[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
           "$OutputEncoding=[System.Text.Encoding]::UTF8;"
           "$ErrorActionPreference='Stop';"
           "try{" + betik + "}catch{'HATA:'+$_.Exception.Message}")
    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", tam],
            capture_output=True, timeout=zaman_asimi,
        )
    except subprocess.TimeoutExpired:
        return {"veri": None, "hata": f"PowerShell zaman aşımı ({zaman_asimi} sn)"}

    cikti = p.stdout.decode("utf-8", errors="replace").strip()
    stderr = p.stderr.decode("utf-8", errors="replace").strip()

    if cikti.startswith("HATA:"):
        return {"veri": None, "hata": cikti[5:][:500]}
    if not cikti:
        # BOŞ ÇIKTI = HATA. "Sonuç yok" ile karıştırılmaz.
        return {"veri": None,
                "hata": "PowerShell boş çıktı döndürdü — betik en az '[]' yazmalıydı. "
                        f"dönüş_kodu={p.returncode} stderr={stderr[:300]!r}"}
    try:
        veri = json.loads(cikti)
    except json.JSONDecodeError as e:
        return {"veri": None, "hata": f"JSON çözülemedi: {e}; ham={cikti[:300]!r}"}
    if isinstance(veri, dict):
        veri = [veri]
    return {"veri": veri, "hata": None}
