# TASARIM KISITLARI

Bu dosya, **ölçülmüş** gerçeklerden türeyen ve projenin tamamını bağlayan
kısıtları toplar. Her kısıt bir ölçüme dayanır; kaynağı ve ölçüm tarihi
belirtilir. Tahmine veya sezgiye dayanan hiçbir madde buraya girmez.

Yeni bir bileşen tasarlanırken bu dosya **önce** okunur.

---

## TK-1 — Makine herhangi bir anda, uyarısız ölebilir

> **Bu sistem, ortalama 4,3 saatte bir ve çoğu zaman uyarısız kapanan bir
> makinede çalışacaktır. 45 günde 54 oturum, 6 beklenmedik kapanma, 0 uyku
> olayı ölçülmüştür. Bu nedenle sistemin hiçbir bileşeni "çalışmaya devam
> edeceğim" varsayımı yapamaz. Her bileşen, herhangi bir anda hiçbir uyarı
> olmadan öleceğini varsayarak tasarlanır: durum sürekli diske yazılır, her
> başlangıçta mutabakat yapılır, yarım kalmış işlem her zaman mümkündür.**

### Kaynak

- **Rapor:** [`reports/03_kesinti_profili.md`](../reports/03_kesinti_profili.md)
- **Ham veri:** `measurements/07_kesinti_adli_analiz.json`
- **Ölçüm tarihi:** 2026-08-19 (45 günlük pencere: 2026-07-05 … 2026-08-19)
- **Ölçüm koşulu:** bilgisayar normal şekilde kullanılmaya devam edilmiştir;
  ölçüm için hiçbir davranış değiştirilmemiştir.

### Ölçülen rakamlar

| Büyüklük | Değer |
|---|---|
| Oturum sayısı (45 gün) | 54 |
| Temiz kapanış | 47 |
| **Beklenmedik kapanış** | **6** |
| Uyku/uyanma olayı | **0** |
| Kesintisiz çalışma — min | 0,01 saat |
| Kesintisiz çalışma — p25 | 2,08 saat |
| **Kesintisiz çalışma — medyan** | **4,32 saat** |
| Kesintisiz çalışma — p75 | 8,95 saat |
| Kesintisiz çalışma — maks | 39,92 saat |

Beklenmedik kapanmaların hiçbiri mavi ekran değil (`BugcheckCode = 0`, çökme
dökümü yok). İki imza ayırt edildi: **ani güç kaybı** ve **askıda kalan
kapanma**. Makine masaüstü olduğu için şebeke elektriğiyle arasında tampon yok.

### Bağlayıcı sonuçlar

Her bileşen aşağıdakileri sağlamak zorundadır:

1. **Durum sürekli diske yazılır.** İlerleme yalnızca bellekte tutulmaz. Yazma
   işlemi tamamlandığında veri fiilen disktedir (`flush` + `fsync`), işletim
   sistemi tamponunda değil.
2. **Yazma atomiktir.** Süreç yazmanın ortasında ölürse yarım dosya kalmaz;
   ya eski hâli ya yeni hâli bulunur. Geçici dosya + `os.replace` deseni.
3. **Her başlangıçta mutabakat yapılır.** Bileşen açıldığında "nerede kalmıştım"
   sorusunu diskteki duruma bakarak yanıtlar; sıfırdan başlamaz ve tamamlanmış
   işi tekrarlamaz.
4. **Yarım kalmış iş her zaman mümkündür.** Yarım indirilmiş dosya, yarım
   yazılmış satır, yarım tamamlanmış dönüşüm normal karşılanır ve tespit
   edilebilir olmalıdır — sessizce "tamam" sayılmaz.
5. **Uzun süren hiçbir iş tek parça değildir.** 4,32 saatlik medyanı aşan her
   iş, aşamalara bölünür ve her aşama ayrı ayrı kalıcılaştırılır.
6. **Ölmeye dayanıklılık iddia değil, test edilir.** Bileşen gerçekten
   öldürülür, yeniden başlatılır ve (a) veri bozulmadığı, (b) tamamlanmış işin
   tekrarlanmadığı gösterilir. Bu, `docs/sessiz_hata_kurallari.md` **K6**
   kuralının bu kısıta özel hâlidir.

### Uygulanma durumu

| Bileşen | Durum |
|---|---|
| Ölçüm kaydı (`src/quant/kayit.py`) | ✅ her satırda `fsync`, öldürme testi geçti |
| Künye/atomik yazma (`src/quant/provenance.py`) | ✅ `.tmp` + `os.replace` |
| Dayanıklılık sondası | ✅ durum dosyası, özgün bitişe devam, 3 oturum |
| Boyut ölçümü | ✅ kısmi sonuç kaydı |
| **Veri indirici** | ✅ manifest + `.part` + öldürme testi (Adım 3) |
| Parquet dönüşümü | ✅ dosya bazında atomik, tamamlananlar atlanır |

---

## TK-2 — İnternet bağlantısı kısa süreli kesilir

Ölçüm penceresinde sonda çalışırken **2 ağ kesintisi** gözlendi: 30,4 sn ve
32,0 sn. İkisinde de birbirinden bağımsız iki anycast hedefi aynı anda düştü,
yani tek bir hedefe özgü değil, yerel bağlantı kaybı.

- **Kaynak:** [`reports/03_kesinti_profili.md`](../reports/03_kesinti_profili.md) §1.2
- **Ölçüm tarihi:** 2026-08-17 … devam ediyor

### Bağlayıcı sonuç

