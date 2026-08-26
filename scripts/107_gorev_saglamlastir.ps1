# 107 — GOREV SAGLAMLASTIRMA (TK-1 karsi onlemi + sessiz calisma)
#
# Uc is yapar, hepsi idempotenttir. Esik/spec DEGISTIRMEZ.
#
# 1) DAYANIKLILIK
#    Gorevler StartWhenAvailable=False, RestartCount=0, batarya kisitli ve
#    ExecutionTimeLimit=PT72H ile kayitliydi. TK-1'e gore bu makine medyan
#    4,32 saatte bir habersiz oluyor; bu ayarlarla kacan her saatlik kosu
#    TELAFI EDILMEDEN kayboluyordu. 30 gunluk forward penceresi boyle
#    doldurulamaz (C7_GATE_PLAIN.yaml: min_calendar_days=30).
#
# 2) SESSIZ CALISMA
#    Gorevler `python.exe <script>` olarak kayitliydi ve kullanicinin
#    oturumunda (LogonType: Interactive) kostugu icin her tetiklemede
#    ekranda KONSOL PENCERESI acilip kapaniyordu -- saatte birkac kez.
#    Cozum: `pythonw.exe 111_sessiz.py <hedef>` -- pythonw konsol HIC
#    ayirmaz, dolayisiyla etkilesimli oturumda bile pencere acilmaz.
#    Ayrica gorev Hidden bayragi ile isaretlenir.
#
#    NOT: principal'i LogonType=S4U yapmak (oturumsuz kosma) daha da temiz
#    olurdu ama YONETICI HAKKI ister ("Erisim engellendi"). Yonetici olarak
#    bir kez calistirilirsa asagidaki $S4U'yu $true yapmak yeterlidir;
#    pythonw zaten pencereyi kestigi icin sart degildir.
#    Cikti KAYBOLMAZ: 111_sessiz.py gorev basina log dosyasina yazar ve
#    yakalanmayan traceback'i de log'a dusurur (K1).

$S4U = $false          # yonetici haklariyla calistirilirsa $true yapilabilir
$py  = "C:\quant\.venv\Scripts\pythonw.exe"
$sar = "C:\quant\scripts\111_sessiz.py"

$gorevler = @(
  "QuantV2-CarryShadow", "QuantV2-ResearchShadow", "QuantV2-C6Shadow",
  "QuantV2-C7Shadow", "QuantV2-DataRefresh", "QuantV2-CCServer",
  "QuantV2-TestnetMirror"
)

function Get-Hedef($task) {
  # Mevcut eylemden hedef script + ek argumanlari cikarir.
  # Zaten sarmalayici kuruluysa oldugu gibi korur (idempotent).
  $a = $task.Actions[0]
  $arg = $a.Arguments
  if ($arg -match [regex]::Escape($sar)) {
    return $arg.Substring($arg.IndexOf($sar) + $sar.Length).Trim(' ', '"')
  }
  return $arg.Trim()
}

$hata = 0
foreach ($ad in $gorevler) {
    $t = Get-ScheduledTask -TaskName $ad -ErrorAction SilentlyContinue
    if ($null -eq $t) { Write-Output "YOK      : $ad"; $hata++; continue }

    # CCServer surekli calisan bir sunucu: sure siniri uygulanmaz.
    $sure = if ($ad -eq "QuantV2-CCServer") { [TimeSpan]::Zero } else { New-TimeSpan -Minutes 30 }

    $s = New-ScheduledTaskSettingsSet `
            -StartWhenAvailable `
            -RestartCount 3 `
            -RestartInterval (New-TimeSpan -Minutes 5) `
            -ExecutionTimeLimit $sure `
            -MultipleInstances IgnoreNew `
            -AllowStartIfOnBatteries `
            -DontStopIfGoingOnBatteries `
            -DontStopOnIdleEnd
    $s.Hidden = $true

    $hedefArgs = Get-Hedef $t
    $yeniArgs  = ('"{0}" {1}' -f $sar, $hedefArgs).Trim()
    $eylem = New-ScheduledTaskAction -Execute $py -Argument $yeniArgs -WorkingDirectory "C:\quant"

    try {
        if ($S4U) {
            # Yonetici hakki ister; basarisiz olursa principal'a DOKUNMADAN
            # devam edilir (pythonw zaten pencereyi kesiyor).
            $prn = New-ScheduledTaskPrincipal -UserId $t.Principal.UserId `
                       -LogonType S4U -RunLevel Limited
            try {
                Set-ScheduledTask -TaskName $ad -Principal $prn -ErrorAction Stop | Out-Null
            } catch {
                Write-Output "  NOT    : $ad principal S4U yapilamadi (yonetici gerekir) - atlandi"
            }
        }
        Set-ScheduledTask -TaskName $ad -Settings $s -Action $eylem -ErrorAction Stop | Out-Null
        $y = Get-ScheduledTask -TaskName $ad
        Write-Output ("OK       : {0,-24} SWA={1} Restart={2} Gizli={3} Logon={4}" -f `
            $ad, $y.Settings.StartWhenAvailable, $y.Settings.RestartCount,
            $y.Settings.Hidden, $y.Principal.LogonType)
    } catch {
        Write-Output "BASARISIZ: $ad -> $($_.Exception.Message)"
        $hata++
    }
}

if ($hata -eq 0) { Write-Output "GOREV SAGLAMLASTIRMA: TAMAM" ; exit 0 }
else { Write-Output "GOREV SAGLAMLASTIRMA: $hata BASARISIZ" ; exit 1 }
