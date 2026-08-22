' Faz 5 panel başlatıcı — masaüstü kısayolu bunu çalıştırır.
' Sunucu çalışmıyorsa arka planda (penceresiz) başlatır, sonra tarayıcıyı açar.
' Zaten çalışıyorsa yalnızca tarayıcıyı açar.

Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\quant"

On Error Resume Next
sh.Run """C:\quant\.venv\Scripts\pythonw.exe"" ""C:\quant\scripts\41_faz5_panel_sunucu.py""", 0, False
If Err.Number <> 0 Then
    Err.Clear
    sh.Run """C:\quant\.venv\Scripts\python.exe"" ""C:\quant\scripts\41_faz5_panel_sunucu.py""", 0, False
End If
On Error GoTo 0

WScript.Sleep 3000
sh.Run "http://127.0.0.1:8765"
