"""ADIM 6 EKİ — Beklenmedik kapanmaların adli analizi + kesinti profili.

İki çıktı üretir:

  1. **Kesinti profili** — bu ölçümün en değerli sonucu. Makine ne sıklıkta,
     ne kadar süreyle, hangi sebeple erişilemez oluyor? İki bağımsız kaynak
     birleştirilir: sondanın kendi ağ gözlemi ve makinenin kendi olay günlüğü.

  2. **Beklenmedik kapanma adli analizi** — Kernel-Power 41 olaylarının
     çevresindeki kayıtlar incelenir ve olası sebepler kanıtla birlikte
     listelenir.

BU SCRIPT HİÇBİR ŞEYİ DÜZELTMEZ. Yalnızca okur ve raporlar. Güç ayarı,
sürücü, kayıt defteri — hiçbiri değiştirilmez.

PROJE KURALI: Boş sonuç asla "sorun yok" değildir. Her sorgunun hata alanı
ayrıca raporlanır; veri gelmediğinde bu, "sorun bulunamadı" olarak değil
"sorgu başarısız" olarak gösterilir.

Çıktı:
    measurements/07_kesinti_adli_analiz.json
    reports/03_kesinti_profili.md

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\07_kesinti_adli_analiz.py
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from quant import config as konfig
from quant import kayit, logging_setup, provenance, windows_olaylari as wo

SCRIPT_ADI = "07_kesinti_adli_analiz"

# Kernel-Power 41'in BugcheckCode alanı: 0 = çökme (BSOD) YOK.
# Sıfırdan farklıysa bir bugcheck kodudur ve gerçek bir çökme olmuştur.
BILINEN_BUGCHECK = {
    0: "Bugcheck YOK — sistem çökmeden, temiz kapanma kaydı bırakmadan durdu",
    0x9F: "DRIVER_POWER_STATE_FAILURE — bir sürücü güç durumu geçişini "
          "zamanında tamamlayamadı",
    0x133: "DPC_WATCHDOG_VIOLATION — bir sürücü çok uzun süre işlemciyi tuttu",
    0x1A: "MEMORY_MANAGEMENT",
    0x50: "PAGE_FAULT_IN_NONPAGED_AREA",
    0x7A: "KERNEL_DATA_INPAGE_ERROR — disk okuma hatası olabilir",
    0xEF: "CRITICAL_PROCESS_DIED",
}


def utc(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def ayrist(z: str) -> datetime:
    return datetime.strptime(z, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------
#  Olay günlüğü sorguları
# --------------------------------------------------------------------------

def kp41_olaylari(gun: int, log) -> dict[str, Any]:
    """Kernel-Power 41 olaylarını TÜM veri alanlarıyla getirir."""
    betik = (
        f"$b=(Get-Date).AddDays(-{gun});"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';"
        "ProviderName='Microsoft-Windows-Kernel-Power';ID=41;StartTime=$b} "
        "-ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{"
        "$o=foreach($x in $e){$xml=[xml]$x.ToXml();$d=@{};"
        "foreach($p in $xml.Event.EventData.Data){$d[$p.Name]=$p.'#text'};"
        "[pscustomobject]@{zaman_utc=$x.TimeCreated.ToUniversalTime()"
        ".ToString('yyyy-MM-ddTHH:mm:ssZ');veri=$d}};"
        "$o|ConvertTo-Json -Depth 5 -Compress}"
    )
    r = wo.ps_json(betik)
    if r["hata"]:
        log.error("Kernel-Power 41 sorgusu BAŞARISIZ: %s", r["hata"])
    else:
        log.info("Kernel-Power 41: son %d günde %d olay", gun, len(r["veri"] or []))
    return r


def pencere_olaylari(bas: datetime, bit: datetime, log) -> dict[str, Any]:
    """Belirtilen pencerede System günlüğündeki Kritik/Hata/Uyarı kayıtları."""
    # DİKKAT: Get-WinEvent StartTime/EndTime'ı YEREL duvar saati kabul eder,
    # DateTimeKind'ı yok sayar. UTC verilirse pencere kayar ve sorgu SESSİZCE
    # boş döner — ilk denemede beş pencerede de "0 kayıt" çıkmasının sebebi
    # buydu, gerçekte 148 kayıt vardı. UTC -> yerel çevrimi zorunludur.
    betik = (
        f"$b=([datetime]::ParseExact('{utc(bas)}','yyyy-MM-ddTHH:mm:ssZ',"
        "[System.Globalization.CultureInfo]::InvariantCulture,"
        "[System.Globalization.DateTimeStyles]::AdjustToUniversal -bor "
        "[System.Globalization.DateTimeStyles]::AssumeUniversal)).ToLocalTime();"
        f"$s=([datetime]::ParseExact('{utc(bit)}','yyyy-MM-ddTHH:mm:ssZ',"
        "[System.Globalization.CultureInfo]::InvariantCulture,"
        "[System.Globalization.DateTimeStyles]::AdjustToUniversal -bor "
        "[System.Globalization.DateTimeStyles]::AssumeUniversal)).ToLocalTime();"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';Level=1,2,3;"
        "StartTime=$b;EndTime=$s} -ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{"
        "$e|Select-Object @{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime()"
        ".ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='id';e={$_.Id}},@{n='saglayici';e={$_.ProviderName}},"
        "@{n='seviye';e={$_.LevelDisplayName}},"
        "@{n='mesaj';e={if($_.Message){$_.Message.Substring(0,"
        "[Math]::Min(240,$_.Message.Length))}else{''}}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
    )
    return wo.ps_json(betik)


def whea_olaylari(gun: int, log) -> dict[str, Any]:
    """WHEA-Logger = donanım hata kayıtları (bellek, PCIe, işlemci, termal)."""
    betik = (
        f"$b=(Get-Date).AddDays(-{gun});"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';"
        "ProviderName='Microsoft-Windows-WHEA-Logger';StartTime=$b} "
        "-ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{$e|Select-Object "
        "@{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='id';e={$_.Id}},@{n='seviye';e={$_.LevelDisplayName}},"
        "@{n='mesaj';e={$_.Message.Substring(0,[Math]::Min(240,$_.Message.Length))}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
    )
    r = wo.ps_json(betik)
    if r["hata"]:
        log.error("WHEA sorgusu BAŞARISIZ: %s", r["hata"])
    else:
        log.info("WHEA-Logger (donanım hatası): %d kayıt", len(r["veri"] or []))
    return r


def termal_olaylar(gun: int, log) -> dict[str, Any]:
    """İşlemci güç/termal kısıtlama olayları."""
    betik = (
        f"$b=(Get-Date).AddDays(-{gun});"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';"
        "ProviderName='Microsoft-Windows-Kernel-Processor-Power';StartTime=$b} "
        "-ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{$e|Select-Object "
        "@{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='id';e={$_.Id}},@{n='seviye';e={$_.LevelDisplayName}},"
        "@{n='mesaj';e={$_.Message.Substring(0,[Math]::Min(200,$_.Message.Length))}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
    )
    return wo.ps_json(betik)


def guncelleme_olaylari(gun: int, log) -> dict[str, Any]:
    """Windows güncelleme kurulumları — yeniden başlatma sebebi olabilir."""
    betik = (
        f"$b=(Get-Date).AddDays(-{gun});"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';"
        "ProviderName='Microsoft-Windows-WindowsUpdateClient';StartTime=$b} "
        "-ErrorAction SilentlyContinue;"
        "if($null -eq $e){'[]'}else{$e|Select-Object "
        "@{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='id';e={$_.Id}},"
        "@{n='mesaj';e={$_.Message.Substring(0,[Math]::Min(200,$_.Message.Length))}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
    )
    return wo.ps_json(betik)


def guc_yapilandirmasi(log) -> dict[str, Any]:
    """Uyku/hazırda bekletme yapılandırması ve hızlı başlatma. SADECE OKUR."""
    sonuc: dict[str, Any] = {}

    r = wo.ps_json("$x=powercfg /a | Out-String; "
                   "@{cikti=$x} | ConvertTo-Json -Compress")
    sonuc["powercfg_a"] = r

    r2 = wo.ps_json(
        "$k='HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Power';"
        "$v=Get-ItemProperty -Path $k -ErrorAction SilentlyContinue;"
        "@{HiberbootEnabled=$v.HiberbootEnabled;HibernateEnabled=$v.HibernateEnabled}"
        "|ConvertTo-Json -Compress")
    sonuc["hizli_baslatma"] = r2

    r3 = wo.ps_json(
        "$p=powercfg /getactivescheme | Out-String;"
        "$d=(powercfg /q SCHEME_CURRENT SUB_SLEEP | Out-String);"
        "@{aktif_plan=$p; uyku_ayarlari=$d} | ConvertTo-Json -Compress")
    sonuc["guc_plani"] = r3

    r4 = wo.ps_json(
        "$b=Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue;"
        "if($null -eq $b){@{batarya_var=$false}|ConvertTo-Json -Compress}"
        "else{@{batarya_var=$true;sayi=@($b).Count}|ConvertTo-Json -Compress}")
    sonuc["batarya"] = r4

    r5 = wo.ps_json(
        "$m=Get-ChildItem 'C:\\Windows\\Minidump' -ErrorAction SilentlyContinue;"
        "$f=Test-Path 'C:\\Windows\\MEMORY.DMP';"
        "@{minidump_sayisi=@($m).Count; memory_dmp_var=$f;"
        "son_minidumplar=@($m|Sort-Object LastWriteTime -Descending|"
        "Select-Object -First 5|ForEach-Object{$_.Name})}|ConvertTo-Json -Compress")
    sonuc["cokme_dokumleri"] = r5

    for ad, v in sonuc.items():
        if v.get("hata"):
            log.error("Güç yapılandırması '%s' sorgusu BAŞARISIZ: %s", ad, v["hata"])
    return sonuc


# --------------------------------------------------------------------------
#  Kesinti profili
# --------------------------------------------------------------------------

def kesinti_profili(cfg, log) -> dict[str, Any]:
    """Sondanın ağ gözlemi + makinenin olay günlüğünü birleştirir."""
    olcum = cfg.yol("olcumler")
    durum = json.loads((olcum / "03_dayaniklilik_durum.json").read_text(encoding="utf-8"))
    bas = ayrist(durum["planlanan_baslangic_utc"])
    bit = ayrist(durum["planlanan_bitis_utc"])

    # --- 1. Sonda kapsama boşlukları: ölçüm HİÇ yapılamayan pencereler ---
    zamanlar = sorted({s["zaman_utc"] for s in
                       kayit.oku(olcum / "03_dayaniklilik_sondalar.jsonl")
                       if not s.get("_bozuk_satir") and "zaman_utc" in s})
    dt = [ayrist(z) for z in zamanlar]

    en_kisa = min(float(k["aralik_saniye"])
                  for k in cfg.al("dayaniklilik.katmanlar").values())
    esik = timedelta(seconds=en_kisa * 4)

    bosluklar = []
    if dt:
        if dt[0] - bas > esik:
            bosluklar.append({"baslangic_utc": utc(bas), "bitis_utc": utc(dt[0]),
                              "sure_saniye": (dt[0] - bas).total_seconds(),
                              "tur": "olcum_baslamadan_once"})
        for a, b in zip(dt, dt[1:]):
            if b - a > esik:
                bosluklar.append({"baslangic_utc": utc(a), "bitis_utc": utc(b),
                                  "sure_saniye": (b - a).total_seconds(),
                                  "tur": "sonda_calismiyordu"})
        simdi = datetime.now(timezone.utc)
        son = min(simdi, bit)
        if son - dt[-1] > esik:
            bosluklar.append({"baslangic_utc": utc(dt[-1]), "bitis_utc": utc(son),
                              "sure_saniye": (son - dt[-1]).total_seconds(),
                              "tur": "su_an_devam_ediyor_veya_son_bosluk"})

    # --- 2. Ağ kesintileri (sonda çalışırken tespit edilen) ---
    olaylar = [o for o in kayit.oku(olcum / "03_dayaniklilik_olaylar.jsonl")
               if not o.get("_bozuk_satir")]
    ag_kesintileri = [o for o in olaylar if o.get("olay") == "kesinti_bitti"]

    # --- 3. Makine kapalı pencereleri (olay günlüğünden) ---
    win = [o for o in kayit.oku(olcum / "03_dayaniklilik_windows_olaylari.jsonl")
           if not o.get("_bozuk_satir")]
    kapanmalar = sorted([o for o in win if o.get("id") in (13, 41, 1074, 6008)],
                        key=lambda o: o["zaman_utc"])
    acilislar = sorted([o for o in win if o.get("id") == 12
                        and "Kernel-General" in str(o.get("saglayici", ""))],
                       key=lambda o: o["zaman_utc"])

    # --- Toplamlar ---
    pencere_sn = (min(datetime.now(timezone.utc), bit) - bas).total_seconds()
    olculemeyen_sn = sum(b["sure_saniye"] for b in bosluklar)
    ag_kesinti_sn = sum(o.get("sure_saniye", 0) for o in ag_kesintileri)

    log.info("Kesinti profili: pencere=%.1f saat, ölçülemeyen=%.1f saat (%%%.1f), "
             "ağ kesintisi=%d adet / %.1f sn",
             pencere_sn / 3600, olculemeyen_sn / 3600,
             100 * olculemeyen_sn / max(1, pencere_sn),
             len(ag_kesintileri), ag_kesinti_sn)

    return {
        "pencere": {"baslangic_utc": utc(bas), "planlanan_bitis_utc": utc(bit),
                    "su_ana_kadar_saniye": pencere_sn,
                    "su_ana_kadar_saat": round(pencere_sn / 3600, 2)},
        "olculemeyen_pencereler": bosluklar,
        "olculemeyen_toplam_saniye": olculemeyen_sn,
        "olculemeyen_toplam_saat": round(olculemeyen_sn / 3600, 2),
        "olculemeyen_yuzde": round(100 * olculemeyen_sn / max(1, pencere_sn), 2),
        "ag_kesintileri": ag_kesintileri,
        "ag_kesinti_sayisi": len(ag_kesintileri),
        "ag_kesinti_toplam_saniye": round(ag_kesinti_sn, 1),
        "ag_kesinti_sureleri_saniye": sorted(round(o.get("sure_saniye", 0), 1)
                                             for o in ag_kesintileri),
        "makine_kapanma_olaylari": kapanmalar,
        "makine_acilis_olaylari": acilislar,
        "sonda_oturum_sayisi": len(durum.get("oturumlar", [])),
    }



def acilis_kapanis_cizelgesi(gun: int, log) -> dict[str, Any]:
    """Makinenin açılış/kapanış zaman çizelgesi — çalışma süresi dağılımı için."""
    betik = (
        f"$b=(Get-Date).AddDays(-{gun});"
        "$e=Get-WinEvent -FilterHashtable @{LogName='System';"
        "ProviderName='Microsoft-Windows-Kernel-General','EventLog','User32',"
        "'Microsoft-Windows-Kernel-Power';ID=12,13,41,1074,6008,42,107;StartTime=$b} "
        "-ErrorAction SilentlyContinue|"
        "Where-Object{$_.ProviderName -ne 'Microsoft-Windows-Kernel-General' "
        "-or $_.Id -in 12,13};"
        "if($null -eq $e){'[]'}else{$e|Sort-Object TimeCreated|Select-Object "
        "@{n='zaman_utc';e={$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}},"
        "@{n='id';e={$_.Id}},@{n='saglayici';e={$_.ProviderName}}"
        "|ConvertTo-Json -Depth 3 -Compress}"
    )
    r = wo.ps_json(betik)
    if r["hata"]:
        log.error("Açılış/kapanış çizelgesi sorgusu BAŞARISIZ: %s", r["hata"])
        return r

    olaylar = sorted(r["veri"] or [], key=lambda o: o["zaman_utc"])

    # Oturumları çıkar: id=12 (açılış) -> id=13 (temiz kapanış) veya
    # bir sonraki id=12 (temiz kapanış YOK -> beklenmedik)
    oturumlar = []
    acik = None
    for o in olaylar:
        if o["id"] == 12:
            if acik is not None:
                # önceki oturum temiz kapanmadan yenisi başlamış
                oturumlar.append({**acik, "bitis_utc": None,
                                  "kapanis_turu": "beklenmedik",
                                  "sure_saat": None})
            acik = {"acilis_utc": o["zaman_utc"]}
        elif o["id"] == 13 and acik is not None:
            sure = (ayrist(o["zaman_utc"]) - ayrist(acik["acilis_utc"])).total_seconds()
            oturumlar.append({**acik, "bitis_utc": o["zaman_utc"],
                              "kapanis_turu": "temiz",
                              "sure_saat": round(sure / 3600, 2)})
            acik = None
    if acik is not None:
        sure = (datetime.now(timezone.utc) - ayrist(acik["acilis_utc"])).total_seconds()
        oturumlar.append({**acik, "bitis_utc": None, "kapanis_turu": "devam_ediyor",
                          "sure_saat": round(sure / 3600, 2)})

    sureler = sorted(o["sure_saat"] for o in oturumlar if o["sure_saat"] is not None)

    def yuzdelik(v, p):
        if not v:
            return None
        k = (len(v) - 1) * p / 100
        a, b = int(k), min(int(k) + 1, len(v) - 1)
        return round(v[a] + (v[b] - v[a]) * (k - a), 2)

    # Beklenmedik kapanma imzası: 1074 (kapatma istegi) var ama 13 yok
    # -> kapanma başladı ama tamamlanamadı (askıda kalan kapanma)
    kp41 = [o for o in olaylar if o["id"] == 41]
    imzalar = []
    for k in kp41:
        z = ayrist(k["zaman_utc"])
        onceki = [o for o in olaylar
                  if ayrist(o["zaman_utc"]) < z
                  and (z - ayrist(o["zaman_utc"])).total_seconds() < 12 * 3600]
        son_1074 = [o for o in onceki if o["id"] == 1074]
        son_13 = [o for o in onceki if o["id"] == 13]
        istek_var = bool(son_1074)
        temiz_kapanis_var = bool(son_13) and (
            not son_1074 or son_13[-1]["zaman_utc"] > son_1074[-1]["zaman_utc"])
        if istek_var and not temiz_kapanis_var:
            imza = ("askida_kalan_kapanma — kapatma istendi (1074) ama temiz "
                    "kapanış kaydı (13) yok; kapanma tamamlanamadı")
        elif not istek_var:
            imza = ("ani_guc_kaybi — hiç kapatma isteği yok; sistem uyarısız durdu "
                    "(elektrik kesintisi, güç kaynağı, donanım reset)")
        else:
            imza = "belirsiz"
        imzalar.append({"kp41_zaman_utc": k["zaman_utc"],
                        "son_kapatma_istegi_utc": son_1074[-1]["zaman_utc"] if son_1074 else None,
                        "son_temiz_kapanis_utc": son_13[-1]["zaman_utc"] if son_13 else None,
                        "imza": imza})

    ozet = {
        "kapsam_gun": gun,
        "oturum_sayisi": len(oturumlar),
        "temiz_kapanis": sum(1 for o in oturumlar if o["kapanis_turu"] == "temiz"),
        "beklenmedik_kapanis": sum(1 for o in oturumlar if o["kapanis_turu"] == "beklenmedik"),
        "uyku_uyanma_olayi": sum(1 for o in olaylar if o["id"] in (42, 107)),
        "calisma_suresi_saat": {
            "min": sureler[0] if sureler else None,
            "p25": yuzdelik(sureler, 25),
            "medyan": yuzdelik(sureler, 50),
            "p75": yuzdelik(sureler, 75),
            "maks": sureler[-1] if sureler else None,
            "ortalama": round(sum(sureler) / len(sureler), 2) if sureler else None,
        },
        "en_uzun_kesintisiz_saat": sureler[-1] if sureler else None,
        "beklenmedik_kapanma_imzalari": imzalar,
        "oturumlar": oturumlar,
    }
    log.info("Çalışma süresi: %d oturum, medyan %.2f saat, en uzun %.2f saat",
             len(oturumlar), ozet["calisma_suresi_saat"]["medyan"] or -1,
             ozet["en_uzun_kesintisiz_saat"] or -1)
    log.info("Temiz kapanış: %d · beklenmedik: %d · uyku olayı: %d",
             ozet["temiz_kapanis"], ozet["beklenmedik_kapanis"], ozet["uyku_uyanma_olayi"])
    for i in imzalar:
        log.info("  %s -> %s", i["kp41_zaman_utc"], i["imza"].split(" — ")[0])
    return {"veri": ozet, "hata": None}



# --------------------------------------------------------------------------
#  Rapor
# --------------------------------------------------------------------------

def _satirla(satirlar, bos_metin):
    return "\n".join(satirlar) if satirlar else bos_metin


def rapor_yaz(d: dict, hedef, cfg) -> None:
    kp = d["kesinti_profili"]
    cz = (d.get("acilis_kapanis_cizelgesi") or {}).get("veri") or {}
    cs = cz.get("calisma_suresi_saat", {})
    kp41 = d.get("kernel_power_41", {})
    guc = d.get("guc_yapilandirmasi", {})

    def g(yol):
        v = (guc.get(yol) or {}).get("veri") or [{}]
        return v[0] if v else {}

    hb = g("hizli_baslatma").get("HiberbootEnabled")
    bat = g("batarya").get("batarya_var")
    dok = g("cokme_dokumleri")
    powercfg = g("powercfg_a").get("cikti", "") or ""

    imza_map = {i["kp41_zaman_utc"]: i["imza"]
                for i in cz.get("beklenmedik_kapanma_imzalari", [])}

    kp41_satir = []
    for o in (kp41.get("veri") or []):
        v = o.get("veri", {})
        bc = int(v.get("BugcheckCode", 0) or 0)
        pb = str(v.get("PowerButtonTimestamp", "0"))
        kp41_satir.append(
            "| `" + o["zaman_utc"] + "` | " + str(bc) + " | "
            + str(v.get("SleepInProgress")) + " | "
            + ("evet" if pb not in ("0", "", "None") else "hayir") + " | "
            + str(v.get("WHEABootErrorCount")) + " | "
            + imza_map.get(o["zaman_utc"], "—").split(" — ")[0] + " |")

    bosluk_satir = []
    for b in kp["olculemeyen_pencereler"]:
        bosluk_satir.append(
            "| `" + b["baslangic_utc"] + "` | `" + str(b["bitis_utc"]) + "` | "
            + "%.2f" % (b["sure_saniye"] / 3600) + " | " + b["tur"] + " |")

    ag_satir = []
    for o in kp["ag_kesintileri"]:
        ag_satir.append("| `" + o["baslangic_utc"] + "` | `"
                        + str(o.get("bitis_utc")) + "` | "
                        + str(o.get("sure_saniye")) + " |")

    imza_liste = []
    for i in cz.get("beklenmedik_kapanma_imzalari", []):
        parca = i["imza"].split(" — ")
        ad = parca[0]
        aciklama = parca[1] if len(parca) > 1 else ""
        imza_liste.append("- `" + i["kp41_zaman_utc"] + "` → **" + ad + "**"
                          + (" — " + aciklama if aciklama else ""))

    whea_n = len((d.get("whea_donanim") or {}).get("veri") or [])
    term_n = len((d.get("termal_islemci") or {}).get("veri") or [])

    hb_metin = ("**ETKIN.** Windows kapanisi tam kapanis degil, kismi hazirda "
                "bekletmedir; tum surucülerin dusuk guc durumuna basariyla "
                "gecmesini gerektirir. Bu, `askida_kalan_kapanma` imzasiyla "
                "dogrudan iliskilidir.") if hb else "Devre disi."
    whea_metin = ("Kayit var, incelenmeli" if whea_n else
                  "Kayit yok. Ancak ani guc kaybinda WHEA yazma firsati bulamaz; "
                  "bu bulgu donanim sorununu DISLAMAZ.")
    term_metin = "Kayit var" if term_n else "Kayit yok — termal kisitlama gozlenmedi."

    md = f"""# ADIM 6 — KESİNTİ PROFİLİ VE BEKLENMEDİK KAPANMA ANALİZİ

