# FAZ 1 — FRAMEWORK VE LİSANS KARŞILAŞTIRMA RAPORU

**Üretim anı (UTC):** 2026-08-20
**Üreten:** Claude Code — bu bir ölçüm scripti çıktısı değil, kaynaklı bir
araştırma raporudur. Karar **kullanıcıya** aittir; bu rapor yalnızca girdi
sağlar (bkz. `docs/PROJE_KURALLARI.md` §5 — "karar senin değil benim").

**Kapsam.** Freqtrade, NautilusTrader, Hummingbot, "kendi çekirdeğimiz".
Hiçbiri kurulmadı, klonlanmadı, çalıştırılmadı — bu saf doküman/kaynak
araştırmasıdır. Üç açık kaynak seçenek için kaynak, sürüm ve erişim tarihi
verilmiş üç ayrı araştırma turuyla toplandı (2026-08-19/20); "kendi
çekirdeğimiz" değerlendirmesi bu repodaki mevcut altyapıya (`src/quant/`)
dayanır.

**Doğrulama etiketi kuralı** (Faz 0'daki checksum ayrımıyla aynı mantık):
bir iddia resmi dokümanda/kaynak kodda **doğrudan görüldüyse** düz yazılır;
görülemediyse **[DOĞRULANMADI]** ile işaretlenir. Hiçbir madde tahminle
kesinmiş gibi sunulmaz.

---

## 1. KRİTER TABLOSU (özet)

| # | Kriter | Freqtrade | NautilusTrader | Hummingbot | Kendi çekirdek |
|---|---|---|---|---|---|
| 1 | Lisans | GPL-3.0 — türev soru **gri alan** | LGPL-3.0-or-later — türev soru **çözüldü**, lisans metni subclass'ı "Application" sayıyor, paylaşım şartı yok | **Apache-2.0** — kopyleft yok, en temiz | Tamamen bizim, sınır yok |
| 2 | TK-1 (çökme kurtarma) | SQLite + borsa senkronu; resmi "reconciliation" sayfası yok | **Resmi, belgeli reconciliation** (Redis/Postgres cache, netlik toleransları tanımlı) | SQLite ama belgeli reconciliation yok; gerçek state-drift bug kayıtları var | Sıfırdan yazılır; Faz 0'ın manifest+journal deseni (`indirici.py`) uyarlanabilir ama trading'de kanıtlanmamış |
| 3 | Backtest/canlı ortaklığı | Aynı strateji kodu, ama bilinen davranış farkları (çağrı sıklığı, ücret) | Aynı motor iddiası + resmi liste (Cache, MessageBus, Portfolio, Actors...) | Mimari hâlâ birleştiriliyor (2026-03 not) — olgun değil | Tasarımda garanti edilebilir ama inşa maliyeti bize ait |
| 4 | Maliyet modeli | Ücret/min-emir var, kayma sınırlı (%5 tavan), kısmi dolum yok | Yapılandırılabilir `FeeModel`+olasılıksal `FillModel`; dolum simülasyonu "basitleştirilmiş" (açık issue) | Yalnızca düz "Trade Cost %" — kayma/kısmi dolum yok | Faz 0'ın ölçtüğü gerçek kademeleri (14_maliyet_envanteri.py) doğrudan kodlarız |
| 5 | K6/determinizm | Örtük (aynı veri→aynı sonuç varsayımı), pytest CI çok platformlu | **Açık mimari iddia** (deterministik, tek iş parçacıklı, sıralı olay teslimi) | Kanıt bulunamadı — CI/coverage izi yok | K6 zaten disiplinimiz; ama execution engine'i sıfırdan test etmek gerekir |
| 6 | Faz 3 uyumu | Walk-forward yerleşik değil; DataFrame export **var** (`load_backtest_data`) | Walk-forward yerleşik değil; DataFrame export doğal (pandas/pyarrow çekirdek bağımlılık) | Optuna ile parametre taraması var; DataFrame export doğrulanmadı | Zaten sıfırdan yazılacak — hiçbirinde yerleşik yok |
| 7 | Veri uyumu | feather/json/parquet destekli ama dış parquet'in doğrudan okunması **doğrulanmadı** | **Doğrudan okumuyor** — wrangler dönüşümü zorunlu, yeni sessiz hata yüzeyi | Native parquet izi yok | Kanonik şemamız zaten native |
| 8 | Bakım | Aylık sürüm, 90 günde 327 commit, 0 açık "bug", **3.14 resmi listelenmiş** | Neredeyse günlük commit, 90 günde 275 PR, **cp314 win_amd64 wheel PyPI'de doğrulandı** | Aktif ama 3.14 resmi beyanı yok; numba/TA-Lib 3.14 desteği çok yeni | N/A — bakım yükü bize ait |
| 9 | Bağımlılık | ~38 bağımlılık, TA-Lib (C) en ağır | ~11 çekirdek + gömülü Rust ikili (~113 MB), öğrenme eğrisi dik (proje kendi kabul ediyor) | 51 bağımlılık, çoğu ilgisiz blockchain SDK'sı | Sıfır yeni bağımlılık dayatması; her şeyi biz seçeriz |

---

## 2. FREQTRADE

**Kaynak:** `github.com/freqtrade/freqtrade` (develop branch), `freqtrade.io` resmi doküman. Erişim: 2026-08-19.

**1 — Lisans.** `LICENSE` dosyası standart GPLv3 metni; `pyproject.toml`
`license = {text = "GPLv3"}` yazıyor — SPDX normalize edilmemiş, **-only mı
-or-later mı belirtilmemiş [DOĞRULANMADI]**. Kullanıcının `IStrategy`'yi
miras alan strateji kodunun GPL kapsamına girip girmediği konusunda
Freqtrade'in kendi SSS'sinde **hiçbir açık ifade yok**. FSF'nin genel eklenti
yorumu (aynı süreçte, base class miras alan kod genelde "combined work"
sayılır) buraya uygulanabilir ama bu proje-özel bir hüküm değil.
**[DOĞRULANMADI / GRİ ALAN]** — sistemi paylaşma niyeti olduğu için bu tek
başına önemli bir risk.

**2 — TK-1.** Açık pozisyon/emir SQLite'a yazılıyor (`tradesv3.sqlite`).
Çalışma döngüsü her turda borsadan emir durumunu çekiyor — yeniden başlatma
sonrası da bu döngü çalışır, dolayısıyla bir tür senkron var. Ama "reconcile"
kelimesi kod tabanında **bulunamadı**; adanmış bir mutabakat tasarımı/sayfası
yok. **Kısmen doğrulandı**, kenar durumlar (süreç ölü iken gerçekleşen bir
dolum) için garanti yok.

**3 — Backtest/canlı.** Resmi iddia: "tek satır değiştirerek aynı kod
backtest/paper/canlı çalışır." Ama belgeli farklar var: backtest mum başına
en fazla bir kez çağrı yapar, canlı ~5 saniyede bir; ücret backtest'te
borsanın en düşük varsayılan kademesini kullanır, canlıda gerçek uygulanan
ücreti. GitHub issue'larında (#8518, #11480, #4976, #8542) kullanıcı
raporlu backtest/canlı sapmaları var.

**4 — Maliyet.** Limit emir kayma varsaymıyor (mum aralığındaysa dolar);
market emir için %5 tavanlı kayma simülasyonu var. Kısmi dolum
modellenmiyor. Ücret `--fee` ile elle girilir — Binance'in kademeli
yapısı otomatik çekilmiyor. Minimum emir kısıtları backtest'te de
uygulanıyor.

**5 — K6.** Backtest export'u, sonucu yeniden üretilebilir kılmak için
strateji dosyası + sanitize config'i birlikte kaydediyor — örtük
determinizm iddiası. CI (`pytest`, Linux/macOS/Windows) mevcut; güncel
coverage yüzdesi **[DOĞRULANMADI]**.

**6 — Faz 3.** Hyperopt'ta yerleşik walk-forward **yok** — alt dönemler
elle koşulup birleştirilmeli. `load_backtest_data()`/`load_backtest_stats()`
sonuçları pandas DataFrame'e çeviriyor; CPCV/PBO/DSR/Monte Carlo dışarıda
kurulabilir. Deneme sayısı (`-e/--epochs`) elle takip edilir, çoklu koşu
üzerinden otomatik toplanmıyor.

**7 — Veri.** `feather`/`json`/`parquet` destekleniyor, `convert-data`
komutu var. Dış bir parquet'in (farklı kolon adlarıyla) doğrudan
okunabildiği **[DOĞRULANMADI]** — muhtemelen `date/open/high/low/close/volume`
adlandırmasına uyum gerekiyor.

**8 — Bakım.** Son sürüm **2026.7** (2026-07-31). Son 90 günde **327
commit**. Açık issue **29**, "Bug" etiketli **0**. `pyproject.toml`
`requires-python = ">=3.11"`, sınıflandırıcılarda **Python 3.14 açıkça
listelenmiş** — doğrulandı.

**9 — Bağımlılık.** ~38 doğrudan bağımlılık: `ccxt`, `SQLAlchemy`,
`numpy`, `pandas`, `TA-Lib` (C kütüphanesi — Windows'ta en büyük kurulum
sürtünmesi), `python-telegram-bot` vb. Docker kurulumu önerilen yol.

---

## 3. NAUTILUSTRADER

**Kaynak:** `github.com/nautechsystems/nautilus_trader`, `nautilustrader.io/docs`, PyPI JSON API. Erişim: 2026-08-19.

**1 — Lisans.** `pyproject.toml`: `LGPL-3.0-or-later` — **doğrulandı**.
`LICENSE` dosyası doğrudan çekilip incelendi (2026-08-20): FSF'nin standart
LGPLv3 metni, hiçbir yerel değişiklik yok.

**Türev soru — ÇÖZÜLDÜ (gri alan değil).** LGPLv3'ün kendi metni (SPDX
kanonik kopyası üzerinden doğrulandı, 2026-08-20), Bölüm 0 Tanımlar'da bu
senaryoyu doğrudan isimlendiriyor: *"Defining a subclass of a class defined
by the Library is deemed a mode of using an interface provided by the
Library."* Yani `Strategy`'yi miras alan kod, lisansın kendi tanımına göre
**"Application"** — kütüphaneye dayalı değil, onu kullanan ayrı bir çalışma.
Bölüm 4 (Combined Works), bir Combined Work dağıtılırken bildirim (a),
lisans metinleri (b), telif bildirimleri (c) ve kullanıcının kütüphaneyi
değiştirilmiş bir sürümle **değiştirebilmesini** (d) şart koşuyor — Python'da
bu, paketi `pip` ile değiştirmek kadar basit, ekstra mühendislik gerekmiyor.
**Uygulamanın kendi kaynak kodunun paylaşılması hiçbir koşulda şart değil.**
Tek istisna: NautilusTrader'ın kendi kaynağını değiştirip o değişikliği
dağıtmak — bu durumda yalnızca o değişiklikler LGPL'e tabi olur, kullanıcı
kodu değil.

