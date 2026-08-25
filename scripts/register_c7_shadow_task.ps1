# QuantV2 plain-momentum forward kolektoru (saatlik :53).
#
# 2026-08-25: 85_c7_shadow.py -> 108_momentum_forward_kolektor.py.
# Gerekce: 85 donmus C7 spec'inden sapiyordu (S2 sabit-kodlu 12 sembollu
# evren, S6 yarim gunluk mum, S7 sessiz evren daralmasi). Ayrinti:
# measurements/archive/c7plain_pre_s2_fix_20260825/NEDEN_ARSIVLENDI.md
$py = "C:\quant\.venv\Scripts\python.exe"
$script = "C:\quant\scripts\108_momentum_forward_kolektor.py"
schtasks /Create /F /TN "QuantV2-C7Shadow" /SC HOURLY /MO 1 /ST 00:53 /TR "`"$py`" `"$script`""
if ($LASTEXITCODE -eq 0) {
    Write-Output "TASK OK: QuantV2-C7Shadow -> 108 (saatlik :53)"
} else { Write-Output "TASK FAIL: elle olusturun" }
