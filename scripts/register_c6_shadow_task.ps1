$py = "C:\quant\.venv\Scripts\python.exe"
schtasks /Create /F /TN "QuantV2-C6Shadow" /SC HOURLY /MO 1 /ST 00:43 /TR "`"$py`" `"C:\quant\scripts\80_c6_shadow.py`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-C6Shadow (saatlik :43)" } else { Write-Output "TASK FAIL" }
