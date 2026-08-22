"""Keşif ölçütleri ve DENEME DEFTERİ.

İki iş bir arada, bilerek: bir denemenin **ölçülmesi** ile **sayılması** aynı
kapıdan geçsin diye.

---------------------------------------------------------------------------
DENEME DEFTERİ — neden jeton?
---------------------------------------------------------------------------
Faz 3'ün PBO ve Deflated Sharpe hesapları "kaç parametre denendi" sayısına
doğrudan bağlıdır. Eksik sayılan bir deneme, DSR'yi **sistematik olarak
şişirir** ve bu tam olarak K1 sınıfı bir hatadır: sayı üretir, makul görünür,
yanlıştır — hiçbir yerde hata fırlatmaz.

Bu yüzden sayaç, "denemeden sonra çağrılması gereken bir kayıt fonksiyonu"
DEĞİLDİR (öyle olsaydı çağırmayı unutmak mümkün olurdu). Sayaç, denemeyi
**çalıştıran** şeydir:

    for parametreler, jeton in defter.dene(izgara):
        sonuc = degerlendir(barlar, parametreler, jeton)   # jeton ZORUNLU
        defter.sonucu_yaz(jeton, sonuc)

`degerlendir` geçerli bir jeton olmadan çalışmaz. Jeton yalnızca defter
tarafından üretilir (`_URETIM_ANAHTARI`), tek kullanımlıktır ve tükenince
geçersizleşir. Yani sayacı atlayan bir yol yoktur: atlamaya çalışan deneme
hiç çalışmaz.

Üç saldırı senaryosu `scripts/20_strateji_sozlesme_testi.py`'de sınanır:
jetonsuz çağrı · sahte jeton · tekrar kullanılan jeton.

---------------------------------------------------------------------------
TK-1
---------------------------------------------------------------------------
Defter her denemeyi, **çalıştırmadan önce** journal'a yazar (`kayit.py`,
her satırda fsync). Süreç ölürse: tamamlanmış denemeler tekrarlanmaz,
yarım kalmış deneme tespit edilir ve yeniden koşulur. Bu yalnızca zaman
tasarrufu değil, **sayacın doğruluğu** meselesidir — çift sayılan deneme de
DSR'yi bozar.

---------------------------------------------------------------------------
KONVANSİYON — pozisyon hizalaması
---------------------------------------------------------------------------
`pozisyonlar[t]` = **t barının getirisi boyunca** tutulan pozisyon.
Dolayısıyla `pozisyonlar[t]` yalnızca `t-1` ve öncesinin bilgisini
kullanabilir. Bu hizalama bozulursa ileriye bakış sızıntısı olur ve sonuç
makul görünür — bkz. sızıntı testi (`20_...py`).
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable, Iterator

import numpy as np

from quant import kayit

# ---------------------------------------------------------------------------
#  Yıllıklandırma — tahmin edilmez, tablodan okunur
# ---------------------------------------------------------------------------

# Kripto 7/24 işlem görür; takvim yılı tam olarak kullanılır.
_YILLIK_PERIYOT = {
    "1h": 24 * 365,
    "1d": 365,
}


def yillik_periyot(zaman_dilimi: str) -> int:
    """Yıllıklandırma katsayısının payda periyodu.

    K2 sınıfı koruma: bilinmeyen zaman dilimi TAHMİN EDİLMEZ. Yanlış katsayı
    Sharpe'ı sessizce şişirir/söndürür.
    """
    if zaman_dilimi not in _YILLIK_PERIYOT:
        raise ValueError(
            f"Yıllıklandırma katsayısı tanımsız: {zaman_dilimi!r}. "
            f"Tanımlı: {sorted(_YILLIK_PERIYOT)}"
        )
    return _YILLIK_PERIYOT[zaman_dilimi]


# ---------------------------------------------------------------------------
#  Ölçütler
# ---------------------------------------------------------------------------

def sharpe(getiriler: np.ndarray, zaman_dilimi: str) -> float | None:
    """Yıllıklandırılmış Sharpe (risksiz faiz = 0).

    Sıfır oynaklıkta None döner — 0 DEĞİL (K1: ikisi aynı şey değil).
    """
    g = np.asarray(getiriler, dtype="float64")
    g = g[np.isfinite(g)]
    if g.size < 2:
        return None
    ss = float(g.std(ddof=1))
    if ss == 0.0:
        return None
    return float(g.mean() / ss * math.sqrt(yillik_periyot(zaman_dilimi)))


def maks_dusus(getiriler: np.ndarray) -> float:
    """Birikimli sermaye eğrisinin en derin tepe-dip düşüşü (pozitif oran)."""
    g = np.asarray(getiriler, dtype="float64")
    g = np.nan_to_num(g, nan=0.0)
    if g.size == 0:
        return 0.0
    sermaye = np.cumprod(1.0 + g)
    tepe = np.maximum.accumulate(sermaye)
    return float(np.max(1.0 - sermaye / tepe))


def toplam_getiri(getiriler: np.ndarray) -> float:
    g = np.nan_to_num(np.asarray(getiriler, dtype="float64"), nan=0.0)
    return float(np.prod(1.0 + g) - 1.0) if g.size else 0.0


def islemler(pozisyonlar: np.ndarray, getiriler: np.ndarray) -> list[float]:
    """Her kapalı işlemin bileşik getirisi.

    Pozisyon 0→1 girişte başlar, 1→0 çıkışta biter. Seri sonunda hâlâ açık
    olan pozisyon da bir işlem sayılır (aksi halde son işlem sessizce kaybolur).
    """
    p = np.asarray(pozisyonlar, dtype="float64")
    g = np.nan_to_num(np.asarray(getiriler, dtype="float64"), nan=0.0)
    if p.size == 0:
        return []

    sonuc: list[float] = []
    icinde = False
    birikim = 1.0
    for i in range(p.size):
        acik = p[i] > 0
        if acik:
            icinde = True
            birikim *= 1.0 + g[i]
        elif icinde:
            sonuc.append(birikim - 1.0)
            icinde, birikim = False, 1.0
    if icinde:
        sonuc.append(birikim - 1.0)
    return sonuc


def tur_sayisi(pozisyonlar: np.ndarray) -> int:
    """Kaç kez pozisyona girildi (1 tur = 1 giriş + 1 çıkış = 2 işlem)."""
    p = np.asarray(pozisyonlar, dtype="float64") > 0
    if p.size == 0:
        return 0
    return int(p[0]) + int(np.sum(p[1:] & ~p[:-1]))


def aylik_tur(tur: int, bar_sayisi: int, zaman_dilimi: str) -> float:
    """Ayda ortalama kaç tur — maliyet duvarı karşılaştırması için."""
    if bar_sayisi <= 0:
        return 0.0
    yil = bar_sayisi / yillik_periyot(zaman_dilimi)
    return float(tur / (yil * 12.0)) if yil > 0 else 0.0


def tek_islem_kar_payi(islem_getirileri: Iterable[float]) -> float | None:
    """En kârlı tek işlemin, toplam KÂR içindeki payı.

    Faz 3'ün 3. eşiğinin habercisi. Toplam kâr yoksa None (K1: 0 değil).
    """
    liste = [float(x) for x in islem_getirileri]
    karlar = [x for x in liste if x > 0]
    if not karlar:
        return None
    toplam_kar = sum(karlar)
    return float(max(karlar) / toplam_kar) if toplam_kar > 0 else None


def maliyet_uygula(pozisyonlar: np.ndarray, getiriler: np.ndarray,
                   komisyon_oran: float, kayma_bps: float) -> np.ndarray:
    """Stratejinin NET getirisi: pozisyonla kapilanmis getiri eksi maliyet.

    Maliyet giris ve cikista ayri ayri uygulanir (tur = 2 islem).

    DIKKAT (S19): bu fonksiyon uzun sure `g - maliyet` dondurdu — pozisyon
    getiriye CARPILMIYORDU. Sonuc: strateji ne yaparsa yapsin olculen sey
    "al-tut eksi maliyet" oluyordu. Hicbir yerde hata cikmadi; Sharpe ve
    MaxDD makul gorundu, yalnizca al-tut'a supheli derecede benzediler.
    `pozisyonlar * getiriler` carpimi bu fonksiyonun ASIL isidir; maliyet
    ikincil bir duzeltmedir.
    """
    p = np.asarray(pozisyonlar, dtype="float64")
    g = np.nan_to_num(np.asarray(getiriler, dtype="float64"), nan=0.0)
    if p.size == 0:
        return g
    if p.size != g.size:
        raise ValueError(
            f"pozisyon ({p.size}) ve getiri ({g.size}) ayni uzunlukta olmali")
    degisim = np.abs(np.diff(np.concatenate([[0.0], p])))
    islem_maliyeti = komisyon_oran + kayma_bps / 10_000.0
    return p * g - degisim * islem_maliyeti


def ozet(pozisyonlar: np.ndarray, getiriler: np.ndarray, zaman_dilimi: str,
         komisyon_oran: float, kayma_bps: float) -> dict[str, Any]:
    """Tek bir denemenin tüm ölçütleri, maliyet uygulanmış hâliyle."""
    net = maliyet_uygula(pozisyonlar, getiriler, komisyon_oran, kayma_bps)
    isl = islemler(pozisyonlar, net)
    tur = tur_sayisi(pozisyonlar)
    return {
        "sharpe": sharpe(net, zaman_dilimi),
        "maks_dusus": maks_dusus(net),
        "toplam_getiri": toplam_getiri(net),
        "islem_sayisi": tur * 2,
        "tur_sayisi": tur,
        "aylik_tur": aylik_tur(tur, len(pozisyonlar), zaman_dilimi),
        "tek_islem_kar_payi": tek_islem_kar_payi(isl),
        "kapali_islem": len(isl),
        "piyasada_kalma_orani": float(np.mean(np.asarray(pozisyonlar) > 0))
        if len(pozisyonlar) else 0.0,
        "komisyon_oran": komisyon_oran,
        "kayma_bps": kayma_bps,
    }


# ---------------------------------------------------------------------------
#  DENEME DEFTERİ
# ---------------------------------------------------------------------------

_URETIM_ANAHTARI = object()
"""Yalnızca bu modülde bulunan üretim anahtarı.