Kalan tek belirsizlik: resmi lisans sayfası bir cümlede "proprietary
products, services, compiled binaries, encrypted container images, hosted
services, and subscription-based offerings are governed by separate terms"
diyor, bunu açmıyor — muhtemelen NautilusTrader'ın kendi ticari/barındırılan
ürünlerine işaret ediyor, bu projenin yerel kullanımını kısıtladığına dair
işaret yok. **[DOĞRULANMADI]**, ama karara engel değil. Nihai teyit için
gerçek hukuki görüş önerilir (DURUM.md §6 genel lisans maddesiyle uyumlu),
ama bu onaylanmadan önce alınacak standart bir adım, projeyi durduran bir
şey değil.

**2 — TK-1.** Bu kriterde açık ara en güçlü seçenek. Cache; bellek içi
varsayılan, isteğe bağlı **Redis** veya **PostgreSQL** ile kalıcı.
`LiveExecEngineConfig.load_cache=true` varsayılanla, düğüm yeniden
başladığında kalıcı cache durumunu **borsaya bağlanmadan önce** geri
yüklüyor. Ayrı, adanmış bir **"Reconciliation" doküman sayfası** var:
emir→dolum→pozisyon mutabakatı başlangıçta ve çalışma sırasında sürekli;
belgeli değişmezler (miktar borsayla eşleşmeli, ortalama giriş fiyatı
%0,01 toleransla, PnL bütünlüğü). Bilinen sınırlar da belgeli (bazı
borsalar eski emir verisini filtreliyor; "yalnızca açık emirler" API'leri
kayıp/kapanmış ayrımı yapamıyor → yeniden başlamadan önce hesabı düzleştirme
önerisi var).