Ağ üzerinden yapılan her iş, **onlarca saniyelik** kesintileri normal kabul
eder: yeniden deneme üstel bekleme ile yapılır, tek bir başarısızlık işi
iptal ettirmez, ve kesintinin kendisi kaydedilir (sessizce yutulmaz).

### Ek — 2026-08-21, bağlantı 30→900 Mbps yükseltmesi sonrası ön gözlem

**Bu bir ekleme, yukarıdaki ölçüm/sonuç SİLİNMEDİ.** Kullanıcının interneti
yükseltildi; 48 saatlik yeni bir ölçüm penceresi açıldı ama ~10,7 saat
sonra kullanıcı kararıyla erken durduruldu (tam rapor:
`reports/15_baglanti_yeniden_olcum.md`).

- **Ağ kesintisi (tüm hedefler aynı anda düşer):** 0 gözlendi (10,7 saatte;
  eski orana göre beklenen ~1,3 — küçük örneklem, istatistiksel olarak
  belirleyici DEĞİL).
- **Gecikme medyanı değişmedi** (tcp_baglanti p50 46,02→45,90ms,
  tcp_avrupa_dc p50 80,65→78,44ms) — fiziksel mesafe kaynaklı gecikme
  hipotezi doğrulandı.
- **Kuyruk gecikmesi ve başarısızlık oranı belirgin iyileşti**
  (tcp_avrupa_dc başarısızlık %18,0→%0,4; dns p95 300,70ms→10,99ms) —
  eski düşük bant genişliğinde tıkanma/paket kaybı olduğunu düşündürüyor.

**Bağlayıcı sonuç DEĞİŞMEDİ** (yukarıdaki paragraf aynen geçerli) — 10,7
saatlik bir ön gözlem bunu değiştirmek için yeterli kanıt değil. Tam 48
saatlik ölçüm istenirse ayrı bir turda tamamlanabilir.

---

## TK-3 — Veri yeniden dağıtılamaz

Adım 2 araştırması, kullanılan beş arşivin hiçbirinin açık bir lisans veya
kullanım şartı yayınlamadığını tespit etti. Hiçbir kaynağın şartlarını
karşıladığımız doğrulanmış değildir.

- **Kaynak:** [`reports/01_veri_kaynaklari.md`](../reports/01_veri_kaynaklari.md) §7
- **Ölçüm tarihi:** 2026-08-17

### Bağlayıcı sonuç

İndirilen piyasa verisi yalnızca bu makinede yerel araştırma için kullanılır.
Proje paylaşılırsa **yalnızca kod paylaşılır**. `config/config.yaml` →
`veri.yeniden_dagitim.izin: false`, `.gitignore` → `data/` hariç.

---

## TK-4 — Sistem paylaşılmadan önce LGPL uyumu için gerçek hukuki teyit alınır

Faz 1 framework kararı (NautilusTrader, LGPL-3.0-or-later) sırasında lisans
metni (SPDX kanonik kopyası) doğrudan okunarak, `Strategy` alt sınıflamasının
lisansın kendi tanımına göre "Application" sayıldığı ve paylaşım şartı
doğurmadığı tespit edildi — bkz. `reports/04_framework_karsilastirma.md` §3
madde 1 ve §8. Bu bir metin okuması, **hukuki görüş değildir**.

- **Kaynak:** `reports/04_framework_karsilastirma.md` §8 — karar tarihi
  2026-08-20.
- Bu bir ölçüme değil, bir dış hukuki belgenin okunmasına dayanır; bu yüzden
  TK-1..TK-3'ten farklı olarak "ölçülen rakam" içermez.

### Bağlayıcı sonuç

Bu proje kapsamında **gerçek hukuki teyit yapılmamıştır**. Sistem başkasıyla
paylaşılmadan önce (Faz 6 sonrası, sermaye büyütme kararıyla birlikte
gündeme gelmesi beklenen an) LGPL uyumu bağımsız bir hukuki görüşle teyit
edilir. Bu teyit alınmadan sistem, kod olarak bile, üçüncü bir tarafa
verilmez.

---

## TK-5 — Memurai lisansı, sistem paylaşılmadan önce teyit edilir

NautilusTrader'ın Cache kalıcılığı yalnızca Redis'i destekliyor (bu sürümde
Postgres seçeneği yok — bkz. `docs/sessiz_hata_kurallari.md` S16). TK-1'in
"otomatik başlatmada az arıza noktası" gereksinimi için Redis yerine
**Memurai Developer** (Windows native Redis-uyumlu servis) seçildi —
gerekçe: Docker+konteyner iki katman gerektirirken Memurai tek katman
(Windows servisi), uyarısız kapanma sonrası toparlanmada daha güvenilir.

- **Kaynak:** bu karar — tarih 2026-08-20, kullanıcı tarafından verildi.
- Bu bir ölçüme değil, bir üçüncü parti lisans şartına dayanır; TK-1..TK-3
  gibi "ölçülen rakam" içermez, TK-4 ile aynı sınıftadır.

### Bağlayıcı sonuç

Bu proje kapsamında **Memurai'nin ücretsiz geliştirici sürümünün lisans
şartları teyit edilmemiştir**. Sistem başkasıyla paylaşılmadan veya ticari
kullanıma geçilmeden önce (TK-4'teki an ile aynı — Faz 6 sonrası, sermaye
büyütme kararıyla birlikte) bu teyit ayrıca yapılır. Teyit alınmadan sistem
üçüncü bir tarafa verilmez.
