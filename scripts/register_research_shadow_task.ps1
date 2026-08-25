$py = "C:\quant\.venv\Scripts\python.exe"
$script = "C:\quant\scripts\76_c5_research_shadow.py"
schtasks /Create /F /TN "QuantV2-ResearchShadow" /SC HOURLY /MO 1 /ST 00:23 /TR "`"$py`" `"$script`""
if ($LASTEXITCODE -eq 0) { Write-Output "TASK OK: QuantV2-ResearchShadow (saatlik :23)" } else { Write-Output "TASK FAIL" }