**3 — Backtest/canlı.** Resmi iddia: aynı kaynak kod hem backtest hem
canlıda, yeniden yazım yok. Paylaşılan bileşenler açıkça sayılmış: Cache,
MessageBus, Portfolio, Actors, Strategies, Execution Algorithms. Ağ
gecikmesinin backtest'te simüle edilip edilmediği **[DOĞRULANMADI]**.

**4 — Maliyet.** `FillModel` olasılıksal (limit/stop dolum olasılığı,
kayma olasılığı, sabit `random_seed` ile tekrarlanabilir). `FeeModel`
(ör. `MakerTakerFeeModel`) enstrüman bazlı gerçek kademe girişine izin
veriyor. Açık bir geliştirme issue'su (#2194) mevcut dolum simülasyonunun
"basitleştirilmiş" olduğunu itiraf ediyor — kısmi dolum gerçekçiliği
sınırlı olabilir.

**5 — K6.** Mimari düzeyde açık determinizm iddiası: tek iş parçacıklı
motor, BTreeMap sıralı zamanlayıcılar, `ts_event` sıralı olay teslimi.
Ayrı Python (`pytest`) ve Rust (`cargo nextest`) test paketleri var,
bileşen izolasyonu resmi geliştirici kılavuzunda teşvik ediliyor. Güncel
coverage yüzdesi **[DOĞRULANMADI]** (Codecov rozetine ulaşılamadı).