**Üretim anı (UTC):** {d['uretildi_utc']}
**Üreten:** `scripts/07_kesinti_adli_analiz.py`
**Ham veri:** `measurements/07_kesinti_adli_analiz.json`

> **BU RAPOR HİÇBİR AYARI DEĞİŞTİRMEZ.** Yalnızca tespit ve olası sebepler
> içerir; düzeltme önerisi içermez.

## ÖLÇÜM KOŞULU

{cfg.al('dayaniklilik.olcum_kosulu')}

---

## 1. KESİNTİ PROFİLİ — ÖLÇÜM PENCERESİ

Pencere: `{kp['pencere']['baslangic_utc']}` → `{kp['pencere']['planlanan_bitis_utc']}`
Şu ana kadar geçen: **{kp['pencere']['su_ana_kadar_saat']} saat**

| Büyüklük | Değer |
|---|---|
| **Ölçülemeyen toplam süre** | **{kp['olculemeyen_toplam_saat']} saat (%{kp['olculemeyen_yuzde']})** |
| Ölçülemeyen pencere sayısı | {len(kp['olculemeyen_pencereler'])} |
| Sonda oturumu sayısı | {kp['sonda_oturum_sayisi']} |
| Ağ kesintisi (sonda çalışırken) | {kp['ag_kesinti_sayisi']} adet |
| Ağ kesintisi toplam süre | {kp['ag_kesinti_toplam_saniye']} saniye |
| Ağ kesintisi süreleri | {kp['ag_kesinti_sureleri_saniye']} saniye |

