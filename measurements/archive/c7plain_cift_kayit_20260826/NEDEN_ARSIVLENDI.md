# c7plain zinciri — ARŞİV (çift kayıt, 7 satır)

**Arşivlenme:** 2026-08-26 · **Sebep:** eşzamanlılık yarışı (benim hatam)

## Ne oldu

Slot `2026-08-26T02` için iki satır yazıldı. İçerikleri birebir aynı; ekonomik
bir yanlışlık taşımıyorlar. Sorun zincirin **slot tekilliği** kuralında.

Kök neden bir **kontrol-et/kullan yarışı** (TOCTOU):

```
1. state.json oku  ->  slot yazilmis mi?
2. hayirsa KANIT SATIRINI YAZ
3. state.json'a slotu isle
```

Zamanlanmış görev `QuantV2-C7Shadow` `:53`'te koşarken, `89_dr_faults`
kampanyası idempotentlik testi için aynı kolektörü elle çalıştırdı. İkisi de
1. adımı diğerinin 3. adımından önce yaptı → iki satır.

Windows görev ayarındaki `MultipleInstances: IgnoreNew` yalnızca **görevin
kendisinin** ikinci kez başlamasını engeller; dışarıdan gelen koşuya karşı
koruma sağlamaz.

## Düzeltme

`src/quant/v2/kilit.py` — kolektörler için tek-örnek kilidi. Üç kolektörün
(66 carry, 76 research, 108 momentum) hepsi artık kilidin altında koşuyor.
Kilit dosyası PID + zaman damgası taşır; sahibi ölürse (TK-1'de olağan)
`ttl` sonra bayat sayılıp devralınır, böylece ölü bir kilit kolektörü süresiz
durduramaz.

Eşzamanlılık testi (iki süreç aynı anda):

```
surec A: baska bir ornek calisiyor (c7plain); atlandi
surec B: slot zaten: 2026-08-26T03
satir: 7 -> 7
```

K6 gereği kilit projenin öz-test kapısına eklendi:
`08_modul_oz_testleri.py -> tek_ornek_kilidi (7/7)`. Toplam 190 -> 197.

## Not

Bu, c7plain zincirinin üçüncü yeniden başlatılmasıdır. İlk ikisi spec
uyumsuzluğu (yanlış evren, yanlış ağırlık) yüzündendi; bu ise altyapı
hatasıydı. Kanıt kaybı ~5 saattir. Zincir bütünlüğünü sonradan onarmak yerine
temiz başlatmak tercih edildi; `106_evidence_auditor` bozuk zinciri sessizce
kabul etmez.
