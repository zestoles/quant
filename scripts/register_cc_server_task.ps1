$py = "C:\quant\.venv\Scripts\python.exe"
schtasks /Create /F /TN "QuantV2-CCServer" /SC HOURLY /MO 1 /ST 00:13 /TR "`"$py`" `"C:\quant\scripts\96_cc_server.py`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-CCServer (saatlik :13, tek-ornek)" } else { Write-Output "TASK FAIL" }