Jeton'un dışarıdan üretilmesini engeller: `Jeton(...)` çağrısı bu nesneyi
argüman olarak veremez, çünkü modül dışına sızdırılmaz.
"""


class Jeton:
    """Tek kullanımlık deneme izni. Yalnızca `DenemeDefteri` üretir."""

    __slots__ = ("_defter", "_sira", "_anahtar_imza", "_tukendi")

    def __init__(self, defter: "DenemeDefteri", sira: int, anahtar: object):
        if anahtar is not _URETIM_ANAHTARI:
            raise RuntimeError(
                "Jeton yalnızca DenemeDefteri tarafından üretilebilir. "
                "Deneme sayacını atlamak mümkün değildir."
            )
        self._defter = defter
        self._sira = sira
        self._tukendi = False

    @property
    def sira(self) -> int:
        return self._sira

    def tuket(self) -> None:
        """Jetonu geçersizleştirir. İkinci çağrı hata fırlatır."""
        if self._tukendi:
            raise RuntimeError(
                f"Jeton #{self._sira} zaten tüketildi. Aynı jetonla ikinci bir "
                "deneme çalıştırılamaz (çift sayım DSR'yi bozar)."
            )
        self._tukendi = True


def jetonu_dogrula(jeton: Any, defter: "DenemeDefteri | None" = None) -> None:
    """Değerlendirme fonksiyonlarının ilk satırı.

    Sahte/eksik/tükenmiş jetonu reddeder. `degerlendir(...)` bu çağrı
    olmadan yazılmaz — sözleşme testi bunu sınar.
    """
    if not isinstance(jeton, Jeton):
        raise RuntimeError(
            f"Geçerli bir Jeton gerekli, alınan: {type(jeton).__name__}. "
            "Her deneme DenemeDefteri'nden geçmek zorundadır."
        )
    if defter is not None and jeton._defter is not defter:
        raise RuntimeError("Jeton başka bir deftere ait.")
    jeton.tuket()


def parametre_imzasi(varyant: str, parametreler: dict[str, Any],
                     veri_anahtari: str) -> str:
    """Bir denemenin kimliği — journal'da tekrarı tespit etmek için."""
    ham = json.dumps(
        {"varyant": varyant, "parametreler": parametreler, "veri": veri_anahtari},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    )
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()[:16]


