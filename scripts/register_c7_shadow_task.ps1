$py = "C:\quant\.venv\Scripts\python.exe"
schtasks /Create /F /TN "QuantV2-C7Shadow" /SC HOURLY /MO 1 /ST 00:53 /TR "`"$py`" `"C:\quant\scripts\85_c7_shadow.py`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-C7Shadow (saatlik :53)" } else { Write-Output "TASK FAIL" }
