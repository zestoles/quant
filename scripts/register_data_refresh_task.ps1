# Campaign-4 Part G: gunluk veri tazeleme + watchdog gorevi (Ox Alpha'siz surer).
$py = "C:\quant\.venv\Scripts\python.exe"
$script = "C:\quant\scripts\71_data_watchdog.py"
schtasks /Create /F /TN "QuantV2-DataRefresh" /SC DAILY /ST 00:17 /TR "`"$py`" `"$script`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-DataRefresh (gunluk 00:17)" } else { Write-Output "TASK FAIL" }