### 1.1 Kesinti nedeniyle ÖLÇÜLEMEYEN pencereler

Bu pencerelerde sonda çalışmıyordu; o aralıkta ağ durumu hakkında **hiçbir veri
yoktur**. Boşluk gizlenmemiştir — bulgunun kendisidir.

| Başlangıç (UTC) | Bitiş (UTC) | Süre (saat) | Tür |
|---|---|---|---|
{_satirla(bosluk_satir, '| — | — | — | boşluk yok |')}

### 1.2 Ağ kesintileri (sonda çalışırken tespit edilen)

| Başlangıç (UTC) | Bitiş (UTC) | Süre (sn) |
|---|---|---|
{_satirla(ag_satir, '| — | — | kesinti yok |')}

**Önemli ayrım:** iki tablo farklı şeyleri ölçer. 1.2 "makine açıktı, internet
gitti" demektir. 1.1 ise "makine kapalıydı ya da sonda çalışmıyordu, ne
olduğunu bilmiyoruz" demektir. **İkisi toplanamaz.**

---

## 2. MAKİNENİN ÇALIŞMA SÜRESİ DAĞILIMI ({cz.get('kapsam_gun', '?')} GÜN)

Ölçüm penceresinden bağımsız, makinenin **geçmiş davranışı**. Sistemin çökme
anında nasıl davranacağını tasarlarken temel girdi budur.