class DenemeDefteri:
    """Denenen her parametre kombinasyonunun tek kayıt noktası.

    Faz 3'e devredilecek iki şeyi üretir:
      1. **Toplam deneme sayısı** (DSR/PBO için)
      2. **Tarama uzayının şekli** — hangi eksenler, hangi değerler, kaç nokta
    """

    def __init__(self, journal_yolu: str | Path, izgara_tanimi: dict[str, Any]):
        self.journal_yolu = Path(journal_yolu)
        self.izgara_tanimi = izgara_tanimi
        self._kaydedici = kayit.JsonlKaydedici(self.journal_yolu)
        self._sira = 0
        self._tamamlanan: dict[str, dict[str, Any]] = {}
        self._bu_oturum = 0
        self._yukle()
        # Izgara tanımı JOURNAL'A yazılır, yalnızca bellekte tutulmaz.
        # Aksi halde koşu sırasında eklenen aşamalar (ör. sıklaştırma uzayı)
        # sonraki bir --sadece-rapor koşusunda KAYBOLUR: künyede "56 deneme"
        # yazar ama o 56'nın hangi uzayda arandığı yazmaz — ve Faz 3'ün
        # PBO/DSR düzeltmesi tam olarak bu bilgiye dayanır.
        self._kaydedici.yaz({"olay": "izgara_tanimi",
                             "tanim": self.izgara_tanimi})

    # -- TK-1: yeniden başlangıçta mutabakat -------------------------------

    def _yukle(self) -> None:
        if not self.journal_yolu.is_file():
            return
        for satir in kayit.oku(self.journal_yolu):
            if satir.get("_bozuk_satir"):
                continue
            if satir.get("olay") == "tamamlandi":
                self._tamamlanan[satir["imza"]] = satir
            elif satir.get("olay") == "izgara_tanimi":
                # Önceki oturumlarda kaydedilen aşamalar geri yüklenir.
                for anahtar, deger in (satir.get("tanim") or {}).items():
                    self.izgara_tanimi.setdefault(anahtar, deger)
        # Sıra numarası daima artar; yeniden başlatma sayacı geri almaz.
        self._sira = len(self._tamamlanan)

    @property
    def tamamlanan_sayisi(self) -> int:
        return len(self._tamamlanan)

    @property
    def bu_oturumda_calisan(self) -> int:
        return self._bu_oturum

    # -- ana döngü ---------------------------------------------------------

    def dene(self, izgara: Iterable[tuple[str, dict[str, Any], str]]
             ) -> Iterator[tuple[str, dict[str, Any], str, Jeton]]:
        """(varyant, parametreler, veri_anahtari, jeton) üretir.

        Her deneme çalıştırılmadan ÖNCE journal'a yazılır. Daha önce
        tamamlanmış denemeler atlanır (TK-1) ama sayımdan düşmez —
        `toplam_deneme` her zaman gerçekte denenen kombinasyon sayısıdır.
        """
        for varyant, parametreler, veri_anahtari in izgara:
            imza = parametre_imzasi(varyant, parametreler, veri_anahtari)
            if imza in self._tamamlanan:
                continue  # önceki oturumda bitmiş — tekrar sayılmaz, tekrar koşulmaz
            self._sira += 1
            self._kaydedici.yaz({
                "olay": "baslatildi",
                "sira": self._sira,
                "imza": imza,
                "varyant": varyant,
                "parametreler": parametreler,
                "veri": veri_anahtari,
            })
            self._bu_oturum += 1
            yield varyant, parametreler, veri_anahtari, Jeton(
                self, self._sira, _URETIM_ANAHTARI)

    def izgara_tanimini_guncelle(self, anahtar: str, deger: Any) -> None:
        """Tarama uzayı tanımına aşama ekler ve JOURNAL'A kalıcılaştırır.

        Doğrudan `defter.izgara_tanimi[...] = ...` YAPILMAZ: o güncelleme
        yalnızca bellekte kalır ve süreç bittiğinde kaybolur.
        """
        self.izgara_tanimi[anahtar] = deger
        self._kaydedici.yaz({"olay": "izgara_tanimi", "tanim": {anahtar: deger}})

    def sonucu_yaz(self, varyant: str, parametreler: dict[str, Any],
                   veri_anahtari: str, sonuc: dict[str, Any]) -> None:
        imza = parametre_imzasi(varyant, parametreler, veri_anahtari)
        satir = {
            "olay": "tamamlandi",
            "imza": imza,
            "varyant": varyant,
            "parametreler": parametreler,
            "veri": veri_anahtari,
            "sonuc": sonuc,
        }
        self._kaydedici.yaz(satir)
        self._tamamlanan[imza] = satir

    # -- Faz 3'e devredilecek kayıt ----------------------------------------

    def kunye_ozeti(self) -> dict[str, Any]:
        """DSR/PBO'nun ihtiyaç duyduğu 'ne kadar arandı' bilgisi."""
        varyant_basina: dict[str, int] = {}
        for s in self._tamamlanan.values():
            varyant_basina[s["varyant"]] = varyant_basina.get(s["varyant"], 0) + 1
        return {
            "toplam_deneme": len(self._tamamlanan),
            "varyant_basina_deneme": varyant_basina,
            "izgara_tanimi": self.izgara_tanimi,
            "journal": str(self.journal_yolu),
            "not": (
                "Bu sayı Faz 3'ün Deflated Sharpe ve PBO hesaplarına doğrudan "
                "girer. Eksik sayım DSR'yi sistematik olarak şişirir."
            ),
        }

    def kapat(self) -> None:
        self._kaydedici.kapat()

    def __enter__(self) -> "DenemeDefteri":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.kapat()