**6 — Faz 3.** `BacktestRunConfig`/`BacktestNode` mimarisi parametre
taraması için tasarlanmış (çoklu config tek node'a beslenebilir) ama
walk-forward/CPCV/PBO/DSR/Monte Carlo **yerleşik değil** — dış döngü
kullanıcı tarafından yazılır. `pandas`/`pyarrow` çekirdek bağımlılık
olduğu için DataFrame'e aktarım doğal.

**7 — Veri.** **Kritik nokta.** `ParquetDataCatalog` dış parquet'i
doğrudan okumuyor — iki adım gerekiyor: bir "loader" veriyi pandas
DataFrame'e okur, bir "wrangler" (`BarDataWrangler`) bunu NautilusTrader'ın
kendi bar nesnelerine (nanosaniye `ts_event`/`ts_init`, sabit noktalı
`Price`/`Quantity`) çevirir. Bu, projenin **S10/S11/S12 sınıfı** hatalarla
tam örtüşen yeni bir yüzey: birim (ms/µs/ns) veya kolon eşleme hatası
sessizce yanlış bar üretebilir. Kanonik OHLCV→bar örneği için resmi genel
bir "cookbook" bu araştırmada bulunamadı (yalnızca Binance order-book-delta
örneği doğrulandı) — orta karmaşıklıkta glue code gerekli, sıfır değil.

**8 — Bakım.** Son sürüm **v1.231.0** (2026-08-02). Son 90 günde **275
merge edilmiş PR**, pratikte günlük commit. Açık issue **106**, "bug"
etiketli **14**, "critical" etiketli **0** (etiket kullanılmıyor olabilir).
`requires-python = ">=3.12,<3.15"`, sınıflandırıcılarda 3.12/3.13/3.14.
Windows+3.14 engelleyici issue #3129 (2025-10-30 açıldı, **2025-11-25
kapandı**, `msgspec` engeldi). **PyPI JSON API'de doğrudan doğrulandı:**
`nautilus_trader-1.231.0-cp314-cp314-win_amd64.whl` mevcut — kaynaktan
derleme gerekmiyor. Tek belgeli çekince: Windows'ta yalnızca standart
hassasiyetli (64-bit) wheel var (MSVC `__int128` yok).

**9 — Bağımlılık.** Çekirdekte ~11 bağımlılık (`numpy`, `pandas`,
`pyarrow`, `msgspec`, `fsspec` vb.) + gömülü Rust/Cython ikili (~113 MB
platform başına). Ağırlık asıl derlenmiş çekirdekte. Öğrenme eğrisi resmi
olarak "dik" diye yazılmasa da proje kendi `ROADMAP.md`'sinde eğitici
sayısını artırma hedefini koyarak dolaylı kabul ediyor.

---

## 4. HUMMINGBOT

**Kaynak:** `github.com/hummingbot/hummingbot`, `hummingbot.org` resmi doküman. Erişim: 2026-08-19/20.

**1 — Lisans.** `LICENSE` dosyası **Apache-2.0**, doğrulandı — üç
seçenek arasında en temiz olan bu. Kopyleft yok; kullanıcı kendi
controller/strateji kodunu tamamen kapalı tutabilir, paylaşma
yükümlülüğü yalnızca Hummingbot'un kendi kodunu **yeniden dağıtırken**
doğar (bildirim/lisans notlarını koru). `NOTICE` dosyası bulunamadı
(**[DOĞRULANMADI olarak yok]** — pratik önemi düşük).