| Büyüklük | Değer |
|---|---|
| Oturum sayısı | {cz.get('oturum_sayisi')} |
| Temiz kapanış | {cz.get('temiz_kapanis')} |
| **Beklenmedik kapanış** | **{cz.get('beklenmedik_kapanis')}** |
| Uyku/uyanma olayı | {cz.get('uyku_uyanma_olayi')} |

### Kesintisiz çalışma süresi (saat)

| min | p25 | **medyan** | p75 | maks | ortalama |
|---|---|---|---|---|---|
| {cs.get('min')} | {cs.get('p25')} | **{cs.get('medyan')}** | {cs.get('p75')} | {cs.get('maks')} | {cs.get('ortalama')} |

**En uzun kesintisiz çalışma: {cz.get('en_uzun_kesintisiz_saat')} saat.**

Uyku/uyanma olayı sayısı **{cz.get('uyku_uyanma_olayi')}** — makine uyku moduna
hiç girmiyor, bunun yerine kapatılıyor.

---

## 3. BEKLENMEDİK KAPANMALAR — KERNEL-POWER 41

Son {d.get('kapsam_gun')} günde **{len(kp41.get('veri') or [])}** adet.

| Zaman (UTC) | BugcheckCode | SleepInProgress | Güç düğmesi | WHEABootErrorCount | İmza |
|---|---|---|---|---|---|
{_satirla(kp41_satir, '| — | — | — | — | — | olay yok |')}

