"""Ölçüm sondaları için ortak yapı taşları.

Burada trading ile ilgili hiçbir şey yoktur; sadece ağ ölçümü, zamanlama ve
hız sınırı davranışı vardır.

Tasarım kararları:

  * **Kayma (drift) yok.** Turlar `baslangic + k * aralik` mutlak zamanlarına
    göre planlanır. `sleep(aralik)` kullanmak, her turda ölçümün kendi süresi
    kadar kayma biriktirir; 72 saatte bu kayma saatlere ulaşır.

  * **DNS ve TCP ayrı ölçülür.** `create_connection(hostname, port)` DNS
    çözümlemesini de içerir; ikisi karışırsa gecikme sayısı yorumlanamaz hale
    gelir. Önce adres çözülür (ölçülür), sonra çözülen IP'ye bağlanılır (ölçülür).

  * **429 sessizce yutulmaz.** Hız sınırı yanıtı alan hedef listeden
    ÇIKARILMAZ; geçici olarak seyrekleştirilir ve hem 429 hem de seyrekleştirme
    ayrı birer olay olarak kaydedilir.
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import requests

from .provenance import simdi_utc

# Ölçüm sondalarının kendini tanıttığı kimlik. Hedef sunucuların loglarında
# bu trafiğin ne olduğu görünsün diye açıkça yazılır.
KULLANICI_AJANI = "quant-faz0-latency-probe/0.1 (pasif olcum; yalnizca HEAD)"


# ---------------------------------------------------------------------------
#  Kayma biriktirmeyen zamanlayıcı
# ---------------------------------------------------------------------------

class Katman:
    """Kendi aralığına sahip bir sonda katmanı.

    `hazir_mi(simdi)` çağrıldığında, o katmanın sırası gelmişse True döner ve
    bir sonraki tetikleme zamanını mutlak zamana göre ilerletir.
    """

    def __init__(self, ad: str, aralik_saniye: float, baslangic_monotonik: float):
        self.ad = ad
        self.aralik = float(aralik_saniye)
        self._baslangic = baslangic_monotonik
        self._sonraki = baslangic_monotonik  # ilk tur hemen çalışsın
        self.tur_sayaci = 0
        self.atlanan_tur = 0

    def hazir_mi(self, simdi_monotonik: float) -> bool:
        if simdi_monotonik < self._sonraki:
            return False
        self.tur_sayaci += 1
        # Mutlak ızgaraya göre ilerlet. Makine uyuduysa arada kalan
        # tetiklemeleri KOVALAMA — atlandı olarak say ve ızgaraya geri dön.
        gecen = simdi_monotonik - self._sonraki
        if gecen > self.aralik:
            atlanan = int(gecen // self.aralik)
            self.atlanan_tur += atlanan
            self._sonraki += self.aralik * (atlanan + 1)
        else:
            self._sonraki += self.aralik
        return True

    def sonraki_ne_zaman(self) -> float:
        return self._sonraki


# ---------------------------------------------------------------------------
#  Hız sınırı / geri çekilme
# ---------------------------------------------------------------------------

@dataclass
class GeriCekilmeDurumu:
    """Bir hedefin hız sınırı durumu.

    Hedef ASLA listeden çıkarılmaz; yalnızca `askiya_alindi_kadar` zamanına
    kadar sorgulanmaz ve bu durum olay olarak kaydedilir.
    """
    hedef: str
    ardisik_hiz_siniri: int = 0
    toplam_hiz_siniri: int = 0
    askiya_alindi_kadar: float = 0.0        # monotonik zaman
    toplam_geri_cekilme_saniye: float = 0.0
    gorulen_kodlar: dict[str, int] = field(default_factory=dict)

    def askida_mi(self, simdi_monotonik: float) -> bool:
        return simdi_monotonik < self.askiya_alindi_kadar


class HizSiniriYoneticisi:
    """429/403/503 olaylarını kaydeder ve geçici seyrekleştirme uygular."""

    def __init__(self, ayarlar: dict[str, Any], olay_yaz: Callable[[dict], None]):
        self.kodlar = set(ayarlar.get("hiz_siniri_kodlari", [429, 403, 503]))
        self.temel_saniye = float(ayarlar.get("geri_cekilme_saniye", 60))
        self.carpan = float(ayarlar.get("geri_cekilme_carpani", 2.0))
        self.maks = float(ayarlar.get("maks_geri_cekilme_saniye", 900))
        self._durumlar: dict[str, GeriCekilmeDurumu] = {}
        self._olay_yaz = olay_yaz

    def durum(self, hedef: str) -> GeriCekilmeDurumu:
        return self._durumlar.setdefault(hedef, GeriCekilmeDurumu(hedef=hedef))

    def askida_mi(self, hedef: str, simdi_monotonik: float) -> bool:
        return self.durum(hedef).askida_mi(simdi_monotonik)

    def sonucu_isle(self, hedef: str, http_kodu: int | None,
                    simdi_monotonik: float, ek: dict | None = None) -> None:
        d = self.durum(hedef)
        if http_kodu is None or http_kodu not in self.kodlar:
            # Başarılı yanıt ardışık sayacı sıfırlar; toplam sayaç korunur.
            d.ardisik_hiz_siniri = 0
            return

        d.ardisik_hiz_siniri += 1
        d.toplam_hiz_siniri += 1
        d.gorulen_kodlar[str(http_kodu)] = d.gorulen_kodlar.get(str(http_kodu), 0) + 1

        sure = min(self.temel_saniye * (self.carpan ** (d.ardisik_hiz_siniri - 1)), self.maks)
        d.askiya_alindi_kadar = simdi_monotonik + sure
        d.toplam_geri_cekilme_saniye += sure

        self._olay_yaz({
            "zaman_utc": simdi_utc(),
            "olay": "hiz_siniri",
            "hedef": hedef,
            "http_kodu": http_kodu,
            "ardisik": d.ardisik_hiz_siniri,
            "toplam": d.toplam_hiz_siniri,
            "geri_cekilme_saniye": round(sure, 1),
            "not": "Hedef listeden CIKARILMADI, yalnizca gecici olarak seyreklestirildi.",
            **(ek or {}),
        })

    def ozet(self) -> dict[str, Any]:
        return {
            h: {
                "toplam_hiz_siniri": d.toplam_hiz_siniri,
                "gorulen_kodlar": d.gorulen_kodlar,
                "toplam_geri_cekilme_saniye": round(d.toplam_geri_cekilme_saniye, 1),
            }
            for h, d in self._durumlar.items() if d.toplam_hiz_siniri
        }


# ---------------------------------------------------------------------------
#  Sonda ölçümleri
# ---------------------------------------------------------------------------

def dns_coz(ana_bilgisayar: str, zaman_asimi: float = 10.0) -> dict[str, Any]:
    """Ad çözümlemesini ölçer. Süre, sistem çözümleyicisinin önbelleğine bağlıdır.

    Adresler aile (IPv4 / IPv6) bazında AYRI döndürülür.

    Neden: önceki sürüm `sorted()` ile tek bir liste döndürüyor ve bağlantı
    listenin ilk elemanına kuruluyordu. Alfabetik sıralamada `2a01:...` (IPv6)
    `78.46...` (IPv4) öncesine düştüğü için Hetzner hedeflerine hep IPv6'dan
    bağlanılmaya çalışıldı; bu makinede IPv6 yönlendirmesi olmadığından
    ölçümlerin %99,8'i "erişilemez" olarak kaydedildi. OVH'de IPv4 alfabetik
    olarak önce geldiği için aynı hata orada görünmedi. Yani hangi ailenin
    ölçüldüğünü ana bilgisayar adının harfleri belirliyordu.
    """
    socket.setdefaulttimeout(zaman_asimi)
    t0 = time.perf_counter()
    try:
        bilgi = socket.getaddrinfo(ana_bilgisayar, None, proto=socket.IPPROTO_TCP)
        ms = (time.perf_counter() - t0) * 1000
        v4 = sorted({b[4][0] for b in bilgi if b[0] == socket.AF_INET})
        v6 = sorted({b[4][0] for b in bilgi if b[0] == socket.AF_INET6})
        return {"basarili": True, "sure_ms": round(ms, 3),
                "adresler_v4": v4, "adresler_v6": v6,
                "adresler": v4 + v6}   # geriye dönük okunabilirlik için
    except Exception as e:
        ms = (time.perf_counter() - t0) * 1000
        return {"basarili": False, "sure_ms": round(ms, 3),
                "hata_turu": type(e).__name__, "hata": str(e)[:200]}


def tcp_baglan(ana_bilgisayar: str, port: int, zaman_asimi: float = 10.0,
               aile_sirasi: tuple[str, ...] = ("v4", "v6")) -> dict[str, Any]:
    """DNS ve TCP el sıkışmasını AYRI ayrı ölçer.

    Bağlantı kurulur kurulmaz kapatılır; veri gönderilmez, TLS yapılmaz.
    Sunucu tarafındaki maliyeti tek bir SYN/SYN-ACK kadardır.

    Adres ailesi TESADÜFE bırakılmaz: `aile_sirasi` ile açıkça belirtilir ve
    ilk aile başarısız olursa diğerine düşülür. Hangi ailenin kullanıldığı ve
    denenen ailelerin tek tek sonucu kayda geçer — böylece "hedef erişilemez"
    ile "bu makinede o adres ailesi çalışmıyor" birbirine karışmaz.
    """
    dns = dns_coz(ana_bilgisayar, zaman_asimi)
    if not dns["basarili"]:
        return {"basarili": False, "asama": "dns", "dns": dns,
                "hata_turu": dns.get("hata_turu"), "hata": dns.get("hata")}

    adaylar = {"v4": dns.get("adresler_v4") or [], "v6": dns.get("adresler_v6") or []}
    denemeler: list[dict[str, Any]] = []

    for aile in aile_sirasi:
        if not adaylar[aile]:
            continue
        ip = adaylar[aile][0]
        t0 = time.perf_counter()
        try:
            s = socket.create_connection((ip, port), timeout=zaman_asimi)
            ms = (time.perf_counter() - t0) * 1000
            s.close()
            return {
                "basarili": True, "asama": "tcp", "ip": ip, "adres_ailesi": aile,
                "tcp_ms": round(ms, 3), "dns_ms": dns["sure_ms"],
                "toplam_ms": round(ms + dns["sure_ms"], 3),
                "denemeler": denemeler or None,
            }
        except Exception as e:
            ms = (time.perf_counter() - t0) * 1000
            denemeler.append({"adres_ailesi": aile, "ip": ip, "tcp_ms": round(ms, 3),
                              "hata_turu": type(e).__name__, "hata": str(e)[:150]})

    if not denemeler:
        return {"basarili": False, "asama": "dns", "dns_ms": dns["sure_ms"],
                "hata_turu": "AdresYok",
                "hata": "Çözümleme başarılı ama istenen ailelerde adres yok"}

    son = denemeler[-1]
    return {"basarili": False, "asama": "tcp", "ip": son["ip"],
            "adres_ailesi": son["adres_ailesi"],
            "tcp_ms": son["tcp_ms"], "dns_ms": dns["sure_ms"],
            "hata_turu": son["hata_turu"], "hata": son["hata"],
            "denemeler": denemeler}


def http_head(url: str, oturum: requests.Session,
              zaman_asimi: float = 10.0) -> dict[str, Any]:
    """Tam yığın (DNS + TCP + TLS + sunucu) gecikmesi. Gövde İNDİRİLMEZ."""
    t0 = time.perf_counter()
    try:
        y = oturum.head(url, timeout=zaman_asimi, allow_redirects=False)
        ms = (time.perf_counter() - t0) * 1000
        return {
            "basarili": True,
            "http_kodu": y.status_code,
            "sure_ms": round(ms, 3),
            "icerik_uzunlugu": y.headers.get("Content-Length"),
            "sunucu": y.headers.get("Server"),
            # Hız sınırı başlıkları varsa kaydet — sonradan yorumlamak için değerli
            "hiz_siniri_basliklari": {
                k: v for k, v in y.headers.items()
                if k.lower().startswith(("x-ratelimit", "retry-after", "ratelimit"))
            } or None,
        }
    except Exception as e:
        ms = (time.perf_counter() - t0) * 1000
        return {"basarili": False, "sure_ms": round(ms, 3),
                "http_kodu": None,
                "hata_turu": type(e).__name__, "hata": str(e)[:200]}


def oturum_olustur() -> requests.Session:
    """Kendini tanıtan, yeniden deneme yapmayan bir HTTP oturumu.

    Yeniden deneme BİLEREK kapalıdır: ölçtüğümüz şey tam olarak ilk denemenin
    sonucudur. Kütüphanenin arka planda sessizce tekrar denemesi, ölçmek
    istediğimiz kesintiyi gizler.
    """
    o = requests.Session()
    o.headers.update({"User-Agent": KULLANICI_AJANI, "Accept": "*/*"})
    return o
