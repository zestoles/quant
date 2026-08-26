# c2 zinciri — ARŞİV (çift kayıt, 2 satır)

**Arşivlenme:** 2026-08-25 · **Sebep:** benim yazdığım kodda sıralama hatası

## Ne oldu

Yeni `76_c5_research_shadow.py` ilk kez koşturulduğunda:

1. `c2_gozlem` başarıyla çalıştı ve kanıt zincirine bir satır **yazdı**.
2. Hemen ardından `rm_gozlem`, `C5_CONTRACT_RM.yaml`'ın bozuk YAML'ı yüzünden
   `ScannerError` ile **çöktü**.
3. `main()` çöktüğü için dedup kaydını tutan `state.json` **hiç diske
   inmedi** — o kayıt yalnızca `main()` sonunda yazılıyordu.
4. İkinci koşuda `state` aynı slotu bilmediği için c2 satırı **tekrar** yazıldı.

Sonuç: `2026-08-25T23` slotu için iki satır.

`106_evidence_auditor` bunu `duplicate id 2026-08-25T23` olarak yakaladı ve
`92_healthcheck` `ACTION_REQUIRED` verdi. Denetim zinciri amacına uygun çalıştı.

## Düzeltme

`yaz_ve_kapat()` eklendi: kanıt satırı ve dedup kaydı **aynı anda** kalıcı olur
(`os.fsync` ile). Kolektörün geçerli/geçersiz bütün çıkış yolları bu fonksiyondan
geçer; artık iki adım arasında bir çöküş çift kayıt üretemez.

Not: aynı hata deseni eski kolektörde de vardı (satır önce, `state` sonra) ama
araya giren bir çöküş yaşanmadığı için görünmemişti.

## Bu zincirdeki satırlar

İkisi de `gecerli: true` ve içerik olarak aynı gözlemdir; ekonomik bir yanlışlık
taşımazlar. Yine de zincir bütünlüğü kuralı gereği silinmediler, buraya alındı
ve zincir GENESIS'ten yeniden başlatıldı.