**2 — TK-1.** En zayıf olduğu kriter. SQLite'a kalıcı yazma var ama
**resmi bir mutabakat/reconciliation sayfası bulunamadı**. Mimari blog
yazısı yalnızca genel bir "ağ kesintisinden kendini toparlama" felsefesinden
bahsediyor, çökme sonrası borsa-durumu senkronizasyonunu ele almıyor.
Somut kanıt: GitHub issue #5122 (AscendEX'te iptal hatasından kurtulamama)
ve #6716 (dYdX'te emirlerin "askıda" kalması) — **gerçek state-drift
vakaları belgeli**. Projenin 4,32 saatlik medyan çalışma süresiyle bu,
görmezden gelinemeyecek bir açık.

**3 — Backtest/canlı.** V2 "Controller"/"Executor" mimarisi hem backtest
hem canlı için tasarlanmış ama **v2.13.0 sürüm notları (2026-03-02)**
"Strategy V2 ve script mimarisinin birleştirilmesi"nden bahsediyor —
mimari hâlâ aktif olarak değişiyor, donmuş bir sözleşme değil.
"Geri dönülemez karar" çerçevesinde bu bir risk.

**4 — Maliyet.** Dashboard backtest arayüzünde tek girdi: düz bir
"Trade Cost %". Kayma, kısmi dolum veya gerçek komisyon kademesi/minimum
emir girişi **bulunamadı [DOĞRULANMADI/yok görünüyor]**. Projenin
maliyet-duvarı merkezli doğrulama hattı için bu ciddi bir eksik.

**5 — K6.** CI workflow dosyası beklenen yolda bulunamadı, README'de
coverage rozeti yok. Test derinliği **[DOĞRULANMADI]**.

**6 — Faz 3.** Optuna tabanlı parametre optimizasyonu doğrulandı
(Dashboard backtest). Yerleşik walk-forward **doğrulanmadı**. `quants-lab`
adlı ayrı Jupyter/pandas araştırma reposu var; DataFrame export yolu
doğrudan **doğrulanmadı**. CPCV/PBO/DSR/Monte Carlo hiçbir yerde yok.

**7 — Veri.** Native parquet ingestion izine rastlanmadı. Mumlar
`CandlesFactory` ile çekilip CSV/DataFrame'e aktarılabiliyor gibi
görünüyor ama ilgili sayfa erişilemedi **[DOĞRULANMADI]**.

**8 — Bakım.** Son sürüm **v2.13.0** (2026-03-02). Commit'ler
2026-07-30'a kadar aktif görünüyor. ~68 açık issue (kritik ayrımı yok).
`setup.py`'de Python alt sınırı `>=3.10.12`, üst sınır yok — ama **3.14
için resmi bir destek beyanı yok**. Daha önemlisi: bağımlılıkları olan
`numba` 3.14 desteğini ancak **2025-12-08**'de (v0.63.0), `TA-Lib` Python
wheel'i ise ancak **2026-07-16** civarında (v0.7.1) kazandı — yani bu
makinenin kullandığı Python sürümüyle **ekosistem uyumu çok yeni**,
kırılgan olabilir.

**9 — Bağımlılık.** 51 doğrudan bağımlılık — `numba`, `TA-Lib`,
`Cython`'ın yanında proje kapsamıyla ilgisi olmayan büyük bir blockchain
SDK yükü (`web3`, `eth-account`, `solders`, `xrpl-py`, `aptos-sdk`,
`injective-py`...) — bu proje yalnızca CEX spot/vadeli kullanacağı için
tamamen gereksiz ek yüzey. Yönlü strateji desteği başlangıçta düşünülenden
daha olgun: `DirectionalTradingControllerBase` ayrı bir sınıf, resmi
trend-takip örnekleri (SMA+Bollinger, MACD+Bollinger, Supertrend) mevcut.
Market-making kökenli kavramlar (çoklu seviye kotasyon, envanter eğimi)
yönlü strateji için kullanılmayan ek karmaşıklık olarak kalıyor.

---

## 5. KENDİ ÇEKİRDEĞİMİZ

**Kaynak:** bu repodaki mevcut kod (`src/quant/`), harici araştırma değil.

**1 — Lisans.** Kısıt yok; kod tamamen bizim, istediğimiz lisansla
(MIT/Apache/kapalı) paylaşırız. Tek dış bağımlılık olası adayı `ccxt`
(borsa API istemcisi) **MIT** — kopyleft riski yok.

