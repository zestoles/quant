# 107 — GOREV SAGLAMLASTIRMA (TK-1 karsi onlemi)
#
# Sorun: QuantV2-* gorevleri StartWhenAvailable=False, RestartCount=0,
# DisallowStartIfOnBatteries=True ile kayitliydi. TK-1'e gore bu makine medyan
# 4,32 saatte bir habersiz oluyor; bu ayarlarla kacan her saatlik kosu
# TELAFI EDILMEDEN kayboluyordu. 30 gunluk forward penceresi bu sekilde
# doldurulamaz (C7_GATE_PLAIN.yaml: min_calendar_days=30, max_stale_gap_hours=26).
#
# Cozum: kacan kosuyu yakala (StartWhenAvailable), hatada yeniden dene
# (RestartCount/RestartInterval), batarya kisitini kaldir, asili kalan sureci
# 30 dakikada kes (ExecutionTimeLimit; eski deger PT72H idi -> saatlik bir
# kolektor icin bir sonraki 71 kosuyu bloklardi).
#
# Idempotenttir; tekrar tekrar calistirilabilir. Esik/spec DEGISTIRMEZ.

$gorevler = @(
  "QuantV2-CarryShadow", "QuantV2-ResearchShadow", "QuantV2-C6Shadow",
  "QuantV2-C7Shadow", "QuantV2-DataRefresh", "QuantV2-CCServer",
  "QuantV2-TestnetMirror"
)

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

    try {
        Set-ScheduledTask -TaskName $ad -Settings $s -ErrorAction Stop | Out-Null
        $y = (Get-ScheduledTask -TaskName $ad).Settings
        Write-Output ("OK       : {0,-24} SWA={1} Restart={2} Batarya={3} Sure={4}" -f `
            $ad, $y.StartWhenAvailable, $y.RestartCount,
            (-not $y.DisallowStartIfOnBatteries), $y.ExecutionTimeLimit)
    } catch {
        Write-Output "BASARISIZ: $ad -> $($_.Exception.Message)"
        $hata++
    }
}

if ($hata -eq 0) { Write-Output "GOREV SAGLAMLASTIRMA: TAMAM" ; exit 0 }
else { Write-Output "GOREV SAGLAMLASTIRMA: $hata BASARISIZ" ; exit 1 }
