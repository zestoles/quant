# Kapı fizibilitesi — donmuş eşikler geçilebilir mi?

**Üretim:** 2026-08-26T11:31:23.724178+00:00 · **OOS gün:** 1270

Eşikler DEĞİŞTİRİLMEDİ. Bu çalışma yalnızca donmuş eşiklerin
tarihsel OOS verisinde ne sıklıkla sağlandığını ölçer.

Model beklentisi (donmuş): PLAIN %20.2 − EW %-3.3 = **23.5 pp/yıl** seçim değeri

| Pencere | n | seçim>0 | DD | benchmark | sapma≤5pp (yıllık) | sapma≤5pp (pencere) | **HEPSİ (yıllık)** | **HEPSİ (pencere)** |
|---|---|---|---|---|---|---|---|---|
| 14 gün | 1256 | %45.6 | %99.4 | %43.8 | %2.0 | %43.0 | **%1.2** | **%17.2** |
| 30 gün | 1240 | %45.9 | %97.7 | %43.8 | %2.7 | %31.0 | **%1.8** | **%14.0** |
| 60 gün | 1210 | %43.4 | %82.8 | %42.6 | %3.4 | %16.5 | **%2.2** | **%8.8** |
| 90 gün | 1180 | %44.1 | %62.9 | %43.4 | %2.5 | %10.8 | **%1.4** | **%5.7** |
| 180 gün | 1090 | %50.6 | %27.0 | %52.6 | %4.4 | %9.6 | **%1.7** | **%3.2** |

## Seçim değeri dağılımı (yıllıklandırılmış pp)

| Pencere | p10 | medyan | p90 | model sapma medyanı |
|---|---|---|---|---|
| 14 gün | -279.1 | -22.3 | 388.5 | 160.4 |
| 30 gün | -186.8 | -14.1 | 266.1 | 100.7 |
| 60 gün | -108.8 | -16.3 | 244.3 | 84.1 |
| 90 gün | -83.0 | -13.4 | 257.0 | 72.3 |
| 180 gün | -49.7 | 1.8 | 250.4 | 58.8 |