**2 — TK-1.** Hazır bir "reconciliation" yok ama **desen zaten var**:
`indirici.py`'nin manifest+journal+`.part`+mutabakat deseni (niyet önce
kalıcı journal'a yazılır, sonra eylem yapılır, başlangıçta gerçeklikle
karşılaştırılır) tam olarak trading'in ihtiyaç duyduğu "emir gönderilmeden
önce niyet diske yazılsın, yeniden başlarken borsayla mutabakat yapılsın"
desenidir. Ama bu desen **indirme için kanıtlanmış, emir yürütme için
kanıtlanmamış** — indirmede en kötü sonuç yeniden indirmedir, emirde en
kötü sonuç çift emir veya kaçırılan iptaldir. Hummingbot'un olgun kod
tabanında bile hâlâ state-drift bug'ları olması (§4, madde 2), bu sınıf
problemin ne kadar zor olduğunu gösteriyor.

**3 — Backtest/canlı ortaklığı.** Tasarımda garanti edilebilir (aynı
sinyal fonksiyonunu her iki yolda da çağırmayı zorunlu kılabiliriz) ama
bunun **inşası ve sürdürülmesi tamamen bize ait** — hazır bir motor yok.

**4 — Maliyet modeli.** Avantaj burada: `14_maliyet_envanteri.py`'nin
zaten ölçtüğü gerçek komisyon kademeleri ve minimum emir kısıtları
doğrudan koda gömülür, üçüncü parti bir modelin varsayımlarına
güvenilmez.

**5 — K6.** Disiplin zaten burada (`dogrulama.py`, 129/129 öz-test) —
ama bu, var olan indirme/dönüştürme/sağlık modüllerini kapsıyor; bir
execution engine henüz yazılmadığı için onun testleri de sıfırdan
yazılmalı.

**6 — Faz 3.** Hiçbir seçenekte CPCV/PBO/DSR/walk-forward/Monte Carlo
yerleşik değil (bkz. §2-4, madde 6 hepsinde). Bu, kendi çekirdek
seçmenin **ekstra** bir maliyeti değil — hangi framework seçilirse
seçilsin zaten yazılacaktı.

**7 — Veri uyumu.** Avantaj burada: kanonik parquet şemamız zaten native
formatımız, dönüşüm yok, dolayısıyla S10-S12 sınıfı yeni bir yüzey açılmıyor.

**8-9 — Bakım/bağımlılık.** Bakım yükü tamamen bize ait — hiçbir dış
topluluk arkamızda yok. Bağımlılık dayatması yok, her paketi biz seçeriz.

---

## 6. EK SORULAR

### A. Kendi çekirdeğin gerçek maliyeti ve Faz 0'ın karşıladığı pay

Faz 0 altyapısı (`kayit.py` — çökmeye dayanıklı append-only kayıt,
`provenance.py` — köken künyesi, `dogrulama.py` — K6 öz-test çatısı,
`saglik.py` — otomatik kapı deseni, `config.py` — parametre merkezileşmesi)
sistemin **denetim/dayanıklılık iskeletinin** büyük bir kısmını gerçekten
karşılıyor — bu kod yeniden yazılmayacak, execution engine'in altına
doğrudan oturur.

Ama karşılamadığı, ve en riskli kısım: **borsa emir yürütme ve durum
makinesi**. Kısmi dolum, oran sınırlama, kimlik doğrulamalı yeniden
deneme, yerel niyet ile borsa gerçekliği arasındaki yarış koşulları —
bunlar, olgun framework'lerin **yıllarca üretim kullanımıyla** sertleştirdiği
sınıf problemlerdir. Kanıt: Hummingbot gibi köklü bir projede bile hâlâ
açık state-drift bug'ları var (§4). Sıfırdan yazmak, aynı hataları en kötü
zamanda (Faz 6, gerçek parayla) yeniden keşfetmek anlamına gelir.

**Kaba pay tahmini:** denetim/dayanıklılık iskeleti (%15-20 civarı, zaten
var) — execution/durum-makinesi sertliği (%40-50, en riskli kısım, sıfırdan
ve kanıtlanmamış) — backtest motoru (orta zorlukta, iyi anlaşılmış bir
problem) — Faz 3 istatistik katmanı (her seçenekte zaten sıfırdan
yazılacak, kendi çekirdeğe özgü bir maliyet değil).

### B. Karma yaklaşım

