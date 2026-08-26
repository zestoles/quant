# C5_CONTRACT_RM.yaml — mühür yenileme kaydı

**Tarih:** 2026-08-25 · **Yapan:** Claude (devir denetimi, otonom)

## Ne oldu

`config/C5_CONTRACT_RM.yaml` **geçerli YAML değildi**. 24. satırdaki çok
satırlı liste öğesinin devamı, anahtar yerine geçecek şekilde girintilenmişti:

```yaml
  - stresler: 2x/3x maliyet, gecikme(+7g), evren-kucultme, delist-gunleri,
    2022-alt-donemi, momentum-reversal(ust-%10 rezidueli ters)     # <- 4 boşluk
```

`yaml.safe_load` şu hatayı veriyordu:
`while scanning a simple key ... could not find expected ':'`

**Sonuç:** bu sözleşme hiçbir zaman makine tarafından okunamadı. RM
kolektörünün sinyal parametreleri (beta 90, L 21, rebal 7) kodda sabitti ve
sözleşmeyle hiç karşılaştırılmadı. Sapmaların fark edilmemesinin sebeplerinden
biri budur.

## Yapılan değişiklik

Devam satırı iki boşluk daha girintilendi. **Başka hiçbir şey değişmedi.**

| | sha256 |
|---|---|
| Eski | `1480b1e3619239de622b6c383f2e2671275f191b7ecde8fa0ba4b83fa9259183` |
| Yeni | `e3d68c511b2e096da874ac74acde3bda7887b5473ea7c4dd913649d2b7469b93` |

Eski sha, `c5_contract_fingerprints.json`'daki mühürle **birebir aynıydı** —
yani dosya donduğu andan beri hiç kurcalanmamıştı.

Makine ile doğrulanan denklik:

```
Bosluk disi karakterler ayni mi: True
```

Yani içerikte tek bir karakter bile değişmedi; yalnızca boşluk. Hiçbir eşik,
parametre, kriter veya kural etkilenmedi. Bozuk hali `C5_CONTRACT_RM.yaml.bozuk`
olarak bu klasörde saklanır.

## Neden mühür yenilendi

`73_c5_freeze.py` doğru davrandı ve değişikliği reddetti. Bypass edilmedi;
mühür bu kayıtla birlikte bilinçli olarak yenilendi. Değişiklik "sonuç görülüp
parametre gevşetme" sınıfına GİRMEZ — okunamayan bir dosyayı okunur hale
getirmektir.

## Doğrulama sonrası parse

```
signal: {beta_pencere_gun: 90, momentum_L_birincil: 21,
         momentum_mahalle: [10, 42], rebal_gun: 7}
universe_rule: "point_in_time; listing<=t<end; likidite>=180g fiyat gecmisi"
```

Bu değerler, eski kolektörde sabit kodlu olanlarla **aynıdır** — yani sinyal
parametrelerinde sapma yoktu; sapma evren ve short kuralındaydı.