# ---------------------------------------------------------------------------
#  İKİ BACAKLI (çift) ölçütler — Faz 2 aile #2
# ---------------------------------------------------------------------------

def maliyet_uygula_cift(poz_a: np.ndarray, poz_b: np.ndarray,
                        get_a: np.ndarray, get_b: np.ndarray,
                        komisyon_oran: float, kayma_bps: float) -> np.ndarray:
    """İki bacaklı portföyün net getirisi.

    DİKKAT — Faz 0'ın notu: bir bacaktan diğerine geçiş **iki işlem**dir
    (birini sat, diğerini al). Tek bacaklı maliyet mantığı bunu yarı
    hesaplar ve maliyeti sistematik olarak EKSİK gösterir. Bu yüzden
    devir hacmi iki bacağın değişimlerinin TOPLAMI üzerinden alınır.
    """
    pa = np.asarray(poz_a, dtype="float64")
    pb = np.asarray(poz_b, dtype="float64")
    ga = np.nan_to_num(np.asarray(get_a, dtype="float64"), nan=0.0)
    gb = np.nan_to_num(np.asarray(get_b, dtype="float64"), nan=0.0)
    if not (pa.size == pb.size == ga.size == gb.size):
        raise ValueError("çift ölçütünde diziler aynı uzunlukta olmalı")

    brut = pa * ga + pb * gb
    devir = (np.abs(np.diff(np.concatenate([[0.0], pa])))
             + np.abs(np.diff(np.concatenate([[0.0], pb]))))
    islem_maliyeti = komisyon_oran + kayma_bps / 10_000.0
    return brut - devir * islem_maliyeti