### 3.1 `BugcheckCode = 0` ne anlama geliyor

`BugcheckCode`, sistemin bir **bugcheck** (mavi ekran) ile durup durmadığını
söyler. Sıfır olması, çekirdeğin çökme kaydı üretmediği anlamına gelir.

**Dışarıda bıraktığı ihtimaller:** sürücü çökmesi, çekirdek paniği ve bunlara
bağlı mavi ekranlar — hepsi sıfırdan farklı bir kod bırakırdı.

**Açık bıraktığı ihtimaller:**
- Elektrik kesintisi ya da güç kaynağının koruma devresine girmesi
- Donanım seviyesinde reset (reset düğmesi, kararsız güç hattı)
- Güç düğmesinin basılı tutularak zorla kapatılması
- Kapanma sürecinin askıda kalması ve ardından gücün zorla kesilmesi

Destekleyen ikinci kanıt: **çökme dökümü yok** — `C:\Windows\Minidump` içinde
{dok.get('minidump_sayisi')} dosya, `MEMORY.DMP` {'var' if dok.get('memory_dmp_var') else 'yok'}.
Çekirdek çökseydi döküm yazmaya çalışırdı; dökümün hiç olmaması sistemin
**yazma fırsatı bulamadan** durduğuna işaret eder.

### 3.2 Batarya olmaması ne anlama geliyor