Mümkün, ve aslında **kaçınılmaz bir ölçüde zaten karma**: hiçbir framework
Faz 3'ün istatistik katmanını (CPCV/PBO/DSR/walk-forward/Monte Carlo)
sağlamıyor — bu her durumda kendi kodumuz olacak, `dogrulama.py`'nin K6
disipliniyle test edilerek. Gerçek soru yalnızca **execution/backtest
motorunu** hazır bir framework'ten mi alacağımız yoksa kendimiz mi
yazacağımız.

Bedeli düşük: framework'ün backtest/trade çıktısını pandas DataFrame'e
aktarıp (üçünde de bu yol var veya makul ölçüde inşa edilebilir) üstüne
kendi istatistik katmanımızı kurmak, zaten planlanan bir entegrasyon
noktası — ekstra mimari karmaşıklık değil, var olan bir arayüzü kullanmak.
Faz 0'ın kendi kayıt/künye altyapısını (özellikle "yapılmayan işlemler"
dahil her karar loglansın kuralı, Yol Haritası Bölüm D) framework'ün kendi
loglamasından **bağımsız** sürdürmek de mantıklı — ikisi çakışmaz.

### C. Pişmanlık senaryoları

- **Freqtrade:** GPL "combined work" sorusu aleyhte çözülürse, sistemi
  paylaşma isteği (ileride) tüm strateji kodunun da GPL ile açılmasını
  zorunlu kılar — geri alınamaz. Ayrıca belgeli backtest/canlı sapmaları,
  Faz 3'ün "geçti" dediği bir stratejinin Faz 5/6'da tutmaması riski
  taşır — projenin tüm sessiz-hata disiplini tam bunu önlemek için var.
- **NautilusTrader:** Öğrenme eğrisi Faz 1'in 2-3 haftalık bütçesinin
  çoğunu yer. Wrangler dönüşümü test edilmeden bırakılırsa (K6 uygulanmazsa)
  S10 sınıfı bir hata sessizce üretir. LGPL gri alanı hâlâ açık —
  paylaşmadan önce hukuki görüş şart. Küçük topluluk, 3 saatte bir ölen
  bir makinede gece yarısı bir şey bozulduğunda yanıt süresini uzatır.
- **Hummingbot:** Düz maliyet modeli, projenin tüm kimliğini oluşturan
  maliyet-duvarı analizini (Faz 0 §1.3) gerçekçi biçimde temsil etmez —
  Faz 3'ün "2× maliyette hâlâ pozitif" eşiği (`PROJE_KURALLARI.md` §4,
  madde 12) burada güvenilir ölçülemeyebilir. TK-1 açığı tam ihtiyaç
  duyulan yerde zayıf. Python 3.14 ekosistem uyumu çok taze, ilk ayda
  beklenmedik bir bağımlılık kırılması olası.
- **Kendi çekirdek:** Aylar, olgun framework'lerin zaten çözdüğü emir
  durum makinesi hatalarını yeniden keşfetmeye gider — 8 aylık takvime
  (Yol Haritası Bölüm F) karşı fırsat maliyeti yüksek. Kendi (veya Claude'un
  yazdığı) bir mutabakat hatası, hiçbir dış topluluğun stres testinden
  geçmeden Faz 6'da gerçek parayla ortaya çıkabilir.

---

## 7. SONDA — TERCİH VE GEREKÇE (bağlayıcı değil, karar kullanıcıda)

Belirtilen en ağır kritere (TK-1) göre sıralarsak: **NautilusTrader**
belirgin farkla önde — tek seçenek olarak adanmış, belgeli bir
mutabakat sözleşmesi sunuyor, ve bu tam olarak "süreç herhangi bir anda
uyarısız ölebilir" gerçeğinin gerektirdiği şey. Belgeli mimari
determinizm (K6 ile doğrudan uyumlu) ve gerçek backtest/canlı motor
ortaklığı bunu güçlendiriyor. Bu makinenin Python 3.14 + Windows
kombinasyonunda derlenmiş bir cp314 wheel'in doğrulanmış olması, kurulumu
çıkmaza sokabilecek en somut riski (Rust derlemesi) ortadan kaldırıyor.

Karşı tarafta durması gereken şey açık: dış parquet verisini kendi bar
formatına çeviren wrangler adımı, bu projenin daha önce iki kez (S10, S11)
yakalandığı sessiz-format-değişikliği hatasıyla aynı sınıfta yeni bir
yüzey açıyor — bu adım kurulursa aynı titizlikle (dosya bazlı biçim
tespiti, K6 testi, künyeye yazma) ele alınmalı, "bir kere doğruladım"
yeterli sayılmamalı (K7).

