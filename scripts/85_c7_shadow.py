"""DEVRE DISI - 2026-08-25. Yerine: 108_momentum_forward_kolektor.py c7plain

Bu kolektor donmus spec'ten sapiyordu ve sapma kanit zincirine sessizce
yaziliyordu:

  S2  sabit-kodlu 12 sembollu evren (45 uyeli PIT havuzunun alfabetik basi,
      CHZ'de kesik) -- sozlesme point-in-time evren sart kosuyor
  S6  fetch_ohlcv("1d") son mumu bugunun TAMAMLANMAMIS gunuydu
  S7  fetch hatasi yutuluyor, daralmis evren zincirde ayirt edilemiyordu

Orijinal kod ve arsivlenen kanit zinciri:
  measurements/archive/c7plain_pre_s2_fix_20260825/

Bu dosya kasitli olarak calismaz; yanlislikla eski kolektorun kanit uretmesini
onler.
"""

print("DEVRE DISI: bu kolektor donmus spec'ten sapiyordu.")
print("Kullan: python 108_momentum_forward_kolektor.py c7plain")
raise SystemExit(3)
