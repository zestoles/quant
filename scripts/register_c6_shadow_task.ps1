# QuantV2 reziduel-momentum arastirma kolektoru (saatlik :43).
#
# 2026-08-25: 80_c6_shadow.py -> 108_momentum_forward_kolektor.py c6resid.
# Gerekce: 80 donmus spec'ten sapiyordu (S2 sabit-kodlu 12 sembollu evren,
# S6 yarim gunluk mum, S7 sessiz evren daralmasi) ve gorev 0xC000013A ile
# oluyordu. Ayrinti:
# measurements/archive/c6a_pre_s2_fix_20260825/NEDEN_ARSIVLENDI.md
$py = "C:\quant\.venv\Scripts\python.exe"
$script = "C:\quant\scripts\108_momentum_forward_kolektor.py"
schtasks /Create /F /TN "QuantV2-C6Shadow" /SC HOURLY /MO 1 /ST 00:43 /TR "`"$py`" `"$script`" c6resid"
if ($LASTEXITCODE -eq 0) {
    Write-Output "TASK OK: QuantV2-C6Shadow -> 108 c6resid (saatlik :43)"
} else { Write-Output "TASK FAIL: elle olusturun" }