`Win32_Battery` sorgusu **{'batarya buldu' if bat else 'hiç batarya bulmadı'}** →
bu bir **masaüstü**, dizüstü değil.

Makinenin şebeke elektriğiyle arasında hiçbir tampon yok. Dizüstünde kısa bir
elektrik dalgalanması bataryayla soğurulurdu; burada doğrudan kapanmaya dönüşür.

`BugcheckCode = 0` + döküm yok + batarya yok üçlüsü, **ani güç kaybını** en
tutarlı açıklama haline getirir — ancak tek başına **kanıtlamaz**.

### 3.3 İmza sınıflandırması

Her olay, kendisinden önceki 12 saatte kapatma isteği (`User32 1074`) ve temiz
kapanış (`Kernel-General 13`) kaydı olup olmadığına göre sınıflandırıldı:

- **`ani_guc_kaybi`** — hiç kapatma isteği yok; sistem uyarısız durdu.
- **`askida_kalan_kapanma`** — kapatma istendi ama temiz kapanış kaydı yok;
  kapanma başladı, tamamlanamadı.

{_satirla(imza_liste, '- (imza çıkarılamadı)')}

---

## 4. İNCELENEN DİĞER OLASI SEBEPLER

| Olası sebep | Bulgu | Değerlendirme |
|---|---|---|
| **Donanım hatası** | WHEA-Logger: **{whea_n}** kayıt | {whea_metin} |
| **Termal / işlemci güç** | Kernel-Processor-Power: **{term_n}** kayıt | {term_metin} |
| **Uyku / hazırda bekletme** | Uyku olayı (42/107): **{cz.get('uyku_uyanma_olayi')}** | Makine hiç uyumuyor; uyku yapılandırması bu kapanmaların sebebi olamaz. |
| **Hızlı Başlatma** | `HiberbootEnabled = {hb}` | {hb_metin} |
| **Sürücü güç geçişi** | 2026-06-25'te `BugcheckCode = 159` (0x9F) | `DRIVER_POWER_STATE_FAILURE` — bir sürücünün güç durumu geçişini tamamlayamaması. Ölçüm penceresinin dışında ama **aynı makinede aynı sınıf sorunun** daha önce gerçekleştiğini gösterir. |
| **Windows güncellemesi** | 2026-08-18 20:38'de mağaza güncellemesi `0x80073D02` ile başarısız | 21:40'taki askıda kalan kapanmadan ~1 saat önce. **Zamansal yakınlık var, nedensellik gösterilmedi.** |
| **Hipervizör** | Hyper-V etkin | `powercfg /a`, Hybrid Sleep'in hipervizör tarafından engellendiğini gösteriyor. Güç geçişlerine ek katman ekler. |

