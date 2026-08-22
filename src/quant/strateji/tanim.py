"""Strateji sözleşmesi: veri kabı, parametre uzayı, saf sinyal fonksiyonu.

NautilusTrader'dan **bağımsızdır** ve öyle kalmalıdır. Gerekçe
(`reports/04_framework_karsilastirma.md` §8 kararının uzantısı):

  * Vektörel keşif hızlı koşsun — framework motoru kurmadan yüzlerce
    parametre taranabilsin.
  * K6 testleri framework olmadan çalışsın.
  * Framework bir gün değişirse strateji mantığı taşınabilir olsun.

NautilusTrader `Strategy` sarmalayıcısı ince bir kabuktur ve buradaki saf
fonksiyonu çağırır; ikisinin **aynı sonucu ve aynı parametre davranışını**
ürettiği K6 ile iki eksende sınanır (`20_strateji_sozlesme_testi.py`).

---------------------------------------------------------------------------
POZİSYON SÖZLEŞMESİ
---------------------------------------------------------------------------
`pozisyon(seri, parametreler)` -> `np.ndarray`, uzunluğu `len(seri)`.

  * Değerler yalnızca **0 veya 1** (Faz 2 kararı: yalnızca uzun, spot —
    `docs/DURUM.md` §7 ve sermaye kuralları). NaN yasak: sessizce yayılır.
  * `pozisyon[t]` = **t barının getirisi boyunca** tutulan pozisyon.
    Dolayısıyla yalnızca `t-1` ve öncesinin bilgisine dayanabilir
    (bkz. `gostergeler.kaydir`).
  * Sözleşme `Strateji.pozisyon()` içinde **fiilen denetlenir** — bir
    varyant yanlışlıkla NaN veya 0/1 dışı değer üretirse hata fırlatılır,
    sessizce ölçüme girmez.

---------------------------------------------------------------------------
PARAMETRE UZAYI — neden katı?
---------------------------------------------------------------------------
`dogrula()` **bilinmeyen anahtarı da** reddeder. Sebebi K1 sınıfı bir
sessiz hata: sarmalayıcı bilinmeyen bir parametreyi yok sayıp varsayılanla
koşarsa, keşifte tarandığını sandığımız parametre **hiç uygulanmamış** olur
ve bu hiçbir yerde hata vermez — tarama uzayı raporda geniş görünür,
gerçekte tek bir noktada koşulmuştur.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Sequence

import numpy as np


# ---------------------------------------------------------------------------
#  Veri kabı
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BarSerisi:
    """Tek bir sembol/zaman dilimi için mum serisi.

    Kanonik şemadan gelir (`arastirma/veri_erisimi.py`); doğrudan elle
    kurulması yalnızca testlerde beklenir.
    """

    sembol: str
    zaman_dilimi: str
    zaman_ms: np.ndarray
    acilis: np.ndarray
    yuksek: np.ndarray
    dusuk: np.ndarray
    kapanis: np.ndarray
    hacim: np.ndarray

    def __post_init__(self) -> None:
        n = self.kapanis.size
        for ad in ("zaman_ms", "acilis", "yuksek", "dusuk", "hacim"):
            if getattr(self, ad).size != n:
                raise ValueError(
                    f"BarSerisi sütun uzunlukları eşit değil: {ad}="
                    f"{getattr(self, ad).size}, kapanis={n}"
                )
        if n and not np.all(np.diff(self.zaman_ms) > 0):
            raise ValueError("BarSerisi zamanı kesin artan olmalı (tekrar/geri sıçrama yok)")

    def __len__(self) -> int:
        return int(self.kapanis.size)

    def getiriler(self) -> np.ndarray:
        """Bar getirileri: `kapanis[t]/kapanis[t-1] - 1`. İlk bar 0.

        İlk barın getirisi tanımsızdır; 0 verilir çünkü o barda hiçbir
        pozisyon tutulamaz (pozisyon en erken t=1'de kurulabilir).
        """
        k = np.asarray(self.kapanis, dtype="float64")
        g = np.zeros(k.size, dtype="float64")
        if k.size > 1:
            g[1:] = k[1:] / k[:-1] - 1.0
        return g

    def veri_anahtari(self) -> str:
        return f"{self.sembol}|{self.zaman_dilimi}"


# ---------------------------------------------------------------------------
#  Parametre uzayı
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ParametreEkseni:
    ad: str
    degerler: tuple[Any, ...]
    aciklama: str = ""

    def __post_init__(self) -> None:
        if not self.degerler:
            raise ValueError(f"'{self.ad}' ekseninin değer kümesi boş olamaz")


class ParametreUzayi:
    """Bir varyantın kabul ettiği parametrelerin tam tanımı.

    `kisit`: kombinasyonlar arası kural (ör. kısa periyot < uzun periyot).
    Geçersizse hata mesajı (str) döndürür, geçerliyse None.
    """

    def __init__(self, eksenler: Sequence[ParametreEkseni],
                 kisit: Callable[[dict[str, Any]], str | None] | None = None,
                 kisit_aciklama: str = ""):
        adlar = [e.ad for e in eksenler]
        if len(set(adlar)) != len(adlar):
            raise ValueError(f"Eksen adları tekrar ediyor: {adlar}")
        self.eksenler = tuple(eksenler)
        self.kisit = kisit
        self.kisit_aciklama = kisit_aciklama

    @property
    def adlar(self) -> tuple[str, ...]:
        return tuple(e.ad for e in self.eksenler)

    def dogrula(self, parametreler: dict[str, Any]) -> None:
        """Geçersiz parametreyi REDDEDER. Sessizce düzeltmez, varsayılan koymaz."""
        if not isinstance(parametreler, dict):
            raise ValueError(f"Parametreler sözlük olmalı, alınan: {type(parametreler).__name__}")

        verilen, beklenen = set(parametreler), set(self.adlar)

        bilinmeyen = verilen - beklenen
        if bilinmeyen:
            # K1: yok sayılsaydı, tarandığını sandığımız parametre hiç
            # uygulanmamış olurdu ve hiçbir yerde hata çıkmazdı.
            raise ValueError(
                f"Bilinmeyen parametre(ler): {sorted(bilinmeyen)}. "
                f"Tanımlı: {sorted(beklenen)}"
            )
        eksik = beklenen - verilen
        if eksik:
            raise ValueError(f"Eksik parametre(ler): {sorted(eksik)}")

        for e in self.eksenler:
            if parametreler[e.ad] not in e.degerler:
                raise ValueError(
                    f"'{e.ad}' için geçersiz değer: {parametreler[e.ad]!r}. "
                    f"Tanımlı: {list(e.degerler)}"
                )

        if self.kisit is not None:
            hata = self.kisit(parametreler)
            if hata:
                raise ValueError(f"Kısıt ihlali: {hata}")

    def izgara(self) -> Iterator[dict[str, Any]]:
        """Kısıtı sağlayan tüm kombinasyonlar."""
        for degerler in itertools.product(*(e.degerler for e in self.eksenler)):
            aday = dict(zip(self.adlar, degerler))
            if self.kisit is not None and self.kisit(aday):
                continue
            yield aday

    def nokta_sayisi(self) -> int:
        return sum(1 for _ in self.izgara())

    def tanim(self) -> dict[str, Any]:
        """Künyeye yazılacak 'tarama uzayının şekli' — Faz 3 bunu okuyacak."""
        return {
            "eksenler": {
                e.ad: {"degerler": list(e.degerler), "aciklama": e.aciklama}
                for e in self.eksenler
            },
            "kisit": self.kisit_aciklama or None,
            "nokta_sayisi": self.nokta_sayisi(),
        }


# ---------------------------------------------------------------------------
#  Strateji
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Strateji:
    """Bir varyant: adı, parametre uzayı, saf sinyal fonksiyonu.

    İki çıktı biçimi vardır ve ayrımı kritiktir:

      * `durum(seri, p)`  — `durum[t]`: **t barının kapanışında** verilen
        karar. Kaydırılmamıştır.
      * `pozisyon(seri, p)` — `pozisyon[t]`: **t barının getirisi boyunca**
        tutulan pozisyon = `durum[t-1]`. Vektörel keşif bunu kullanır.

    Sarmalayıcı `durum`'a ihtiyaç duyar: `t` barı kapandığında `t+1` için
    pozisyon kurar, yani `durum[t]`. Kaydırılmış diziden bu değer bir önek
    üzerinden elde EDİLEMEZ (önek `t`'de bitiyorsa `pozisyon[t]` yalnızca
    `durum[t-1]`'i verir) — bu yüzden ikisi ayrı ayrı açılmıştır.

    `pozisyon == kaydir(durum, 1)` bağıntısı K6 ile sınanır; ikisinin
    ayrışması sessiz bir bir-bar kaymasıdır.
    """

    ad: str
    uzay: ParametreUzayi
    sinyal: Callable[[BarSerisi, dict[str, Any]], np.ndarray] = field(repr=False)
    aciklama: str = ""
    durum_sinyal: Callable[[BarSerisi, dict[str, Any]], np.ndarray] | None = field(
        default=None, repr=False)

    def durum(self, seri: BarSerisi, parametreler: dict[str, Any]) -> np.ndarray:
        """Kaydırılmamış karar serisi — sarmalayıcının kullandığı biçim."""
        if self.durum_sinyal is None:
            raise NotImplementedError(f"'{self.ad}' durum serisi sunmuyor")
        self.uzay.dogrula(parametreler)
        durum = np.asarray(self.durum_sinyal(seri, parametreler), dtype="float64")
        self._cikti_dogrula(durum, seri, "durum")
        return durum

    def pozisyon(self, seri: BarSerisi, parametreler: dict[str, Any]) -> np.ndarray:
        """Sözleşmeyi zorlayan tek giriş noktası.

        Hem parametreyi hem çıktıyı denetler; ikisi de sessizce geçmez.
        """
        self.uzay.dogrula(parametreler)
        poz = np.asarray(self.sinyal(seri, parametreler), dtype="float64")
        self._cikti_dogrula(poz, seri, "pozisyon")
        return poz

    def _cikti_dogrula(self, dizi: np.ndarray, seri, ad: str) -> None:
        if dizi.size != len(seri):
            raise ValueError(
                f"'{self.ad}': {ad} uzunluğu {dizi.size}, seri uzunluğu {len(seri)}"
            )
        if np.any(~np.isfinite(dizi)):
            # NaN sessizce yayılır ve ölçütleri bozar.
            raise ValueError(f"'{self.ad}': {ad} dizisinde NaN/sonsuz değer var")
        if not np.all(np.isin(dizi, (0.0, 1.0))):
            raise ValueError(
                f"'{self.ad}': {ad} yalnızca 0 veya 1 olabilir "
                "(Faz 2 kararı: yalnızca uzun, spot)"
            )


# ---------------------------------------------------------------------------
#  ÇİFT (iki bacaklı) sözleşme — Faz 2 aile #2
# ---------------------------------------------------------------------------

_BAR_ARALIGI_MS = {"1h": 3_600_000, "1d": 86_400_000}


@dataclass(frozen=True)
class CiftSerisi:
    """Zaman ekseninde HİZALANMIŞ iki bar serisi.

    Hizalılık VARSAYILMAZ, kurulurken fiilen doğrulanır — S18: BTCUSDT ve
    ETHUSDT 1h serileri aynı uzunlukta (78.781) ve aynı uç tarihlerdeydi ama
    43 barın damgası 11 ms kaymıştı. Eşit uzunluk hizalılık kanıtı değildir.
    """

    a: BarSerisi
    b: BarSerisi
    hizalama_raporu: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.a.zaman_dilimi != self.b.zaman_dilimi:
            raise ValueError(
                f"Çiftin zaman dilimleri farklı: {self.a.zaman_dilimi} / "
                f"{self.b.zaman_dilimi}")
        if len(self.a) != len(self.b):
            raise ValueError(
                f"Çift bacakları farklı uzunlukta: {len(self.a)} / {len(self.b)}")
        if not np.array_equal(self.a.zaman_ms, self.b.zaman_ms):
            raise ValueError(
                "Çift bacakları hizalı değil. `CiftSerisi.hizala()` kullanın — "
                "elle kurulan çiftte hizalama sessizce kayabilir (S18).")

    def __len__(self) -> int:
        return len(self.a)

    @property
    def zaman_dilimi(self) -> str:
        return self.a.zaman_dilimi

    @property
    def zaman_ms(self) -> np.ndarray:
        return self.a.zaman_ms

    def veri_anahtari(self) -> str:
        return f"{self.a.sembol}~{self.b.sembol}|{self.zaman_dilimi}"

    @classmethod
    def hizala(cls, a: BarSerisi, b: BarSerisi,
               maks_kayip_orani: float = 0.01) -> "CiftSerisi":
        """İki seriyi bar aralığına yuvarlayıp kesişimde hizalar.

        `maks_kayip_orani`: kesişimde kaybolan bar oranı bu eşiği aşarsa
        hata fırlatılır. Sessizce daraltılmış bir kesişim üzerinde araştırma
        yapılmaz (K1) — iki serinin gerçekten aynı dönemi kapsadığı
        varsayılmaz.
        """
        if a.zaman_dilimi != b.zaman_dilimi:
            raise ValueError("Zaman dilimleri farklı")
        aralik = _BAR_ARALIGI_MS.get(a.zaman_dilimi)
        if aralik is None:
            raise ValueError(f"Bar aralığı tanımsız: {a.zaman_dilimi!r}")

        a_yuvarlak = (a.zaman_ms // aralik) * aralik
        b_yuvarlak = (b.zaman_ms // aralik) * aralik
        for ad, ham, yuvarlak in (("a", a.zaman_ms, a_yuvarlak),
                                  ("b", b.zaman_ms, b_yuvarlak)):
            if len(np.unique(yuvarlak)) != len(yuvarlak):
                raise ValueError(
                    f"'{ad}' bacağında yuvarlama sonrası tekrar eden zaman "
                    "damgası var — yuvarlama bu seride güvenli değil")

        ortak = np.intersect1d(a_yuvarlak, b_yuvarlak)
        if ortak.size == 0:
            raise ValueError("İki serinin kesişimi boş")

        kayip = 1.0 - ortak.size / max(a_yuvarlak.size, b_yuvarlak.size)
        if kayip > maks_kayip_orani:
            raise ValueError(
                f"Hizalamada bar kaybı çok yüksek: %{kayip*100:.2f} "
                f"(eşik %{maks_kayip_orani*100:.2f}). İki seri aynı dönemi "
                "kapsamıyor olabilir.")

        ia = np.isin(a_yuvarlak, ortak)
        ib = np.isin(b_yuvarlak, ortak)
        rapor = {
            "yuvarlanan_bar_a": int(np.sum(a.zaman_ms % aralik != 0)),
            "yuvarlanan_bar_b": int(np.sum(b.zaman_ms % aralik != 0)),
            "kesisim_bar": int(ortak.size),
            "kaybolan_bar_a": int(a_yuvarlak.size - ortak.size),
            "kaybolan_bar_b": int(b_yuvarlak.size - ortak.size),
            "kayip_orani": float(kayip),
        }

        def _kirp(seri: BarSerisi, maske, yeni_zaman) -> BarSerisi:
            return BarSerisi(
                sembol=seri.sembol, zaman_dilimi=seri.zaman_dilimi,
                zaman_ms=yeni_zaman[maske],
                acilis=seri.acilis[maske], yuksek=seri.yuksek[maske],
                dusuk=seri.dusuk[maske], kapanis=seri.kapanis[maske],
                hacim=seri.hacim[maske])

        return cls(a=_kirp(a, ia, a_yuvarlak), b=_kirp(b, ib, b_yuvarlak),
                   hizalama_raporu=rapor)


@dataclass(frozen=True)
class CiftStrateji:
    """İki bacaklı varyant. Çıktı: her bacak için 0/1 pozisyon.

    Faz 2 kararı (A — göreli değer rotasyonu, spot, yalnızca uzun):
    aynı anda **en fazla bir bacak** tutulur. Açığa satış yok, kaldıraç yok.
    Bu kısıt `pozisyon()` içinde fiilen denetlenir.
    """

    ad: str
    uzay: ParametreUzayi
    durum_sinyal: Callable[["CiftSerisi", dict[str, Any]],
                           tuple[np.ndarray, np.ndarray]] = field(repr=False)
    aciklama: str = ""

    def durum(self, cift: CiftSerisi, parametreler: dict[str, Any]):
        self.uzay.dogrula(parametreler)
        da, db = self.durum_sinyal(cift, parametreler)
        return self._dogrula(np.asarray(da, dtype="float64"),
                             np.asarray(db, dtype="float64"), cift, "durum")

    def pozisyon(self, cift: CiftSerisi, parametreler: dict[str, Any]):
        from quant.strateji import gostergeler as _g
        da, db = self.durum(cift, parametreler)
        pa = np.nan_to_num(_g.kaydir(da, 1), nan=0.0)
        pb = np.nan_to_num(_g.kaydir(db, 1), nan=0.0)
        return self._dogrula(pa, pb, cift, "pozisyon")

    def _dogrula(self, da: np.ndarray, db: np.ndarray, cift: CiftSerisi,
                 ad: str):
        n = len(cift)
        for etiket, dizi in (("a", da), ("b", db)):
            if dizi.size != n:
                raise ValueError(
                    f"'{self.ad}': {ad}[{etiket}] uzunluğu {dizi.size}, "
                    f"seri uzunluğu {n}")
            if np.any(~np.isfinite(dizi)):
                raise ValueError(f"'{self.ad}': {ad}[{etiket}] NaN/sonsuz içeriyor")
            if not np.all(np.isin(dizi, (0.0, 1.0))):
                raise ValueError(
                    f"'{self.ad}': {ad}[{etiket}] yalnızca 0 veya 1 olabilir")
        if np.any(da + db > 1.0):
            raise ValueError(
                f"'{self.ad}': aynı anda iki bacak birden tutulamaz "
                "(Faz 2 kararı A: göreli değer rotasyonu, yalnızca uzun)")
        return da, db
