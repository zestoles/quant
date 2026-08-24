# QuantV2 carry SHADOW kolektörünü saatlik çalıştıracak kullanıcı-seviyesi görev.
# Ox Alpha olmasa da devam eder; reboot sonrası sonraki saat diliminde kendini yakalar
# (collector içindeki catch-up son 3 funding olayını geri doldurur).
$py = "C:\quant\.venv\Scripts\python.exe"
$script = "C:\quant\scripts\66_carry_shadow_collector.py"
$wd = "C:\quant"
schtasks /Create /F /TN "QuantV2-CarryShadow" /SC HOURLY /MO 1 /ST 00:07 /TR "`"$py`" `"$script`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-CarryShadow (saatlik :07)" } else { Write-Output "TASK FAIL: elle olusturun" }
