"""K6 — Ölçüm modüllerinin bilinen cevaplı öz-testleri.

`docs/sessiz_hata_kurallari.md` K6:
    Kendi aracına güvenmeden onunla ölçüm yapma.

Bu script, ölçüm yapan HER modülü cevabı önceden bilinen bir girdiyle sınar.
Testler modülün kendi kodunu çağırır; ayrı bir taklit uygulama yazılmaz.

Test edilenler ve bilinen cevapları:
  1. Yüzdelik hesabı          — elle hesaplanmış diziler
  2. Sütun sırası doğrulayıcı — sentetik OHLC; doğru sırayı kabul, ters sırayı RET
  3. DNS sondası              — çözülmesi kesin ad + çözülmemesi kesin ad
  4. TCP sondası              — erişilebilir uç + ayrılmış (erişilemez) uç
  5. Adres ailesi seçimi      — istenen ailenin seçildiği doğrulanır (S6)
  6. PowerShell köprüsü       — cevabı bilinen hesap + boş çıktının HATA sayılması (S7)
  7. Olay günlüğü penceresi   — kesin olay içeren pencere sıfır dönmemeli (S8)
  8. S3 sayfalaması           — iki kovada da ilerlemeli; ilerlemezse hata (S4/S9)
  9. Kesinti tespiti          — bilinen başarı/başarısızlık dizisi, bilinen kesinti sayısı
 10. JSONL kaydı              — yazılan satır sayısı ve oturum ayrımı
 11. Manifest journal         — anlık görüntü yazılmadan ölmede kayıt kaybı yok (TK-1)
 12. Okuyucu                  — üç kaynağın gerçek satırları, elle doğrulanmış değerler
 13. Sağlık kapıları          — S10 imzasını yakalıyor VE yanlış alarm vermiyor (K7)
 14. NautilusTrader köprüsü   — elle hesaplanmış barlar + biçim sapması RET +
                                 gerçek kanonik veriyle satır satır round-trip (S14/S15)

Çıktı:
    measurements/08_modul_oz_testleri.json

Çıkış kodu 0 = tüm modüller ölçüm için kullanılabilir.
Çıkış kodu 1 = EN AZ BİR MODÜL GÜVENİLİR DEĞİL, ölçüm yapma.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\08_modul_oz_testleri.py
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from quant import config as konfig
from quant import kayit, logging_setup, provenance, sonda
from quant import windows_olaylari as wo
from quant.dogrulama import Dogrulayici, yuzdelik

SCRIPT_ADI = "08_modul_oz_testleri"


def _modul_yukle(ad: str, yol: Path):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# --------------------------------------------------------------------------
# 1. Yüzdelik
# --------------------------------------------------------------------------

def test_yuzdelik(log) -> Dogrulayici:
    d = Dogrulayici("yuzdelik", log)
    # 1..5 sıralı: ortanca 3. p0=1, p100=5.
    d.esit("p50 [1..5]", yuzdelik([1, 2, 3, 4, 5], 50), 3.0,
           "5 elemanlı sıralı dizinin ortancası ortadaki eleman: 3")
    d.esit("p0 [1..5]", yuzdelik([1, 2, 3, 4, 5], 0), 1.0, "en küçük eleman")
    d.esit("p100 [1..5]", yuzdelik([1, 2, 3, 4, 5], 100), 5.0, "en büyük eleman")
    # 4 elemanlı: p50 = 2 ve 3 arasının ortası = 2.5
    d.esit("p50 [1,2,3,4]", yuzdelik([1, 2, 3, 4], 50), 2.5,
           "çift elemanlı dizide ortanca iki ortanın interpolasyonu")
    # sıralanmamış girdi de aynı sonucu vermeli
    d.esit("sırasız girdi", yuzdelik([5, 1, 4, 2, 3], 50), 3.0,
           "fonksiyon girdiyi kendi sıralamalı")
    d.esit("tek eleman", yuzdelik([42], 95), 42.0, "tek elemanlı dizide her yüzdelik o eleman")
    d.esit("boş dizi", yuzdelik([], 50), None, "boş girdide None döner, 0 DEĞİL")
    # 0 ile None karışmamalı — K1
    d.yanlis("boş dizi 0 döndürmüyor", yuzdelik([], 50) == 0,
             "K1: boş sonuç 'sıfır' olarak raporlanmamalı")
    return d


# --------------------------------------------------------------------------
# 2. Sütun sırası doğrulayıcı
# --------------------------------------------------------------------------

def test_sutun_sirasi(log, kok: Path) -> Dogrulayici:
    d = Dogrulayici("sutun_sirasi_dogrula", log)
    m = _modul_yukle("arastirma", kok / "scripts" / "05_veri_kaynagi_arastirmasi.py")

    # Sentetik mumlar: kapanış[n] == açılış[n+1] BİLEREK sağlanıyor.
    # Sıra: zaman, ACILIS, YUKSEK, DUSUK, KAPANIS
    kapanislar = [100.0, 101.0, 99.5, 102.0, 103.5]
    satirlar = []
    acilis = 99.0
    for i, k in enumerate(kapanislar):
        y = max(acilis, k) + 0.5
        dus = min(acilis, k) - 0.5
        satirlar.append(f"{1700000000 + i * 60},{acilis},{y},{dus},{k}")
        acilis = k  # bir sonraki mumun açılışı bu mumun kapanışı

    dogru_idx = {"zaman": 0, "acilis": 1, "yuksek": 2, "dusuk": 3, "kapanis": 4}
    r = m.sutun_sirasi_dogrula(satirlar, dogru_idx, atla_baslik=False)
    d.dogru("doğru sırayı KABUL ediyor", r.get("hipotez_tutarli"),
            "açılış/kapanış aralık içinde ve kapanış[n]==açılış[n+1] %100")
    d.esit("süreklilik oranı %100", r.get("kapanis_n_esittir_acilis_n1"),
           "4/4 (100.0%)", "sentetik veride süreklilik bilerek tam sağlandı")
    d.esit("ters hipotez %0", r.get("ters_hipotez_esitligi"), "0/4 (0.0%)",
           "açılış[n]==kapanış[n+1] sentetik veride sağlanmıyor")
    d.yanlis("ters kronolojik değil", r.get("ters_kronolojik"),
             "zaman damgaları artan sırada üretildi")

    # Açılış ve kapanış YER DEĞİŞTİRİLMİŞ hipotez REDDEDİLMELİ
    ters_idx = {"zaman": 0, "acilis": 4, "yuksek": 2, "dusuk": 3, "kapanis": 1}
    r2 = m.sutun_sirasi_dogrula(satirlar, ters_idx, atla_baslik=False)
    d.esit("yanlış hipotezde süreklilik %0", r2.get("kapanis_n_esittir_acilis_n1"),
           "0/4 (0.0%)", "S6 dersi: yanlış sütun eşlemesi ayırt edilebilmeli")

    # Ters kronolojik veriyi tespit etmeli
    r3 = m.sutun_sirasi_dogrula(satirlar[::-1], dogru_idx, atla_baslik=False)
    d.dogru("ters kronolojik veriyi TESPİT ediyor", r3.get("ters_kronolojik"),
            "KuCoin verisi ters sırada geliyor; tespit edilmezse tüm analiz bozulur")
    d.dogru("ters sıralı veri düzeltilince tutarlı", r3.get("hipotez_tutarli"),
            "fonksiyon kronolojik sıraya çevirip değerlendirmeli")
    return d


# --------------------------------------------------------------------------
# 3-5. Ağ sondaları
# --------------------------------------------------------------------------

def test_sondalar(log) -> Dogrulayici:
    d = Dogrulayici("sonda", log)

    # --- DNS: çözülmesi kesin / çözülmemesi kesin ---
    r = sonda.dns_coz("example.com")
    d.dogru("bilinen ad çözülüyor", r["basarili"],
            "example.com IANA tarafından ayrılmış, daima çözülür")
    d.sifirdan_buyuk("çözülen adres sayısı", r.get("adresler"),
                     "K1: başarılı çözümlemede adres listesi boş olmamalı")
    d.dogru("v4/v6 ayrı raporlanıyor",
            "adresler_v4" in r and "adresler_v6" in r,
            "S6 dersi: aile bazında ayrım olmadan seçim tesadüfe kalır")

    yok = sonda.dns_coz("bu-ad-kesinlikle-yok-quant-faz0.invalid")
    d.yanlis("olmayan ad çözülmüyor", yok["basarili"],
             ".invalid RFC 2606 gereği asla çözülmez")
    d.dogru("başarısızlıkta hata türü kaydediliyor", yok.get("hata_turu"),
            "K1: başarısızlık sessizce boş sonuca dönüşmemeli")

    # --- TCP: erişilebilir uç ---
    ok = sonda.tcp_baglan("1.1.1.1", 443)
    d.dogru("erişilebilir uca bağlanıyor", ok["basarili"],
            "1.1.1.1:443 Cloudflare DoH, herkese açık")
    d.esit("kullanılan aile kaydediliyor", ok.get("adres_ailesi"), "v4",
           "S6: hangi ailenin kullanıldığı kayıtta görünmeli")
    d.dogru("tcp süresi ölçülüyor", (ok.get("tcp_ms") or 0) > 0,
            "bağlantı süresi pozitif olmalı")

    # --- TCP: erişilemez uç (TEST-NET-1, RFC 5737 — yönlendirilmez) ---
    t0 = time.perf_counter()
    kotu = sonda.tcp_baglan("192.0.2.1", 443, zaman_asimi=3.0)
    gecen = time.perf_counter() - t0
    d.yanlis("erişilemez uca bağlanmıyor", kotu["basarili"],
             "192.0.2.1 RFC 5737 TEST-NET-1, internette yönlendirilmez")
    d.dogru("başarısızlıkta hata kaydediliyor", kotu.get("hata_turu"),
            "K1: başarısızlık ayırt edilebilir olmalı")
    d.dogru("zaman aşımına uyuluyor", gecen < 15,
            "3 sn zaman aşımı verildi; sonda takılıp kalmamalı")

    # --- Adres ailesi seçimi açıkça kontrol ediliyor mu (S6) ---
    v6_once = sonda.tcp_baglan("fsn1-speed.hetzner.com", 443,
                               zaman_asimi=5.0, aile_sirasi=("v6", "v4"))
    v4_once = sonda.tcp_baglan("fsn1-speed.hetzner.com", 443,
                               zaman_asimi=5.0, aile_sirasi=("v4",))
    d.esit("v4-only istendiğinde v4 kullanılıyor", v4_once.get("adres_ailesi"), "v4",
           "S6: aile sırası yapılandırmadan gelmeli, alfabeden değil")
    d.dogru("v6 önce denendiğinde deneme kaydı tutuluyor",
            v6_once.get("basarili") is False or v6_once.get("denemeler") is not None
            or v6_once.get("adres_ailesi") == "v6",
            "hangi ailelerin denendiği ham veriye yazılmalı")
    return d


# --------------------------------------------------------------------------
# 6-7. PowerShell köprüsü ve olay günlüğü
# --------------------------------------------------------------------------

def test_powershell(log, cfg) -> Dogrulayici:
    d = Dogrulayici("windows_olaylari", log)

    r = wo.ps_json("@{sonuc=(2+2)} | ConvertTo-Json -Compress")
    d.esit("bilinen hesap doğru", (r["veri"] or [{}])[0].get("sonuc"), 4,
           "2+2=4 — köprünün çıktı çözümlemesi doğru çalışmalı")
    d.esit("hata alanı boş", r["hata"], None, "başarılı çağrıda hata olmamalı")

    # Türkçe karakter geri gelmeli (S7)
    r2 = wo.ps_json("@{m='ÇĞİÖŞÜçğıöşü'} | ConvertTo-Json -Compress")
    d.esit("Türkçe karakterler bozulmuyor", (r2["veri"] or [{}])[0].get("m"),
           "ÇĞİÖŞÜçğıöşü", "S7: kodlama açıkça UTF-8'e sabitlendi")

    # BOŞ ÇIKTI HATA SAYILMALI (S7 + K1)
    r3 = wo.ps_json("$null")
    d.dogru("boş çıktı HATA olarak dönüyor", r3["hata"],
            "K1: boş çıktı 'veri yok' değil, 'sorgu başarısız' demektir")
    d.esit("boş çıktıda veri None", r3["veri"], None,
           "boş çıktı sessizce boş listeye dönüşmemeli")

    # --- Olay günlüğü zaman penceresi (S8) ---
    # Makinenin en son açılışı BİLİNEN bir olaydır; onu içeren pencere
    # kesinlikle sıfırdan fazla kayıt döndürmelidir.
    c = wo.makine_calisma_suresi()
    acilis = datetime.strptime(c["acilis_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc)
    r4 = wo.olaylari_getir(cfg.al("dayaniklilik.windows_olaylari"),
                           acilis - timedelta(minutes=5))
    d.esit("olay sorgusu hatasız", r4["hata"], None, "sorgu çalışmalı")
    d.sifirdan_buyuk("açılışı içeren pencerede olay var", r4["olaylar"],
                     "S8: makine az önce açıldı, 'OS başladı' olayı bu pencerede "
                     "OLMAK ZORUNDA. Sıfır dönerse zaman dilimi hatası vardır.")
    idler = {o.get("id") for o in (r4["olaylar"] or [])}
    d.dogru("açılış olayı (id=12) bulundu", 12 in idler,
            "bilinen cevap: makine açıldıysa Kernel-General 12 kaydı olmalı")

    # Gelecekteki bir pencere BOŞ dönmeli — testin ayırt ediciliği
    ileri = datetime.now(timezone.utc) + timedelta(days=3650)
    r5 = wo.olaylari_getir(cfg.al("dayaniklilik.windows_olaylari"), ileri)
    d.esit("gelecek pencerede olay yok", len(r5["olaylar"] or []), 0,
           "10 yıl sonrası için kayıt olamaz — test gerçekten ayırt edici mi")
    return d


# --------------------------------------------------------------------------
# 8. S3 sayfalaması
# --------------------------------------------------------------------------

def test_s3_sayfalama(log, kok: Path) -> Dogrulayici:
    d = Dogrulayici("s3_sayfalama", log)
    m = _modul_yukle("boyut", kok / "scripts" / "06_boyut_tahmini.py")

    # Binance: 1m spot BTCUSDT -> 108 zip + 108 CHECKSUM = 216 nesne (bilinen)
    b = m.s3_nesneler("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision",
                      "data/spot/monthly/klines/BTCUSDT/1m/")
    bz = [x for x in b if x["anahtar"].endswith(".zip")]
    d.dogru("Binance listesi 1000'i aşan kovada tam", len(bz) >= 108,
            "bilinen cevap: 2017-08..2026-07 arası en az 108 aylık dosya")
    d.dogru("boyut alanı okunuyor", all(x["boyut"] > 0 for x in bz),
            "Size alanı olmadan boyut ölçümü yapılamaz")

    # KuCoin: 1000 nesne sınırını AŞAN dizin — S4/S9'un yaşandığı yer
    k = m.s3_nesneler("https://historical-data.kucoin.com",
                      "data/spot/daily/klines/BTCUSDT/1m/")
    kz = [x for x in k if x["anahtar"].endswith(".zip")]
    d.dogru("KuCoin listesi 1000 nesnede KESİLMİYOR", len(k) > 1000,
            "S4: bu kovada listeleme sessizce 1000'de kesiliyordu")
    d.dogru("KuCoin son dosyası güncel", len(kz) > 1300,
            "bilinen cevap: 2022-12-31'den bugüne 1300+ günlük dosya olmalı")
    son = sorted(x["anahtar"] for x in kz)[-1]
    d.dogru("son dosya 2026 tarihli", "2026-" in son,
            f"S4: arşiv güncel olmalı; bulunan son dosya={son.split('/')[-1]}")

    # İlerlemeyen sayfalama HATA fırlatmalı (S9) — sahte kova ile sınanır
    class SahteYanit:
        text = ('<?xml version="1.0"?><ListBucketResult '
                'xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
                + "".join(f"<Contents><Key>k{i:04d}</Key><Size>1</Size></Contents>"
                          for i in range(1000))
                + "</ListBucketResult>")

    class SahteOturum:
        headers: dict = {}

        def get(self, *a, **k):
            return SahteYanit()

    gercek = m.S
    m.S = SahteOturum()
    try:
        d.hata_verir("ilerlemeyen sayfalamada hata fırlatılıyor",
                     lambda: m.s3_nesneler("http://sahte", "p/"),
                     RuntimeError,
                     "S9: aynı 1000 nesne dönüyorsa sonsuz döngü değil HATA")
    finally:
        m.S = gercek
    return d


# --------------------------------------------------------------------------
# 9. Kesinti tespiti
# --------------------------------------------------------------------------

def test_kesinti(log, kok: Path) -> Dogrulayici:
    d = Dogrulayici("kesinti_tespiti", log)
    m = _modul_yukle("sondascript", kok / "scripts" / "03_dayaniklilik_sondasi.py")

    olaylar: list[dict] = []
    k = m.Kesinti(esik=2, olay_yaz=olaylar.append)
    # Bilinen dizi: OK OK FAIL FAIL FAIL OK OK FAIL FAIL OK
    #               -> eşik 2 ile TAM 2 kesinti
    dizi = [True, True, False, False, False, True, True, False, False, True]
    for x in dizi:
        k.tur_sonucu(x, {"test": True})
    d.esit("kesinti sayısı", len(k.kesintiler), 2,
           "elle sayıldı: 3'lü ve 2'li iki başarısızlık öbeği, eşik=2")
    d.esit("kesinti_basladi olayı", sum(1 for o in olaylar
                                        if o["olay"] == "kesinti_basladi"), 2,
           "her kesinti için tam bir başlangıç olayı")
    d.esit("kesinti_bitti olayı", sum(1 for o in olaylar
                                      if o["olay"] == "kesinti_bitti"), 2,
           "iki kesinti de kapandı")

    # Eşiğin ALTINDA kalan tek başarısızlık kesinti SAYILMAMALI
    olaylar2: list[dict] = []
    k2 = m.Kesinti(esik=2, olay_yaz=olaylar2.append)
    for x in [True, False, True, False, True]:
        k2.tur_sonucu(x, {})
    d.esit("tek başarısızlıklar kesinti değil", len(k2.kesintiler), 0,
           "eşik 2; art arda 2 başarısızlık yok, kesinti olmamalı")

    # Açık kesinti kapat() ile yarım bırakılmamalı
    k3 = m.Kesinti(esik=1, olay_yaz=lambda o: None)
    k3.tur_sonucu(False, {})
    k3.kapat()
    d.esit("açık kesinti kapatılıyor", len(k3.kesintiler), 1,
           "ölçüm biterken süren kesinti kaydedilmeli, yutulmamalı")
    d.esit("kapatılan kesintide bitiş yok", k3.kesintiler[0]["bitis_utc"], None,
           "bitmemiş kesinti 'bitti' gibi gösterilmemeli")

    # HedefSagligi: bilinen ardışık hata sayısında TAM bir olay
    olaylar3: list[dict] = []
    hs = m.HedefSagligi(esik=3, olay_yaz=olaylar3.append)
    for _ in range(5):
        hs.sonuc("h1", {"basarili": False, "hata_turu": "OSError"})
    d.esit("sürekli erişilemezlik olayı 1 kez", sum(
        1 for o in olaylar3 if o["olay"] == "hedef_surekli_erisilemiyor"), 1,
        "eşik aşıldığında tek olay; her turda tekrar yazılmamalı")
    hs.sonuc("h1", {"basarili": True, "adres_ailesi": "v4"})
    d.esit("geri gelme olayı", sum(1 for o in olaylar3
                                   if o["olay"] == "hedef_geri_geldi"), 1,
           "hedef düzelince bu da kayda geçmeli")
    d.esit("özet başarısız sayısı", hs.ozet["h1"]["basarisiz"], 5,
           "5 başarısızlık sayıldı")
    return d


# --------------------------------------------------------------------------
# 10. JSONL kaydı
# --------------------------------------------------------------------------

def test_kayit(log, cfg) -> Dogrulayici:
    d = Dogrulayici("kayit", log)
    yol = cfg.yol("olcumler") / "08_oz_test_kayit.jsonl"
    if yol.exists():
        yol.unlink()

    with kayit.JsonlKaydedici(yol) as k1:
        for i in range(7):
            k1.yaz({"i": i})
        oturum1 = k1.oturum_id
    okunan = [x for x in kayit.oku(yol) if not x.get("_bozuk_satir")]
    d.esit("yazılan satır sayısı", len(okunan), 7, "7 kayıt yazıldı")
    d.esit("değerler korunuyor", [x["i"] for x in okunan], list(range(7)),
           "sıra ve içerik bozulmamalı")

    with kayit.JsonlKaydedici(yol) as k2:
        for i in range(7, 10):
            k2.yaz({"i": i})
        oturum2 = k2.oturum_id
    okunan2 = [x for x in kayit.oku(yol) if not x.get("_bozuk_satir")]
    d.esit("ekleme sonrası toplam", len(okunan2), 10,
           "ikinci oturum üstüne yazmamalı, eklemeli")
    d.yanlis("oturum kimlikleri farklı", oturum1 == oturum2,
             "her çalıştırma ayrı oturum_id almalı")
    d.esit("iki oturum görünüyor",
           len({x["oturum_id"] for x in okunan2}), 2,
           "kesintinin nerede olduğu ham veriden çıkarılabilmeli")

    # Bozuk satır sessizce atlanmamalı, işaretlenmeli
    with open(yol, "ab") as f:
        f.write(b'{"bozuk": ')
    hepsi = list(kayit.oku(yol))
    d.esit("bozuk satır işaretlendi",
           sum(1 for x in hepsi if x.get("_bozuk_satir")), 1,
           "K1: bozuk satır sessizce yok sayılmamalı")
    yol.unlink()
    return d


# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# 11. Manifest journal kurtarma (TK-1)
# --------------------------------------------------------------------------

def test_manifest_journal(log, cfg) -> Dogrulayici:
    """Journal, anlık görüntü ile kesme arasında ölmeye dayanıklı mı?

    Bilinen cevap: N kayıt journal'a yazıldıysa, yeni bir Manifest nesnesi aynı
    yolda açıldığında TAM N kaydı görmelidir — anlık görüntü hiç yazılmamış olsa
    bile.
    """
    from quant import indirici as ind

    d = Dogrulayici("manifest_journal", log)
    calisma = cfg.yol("olcumler") / "08_journal_testi"
    if calisma.exists():
        shutil.rmtree(calisma)
    calisma.mkdir(parents=True)
    yol = calisma / "manifest.json"

    # --- 1. Anlık görüntü YAZILMADAN journal'a yaz, sonra yeniden aç ---
    m1 = ind.Manifest(yol)
    for i in range(9):
        m1.yaz_kayit(f"anahtar-{i}", {"durum": "tamam", "boyut_bayt": i * 10})
    # kaydet() ÇAĞRILMIYOR — süreç burada ölmüş gibi davranıyoruz.
    d.yanlis("anlık görüntü henüz yazılmadı", yol.is_file(),
             "kaydet() çağrılmadan manifest.json oluşmamalı")
    d.dogru("journal dosyası var", m1.journal_yolu.is_file(),
            "kayıtlar journal'a yazılmış olmalı")

    m2 = ind.Manifest(yol)
    d.esit("journal'dan kurtarılan kayıt", m2.journalden_kurtarilan, 9,
           "9 kayıt yazıldı, 9'u kurtarılmalı")
    d.esit("kurtarılan kayıt sayısı", len(m2.kayitlar), 9,
           "anlık görüntü olmasa da tüm kayıtlar okunmalı")
    d.dogru("kayıt içeriği doğru", m2.durum("anahtar-5") ==
            {"durum": "tamam", "boyut_bayt": 50},
            "bilinen cevap: anahtar-5 -> boyut 50")
    d.dogru("tamam_mi doğru çalışıyor", m2.tamam_mi("anahtar-3"),
            "journal'dan gelen kayıt da 'tamam' sayılmalı")

    # --- 2. Checkpoint sonrası journal kesiliyor, kayıtlar duruyor ---
    m2.kaydet(zorla=True)
    d.dogru("anlık görüntü yazıldı", yol.is_file(), "kaydet() dosyayı oluşturmalı")
    d.esit("journal kesildi", m2.journal_yolu.stat().st_size, 0,
           "checkpoint sonrası journal boşalmalı")
    m2.kapat()

    m3 = ind.Manifest(yol)
    d.esit("checkpoint sonrası kayıtlar korunuyor", len(m3.kayitlar), 9,
           "anlık görüntüden okunmalı")
    d.esit("checkpoint sonrası journal kurtarma sıfır",
           m3.journalden_kurtarilan, 0,
           "journal boş olduğu için kurtarılacak kayıt olmamalı")

    # --- 3. Checkpoint SONRASI yazılanlar da kurtarılmalı ---
    m3.yaz_kayit("anahtar-yeni", {"durum": "tamam", "boyut_bayt": 999})
    m4 = ind.Manifest(yol)
    d.esit("checkpoint sonrası yeni kayıt kurtarıldı",
           m4.journalden_kurtarilan, 1,
           "anlık görüntüden sonra yazılan tek kayıt journal'dan gelmeli")
    d.esit("toplam kayıt", len(m4.kayitlar), 10,
           "9 anlık görüntüden + 1 journal'dan")
    m3.kapat()
    m4.kapat()

    # --- 4. Yarım kalmış journal satırı: GEÇERLİ olan kurtarılır, bozuk atlanır ---
    # Gerçek senaryo: süreç bir satırı yazdıktan sonra, bir sonrakini yazarken
    # ölüyor. Beklenen: geçerli satır kurtarılır, yarım satır kayda dönüşmez.
    m6 = ind.Manifest(yol)
    m6.yaz_kayit("anahtar-saglam", {"durum": "tamam", "boyut_bayt": 111})
    with open(m6.journal_yolu, "ab") as f:
        f.write(b'{"anahtar":"yarim","kay')      # süreç yazarken öldü
        f.flush()
    m6._journal.close()      # süreç öldü: tutamaç kapandı, checkpoint YAPILMADI

    m5 = ind.Manifest(yol)
    d.esit("geçerli satır kurtarıldı", m5.journalden_kurtarilan, 1,
           "bir geçerli + bir yarım satır var; yalnızca geçerli sayılmalı")
    d.dogru("geçerli kayıt erişilebilir", m5.tamam_mi("anahtar-saglam"),
            "bilinen cevap: anahtar-saglam 'tamam' olmalı")
    d.esit("toplam kayıt", len(m5.kayitlar), 11,
           "10 anlık görüntüden + 1 journal'dan; yarım satır kayıt üretmemeli")
    d.yanlis("yarım kayıt 'tamam' değil", m5.tamam_mi("yarim"),
             "yarım yazılmış kayıt tamamlanmış sayılmamalı")
    m5.kapat()

    shutil.rmtree(calisma, ignore_errors=True)
    return d



# --------------------------------------------------------------------------
# 12. Okuyucu — üç kaynağın biçimini kanonik şemaya çevirme (K2, K3)
# --------------------------------------------------------------------------

def test_okuyucu(log, cfg) -> Dogrulayici:
    """Bilinen cevaplar, Adım 2 araştırmasında ELLE doğrulanmış gerçek satırlar.

    Sentetik veri kullanılmıyor: gerçek dosyalardan alınmış, sütun sırası ve
    zaman birimi canlı API karşılaştırmasıyla teyit edilmiş satırlar var.
    """
    import gzip
    import zipfile
    from quant import okuyucu

    d = Dogrulayici("okuyucu", log)
    calisma = cfg.yol("olcumler") / "08_okuyucu_testi"
    if calisma.exists():
        shutil.rmtree(calisma)
    calisma.mkdir(parents=True)
    kaynaklar = {k["id"]: k for k in cfg.al("veri.kaynaklar")}

    def zip_yaz(ad: str, icerik: str) -> Path:
        y = calisma / ad
        with zipfile.ZipFile(y, "w") as zf:
            zf.writestr(ad.replace(".zip", ".csv"), icerik)
        return y

    def gz_yaz(ad: str, icerik: str) -> Path:
        y = calisma / ad
        y.write_bytes(gzip.compress(icerik.encode("utf-8")))
        return y

    # ---- BINANCE: ms, O H L C sırası, başlık yok -------------------------
    # Gerçek satır (BTCUSDT-1h-2024-01.zip, ilk satır):
    #   1704067200000 = 2024-01-01T00:00:00Z
    #   O=42283.58  H=42554.57  L=42261.02  C=42475.23  hacim=1271.68108
    b_satir = ("1704067200000,42283.58000000,42554.57000000,42261.02000000,"
               "42475.23000000,1271.68108000,1704070799999,53957248.97378900,"
               "47134,682.57581000,28957416.81,0\n"
               "1704070800000,42475.23000000,42600.00000000,42400.00000000,"
               "42500.00000000,1000.00000000,1704074399999,42500000.0,"
               "1000,500.0,21250000.0,0")
    yol = zip_yaz("BTCUSDT-1h-2024-01.zip", b_satir)
    et = {"kaynak": "binance", "piyasa": "spot", "sembol": "BTCUSDT",
          "zaman_dilimi": "1h"}
    df = okuyucu.oku(yol, kaynaklar["binance"], et)
    d.esit("binance satır sayısı", len(df), 2, "iki satır verildi")
    d.esit("binance zaman ms", int(df.iloc[0]["acilis_zamani_ms"]),
           1704067200000, "ms birimi olduğu gibi korunmalı")
    d.esit("binance UTC", str(df.iloc[0]["acilis_zamani_utc"]),
           "2024-01-01 00:00:00+00:00", "1704067200000 ms = 2024-01-01T00:00Z")
    d.esit("binance açılış", float(df.iloc[0]["acilis"]), 42283.58,
           "2. sütun açılış (config: acilis_ms, ACILIS, YUKSEK, DUSUK, KAPANIS)")
    d.esit("binance yüksek", float(df.iloc[0]["yuksek"]), 42554.57, "3. sütun")
    d.esit("binance düşük", float(df.iloc[0]["dusuk"]), 42261.02, "4. sütun")
    d.esit("binance kapanış", float(df.iloc[0]["kapanis"]), 42475.23, "5. sütun")
    d.esit("binance hacim", float(df.iloc[0]["hacim"]), 1271.68108,
           "6. sütun TABAN hacim")

    # ---- GATE.IO: saniye, KAPANIS açılıştan ÖNCE, hacim 2. sütunda -------
    # Gerçek satır (BTC_USDT-202401.csv.gz, ilk satır):
    #   1704067200 s = 2024-01-01T00:00:00Z
    #   hacim=155.9576628968  C=42472.0  H=42554.9  L=42262.8  O=42285.5
    g_satir = ("1704067200,155.9576628968,42472.0,42554.9,42262.8,42285.5\n"
               "1704070800,132.5197673284,42614.8,42773.7,42428.6,42472.0")
    yol = gz_yaz("BTC_USDT-202401.csv.gz", g_satir)
    et = {"kaynak": "gateio", "piyasa": "spot", "sembol": "BTC_USDT",
          "zaman_dilimi": "1h"}
    df = okuyucu.oku(yol, kaynaklar["gateio"], et)
    d.esit("gateio UTC", str(df.iloc[0]["acilis_zamani_utc"]),
           "2024-01-01 00:00:00+00:00",
           "K2: saniye birimi ms'ye çevrilmeli — 1704067200 s")
    d.esit("gateio KAPANIŞ 3. sütundan", float(df.iloc[0]["kapanis"]), 42472.0,
           "Gate.io'da kapanış açılıştan ÖNCE gelir")
    d.esit("gateio AÇILIŞ 6. sütundan", float(df.iloc[0]["acilis"]), 42285.5,
           "açılış son sütunda")
    d.esit("gateio yüksek", float(df.iloc[0]["yuksek"]), 42554.9, "4. sütun")
    d.esit("gateio düşük", float(df.iloc[0]["dusuk"]), 42262.8, "5. sütun")
    d.esit("gateio hacim 2. sütundan", float(df.iloc[0]["hacim"]),
           155.9576628968, "hacim 2. sütunda ve TABAN cinsinden")
    d.esit("gateio sembol kanonikleşti", str(df.iloc[0]["sembol"]), "BTCUSDT",
           "BTC_USDT -> BTCUSDT")
    # süreklilik: 1. mumun kapanışı 2. mumun açılışına eşit (gerçek veride öyle)
    d.esit("gateio süreklilik", float(df.iloc[0]["kapanis"]),
           float(df.iloc[1]["acilis"]),
           "gerçek veride kapanış[0]=42472.0=açılış[1]; eşleme doğruysa tutar")

    # ---- KUCOIN: saniye, başlık VAR, O C H L sırası, TERS kronolojik ----
    # Gerçek satır (BTCUSDT-1h-2024-01-15.zip):
    #   1705356000 s, O=42715.0 C=42623.4 H=42808.3 L=42348.5 hacim=125.47429465
    #   ve satırlar YENIDEN ESKIYE sıralı
    k_satir = ("time,open,close,high,low,volume,turnover\n"
               "1705356000,42715.0,42623.4,42808.3,42348.5,125.47429465,5341727.79\n"
               "1705352400,42600.0,42715.0,42800.0,42500.0,100.0,4260000.0")
    yol = zip_yaz("BTCUSDT-1h-2024-01-15.zip", k_satir)
    et = {"kaynak": "kucoin", "piyasa": "spot", "sembol": "BTCUSDT",
          "zaman_dilimi": "1h"}
    df = okuyucu.oku(yol, kaynaklar["kucoin"], et)
    d.esit("kucoin satır sayısı", len(df), 2, "başlık satırı atlanmalı")
    d.dogru("kucoin KRONOLOJİK sıraya çevrildi",
            df.iloc[0]["acilis_zamani_ms"] < df.iloc[1]["acilis_zamani_ms"],
            "kaynak yeniden eskiye veriyor; çıktı eskiden yeniye olmalı")
    d.esit("kucoin ilk satır artık eski olan", str(df.iloc[0]["acilis_zamani_utc"]),
           "2024-01-15 21:00:00+00:00", "1705352400 s = 2024-01-15T21:00Z")
    d.esit("kucoin açılış 2. sütundan", float(df.iloc[1]["acilis"]), 42715.0,
           "KuCoin sırası: time, ACILIS, KAPANIS, YUKSEK, DUSUK")
    d.esit("kucoin kapanış 3. sütundan", float(df.iloc[1]["kapanis"]), 42623.4,
           "kapanış açılıştan HEMEN SONRA, yüksek/düşükten ÖNCE")
    d.esit("kucoin yüksek 4. sütundan", float(df.iloc[1]["yuksek"]), 42808.3, "")
    d.esit("kucoin düşük 5. sütundan", float(df.iloc[1]["dusuk"]), 42348.5, "")

    # ---- K2: yapılandırmadaki birim YANLIŞSA doğrusu tespit edilmeli -----
    # Okuyucu birimi büyüklükten tespit ediyor; yapılandırma yalnızca BEKLENEN.
    # Yanlış yapılandırma veriyi bozmamalı ama uyuşmazlık KAYDA GEÇMELİ.
    yanlis_cfg = dict(kaynaklar["gateio"])
    yanlis_cfg["zaman_birimi"] = "milisaniye"     # gerçekte saniye
    yol = gz_yaz("yanlis_birim.csv.gz", g_satir)
    r_yanlis: dict = {}
    df_y = okuyucu.oku(yol, yanlis_cfg,
                       {"kaynak": "gateio", "piyasa": "spot",
                        "sembol": "BTC_USDT", "zaman_dilimi": "1h"},
                       rapor=r_yanlis)
    d.esit("yanlış yapılandırmaya rağmen doğru birim tespit edildi",
           r_yanlis["tespit_edilen_birim"], "saniye",
           "1704067200 büyüklüğü yalnızca saniye aralığına uyar")
    d.yanlis("uyuşmazlık kayda geçti", r_yanlis["uyusuyor"],
             "K1: yapılandırma ile gerçek arasındaki fark sessizce yutulmamalı")
    d.esit("veri doğru tarihte", str(df_y.iloc[0]["acilis_zamani_utc"]),
           "2024-01-01 00:00:00+00:00",
           "yanlış yapılandırma veriyi 1970'e taşımamalı")

    # ---- Hiçbir birime uymayan zaman damgası HATA fırlatmalı ------------
    yol = gz_yaz("sacma_zaman.csv.gz",
                 "42,155.9,42472.0,42554.9,42262.8,42285.5\\n"
                 "43,132.5,42614.8,42773.7,42428.6,42472.0")
    d.hata_verir("tanınmayan zaman büyüklüğü HATA veriyor",
                 lambda: okuyucu.oku(yol, kaynaklar["gateio"],
                                     {"kaynak": "gateio", "piyasa": "spot",
                                      "sembol": "BTC_USDT", "zaman_dilimi": "1h"}),
                 okuyucu.BicimHatasi,
                 "42 hiçbir epoch birimine uymaz; tahmin edilmeye çalışılmamalı")

    # ---- K1: boş dosya HATA fırlatmalı ----------------------------------
    yol = gz_yaz("bos.csv.gz", "")
    d.hata_verir("boş dosya HATA veriyor",
                 lambda: okuyucu.oku(yol, kaynaklar["gateio"],
                                     {"kaynak": "gateio", "piyasa": "spot",
                                      "sembol": "BTC_USDT", "zaman_dilimi": "1h"}),
                 okuyucu.BicimHatasi,
                 "K1: sıfır satır 'sorun yok' değildir")

    # ---- Tutarsız sütun sayısı HATA fırlatmalı --------------------------
    yol = gz_yaz("tutarsiz.csv.gz",
                 "1704067200,155.9,42472.0,42554.9,42262.8,42285.5\n"
                 "1704070800,132.5,42614.8")
    d.hata_verir("tutarsız sütun sayısı HATA veriyor",
                 lambda: okuyucu.oku(yol, kaynaklar["gateio"],
                                     {"kaynak": "gateio", "piyasa": "spot",
                                      "sembol": "BTC_USDT", "zaman_dilimi": "1h"}),
                 okuyucu.BicimHatasi,
                 "bozuk satır sessizce kırpılmamalı")

    # ---- Kanonik şema sabit mi ------------------------------------------
    yol = zip_yaz("sema.zip", b_satir)
    df = okuyucu.oku(yol, kaynaklar["binance"],
                     {"kaynak": "binance", "piyasa": "spot",
                      "sembol": "BTCUSDT", "zaman_dilimi": "1h"})
    d.esit("kanonik sütunlar", list(df.columns), okuyucu.KANONIK_SUTUNLAR,
           "üç kaynak da AYNI şemayı üretmeli, yoksa birleştirme anlamsız")
    d.esit("zaman dtype", str(df["acilis_zamani_utc"].dtype),
           "datetime64[ms, UTC]",
           "S3 dersi: birim dtype'ta görünmeli, varsayılmamalı")


    # ---- S10/S11: biçim DEĞİŞİKLİĞİ dosya bazında tespit ediliyor mu ----
    # Binance 2025-01'den itibaren mikrosaniyeye geçti, vadelide 2022-01'den
    # itibaren başlık satırı var. Yapılandırmada tek değer yazıyor; okuyucu
    # dosya bazında tespit etmeli.
    b_mikro = ("1735689600000000,93576.00000000,94509.42000000,93489.03000000,"
               "94401.14000000,755.99010000,1735693199999,71000000.0,"
               "500000,377.0,35000000.0,0")
    yol = zip_yaz("BTCUSDT-1h-2025-01.zip", b_mikro)
    r = {}
    df = okuyucu.oku(yol, kaynaklar["binance"],
                     {"kaynak": "binance", "piyasa": "spot",
                      "sembol": "BTCUSDT", "zaman_dilimi": "1h"}, rapor=r)
    d.esit("S10: mikrosaniye tespit edildi", r["tespit_edilen_birim"],
           "mikrosaniye", "1735689600000000 -> 2025-01-01, ms olarak okunursa 56000 yılı")
    d.yanlis("S10: yapılandırmayla uyuşmuyor olarak işaretlendi", r["uyusuyor"],
             "config 'milisaniye' diyor; uyuşmazlık kayda geçmeli, yutulmamalı")
    d.esit("S10: doğru tarihe çevrildi", str(df.iloc[0]["acilis_zamani_utc"]),
           "2025-01-01 00:00:00+00:00", "mikrosaniye ms'ye bölünmeli")

    b_baslikli = ("open_time,open,high,low,close,volume,close_time,quote_volume,"
                  "count,taker_buy_volume,taker_buy_quote_volume,ignore\n"
                  "1640995200000,46216.93,47954.63,46208.37,47733.99,50000.0,"
                  "1640998799999,2000000000.0,100000,25000.0,1000000000.0,0")
    yol = zip_yaz("BTCUSDT-1h-2022-01.zip", b_baslikli)
    r2 = {}
    df2 = okuyucu.oku(yol, kaynaklar["binance"],
                      {"kaynak": "binance", "piyasa": "usdt_vadeli",
                       "sembol": "BTCUSDT", "zaman_dilimi": "1h"}, rapor=r2)
    d.dogru("S11: başlık satırı tespit edildi", r2["baslik_var"],
            "2022-01'den itibaren vadeli dosyalarda CSV başlığı var")
    d.yanlis("S11: yapılandırmayla uyuşmuyor olarak işaretlendi",
             r2["baslik_yapilandirmayla_uyusuyor"],
             "config 'baslik_satiri: false' diyor; uyuşmazlık kayda geçmeli")
    d.esit("S11: başlık veriye karışmadı", len(df2), 1,
           "bir veri satırı var; başlık satır sayılmamalı")
    d.esit("S11: değerler doğru", float(df2.iloc[0]["acilis"]), 46216.93,
           "başlık atlandıktan sonra ilk veri satırı okunmalı")

    # Başlıksız dosyada yanlışlıkla ilk satır atlanmamalı
    r3 = {}
    yol = zip_yaz("baslıksiz.zip", b_satir)
    df3 = okuyucu.oku(yol, kaynaklar["binance"],
                      {"kaynak": "binance", "piyasa": "spot",
                       "sembol": "BTCUSDT", "zaman_dilimi": "1h"}, rapor=r3)
    d.yanlis("başlıksız dosyada başlık tespit edilmiyor", r3["baslik_var"],
             "ilk alan sayı ise başlık yoktur; veri satırı yenmemeli")
    d.esit("başlıksız dosyada satır sayısı", len(df3), 2, "iki satır korunmalı")

    shutil.rmtree(calisma, ignore_errors=True)
    return d



# --------------------------------------------------------------------------
# 13. Sağlık kapıları — kapsam ve ölçek (K7)
# --------------------------------------------------------------------------

def test_saglik(log, cfg) -> Dogrulayici:
    """S10'un imzasını otomatik yakalıyor mu, ve YANLIŞ ALARM veriyor mu?

    Bir dedektörün iki yönü de sınanır: gerçek sorunu yakalaması VE normal
    veriyi sorun sanmaması. Yalnızca ilkini sınamak, her şeye "sorun" diyen
    bir dedektörü de geçirir.
    """
    import numpy as np
    import pandas as pd
    from quant import saglik

    d = Dogrulayici("saglik_kapilari", log)

    def cerceve(bas: str, gun: int, fiyat: float = 100.0, hacim: float = 10.0,
                ondalik: int = 2) -> pd.DataFrame:
        ms = pd.date_range(bas, periods=gun, freq="D", tz="UTC")
        # DİKKAT (S3 dersi): pandas 3.x'te DatetimeIndex çözünürlüğü ns
        # OLMAYABİLİR; `astype("int64") // 10**6` varsayımı değerleri 1970'e
        # düşürüyordu. Epoch milisaniye açıkça hesaplanır, çözünürlükten
        # bağımsız olarak.
        epoch_ms = [int(t.timestamp() * 1000) for t in ms]
        return pd.DataFrame({
            "acilis_zamani_ms": epoch_ms,
            "acilis_zamani_utc": ms,
            "acilis": np.round(np.linspace(fiyat, fiyat * 1.1, gun), ondalik),
            "yuksek": np.round(np.linspace(fiyat, fiyat * 1.1, gun) * 1.01, ondalik),
            "dusuk": np.round(np.linspace(fiyat, fiyat * 1.1, gun) * 0.99, ondalik),
            "kapanis": np.round(np.linspace(fiyat, fiyat * 1.1, gun), ondalik),
            "hacim": np.linspace(hacim, hacim * 1.2, gun),
        })

    # ---- dönem etiketi ayrıştırma: üç biçim + bilinmeyen ----
    d.esit("dönem YYYY-MM-DD", saglik._donem_normalle("2026-08-17"),
           ("2026-08-17", True), "günlük dosya etiketi")
    d.esit("dönem YYYY-MM", saglik._donem_normalle("2026-07"),
           ("2026-07-01", False), "Binance aylık etiketi")
    d.esit("dönem YYYYMM", saglik._donem_normalle("202607"),
           ("2026-07-01", False), "Gate.io aylık etiketi")
    d.esit("bilinmeyen dönem None", saglik._donem_normalle("2026/07"), None,
           "K1: tanınmayan biçim tahmin edilmez, None döner")

    # ---- KAPSAM KAPISI: S10'un imzası ----
    # 2017-08'den 2026-07'ye kadar dosya indirilmiş ama veri 2024-12'de bitiyor.
    donemler = [f"{y}-{m:02d}" for y in range(2017, 2027) for m in range(1, 13)
                if (y, m) >= (2017, 8) and (y, m) <= (2026, 7)]
    erken_gun = (pd.Timestamp("2024-12-31", tz="UTC")
                 - pd.Timestamp("2017-08-01", tz="UTC")).days + 1
    erken_biten = cerceve("2017-08-01", erken_gun)  # 2024-12-31'de biter
    k = saglik.kapsam_kapisi(erken_biten, "1d", donemler, ["aylik"] * len(donemler))
    d.yanlis("S10 imzası YAKALANDI", k["gecti"],
             "veri 2024-12'de bitiyor ama 2026-07'ye kadar dosya var — kapı kalmalı")
    d.dogru("kapı sebebi yazıldı", k.get("sebep"),
            "neden kaldığı açıkça belirtilmeli")
    d.dogru("bitiş sapması büyük", k["bitis_sapmasi_gun"] > 500,
            "yaklaşık 1.5 yıllık eksik kapsam ölçülmeli")

    # YANLIŞ ALARM kontrolü: veri son döneme kadar gidiyorsa kapı GEÇMELİ
    gun_sayisi = (pd.Timestamp("2026-08-17", tz="UTC")
                  - pd.Timestamp("2017-08-01", tz="UTC")).days + 1
    tam = cerceve("2017-08-01", gun_sayisi)        # 2026-08-17'ye kadar
    donem2 = donemler + ["2026-08-17"]
    k2 = saglik.kapsam_kapisi(tam, "1d", donem2, ["aylik"] * len(donem2))
    d.dogru("tam kapsamda kapı GEÇİYOR", k2["gecti"],
            "yanlış alarm olmamalı: veri indirilen son döneme kadar gidiyor")
    d.dogru("kapsama oranı ~1", 0.95 <= k2["kapsama_orani"] <= 1.05,
            "günlük veride beklenen mum sayısı gerçekleşene yakın olmalı")

    # ---- ÖLÇEK KAPISI: hacim sıçraması ----
    a = cerceve("2020-01-01", 60, hacim=10000.0)
    b = cerceve("2020-03-01", 60, hacim=10.0)      # 1000 kat düşüş
    k3 = saglik.olcek_kapisi(pd.concat([a, b], ignore_index=True))
    d.yanlis("hacim ölçek sıçraması YAKALANDI", k3["gecti"],
             "1000 kat hacim düşüşü piyasa hareketi olamaz")
    d.dogru("sıçrama hacim sütununda", any(s["sutun"] == "hacim"
                                           for s in k3["sicramalar"]),
            "hangi sütunun sıçradığı belirtilmeli")

    # YANLIŞ ALARM: normal piyasa hareketi (2 kat) işaretlenmemeli
    c = cerceve("2020-01-01", 60, fiyat=100.0, hacim=100.0)
    e = cerceve("2020-03-01", 60, fiyat=200.0, hacim=200.0)   # 2 kat
    k4 = saglik.olcek_kapisi(pd.concat([c, e], ignore_index=True))
    d.dogru("normal piyasa hareketi işaretlenmiyor", k4["gecti"],
            "2 kat fiyat/hacim artışı gerçek piyasada olur; yanlış alarm olmamalı")

    # ---- ONDALIK HASSASİYET sıçraması (Gate.io 2017-10 imzası) ----
    f = cerceve("2017-08-01", 60, fiyat=300.0, ondalik=1)
    g2 = cerceve("2017-10-01", 60, fiyat=300.0, ondalik=6)
    k5 = saglik.olcek_kapisi(pd.concat([f, g2], ignore_index=True))
    d.yanlis("ondalık hassasiyet sıçraması YAKALANDI", k5["gecti"],
             "1 haneden 6 haneye geçiş piyasa hareketi değil, kaynak değişikliği")
    d.dogru("hassasiyet sıçraması kaydedildi",
            len(k5.get("hassasiyet_sicramalari", [])) > 0,
            "ayrı bir liste olarak raporlanmalı")

    # YANLIŞ ALARM: sabit hassasiyet işaretlenmemeli
    h = cerceve("2020-01-01", 60, fiyat=100.0, ondalik=2)
    i2 = cerceve("2020-03-01", 60, fiyat=110.0, ondalik=2)
    k6 = saglik.olcek_kapisi(pd.concat([h, i2], ignore_index=True))
    d.dogru("sabit hassasiyette yanlış alarm yok", k6["gecti"],
            "ondalık hane değişmiyorsa işaretlenmemeli")

    return d


# --------------------------------------------------------------------------
# 14. NautilusTrader köprüsü (S14, S15) — Faz 1
# --------------------------------------------------------------------------

def test_nautilus_koprusu(log, kok: Path) -> Dogrulayici:
    """Wrangler doğrulama planı — Faz 1 karar şartı (K6+K7).

    Üç bölüm, üçü de kararın kendisinde şart koşuldu:
      a) bilinen-cevaplı sentetik test — elle hesaplanmış barlar
      b) dosya bazlı biçim tespiti — sapma sessizce geçilmez, hata fırlatır
      c) gerçek kanonik veriyle satır satır round-trip — checksum doğrulanmış
         dosyalardan örneklenen mumlar, dönüşüm sonrası birebir karşılaştırılır
    """
    import pandas as pd
    import pyarrow as pa
    import pyarrow.parquet as pq
    from nautilus_trader.model.currencies import USDT

    from quant import nautilus_koprusu as nk

    d = Dogrulayici("nautilus_koprusu", log)

    # -- (a) bilinen-cevaplı sentetik test -----------------------------------
    calisma = kok / "measurements" / "_nautilus_koprusu_gecici"
    calisma.mkdir(parents=True, exist_ok=True)
    try:
        zamanlar_ms = [1704067200000, 1704070800000, 1704074400000]  # 2024-01-01 00/01/02 UTC
        sentetik = pa.table({
            "acilis_zamani_ms": pa.array(zamanlar_ms, type=pa.int64()),
            "acilis_zamani_utc": pa.array(
                pd.to_datetime(zamanlar_ms, unit="ms", utc=True)),
            "acilis": pa.array([100.12, 100.55, 101.80], type=pa.float64()),
            "yuksek": pa.array([101.34, 102.00, 102.40], type=pa.float64()),
            "dusuk": pa.array([99.01, 100.10, 101.00], type=pa.float64()),
            "kapanis": pa.array([100.55, 101.80, 101.90], type=pa.float64()),
            "hacim": pa.array([12.34567890, 5.43210000, 8.00000001], type=pa.float64()),
            "kaynak": pa.array(["sentetik"] * 3, type=pa.large_string()),
            "piyasa": pa.array(["spot"] * 3, type=pa.large_string()),
            "sembol": pa.array(["BTCUSDT"] * 3, type=pa.large_string()),
            "zaman_dilimi": pa.array(["1h"] * 3, type=pa.large_string()),
            "kaynak_checksum_dogrulandi": pa.array([True] * 3, type=pa.bool_()),
            "geri_doldurulmus": pa.array([False] * 3, type=pa.bool_()),
        })
        sentetik_yol = calisma / "sentetik_btc_1h.parquet"
        pq.write_table(sentetik, sentetik_yol)

        barlar = nk.parquet_dosyasindan_barlar(sentetik_yol, "BTCUSDT", "1h")
        d.esit("sentetik: bar sayısı", len(barlar), 3, "üç satırlık girdi üç bar üretmeli")
        if len(barlar) == 3:
            d.esit("sentetik: bar[0].open", float(barlar[0].open), 100.12,
                   "elle hazırlanmış değer birebir")
            d.esit("sentetik: bar[1].high", float(barlar[1].high), 102.00,
                   "elle hazırlanmış değer birebir")
            d.esit("sentetik: bar[2].hacim", float(barlar[2].volume), 8.00000001,
                   "8 ondalık hane, size_precision=8 ile kayıpsız kalmalı")
            d.esit("sentetik: bar[0].ts_event", barlar[0].ts_event,
                   1704067200000000000,
                   "2024-01-01T00:00:00Z ns cinsinden — S15: 1000 kat küçük ÇIKMAMALI")
            d.esit("sentetik: bar sırası artan zaman",
                   [b.ts_event for b in barlar] == sorted(b.ts_event for b in barlar),
                   True, "girdi zaten artan sırada verildi")

        # -- (b) dosya bazlı biçim tespiti — sütun eksik ---------------------
        eksik = sentetik.drop_columns(["hacim"])
        eksik_yol = calisma / "eksik_sutun.parquet"
        pq.write_table(eksik, eksik_yol)
        d.hata_verir("biçim sapması: eksik sütun RET",
                     lambda: nk.parquet_dosyasindan_barlar(eksik_yol, "BTCUSDT", "1h"),
                     ValueError,
                     "K7: eksik/değişmiş sütun varsayılmaz, sessizce geçilmez")

        # -- (b) dosya bazlı biçim tespiti — yanlış tür (tz'siz zaman) -------
        yanlis_tip = sentetik.set_column(
            sentetik.schema.get_field_index("acilis_zamani_utc"),
            "acilis_zamani_utc",
            pa.array(pd.to_datetime(zamanlar_ms, unit="ms")),  # tz YOK
        )
        yanlis_tip_yol = calisma / "yanlis_tip.parquet"
        pq.write_table(yanlis_tip, yanlis_tip_yol)
        d.hata_verir("biçim sapması: tz'siz zaman damgası RET",
                     lambda: nk.parquet_dosyasindan_barlar(yanlis_tip_yol, "BTCUSDT", "1h"),
                     ValueError,
                     "kanonik şema UTC tz zorunlu kılıyor; sapma tespit edilmeli")
    finally:
        import shutil
        shutil.rmtree(calisma, ignore_errors=True)

    # -- (c) gerçek kanonik veriyle satır satır round-trip -------------------
    kombinasyonlar = [
        ("BTCUSDT", "1h", kok / "data/processed/binance/spot/BTCUSDT/1h.parquet"),
        ("ETHUSDT", "1h", kok / "data/processed/binance/spot/ETHUSDT/1h.parquet"),
        ("BTCUSDT", "1d", kok / "data/processed/binance/spot/BTCUSDT/1d.parquet"),
        ("ETHUSDT", "1d", kok / "data/processed/binance/spot/ETHUSDT/1d.parquet"),
    ]
    for sembol, zd, yol in kombinasyonlar:
        if not yol.is_file():
            d._ekle(f"round-trip {sembol}/{zd}: dosya mevcut", False, "dosya var",
                    "dosya yok", "gerçek kanonik veri olmadan round-trip sınanamaz")
            continue

        orijinal = pq.read_table(yol).to_pandas()
        # Baş, orta ve son N satır — farklı dönemlerdeki hassasiyet/ölçek
        # rejimlerini (S10/S11'de görülen türden) tek örneklemde kapsamak için.
        n = 200
        idx = sorted(set(
            list(range(0, min(n, len(orijinal)))) +
            list(range(max(0, len(orijinal) // 2 - n // 2),
                       min(len(orijinal), len(orijinal) // 2 + n // 2))) +
            list(range(max(0, len(orijinal) - n), len(orijinal)))
        ))
        ornek = orijinal.iloc[idx].reset_index(drop=True)
        ornek_yol_klasoru = kok / "measurements" / "_nautilus_koprusu_gecici_c"
        ornek_yol_klasoru.mkdir(parents=True, exist_ok=True)
        ornek_yol = ornek_yol_klasoru / f"{sembol}_{zd}_ornek.parquet"
        try:
            pa_ornek = pa.Table.from_pandas(ornek, preserve_index=False)
            pq.write_table(pa_ornek, ornek_yol)

            barlar = nk.parquet_dosyasindan_barlar(ornek_yol, sembol, zd)
            geri = nk.barlari_tabloya_cevir(barlar)

            d.esit(f"round-trip {sembol}/{zd}: satır sayısı",
                   len(geri), len(ornek), "her girdi satırı bir bar üretmeli")

            if len(geri) == len(ornek):
                zaman_ok = (geri["acilis_zamani_ms"].to_numpy()
                            == ornek["acilis_zamani_ms"].to_numpy()).all()
                d.dogru(f"round-trip {sembol}/{zd}: zaman sıfır toleranslı eşleşiyor",
                        zaman_ok, "ts_event -> ms geri çevrimi milisaniyeye kadar birebir olmalı")

                for sutun in ("acilis", "yuksek", "dusuk", "kapanis"):
                    fark = (geri[sutun].to_numpy() - ornek[sutun].to_numpy())
                    maks_fark = float(abs(fark).max()) if len(fark) else 0.0
                    d.yaklasik(f"round-trip {sembol}/{zd}: {sutun} maks fark",
                               maks_fark, 0.0, 1e-9,
                               "price_precision=2 kayıpsız olmalı; fark sıfıra yakın")

                fark_h = (geri["hacim"].to_numpy() - ornek["hacim"].to_numpy())
                maks_fark_h = float(abs(fark_h).max()) if len(fark_h) else 0.0
                d.yaklasik(f"round-trip {sembol}/{zd}: hacim maks fark",
                           maks_fark_h, 0.0, 1e-8,
                           "size_precision=8, gözlenen maks 6 ondalık haneyi kayıpsız kapsamalı")
        finally:
            import shutil
            shutil.rmtree(ornek_yol_klasoru, ignore_errors=True)

    # -- (d) CryptoPerpetual — kısıtlı vadeli genişletme (§3.6) --------------
    # Enstrüman tanımının margin/funding alanlarının DOĞRU okunduğu: canlı
    # doğrulanmış (2026-08-20, fapi exchangeInfo) hassasiyet/komisyon
    # değerleriyle bire bir eşleşiyor mu, ve funding'in BİLEREK dışarıda
    # bırakıldığı (bu NautilusTrader sürümünde alan yok) doğru mu.
    inst_btc = nk.enstruman_vadeli("BTCUSDT")
    inst_eth = nk.enstruman_vadeli("ETHUSDT")
    d.esit("vadeli BTCUSDT: price_precision", inst_btc.price_precision, 2,
           "GÖZLENEN veriden (canlı tickSize=0,10 DEĞİL — arşiv verisi cent "
           "hizalı, tick zamanla genişlemiş olabilir; K6 bu farkı yakaladı)")
    d.esit("vadeli ETHUSDT: price_precision", inst_eth.price_precision, 2,
           "gözlenen veride cent hizalı")
    d.esit("vadeli: size_precision (ikisi de)", inst_btc.size_precision, 3,
           "canlı doğrulandı: stepSize=0,001 (BTCUSDT ve ETHUSDT aynı)")
    d.yaklasik("vadeli: maker_fee", float(inst_btc.maker_fee), 0.0002, 1e-12,
               "ölçüldü: measurements/14_maliyet_envanteri.json (Binance USDT-M VIP 0)")
    d.yaklasik("vadeli: taker_fee", float(inst_btc.taker_fee), 0.0005, 1e-12,
               "ölçüldü: measurements/14_maliyet_envanteri.json")
    d.dogru("vadeli: linear (is_inverse=False)", inst_btc.is_inverse is False,
            "USDT-M süresiz — margin/PNL USDT cinsinden, ters kontrat DEĞİL")
    d.esit("vadeli: settlement_currency USDT", inst_btc.settlement_currency, USDT,
           "linear kontratta uzlaşma para birimi teklif para birimiyle aynı olmalı")
    d.dogru("vadeli: funding alanı bu sürümde YOK (bilerek dışarıda)",
            not hasattr(inst_btc, "funding_rate"),
            "K1/dürüstlük kaydı: funding maliyeti bu turda ÖLÇÜLMEDİ — "
            "enstrüman tanımının kendisinde de alan yok, ayrı bir veri akışı "
            "gerektirir. Rapora açıkça yazılmalı (reports/12_aile1_kisa_taraf.md).")
    d.hata_verir("vadeli: tanımsız sembol RET",
                 lambda: nk.enstruman_vadeli("SOLUSDT"), ValueError,
                 "yalnızca BTCUSDT/ETHUSDT tanımlı — sessizce varsayılan üretilmez")

    # Gerçek kanonik VADELİ veriyle round-trip (spot (c)'nin aynısı, piyasa="usdt_vadeli")
    vadeli_kombinasyonlar = [
        ("BTCUSDT", "1h", kok / "data/processed/binance/usdt_vadeli/BTCUSDT/1h.parquet"),
        ("ETHUSDT", "1d", kok / "data/processed/binance/usdt_vadeli/ETHUSDT/1d.parquet"),
    ]
    for sembol, zd, yol in vadeli_kombinasyonlar:
        if not yol.is_file():
            d._ekle(f"vadeli round-trip {sembol}/{zd}: dosya mevcut", False,
                    "dosya var", "dosya yok",
                    "gerçek kanonik vadeli veri olmadan round-trip sınanamaz")
            continue
        orijinal = pq.read_table(yol).to_pandas()
        n = 100
        idx = sorted(set(list(range(0, min(n, len(orijinal))))
                         + list(range(max(0, len(orijinal) - n), len(orijinal)))))
        ornek = orijinal.iloc[idx].reset_index(drop=True)
        klasor = kok / "measurements" / "_nautilus_koprusu_gecici_vadeli"
        klasor.mkdir(parents=True, exist_ok=True)
        ornek_yol = klasor / f"{sembol}_{zd}_vadeli_ornek.parquet"
        try:
            pq.write_table(pa.Table.from_pandas(ornek, preserve_index=False), ornek_yol)
            barlar = nk.parquet_dosyasindan_barlar(ornek_yol, sembol, zd,
                                                    piyasa="usdt_vadeli")
            geri = nk.barlari_tabloya_cevir(barlar)
            d.esit(f"vadeli round-trip {sembol}/{zd}: satır sayısı",
                   len(geri), len(ornek), "her girdi satırı bir bar üretmeli")
            if len(geri) == len(ornek):
                for sutun in ("acilis", "yuksek", "dusuk", "kapanis"):
                    fark = geri[sutun].to_numpy() - ornek[sutun].to_numpy()
                    maks_fark = float(abs(fark).max()) if len(fark) else 0.0
                    d.yaklasik(f"vadeli round-trip {sembol}/{zd}: {sutun} maks fark",
                               maks_fark, 0.0, 1e-9,
                               "vadeli enstrüman hassasiyeti kayıpsız olmalı")
        finally:
            import shutil
            shutil.rmtree(klasor, ignore_errors=True)

    return d


# --------------------------------------------------------------------------
# 15. Kalıcı durum zinciri — yapılandırma değişmezleri (TK-1)
# --------------------------------------------------------------------------

def test_gizli_maskeleme(log) -> Dogrulayici:
    """Log'a gerçek bir API anahtarı düşebilir mi?

    Gerekçe (yaşanmış, 2026-08-26): `ccxt` DEBUG seviyesinde her HTTP
    isteğinin TAM başlığını yazıyor ve `'X-MBX-APIKEY': '<gerçek anahtar>'`
    diske düşüyordu. `loglama.dosya_seviye: DEBUG` olduğu için 200 MB log
    içinde gerçek bir API anahtarı düz metin duruyordu; 11 dosyada 200 başlık.

    Projenin sızıntı dedektörü vardı ama deseni `apiKey=...` biçimini
    yakalıyordu; başlık biçiminde `APIKEY` ile `:` arasında tırnak olduğu için
    ESLESMIYORDU. O yüzden yıllarca görülmedi.

    Ayrıca ilk düzeltme denemesi filtreyi KÖK LOGGER'a takmıştı; alt
    logger'lardan yayılan kayıtlar parent filtrelerini atladığı için anahtar
    yine diske düştü. Filtre artık HANDLER seviyesindedir.

    K6: maskeleme bir güvenlik aracıdır; onunla üretime çıkmadan önce fiilen
    test edilir.
    """
    import logging as _lg
    import os
    from quant.v2 import guvenlik as gv

    d = Dogrulayici("gizli_maskeleme", log)

    # 1) desen: başlık biçimini yakalıyor mu (eski açığın ta kendisi)
    baslik = "'X-MBX-APIKEY': 'aHpIos3GGcC7L5ODLQbEjfEJy65tVDs9yiQo5YPFkPF'"
    d.dogru("başlık biçimi sızıntı olarak görülür",
            gv.gizli_sizintisi_var_mi(baslik),
            "ccxt DEBUG çıktısı bu biçimde yazıyor")
    d.dogru("başlık biçimi maskelenir",
            "aHpIos3GGcC7" not in gv.maskele(baslik),
            "maskeleme anahtarı metinden çıkarmalı")

    for ornek in ("apiKey=ABC123456789xyz", "secret: supersecretvalue123"):
        d.dogru(f"maskelenir: {ornek[:12]}…",
                gv.MASKE in gv.maskele(ornek), "bilinen gizli biçimi")

    d.esit("temiz satır bozulmaz", gv.maskele("normal log satiri"),
           "normal log satiri", "maskeleme yanlış pozitif üretmemeli")

    # 2) değer tabanlı: ortamdaki GERÇEK değer geçerse maskelenir
    onceki = os.environ.get("BINANCE_TESTNET_KEY")
    os.environ["BINANCE_TESTNET_KEY"] = "Z" * 48
    try:
        d.dogru("ortamdaki gerçek değer maskelenir",
                "Z" * 48 not in gv.maskele("rastgele metin " + "Z" * 48),
                "desen kaçırsa bile değer eşleşmesi yakalamalı")
    finally:
        if onceki is None:
            os.environ.pop("BINANCE_TESTNET_KEY", None)
        else:
            os.environ["BINANCE_TESTNET_KEY"] = onceki

    # 3) filtre HANDLER'da mı (logger'da olsa yayılan kayıt kaçardı)
    from quant.logging_setup import _GizliMaskeleyici
    kok = _lg.getLogger()
    handler_filtreli = [h for h in kok.handlers
                        if any(isinstance(f, _GizliMaskeleyici)
                               for f in h.filters)]
    d.dogru("maskeleme filtresi handler seviyesinde",
            len(handler_filtreli) >= 1,
            "logger seviyesinde olsaydı yayılan kayıtlar filtreyi atlardı")
    return d


def test_tek_ornek_kilidi(log) -> Dogrulayici:
    """Kolektör tek-örnek kilidi gerçekten ikinci örneği durduruyor mu?

    Gerekçe (yaşanmış): slot tekilleştirmesi kontrol-et/kullan yarışına açıktı.
    Zamanlanmış görev koşarken DR arıza kampanyası aynı kolektörü elle
    çalıştırdı; ikisi de "slot yazılmamış" gördü ve kanıt zincirine aynı slot
    için İKİ satır yazıldı (`106_evidence_auditor` -> duplicate id).

    Windows görev ayarındaki `MultipleInstances: IgnoreNew` yalnızca görevin
    kendisini korur, dışarıdan gelen koşuyu korumaz.

    K6: kilit bir ölçüm aracıdır; onunla kanıt toplamadan önce fiilen test
    edilir. Bu grup YIKICI DEĞİLDİR, gerçek kilit adlarına dokunmaz.
    """
    import os                      # bu modul normalde pathlib kullanir
    from quant.v2.kilit import tek_ornek, _yol as _kilit_yolu

    d = Dogrulayici("tek_ornek_kilidi", log)
    ad = "oztest_kilit"

    with tek_ornek(ad) as birinci:
        d.dogru("ilk örnek kilidi alır", birinci is True,
                "kilit boştayken alınmalı")
        with tek_ornek(ad) as ikinci:
            d.dogru("ikinci örnek REDDEDİLİR", ikinci is False,
                    "aynı anda iki kolektör kanıt yazamamalı")
        d.dogru("iç içe reddedilen kilit dosyayı silmez",
                os.path.exists(_kilit_yolu(ad)),
                "reddedilen örnek sahibin kilidini kaldırmamalı")

    d.dogru("çıkışta kilit bırakılır", not os.path.exists(_kilit_yolu(ad)),
            "bağlam bitince kilit serbest kalmalı")

    with tek_ornek(ad) as tekrar:
        d.dogru("bırakıldıktan sonra yeniden alınır", tekrar is True,
                "kilit tek kullanımlık olmamalı")

    # bayat kilit: sahibi ölmüş (TK-1'de olağan) -> devralınmalı, yoksa
    # ölü bir kilit kolektörü kalıcı olarak durdururdu
    bayat = _kilit_yolu(ad + "_bayat")
    os.makedirs(os.path.dirname(bayat), exist_ok=True)
    with open(bayat, "w", encoding="utf-8") as f:
        f.write("{}")
    eski = time.time() - 10_000
    os.utime(bayat, (eski, eski))
    with tek_ornek(ad + "_bayat", ttl_saniye=60) as devral:
        d.dogru("bayat kilit devralınır", devral is True,
                "ölü sahibin kilidi kolektörü süresiz durduramaz")

    taze = _kilit_yolu(ad + "_taze")
    with open(taze, "w", encoding="utf-8") as f:
        f.write("{}")
    with tek_ornek(ad + "_taze", ttl_saniye=3600) as red:
        d.dogru("taze kilit devralınmaz", red is False,
                "yaşayan sahibin kilidi çalınmamalı")
    if os.path.exists(taze):
        os.remove(taze)
    return d


def test_kalicilik_yapilandirmasi(log, cfg) -> Dogrulayici:
    """Memurai kalıcılık ayarları hâlâ TK-1'i karşılıyor mu?

    Bu grup YIKICI DEĞİLDİR — hiçbir şey öldürmez, yalnızca yapılandırmanın
    doğru kaldığını sınar; bu yüzden rutin kapıda her koşuda çalışabilir.
    Asıl ani-ölüm kabul testi ayrı bir scripttedir ve yönetici hakkı ister:
    `scripts/18_tk1_kurtarma_testi.py`.

    Gerekçe (S17'nin dersi): kurulumun başarılı olması yapılandırmanın doğru
    olduğu anlamına gelmiyordu — Memurai varsayılanı AOF'u KAPALI getirdi ve
    servis kurtarma eylemi tanımsızdı. İkisi de elle açıldı; bu test onların
    sessizce geri alınmasını yakalar.
    """
    d = Dogrulayici("kalicilik_yapilandirmasi", log)

    cli = Path(r"C:\Program Files\Memurai\memurai-cli.exe")
    if not cli.is_file():
        # K1: "bulunamadı" sessizce geçilmez, açık bir KALDI olur.
        d._ekle("memurai-cli bulundu", False, str(cli), "yok",
                "kalıcılık zinciri kurulu olmadan TK-1 karşılanamaz")
        return d
    d.dogru("memurai-cli bulundu", True, "kalıcılık zincirinin istemcisi kurulu")

    def _cli(*args: str) -> str:
        r = subprocess.run([str(cli), *args], capture_output=True, timeout=15)
        return r.stdout.decode("utf-8", errors="replace").strip()

    d.esit("Memurai yanıt veriyor", _cli("PING"), "PONG",
           "servis ayakta değilse durum kalıcılığı yok")

    aof = _cli("CONFIG", "GET", "appendonly").splitlines()
    d.esit("AOF açık (çalışan sunucu)", aof[-1] if aof else None, "yes",
           "AOF kapalıysa ani ölümde son yazmalar diske hiç ulaşmaz")

    # Çalışan ayar doğru ama conf dosyası yanlışsa, bir sonraki yeniden
    # başlatmada SESSİZCE geri döner — CONFIG REWRITE bu makinede
    # başarısız olmuştu, bu yüzden dosya ayrıca sınanır.
    conf = Path(r"C:\Program Files\Memurai\memurai.conf")
    if conf.is_file():
        satirlar = conf.read_text(encoding="utf-8", errors="replace").splitlines()
        d.dogru("AOF conf dosyasında da açık",
                any(s.strip() == "appendonly yes" for s in satirlar),
                "yeniden başlatma sonrası ayarın korunması için conf'ta da yazmalı")
        d.yanlis("conf'ta 'appendonly no' KALMAMIŞ",
                 any(s.strip() == "appendonly no" for s in satirlar),
                 "eski satır duruyorsa hangisinin kazandığı belirsizdir")

    kurtarma = subprocess.run(["sc.exe", "qfailure", "Memurai"],
                              capture_output=True, timeout=15
                              ).stdout.decode("utf-8", errors="replace")
    d.dogru("servis kurtarma eylemi tanımlı", "RESTART" in kurtarma.upper(),
            "tanımsızsa süreç öldüğünde servis ölü kalır; Automatic başlatma "
            "yalnızca makine yeniden başlarken devreye girer")

    return d


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kok = konfig.KOK

    log.info("=" * 78)
    log.info("K6 — BİLİNEN CEVAPLI MODÜL ÖZ-TESTLERİ")
    log.info("Kural: kendi aracına güvenmeden onunla ölçüm yapma.")
    log.info("=" * 78)

    dogrulayicilar = []
    for ad, fn in [
        ("yuzdelik", lambda: test_yuzdelik(log)),
        ("sutun_sirasi", lambda: test_sutun_sirasi(log, kok)),
        ("sondalar", lambda: test_sondalar(log)),
        ("powershell_olay", lambda: test_powershell(log, cfg)),
        ("s3_sayfalama", lambda: test_s3_sayfalama(log, kok)),
        ("kesinti", lambda: test_kesinti(log, kok)),
        ("kayit", lambda: test_kayit(log, cfg)),
        ("manifest_journal", lambda: test_manifest_journal(log, cfg)),
        ("okuyucu", lambda: test_okuyucu(log, cfg)),
        ("saglik", lambda: test_saglik(log, cfg)),
        ("nautilus_koprusu", lambda: test_nautilus_koprusu(log, kok)),
        ("gizli_maskeleme", lambda: test_gizli_maskeleme(log)),
        ("tek_ornek_kilidi", lambda: test_tek_ornek_kilidi(log)),
        ("kalicilik_yapilandirmasi", lambda: test_kalicilik_yapilandirmasi(log, cfg)),
    ]:
        log.info("")
        log.info("--- %s ---", ad)
        try:
            dogrulayicilar.append(fn())
        except Exception as e:
            log.exception("%s test grubu ÇÖKTÜ", ad)
            d = Dogrulayici(ad, log)
            d._ekle("test grubu çalıştı", False, "hatasız",
                    f"{type(e).__name__}: {e}", "test grubunun kendisi çökmemeli")
            dogrulayicilar.append(d)

    ozetler = [d.ozet() for d in dogrulayicilar]
    toplam = sum(o["toplam"] for o in ozetler)
    gecen = sum(o["gecen"] for o in ozetler)
    hepsi = all(o["hepsi_gecti"] for o in ozetler)

    sonuc = {
        "calistirildi_utc": provenance.simdi_utc(),
        "kural": "K6 — docs/sessiz_hata_kurallari.md",
        "toplam_test": toplam,
        "gecen": gecen,
        "kalan": toplam - gecen,
        "tum_moduller_guvenilir": hepsi,
        "moduller": ozetler,
    }
    hedef = cfg.yol("olcumler") / "08_modul_oz_testleri.json"
    provenance.atomik_yaz(hedef, json.dumps(sonuc, ensure_ascii=False,
                                            indent=2).encode("utf-8"))
    provenance.kunye_yaz(hedef, provenance.kunye(
        script=SCRIPT_ADI, aciklama="Ölçüm modüllerinin bilinen cevaplı öz-testleri",
        parametreler={"tam_config": cfg.ham}, cikti=hedef))

    log.info("")
    log.info("=" * 78)
    for o in ozetler:
        log.info("%-24s %2d/%-2d  %s", o["modul"], o["gecen"], o["toplam"],
                 "GEÇTİ" if o["hepsi_gecti"] else "*** KALDI ***")
    log.info("=" * 78)
    log.info("TOPLAM: %d/%d", gecen, toplam)
    if hepsi:
        log.info("Tüm modüller ölçüm için kullanılabilir.")
    else:
        log.error("EN AZ BİR MODÜL GÜVENİLİR DEĞİL — bu modülle ölçüm YAPMA.")
    log.info("Ham sonuç: %s", hedef)
    return 0 if hepsi else 1


if __name__ == "__main__":
    raise SystemExit(main())