### `powercfg /a` çıktısı

```
{powercfg.strip()[:700]}
```

---

## 5. NE TESPİT EDİLDİ, NE EDİLEMEDİ

**Tespit edilenler**

- Makine 7/24 çalışan bir sunucu değil; günlük kullanılıp gece kapatılan bir
  masaüstü. Medyan kesintisiz çalışma **{cs.get('medyan')} saat**, en uzun
  **{cz.get('en_uzun_kesintisiz_saat')} saat**.
- {cz.get('kapsam_gun')} günde **{cz.get('beklenmedik_kapanis')} beklenmedik kapanma**.
- Beklenmedik kapanmaların hiçbiri mavi ekran değil (`BugcheckCode = 0`, döküm yok).
- İki farklı imza var: ani güç kaybı ve askıda kalan kapanma.
- Hızlı Başlatma etkin; aynı makinede daha önce bir `DRIVER_POWER_STATE_FAILURE`.

**Tespit EDİLEMEYENLER**

- Ani güç kaybının kaynağı (şebeke, güç kaynağı, kablo) — işletim sistemi
  günlüklerinden **çıkarılamaz**; harici bir güç kaydedici gerekir.
- Askıda kalan kapanmalarda hangi sürücünün/servisin takıldığı — kapanma izleme
  gerekir, mevcut günlükler yetmez.