Freqtrade ikinci sırada değerlendirilebilir — yönlü strateji için en
doğal uyum, en sağlıklı bakım sinyalleri — ama GPL'in "combined work"
belirsizliği, sistemi paylaşma hedefi göz önüne alındığında NautilusTrader'ın
kendi gri alanından daha ağır basıyor.

Hummingbot, TK-1 ve maliyet-modeli zayıflıkları bu projenin tam da
merkezinde olan iki noktaya denk geldiği için önerilmiyor — mimarisi
yön bazlı stratejiye düşünülenden daha uygun olsa da bu iki açık,
projenin öncelikleriyle doğrudan çelişiyor.

Kendi çekirdek, uzun vadede (Faz 7 ölçekleme sonrası, ihtiyaçlar netleştikten
sonra) mantıklı olabilir, ama Faz 1'de — en riskli bileşeni (execution
state machine) sıfırdan ve kanıtlanmamış yazmak, 8 aylık takvime karşı
orantısız bir bahis.

**Karma yaklaşım zaten örtük olarak öneriliyor:** hangi motor seçilirse
seçilsin, Faz 3'ün istatistik katmanı ve Faz 0'ın denetim/kayıt altyapısı
kendi kodumuz olarak kalacak.

---

## 8. KARAR — 2026-08-20

**Seçilen framework: NautilusTrader.**

**Gerekçe (kullanıcı tarafından verildi):** TK-1 bu projenin en pahalı
başarısızlık modu — süreç medyan 4,32 saatte bir uyarısız ölüyor ve tek
resmi/belgeli reconciliation sözleşmesi NautilusTrader'da var. Bu, diğer
sekiz kriterin toplamından daha ağır basıyor: kurtarma zayıfsa geri kalan
her şey (maliyet modeli, K6 uyumu, bakım) bir gün gerçek parayla test
edilirken yarı yolda bırakabilir.

**Lisans engeli kaldırıldı** (§3, madde 1 — 2026-08-20 güncellendi):
LGPLv3'ün kendi metni, `Strategy` alt sınıflamasını "Application" (kütüphaneyi
kullanan, ona dayalı olmayan çalışma) olarak tanımlıyor; Combined Work
dağıtımı uygulamanın kendi kaynağının paylaşılmasını şart koşmuyor. Freqtrade'in
GPL-3.0'daki çözülmemiş riskinin karşılığı burada yok.

**Kabul edilen risk ve şartı:** Wrangler adımı (dış parquet → NautilusTrader
bar formatı) S10/S11 sınıfı sessiz format hatası riski taşıyor. Bu risk
körü körüne kabul edilmedi — aşağıdaki üç şart bağlayıcı:

1. Dönüşüm her dosyada biçimi **tespit eder, varsaymaz** (`okuyucu.py`'nin
   S10/S11'den sonra benimsediği ilkeyle aynı — K7).
2. Dönüşüm sonrası çıktı, Faz 0'da checksum ile doğrulanmış kanonik
   parquet'in aynı satırlarıyla **satır satır** karşılaştırılır (zaman:
   sıfır tolerans, fiyat: minimal yuvarlama toleransı). Tek satır
   uyuşmazlığı bile testi düşürür.
3. Bu karşılaştırma `08_modul_oz_testleri.py`'ye yeni bir `Dogrulayici`
   grubu olarak eklenir, toplam sayaca dahil olur (K6) — wrangler kodu
   kendi test grubu geçmeden veri işlemede kullanılmaz.

**Doğrulanan bağımsız gerçek:** Faz 3'ün istatistik katmanı (CPCV, PBO,
DSR, walk-forward, Monte Carlo) hiçbir framework'te yerleşik değildi (§2-5,
madde 6). Bu katman NautilusTrader'ın backtest/trade çıktısını pandas
DataFrame'e aktarıp üstüne kurulacak kendi kodumuz olarak kalıyor — framework
seçimi bu katmanı kısıtlamıyor.

**Açık kalan, karara engel olmayan madde:** NautilusTrader'ın resmi lisans
sayfasındaki "proprietary products... hosted services... governed by
separate terms" cümlesi açılmadı — **[DOĞRULANMADI]**, kendi makinemizde
çalıştırma senaryosunu etkilediğine dair işaret yok. Nihai dağıtım öncesi
(Faz 6 sonrası, sistem paylaşılacaksa) gerçek hukuki görüşle teyit
edilecek — DURUM.md §6 genel lisans maddesiyle aynı çizgide.