def tur_sayisi_cift(poz_a: np.ndarray, poz_b: np.ndarray) -> int:
    """Kaç kez pozisyon AÇILDI (nakitten bir bacağa geçiş)."""
    pa = np.asarray(poz_a, dtype="float64") > 0
    pb = np.asarray(poz_b, dtype="float64") > 0
    icinde = pa | pb
    if icinde.size == 0:
        return 0
    return int(icinde[0]) + int(np.sum(icinde[1:] & ~icinde[:-1]))


def islem_sayisi_cift(poz_a: np.ndarray, poz_b: np.ndarray) -> int:
    """Toplam işlem adedi — her bacak değişimi ayrı bir işlemdir."""
    pa = np.asarray(poz_a, dtype="float64")
    pb = np.asarray(poz_b, dtype="float64")
    return int(np.abs(np.diff(np.concatenate([[0.0], pa]))).sum()
               + np.abs(np.diff(np.concatenate([[0.0], pb]))).sum())


def ozet_cift(poz_a: np.ndarray, poz_b: np.ndarray,
              get_a: np.ndarray, get_b: np.ndarray, zaman_dilimi: str,
              komisyon_oran: float, kayma_bps: float) -> dict[str, Any]:
    net = maliyet_uygula_cift(poz_a, poz_b, get_a, get_b,
                              komisyon_oran, kayma_bps)
    tur = tur_sayisi_cift(poz_a, poz_b)
    islem = islem_sayisi_cift(poz_a, poz_b)
    icinde = (np.asarray(poz_a) > 0) | (np.asarray(poz_b) > 0)
    isl = islemler(icinde.astype("float64"), net)
    return {
        "sharpe": sharpe(net, zaman_dilimi),
        "maks_dusus": maks_dusus(net),
        "toplam_getiri": toplam_getiri(net),
        "islem_sayisi": islem,
        "tur_sayisi": tur,
        "aylik_tur": aylik_tur(tur, len(net), zaman_dilimi),
        # DİKKAT: rotasyonda "tur" (nakit -> pozisyon -> nakit) gerçek işlem
        # etkinliğini ÖLÇMEZ. cikis_esigi=0 gibi bir ayarda strateji bir kez
        # girip nakde hiç dönmez (tur=1) ama bacaklar arasında yüzlerce kez
        # geçiş yapar. Maliyet doğru hesaplanır, ama "aylık tur" bakan biri
        # "neredeyse hiç işlem yok" sanır. Maliyet duvarı karşılaştırması bu
        # ailede AYLIK İŞLEM üzerinden yapılmalıdır.
        "aylik_islem": aylik_tur(islem, len(net), zaman_dilimi),
        "tek_islem_kar_payi": tek_islem_kar_payi(isl),
        "kapali_islem": len(isl),
        "piyasada_kalma_orani": float(np.mean(icinde)) if icinde.size else 0.0,
        "a_bacagi_orani": float(np.mean(np.asarray(poz_a) > 0)) if len(poz_a) else 0.0,
        "b_bacagi_orani": float(np.mean(np.asarray(poz_b) > 0)) if len(poz_b) else 0.0,
        "komisyon_oran": komisyon_oran,
        "kayma_bps": kayma_bps,
    }


def esit_agirlikli_al_tut(get_a: np.ndarray, get_b: np.ndarray) -> np.ndarray:
    """Kıyas ölçütü: başta 50/50 al, TUT (yeniden dengeleme YOK).

    Dengelemeyen versiyon bilinçli seçim: yeniden dengeleme kendisi bir
    stratejidir ve kıyası yapay olarak zayıflatır. Ağırlıklar zamanla
    kayar; portföy getirisi de buna göre hesaplanır.
    """
    ga = np.nan_to_num(np.asarray(get_a, dtype="float64"), nan=0.0)
    gb = np.nan_to_num(np.asarray(get_b, dtype="float64"), nan=0.0)
    if ga.size != gb.size:
        raise ValueError("kıyas için diziler aynı uzunlukta olmalı")
    # Her bacağın 0,5 birimle başlayıp bileşiklenen değeri.
    deger_a = 0.5 * np.cumprod(1.0 + ga)
    deger_b = 0.5 * np.cumprod(1.0 + gb)
    toplam = deger_a + deger_b
    portfoy = np.zeros(ga.size, dtype="float64")
    if ga.size > 1:
        portfoy[1:] = toplam[1:] / toplam[:-1] - 1.0
    return portfoy
