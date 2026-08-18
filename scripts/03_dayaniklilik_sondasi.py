"""ADIM 6 — 72 saatlik 7/24 dayanıklılık ölçümü.

Ölçtüğü şeyler:
  * İnternet bağlantısı kesinti sayısı ve süreleri
  * Birkaç Avrupa veri merkezine gecikme ve jitter (referans amaçlı)
  * Makinenin kesintisiz çalışma süresi, uyku / yeniden başlatma olayları
  * Süreç öldürülüp yeniden başlatıldığında veri kaybı olup olmadığı

ÖLÇÜM KOŞULU: Bilgisayar bu 72 saat boyunca normal şekilde kullanılmaya devam
eder. Ölçüm için hiçbir davranış değiştirilmez. Ölçülen şey "ideal koşulda
makine" değil, "gerçek kullanımda makine"dir. Bu koşul ham çıktıya ve rapora
aynen yazılır.

SONDA SIKLIĞI muhafazakârdır ve config'de gerekçesiyle birlikte belgelenmiştir.
Gecikme HTTP ile değil TCP connect ile ölçülür (tek SYN/SYN-ACK, sunucuda işlem
yükü yok). 429 / engellenme sessizce geçiştirilmez, ayrı olay olarak kaydedilir
ve hedef listeden çıkarılmaz.

Yeniden başlatılabilir: özgün bitiş zamanı bir durum dosyasında tutulur.
Süreç öldürülürse, yeniden başlatıldığında AYNI bitiş zamanına kadar devam eder
ve önceki oturumun verisinin üstüne yazmaz.

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\03_dayaniklilik_sondasi.py
Baştan başlatmak için (eski veri arşivlenir):
    .venv\\Scripts\\python.exe scripts\\03_dayaniklilik_sondasi.py --yeniden-basla
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from quant import config as konfig
from quant import kayit, logging_setup, provenance, sonda, windows_olaylari

SCRIPT_ADI = "03_dayaniklilik_sondasi"


class Kesinti:
    """Art arda başarısızlıkları bir kesinti olayına dönüştürür."""

    def __init__(self, esik: int, olay_yaz):
        self.esik = esik
        self._olay_yaz = olay_yaz
        self.ardisik_hata = 0
        self.acik_kesinti: dict[str, Any] | None = None
        self.kesintiler: list[dict[str, Any]] = []

    def tur_sonucu(self, basarili: bool, ayrinti: dict[str, Any]) -> None:
        if basarili:
            if self.acik_kesinti is not None:
                bitis = time.time()
                self.acik_kesinti["bitis_utc"] = provenance.simdi_utc()
                self.acik_kesinti["sure_saniye"] = round(
                    bitis - self.acik_kesinti["_baslangic_epoch"], 1)
                self.acik_kesinti.pop("_baslangic_epoch", None)
                self.kesintiler.append(self.acik_kesinti)
                self._olay_yaz({"zaman_utc": provenance.simdi_utc(),
                                "olay": "kesinti_bitti", **self.acik_kesinti})
                self.acik_kesinti = None
            self.ardisik_hata = 0
            return

        self.ardisik_hata += 1
        if self.ardisik_hata == self.esik and self.acik_kesinti is None:
            self.acik_kesinti = {
                "baslangic_utc": provenance.simdi_utc(),
                "_baslangic_epoch": time.time(),
                "esik_ardisik_hata": self.esik,
                "ilk_hata_ayrintisi": ayrinti,
            }
            self._olay_yaz({"zaman_utc": provenance.simdi_utc(),
                            "olay": "kesinti_basladi",
                            "ardisik_hata": self.ardisik_hata,
                            "ayrinti": ayrinti})

    def kapat(self) -> None:
        """Ölçüm biterken hâlâ açık bir kesinti varsa yarım bırakma."""
        if self.acik_kesinti is not None:
            self.acik_kesinti["bitis_utc"] = None
            self.acik_kesinti["sure_saniye"] = round(
                time.time() - self.acik_kesinti["_baslangic_epoch"], 1)
            self.acik_kesinti["not"] = "Ölçüm bittiğinde kesinti hâlâ sürüyordu"
            self.acik_kesinti.pop("_baslangic_epoch", None)
            self.kesintiler.append(self.acik_kesinti)


class HedefSagligi:
    """Hedef bazında sürekli başarısızlığı OLAY olarak kaydeder.

    Hız sınırı yöneticisi yalnızca HTTP durum kodlarına bakar; DNS ve TCP
    katmanındaki sürekli başarısızlıklar (erişilemez ağ, bağlantı reddi,
    engellenme) hiçbir olay üretmiyordu. O durumda ham veride görünüyor ama
    rapora "bu hedef ölçülemedi" olarak yansımıyordu.

    Hedef ASLA listeden çıkarılmaz; yalnızca durumu bildirilir.
    """

    def __init__(self, esik: int, olay_yaz):
        self.esik = esik
        self._olay_yaz = olay_yaz
        self._ardisik: dict[str, int] = {}
        self._bildirildi: set[str] = set()
        self.ozet: dict[str, dict[str, Any]] = {}

    def sonuc(self, hedef: str, r: dict[str, Any]) -> None:
        d = self.ozet.setdefault(hedef, {"basarili": 0, "basarisiz": 0,
                                         "hata_turleri": {}, "aileler": {}})
        if r.get("basarili"):
            d["basarili"] += 1
            if aile := r.get("adres_ailesi"):
                d["aileler"][aile] = d["aileler"].get(aile, 0) + 1
            if self._ardisik.get(hedef, 0) >= self.esik and hedef in self._bildirildi:
                self._olay_yaz({
                    "zaman_utc": provenance.simdi_utc(),
                    "olay": "hedef_geri_geldi", "hedef": hedef,
                    "onceki_ardisik_hata": self._ardisik[hedef],
                })
                self._bildirildi.discard(hedef)
            self._ardisik[hedef] = 0
            return

        d["basarisiz"] += 1
        t = r.get("hata_turu") or "bilinmiyor"
        d["hata_turleri"][t] = d["hata_turleri"].get(t, 0) + 1
        self._ardisik[hedef] = self._ardisik.get(hedef, 0) + 1

        if self._ardisik[hedef] == self.esik and hedef not in self._bildirildi:
            self._bildirildi.add(hedef)
            self._olay_yaz({
                "zaman_utc": provenance.simdi_utc(),
                "olay": "hedef_surekli_erisilemiyor",
                "hedef": hedef,
                "ardisik_hata": self._ardisik[hedef],
                "hata_turu": t,
                "hata": str(r.get("hata"))[:200],
                "denemeler": r.get("denemeler"),
                "not": "Hedef listeden CIKARILMADI; ayni siklikta sorgulanmaya "
                       "devam ediyor. Bu olay, ham veride kaybolmasin diye yazildi.",
            })


def durum_yukle(yol: Path, toplam_saat: float, yeniden: bool, log) -> dict[str, Any]:
    """Ölçümün özgün başlangıç/bitiş zamanını korur; yeniden başlatmaya izin verir."""
    if yol.is_file() and not yeniden:
        d = json.loads(yol.read_text(encoding="utf-8"))
        log.info("Mevcut ölçüm durumu bulundu — devam ediliyor.")
        log.info("Özgün başlangıç: %s · planlanan bitiş: %s",
                 d["planlanan_baslangic_utc"], d["planlanan_bitis_utc"])
        log.info("Önceki oturum sayısı: %d", len(d.get("oturumlar", [])))
        return d

    baslangic = datetime.now(timezone.utc)
    d = {
        "planlanan_baslangic_utc": baslangic.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "planlanan_bitis_utc": (baslangic + timedelta(hours=toplam_saat)
                                ).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "toplam_sure_saat": toplam_saat,
        "oturumlar": [],
    }
    log.info("Yeni ölçüm başlatılıyor · bitiş: %s", d["planlanan_bitis_utc"])
    return d


def durum_yaz(yol: Path, d: dict[str, Any]) -> None:
    provenance.atomik_yaz(yol, json.dumps(d, ensure_ascii=False, indent=2).encode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yeniden-basla", action="store_true",
                    help="Özgün bitiş zamanını sıfırla ve ölçümü baştan başlat")
    args = ap.parse_args()

    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    d_cfg = cfg["dayaniklilik"]
    olcum_klasoru = cfg.yol("olcumler")

    durum_yolu = olcum_klasoru / "03_dayaniklilik_durum.json"
    sonda_yolu = olcum_klasoru / "03_dayaniklilik_sondalar.jsonl"
    olay_yolu = olcum_klasoru / "03_dayaniklilik_olaylar.jsonl"
    winolay_yolu = olcum_klasoru / "03_dayaniklilik_windows_olaylari.jsonl"

    if args.yeniden_basla:
        for p in (sonda_yolu, olay_yolu, winolay_yolu):
            if p.is_file():
                arsiv = p.with_name(p.stem + f".onceki_{int(time.time())}" + p.suffix)
                p.rename(arsiv)
                log.warning("Önceki veri arşivlendi: %s", arsiv.name)

    durum = durum_yukle(durum_yolu, float(d_cfg["toplam_sure_saat"]),
                        args.yeniden_basla, log)
    bitis_utc = datetime.strptime(durum["planlanan_bitis_utc"], "%Y-%m-%dT%H:%M:%SZ"
                                  ).replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) >= bitis_utc:
        log.info("Planlanan bitiş zamanı çoktan geçmiş. Ölçüm tamamlanmış sayılıyor.")
        return 0

    sonda_kaydi = kayit.JsonlKaydedici(sonda_yolu)
    olay_kaydi = kayit.JsonlKaydedici(olay_yolu, oturum_id=sonda_kaydi.oturum_id)
    winolay_kaydi = kayit.JsonlKaydedici(winolay_yolu, oturum_id=sonda_kaydi.oturum_id)

    def olay_yaz(o: dict) -> None:
        olay_kaydi.yaz(o)
        log.info("OLAY · %s · %s", o.get("olay"), json.dumps(
            {k: v for k, v in o.items() if k not in ("olay", "oturum_id")},
            ensure_ascii=False)[:300])

    # --- Oturum kaydı: kaldığı yerden devam ettiğini kanıtlar ---
    calisma = windows_olaylari.makine_calisma_suresi()
    oturum_bilgisi = {
        "oturum_id": sonda_kaydi.oturum_id,
        "baslangic_utc": provenance.simdi_utc(),
        "onceki_sonda_satiri": sonda_kaydi.onceki_satir_sayisi,
        "makine_acilis_utc": calisma["acilis_utc"],
    }
    durum.setdefault("oturumlar", []).append(oturum_bilgisi)
    durum_yaz(durum_yolu, durum)
    olay_yaz({"zaman_utc": provenance.simdi_utc(), "olay": "oturum_basladi",
              **oturum_bilgisi, "makine_calisma_suresi_saat": calisma["calisma_suresi_saat"]})

    # --- Künye: ölçüm daha başlarken yazılır ---
    for hedef_dosya, aciklama in (
        (sonda_yolu, "72 saatlik dayanıklılık ölçümü — ham sonda kayıtları"),
        (olay_yolu, "72 saatlik dayanıklılık ölçümü — olaylar (kesinti, hız sınırı, zaman atlaması)"),
        (winolay_yolu, "72 saatlik dayanıklılık ölçümü — Windows uyku/yeniden başlatma olayları"),
    ):
        provenance.kunye_yaz(hedef_dosya, provenance.kunye(
            script=SCRIPT_ADI, aciklama=aciklama,
            parametreler={
                "olcum_kosulu": d_cfg["olcum_kosulu"],
                "planlanan_baslangic_utc": durum["planlanan_baslangic_utc"],
                "planlanan_bitis_utc": durum["planlanan_bitis_utc"],
                "tam_config": cfg.ham,
            },
        ))

    # --- Katmanlar ---
    t0 = time.monotonic()
    katman_cfg = d_cfg["katmanlar"]
    katmanlar = {ad: sonda.Katman(ad, k["aralik_saniye"], t0)
                 for ad, k in katman_cfg.items()}
    winolay_katmani = sonda.Katman(
        "windows_olay_gunlugu",
        float(d_cfg["olay_gunlugu_tarama_araligi_saniye"]), t0)

    hiz = sonda.HizSiniriYoneticisi(cfg["hiz_siniri"], olay_yaz)
    kesinti = Kesinti(int(d_cfg["kesinti_esigi_ardisik_hata"]), olay_yaz)
    saglik = HedefSagligi(int(d_cfg.get("hedef_saglik_esigi_ardisik_hata", 5)), olay_yaz)
    oturum = sonda.oturum_olustur()

    aile_sirasi = tuple(d_cfg.get("tcp_adres_ailesi_sirasi", ["v4", "v6"]))
    log.info("TCP adres ailesi deneme sırası: %s", aile_sirasi)
    zaman_carpani = float(d_cfg["zaman_atlamasi_carpani"])
    en_kisa_aralik = min(float(k["aralik_saniye"]) for k in katman_cfg.values())

    gorulen_win_olaylar: set[str] = set()
    if winolay_yolu.is_file():
        for s in kayit.oku(winolay_yolu):
            if not s.get("_bozuk_satir"):
                gorulen_win_olaylar.add(windows_olaylari.olay_anahtari(s))
        log.info("Daha önce kaydedilmiş %d Windows olayı tanınıyor",
                 len(gorulen_win_olaylar))

    log.info("=" * 78)
    log.info("ÖLÇÜM BAŞLADI · bitiş: %s (%.1f saat sonra)",
             durum["planlanan_bitis_utc"],
             (bitis_utc - datetime.now(timezone.utc)).total_seconds() / 3600)
    log.info("Katman sıklıkları: %s", {a: f"{k['aralik_saniye']}s"
                                       for a, k in katman_cfg.items()})
    log.info("ÖLÇÜM KOŞULU: %s", d_cfg["olcum_kosulu"])
    log.info("=" * 78)

    son_tur_monotonik = time.monotonic()
    son_tur_duvar = time.time()
    sayac = {"tur": 0, "sonda": 0, "basarisiz": 0}

    try:
        while datetime.now(timezone.utc) < bitis_utc:
            simdi_m = time.monotonic()
            sayac["tur"] += 1

            # --- Zaman atlaması (uyku / donma) tespiti -------------------
            m_gecen = simdi_m - son_tur_monotonik
            duvar_gecen = time.time() - son_tur_duvar
            if m_gecen > en_kisa_aralik * zaman_carpani:
                olay_yaz({
                    "zaman_utc": provenance.simdi_utc(),
                    "olay": "zaman_atlamasi",
                    "monotonik_gecen_saniye": round(m_gecen, 1),
                    "duvar_saati_gecen_saniye": round(duvar_gecen, 1),
                    "beklenen_azami_saniye": round(en_kisa_aralik * zaman_carpani, 1),
                    "yorum": "Sürecin turları arasında beklenenden uzun süre geçti; "
                             "makine uyumuş, askıya alınmış veya ağır yük altında olabilir. "
                             "Windows olay günlüğü kayıtlarıyla birlikte yorumlanmalı.",
                })
            son_tur_monotonik = simdi_m
            son_tur_duvar = time.time()

            tur_sonuclari: list[bool] = []

            # --- DNS katmanı --------------------------------------------
            if katmanlar["dns"].hazir_mi(simdi_m):
                for ad in katman_cfg["dns"]["hedefler"]:
                    r = sonda.dns_coz(ad)
                    sonda_kaydi.yaz({"zaman_utc": provenance.simdi_utc(),
                                     "katman": "dns", "hedef": ad, **r})
                    sayac["sonda"] += 1
                    sayac["basarisiz"] += 0 if r["basarili"] else 1
                    saglik.sonuc("dns:" + ad, r)

            # --- TCP bağlantı katmanı (kesinti tespiti) -----------------
            if katmanlar["tcp_baglanti"].hazir_mi(simdi_m):
                for h in katman_cfg["tcp_baglanti"]["hedefler"]:
                    if hiz.askida_mi(h["ad"], simdi_m):
                        continue
                    r = sonda.tcp_baglan(h["host"], h["port"], aile_sirasi=aile_sirasi)
                    sonda_kaydi.yaz({"zaman_utc": provenance.simdi_utc(),
                                     "katman": "tcp_baglanti", "hedef": h["ad"],
                                     "bolge": h["bolge"], "host": h["host"],
                                     "port": h["port"], **r})
                    sayac["sonda"] += 1
                    sayac["basarisiz"] += 0 if r["basarili"] else 1
                    saglik.sonuc(h["ad"], r)
                    tur_sonuclari.append(r["basarili"])

            # --- TCP Avrupa DC katmanı (gecikme/jitter referansı) -------
            if katmanlar["tcp_avrupa_dc"].hazir_mi(simdi_m):
                for h in katman_cfg["tcp_avrupa_dc"]["hedefler"]:
                    if hiz.askida_mi(h["ad"], simdi_m):
                        continue
                    r = sonda.tcp_baglan(h["host"], h["port"], aile_sirasi=aile_sirasi)
                    sonda_kaydi.yaz({"zaman_utc": provenance.simdi_utc(),
                                     "katman": "tcp_avrupa_dc", "hedef": h["ad"],
                                     "bolge": h["bolge"], "host": h["host"],
                                     "port": h["port"], **r})
                    sayac["sonda"] += 1
                    sayac["basarisiz"] += 0 if r["basarili"] else 1
                    saglik.sonuc(h["ad"], r)

            # --- HTTP tam yığın katmanı ---------------------------------
            if katmanlar["http_tam_yigin"].hazir_mi(simdi_m):
                for h in katman_cfg["http_tam_yigin"]["hedefler"]:
                    if hiz.askida_mi(h["ad"], simdi_m):
                        continue
                    r = sonda.http_head(h["url"], oturum)
                    sonda_kaydi.yaz({"zaman_utc": provenance.simdi_utc(),
                                     "katman": "http_tam_yigin", "hedef": h["ad"],
                                     "bolge": h["bolge"], "url": h["url"], **r})
                    sayac["sonda"] += 1
                    sayac["basarisiz"] += 0 if r["basarili"] else 1
                    saglik.sonuc("http:" + h["ad"], r)
                    hiz.sonucu_isle(h["ad"], r.get("http_kodu"), simdi_m,
                                    ek={"url": h["url"],
                                        "hiz_siniri_basliklari": r.get("hiz_siniri_basliklari")})

            # --- Kesinti değerlendirmesi --------------------------------
            if tur_sonuclari:
                kesinti.tur_sonucu(any(tur_sonuclari),
                                   {"tcp_baglanti_sonuclari": tur_sonuclari})

            # --- Windows olay günlüğü -----------------------------------
            if winolay_katmani.hazir_mi(simdi_m):
                bas = datetime.strptime(durum["planlanan_baslangic_utc"],
                                        "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                r = windows_olaylari.olaylari_getir(d_cfg["windows_olaylari"], bas)
                if r["hata"]:
                    olay_yaz({"zaman_utc": provenance.simdi_utc(),
                              "olay": "windows_olay_gunlugu_okunamadi",
                              "hata": r["hata"]})
                yeni = 0
                for o in r["olaylar"]:
                    a = windows_olaylari.olay_anahtari(o)
                    if a in gorulen_win_olaylar:
                        continue
                    gorulen_win_olaylar.add(a)
                    winolay_kaydi.yaz({"kaydedildi_utc": provenance.simdi_utc(), **o})
                    yeni += 1
                if yeni:
                    olay_yaz({"zaman_utc": provenance.simdi_utc(),
                              "olay": "windows_olaylari_bulundu", "yeni_olay": yeni})
                c = windows_olaylari.makine_calisma_suresi()
                sonda_kaydi.yaz({"zaman_utc": provenance.simdi_utc(),
                                 "katman": "makine_durumu", **c})

            # --- İlerleme logu (her ~10 dakikada bir) --------------------
            if sayac["tur"] % max(1, int(600 / en_kisa_aralik)) == 0:
                kalan = (bitis_utc - datetime.now(timezone.utc)).total_seconds() / 3600
                log.info("İlerleme · tur=%d sonda=%d başarısız=%d kesinti=%d "
                         "kalan=%.2f saat",
                         sayac["tur"], sayac["sonda"], sayac["basarisiz"],
                         len(kesinti.kesintiler), kalan)

            # --- Bir sonraki tetiklemeye kadar uyu ----------------------
            sonraki = min([k.sonraki_ne_zaman() for k in katmanlar.values()]
                          + [winolay_katmani.sonraki_ne_zaman()])
            uyku = sonraki - time.monotonic()
            if uyku > 0:
                time.sleep(min(uyku, 5.0))   # 5 sn'lik dilimler: durdurmaya duyarlı

    except KeyboardInterrupt:
        log.warning("Kullanıcı tarafından durduruldu (Ctrl+C).")
        olay_yaz({"zaman_utc": provenance.simdi_utc(), "olay": "oturum_kesildi",
                  "sebep": "KeyboardInterrupt"})
    finally:
        kesinti.kapat()
        bitti = datetime.now(timezone.utc) >= bitis_utc
        olay_yaz({
            "zaman_utc": provenance.simdi_utc(),
            "olay": "oturum_bitti",
            "bu_oturumda_yazilan_sonda": sonda_kaydi.yazilan_satir,
            "toplam_sonda_satiri": sonda_kaydi.onceki_satir_sayisi + sonda_kaydi.yazilan_satir,
            "basarisiz_sonda": sayac["basarisiz"],
            "kesinti_sayisi": len(kesinti.kesintiler),
            "hiz_siniri_ozeti": hiz.ozet(),
            "hedef_saglik_ozeti": saglik.ozet,
            "atlanan_tur": {a: k.atlanan_tur for a, k in katmanlar.items()},
            "olcum_tamamlandi": bitti,
        })
        oturum_bilgisi["bitis_utc"] = provenance.simdi_utc()
        oturum_bilgisi["yazilan_sonda"] = sonda_kaydi.yazilan_satir
        oturum_bilgisi["kesinti_sayisi"] = len(kesinti.kesintiler)
        durum["kesintiler"] = durum.get("kesintiler", []) + kesinti.kesintiler
        durum["tamamlandi"] = bitti
        durum_yaz(durum_yolu, durum)

        sonda_kaydi.kapat()
        olay_kaydi.kapat()
        winolay_kaydi.kapat()
        oturum.close()

        log.info("=" * 78)
        log.info("Oturum bitti · bu oturumda %d sonda yazıldı · toplam %d satır",
                 sonda_kaydi.yazilan_satir,
                 sonda_kaydi.onceki_satir_sayisi + sonda_kaydi.yazilan_satir)
        log.info("Ölçüm tamamlandı mı: %s", bitti)
        if not bitti:
            log.info("Devam etmek için aynı komutu tekrar çalıştır; "
                     "aynı bitiş zamanına kadar sürer ve veri kaybolmaz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