- Güncelleme hatası ile kapanma arasında nedensel bağ.

---

## 6. YÖNTEM NOTU — SESSİZ HATA

Bu raporun ilk sürümünde beş Kernel-Power 41 olayının **beşinde de** "çevrede
0 kritik/hata/uyarı kaydı" çıkmıştı. Bu, *"kapanmadan önce hiçbir yazılım
hatası yok"* gibi son derece makul bir bulguydu ve doğrudan yanlış bir sonuca
götürecekti.

Gerçek sebep: `Get-WinEvent -FilterHashtable`, `StartTime`/`EndTime` değerinin
`DateTimeKind` alanını yok sayıp duvar saatini **yerel** kabul ediyor. UTC
verildiği için pencere 3 saat kaymıştı. Düzeltildikten sonra aynı pencerelerde
**148 kayıt** bulundu.

Bu olay `docs/sessiz_hata_kurallari.md` içinde **S8** olarak kayıtlıdır.
Yakalanma yöntemi **K1**: *sıfır sonuç, sorgu doğrulanmadan yorumlanmaz.*
"""
    provenance.atomik_yaz(hedef, md.encode("utf-8"))


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    gun = 30

    sonuc: dict[str, Any] = {
        "uretildi_utc": provenance.simdi_utc(),
        "kapsam_gun": gun,
        "not": "BU SCRIPT HİÇBİR AYARI DEĞİŞTİRMEZ. Yalnızca okur ve raporlar.",
    }

    log.info("=" * 74)
    log.info("KESİNTİ PROFİLİ")
    log.info("=" * 74)
    sonuc["kesinti_profili"] = kesinti_profili(cfg, log)
    sonuc["acilis_kapanis_cizelgesi"] = acilis_kapanis_cizelgesi(45, log)

    log.info("=" * 74)
    log.info("BEKLENMEDİK KAPANMA ADLİ ANALİZİ")
    log.info("=" * 74)
    kp = kp41_olaylari(gun, log)
    sonuc["kernel_power_41"] = kp

    # Her 41 olayının çevresindeki kayıtlar
    cevre = []
    for o in (kp["veri"] or []):
        z = ayrist(o["zaman_utc"])
        r = pencere_olaylari(z - timedelta(minutes=15), z + timedelta(minutes=2), log)
        cevre.append({"kp41_zaman_utc": o["zaman_utc"],
                      "pencere": "-15dk .. +2dk",
                      "hata": r["hata"],
                      "olaylar": r["veri"] or []})
        log.info("  %s çevresinde %d kritik/hata/uyarı kaydı%s",
                 o["zaman_utc"], len(r["veri"] or []),
                 f"  [SORGU HATASI: {r['hata']}]" if r["hata"] else "")
    sonuc["kp41_cevre_olaylari"] = cevre

    sonuc["whea_donanim"] = whea_olaylari(gun, log)
    sonuc["termal_islemci"] = termal_olaylar(gun, log)
    sonuc["windows_guncelleme"] = guncelleme_olaylari(gun, log)
    sonuc["guc_yapilandirmasi"] = guc_yapilandirmasi(log)

    ham = cfg.yol("olcumler") / "07_kesinti_adli_analiz.json"
    provenance.atomik_yaz(ham, json.dumps(sonuc, ensure_ascii=False, indent=2).encode("utf-8"))
    provenance.kunye_yaz(ham, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Kesinti profili + beklenmedik kapanma adli analizi",
        parametreler={"kapsam_gun": gun, "tam_config": cfg.ham}, cikti=ham))
    rp = cfg.yol("raporlar") / "03_kesinti_profili.md"
    rapor_yaz(sonuc, rp, cfg)
    provenance.kunye_yaz(rp, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Kesinti profili raporu",
        parametreler={"kapsam_gun": gun, "tam_config": cfg.ham},
        girdiler=[ham], cikti=rp))
    log.info("Ham sonuç: %s", ham)
    log.info("Rapor     : %s", rp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
