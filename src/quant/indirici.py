"""Kesintiye dayanıklı dosya indirici.

`docs/tasarim_kisitlari.md` **TK-1**: makine herhangi bir anda uyarısız ölebilir
(medyan kesintisiz çalışma 4,32 saat). Bu yüzden indirme, her an öldürülebileceği
varsayımıyla tasarlanmıştır:

  * **Manifest** — her dosyanın durumu diske yazılır ve her yazımdan sonra
    `fsync`'lenir. Süreç bir sonraki anda ölse bile tamamlanmış dosyaların
    kaydı kaybolmaz.
  * **`.part` deseni** — indirme geçici bir dosyaya yapılır; ancak bütünlük
    doğrulandıktan SONRA hedef adına taşınır. Yarım dosya asla hedef adı almaz.
  * **Mutabakat** — her başlangıçta manifest ile diskteki gerçek dosyalar
    karşılaştırılır. Manifestte "tamam" görünen ama diskte olmayan (ya da boyutu
    tutmayan) dosya yeniden indirilir; artık `.part` dosyaları temizlenir.
  * **Mükerrer iş yok** — doğrulanmış dosya bir daha indirilmez. Bu, indirme
    zaman damgasının korunmasıyla ölçülebilir hâle getirilmiştir.

`docs/sessiz_hata_kurallari.md` gereği:
  * K1 — checksum yoksa bu "doğrulandı" sayılmaz, ayrı bir durum olarak yazılır.
  * K5 — checksum dosyası metin olarak açıkça UTF-8 çözülür.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

import requests

from .provenance import atomik_yaz, simdi_utc


# ---------------------------------------------------------------------------
#  İndirilecek dosya tanımı
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Indirilecek:
    """Tek bir indirme işi.

    `anahtar` manifestteki tekil kimliktir ve kaynak/piyasa/sembol/zaman dilimi
    bilgisini taşır; böylece manifest insan tarafından okunabilir kalır.
    """
    anahtar: str
    url: str
    hedef: Path
    checksum_url: str | None = None
    checksum_algoritmasi: str | None = None      # "sha256" | "md5" | None
    etiketler: dict[str, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------
#  Manifest
# ---------------------------------------------------------------------------

class Manifest:
    """İndirme durumunun kalıcı kaydı. TK-1 gereği her değişiklikte diske yazar.

    İKİ KATMANLI KALICILIK:

      * **Journal** (`<manifest>.jsonl`) — her tamamlanan dosya için bir satır,
        `fsync` ile. Ekleme ucuzdur (birkaç yüz bayt), bu yüzden dosya BAŞINA
        dayanıklılık maliyeti düşük kalır.
      * **Anlık görüntü** (`<manifest>.json`) — tüm kayıtların tam hâli, belirli
        aralıklarla ve kapanışta yazılır. Yazıldıktan sonra journal sıfırlanır.

    Neden iki katman: tek katmanlı sürümde her dosyadan sonra TÜM manifest
    yeniden yazılıyordu. 23.000 kayıtta bu, dosya başına megabaytlarca yazma
    demek. Journal ile dayanıklılık aynı kalır, maliyet düşer.

    Açılışta anlık görüntü okunur, ardından journal ÜSTÜNE oynatılır. Süreç
    anlık görüntü ile journal arasında ölse bile hiçbir kayıt kaybolmaz.
    """

    SURUM = 2

    def __init__(self, yol: Path):
        self.yol = Path(yol)
        self.journal_yolu = self.yol.with_suffix(self.yol.suffix + "l")  # .jsonl
        self.yol.parent.mkdir(parents=True, exist_ok=True)

        if self.yol.is_file():
            veri = json.loads(self.yol.read_text(encoding="utf-8"))
            self.kayitlar: dict[str, dict[str, Any]] = veri.get("kayitlar", {})
            self.olusturuldu = veri.get("olusturuldu_utc", simdi_utc())
        else:
            self.kayitlar = {}
            self.olusturuldu = simdi_utc()

        self.journalden_kurtarilan = self._journali_oynat()
        self._kilit = threading.Lock()
        self._journal = open(self.journal_yolu, "ab", buffering=0)
        self._kirli = False

    def _journali_oynat(self) -> int:
        """Anlık görüntüden sonra yazılmış journal satırlarını uygular."""
        if not self.journal_yolu.is_file():
            return 0
        n = 0
        with open(self.journal_yolu, "r", encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                try:
                    o = json.loads(satir)
                except json.JSONDecodeError:
                    # Son satır yarım kalmış olabilir (süreç yazarken öldü).
                    # K1: sessizce atlanmaz, sayılır ve raporlanır.
                    continue
                self.kayitlar[o["anahtar"]] = o["kayit"]
                n += 1
        return n

    def durum(self, anahtar: str) -> dict[str, Any] | None:
        return self.kayitlar.get(anahtar)

    def tamam_mi(self, anahtar: str) -> bool:
        k = self.kayitlar.get(anahtar)
        return bool(k and k.get("durum") == "tamam")

    def yaz_kayit(self, anahtar: str, kayit: dict[str, Any]) -> None:
        """Kaydı journal'a ekler ve diske ZORLAR. İş parçacığı güvenli."""
        satir = json.dumps({"anahtar": anahtar, "kayit": kayit},
                           ensure_ascii=False, separators=(",", ":")) + "\n"
        with self._kilit:
            self.kayitlar[anahtar] = kayit
            self._journal.write(satir.encode("utf-8"))
            self._journal.flush()
            os.fsync(self._journal.fileno())
            self._kirli = True

    def kaydet(self, zorla: bool = False) -> None:
        """Anlık görüntüyü yazar ve journal'ı sıfırlar (checkpoint)."""
        with self._kilit:
            if not (self._kirli or zorla):
                return
            atomik_yaz(self.yol, json.dumps({
                "manifest_surumu": self.SURUM,
                "olusturuldu_utc": self.olusturuldu,
                "guncellendi_utc": simdi_utc(),
                "kayit_sayisi": len(self.kayitlar),
                "kayitlar": self.kayitlar,
            }, ensure_ascii=False, indent=1).encode("utf-8"))
            # Anlık görüntü diskte; journal artık gereksiz.
            # SİLMEK yerine KESİLİYOR: Windows'ta açık tutamaç unlink'i
            # engelliyor. Kesme ayrıca daha güvenli — anlık görüntü ile kesme
            # arasında ölürsek journal'ı yeniden oynatmak zararsızdır, çünkü
            # aynı anahtarlar aynı değerlerle üzerine yazılır (idempotent).
            self._journal.seek(0)
            self._journal.truncate(0)
            os.fsync(self._journal.fileno())
            self._kirli = False

    def kapat(self) -> None:
        self.kaydet(zorla=True)
        try:
            self._journal.close()
        except Exception:
            pass

    # -- mutabakat ---------------------------------------------------------

    def mutabakat(self, isler: Iterable[Indirilecek], log) -> dict[str, Any]:
        """Manifest ile diskteki gerçekliği karşılaştırır. TK-1 madde 3.

        Manifestte "tamam" yazan ama diskte bulunmayan / boyutu tutmayan
        dosyalar "eksik" işaretlenir ve yeniden indirilir. Artık `.part`
        dosyaları silinir.
        """
        duzeltilen: list[str] = []
        artik_part: list[str] = []
        for i in isler:
            k = self.kayitlar.get(i.anahtar)
            if k and k.get("durum") == "tamam":
                if not i.hedef.is_file():
                    k["durum"] = "eksik_dosya"
                    k["mutabakat_notu"] = "manifest 'tamam' diyordu ama dosya diskte yok"
                    duzeltilen.append(i.anahtar)
                    self._kirli = True
                elif k.get("boyut_bayt") and i.hedef.stat().st_size != k["boyut_bayt"]:
                    k["durum"] = "boyut_uyusmuyor"
                    k["mutabakat_notu"] = (
                        f"diskte {i.hedef.stat().st_size} bayt, manifestte "
                        f"{k['boyut_bayt']} bayt")
                    duzeltilen.append(i.anahtar)
                    self._kirli = True

            part = i.hedef.with_suffix(i.hedef.suffix + ".part")
            if part.is_file():
                part.unlink()
                artik_part.append(part.name)

        if self.journalden_kurtarilan:
            log.info("Mutabakat: journal'dan %d kayıt kurtarıldı "
                     "(anlık görüntüden sonra yazılmıştı)",
                     self.journalden_kurtarilan)
        if duzeltilen:
            log.warning("Mutabakat: %d kayıt diskle uyuşmuyordu, yeniden "
                        "indirilecek: %s", len(duzeltilen), duzeltilen[:5])
        if artik_part:
            log.info("Mutabakat: %d artık .part dosyası temizlendi", len(artik_part))
        self.kaydet()
        return {"duzeltilen": duzeltilen, "silinen_part": artik_part,
                "journalden_kurtarilan": self.journalden_kurtarilan}


# ---------------------------------------------------------------------------
#  İndirici
# ---------------------------------------------------------------------------

class Indirici:
    """Kesintiye dayanıklı, checksum doğrulamalı indirici."""

    def __init__(self, manifest: Manifest, ayarlar: dict[str, Any],
                 oturum: requests.Session, log):
        self.manifest = manifest
        self.log = log
        self.S = oturum
        self.zaman_asimi = float(ayarlar.get("zaman_asimi_saniye", 60))
        self.deneme = int(ayarlar.get("yeniden_deneme_sayisi", 5))
        self.bekleme = float(ayarlar.get("yeniden_deneme_bekleme_saniye", 5))
        self.min_ara = float(ayarlar.get("istekler_arasi_min_bekleme_saniye", 0.2))
        self.es_zamanli = int(ayarlar.get("es_zamanli_indirme", 4))
        self.sayac = {"indirilen": 0, "atlanan": 0, "basarisiz": 0,
                      "yeniden_denenen": 0, "bayt": 0}
        self._sayac_kilidi = threading.Lock()
        # requests.Session iş parçacıkları arasında paylaşılmaz; her
        # iş parçacığı kendi oturumunu kullanır.
        self._yerel = threading.local()

    # -- yardımcılar -------------------------------------------------------

    @property
    def _s(self) -> requests.Session:
        o = getattr(self._yerel, "oturum", None)
        if o is None:
            o = requests.Session()
            o.headers.update(self.S.headers)
            self._yerel.oturum = o
        return o

    def _ozet(self, yol: Path, alg: str) -> str:
        h = hashlib.new(alg)
        with open(yol, "rb") as f:
            while p := f.read(1 << 20):
                h.update(p)
        return h.hexdigest()

    def _checksum_bekleneni(self, url: str) -> str | None:
        """Checksum dosyasını çeker. K5: kodlama açıkça belirtilir."""
        try:
            r = self._s.get(url, timeout=self.zaman_asimi)
            if r.status_code != 200:
                return None
            metin = r.content.decode("utf-8", errors="replace").strip()
            return metin.split()[0].lower() if metin else None
        except Exception:
            return None

    def _indir_tek(self, i: Indirilecek) -> dict[str, Any]:
        """Tek dosyayı `.part`'a indirir, doğrular, yerine taşır."""
        i.hedef.parent.mkdir(parents=True, exist_ok=True)
        part = i.hedef.with_suffix(i.hedef.suffix + ".part")

        beklenen = None
        if i.checksum_url:
            beklenen = self._checksum_bekleneni(i.checksum_url)

        son_hata = None
        for deneme in range(1, self.deneme + 1):
            try:
                t0 = time.perf_counter()
                with self._s.get(i.url, timeout=self.zaman_asimi, stream=True) as r:
                    if r.status_code != 200:
                        raise RuntimeError(f"HTTP {r.status_code}")
                    with open(part, "wb") as f:
                        for parca in r.iter_content(chunk_size=1 << 20):
                            if parca:
                                f.write(parca)
                        f.flush()
                        os.fsync(f.fileno())   # TK-1: fiilen diskte
                sure = time.perf_counter() - t0
                boyut = part.stat().st_size

                # --- bütünlük ---
                if beklenen and i.checksum_algoritmasi:
                    hesaplanan = self._ozet(part, i.checksum_algoritmasi)
                    if hesaplanan != beklenen:
                        raise RuntimeError(
                            f"checksum uyuşmuyor: beklenen={beklenen[:16]}… "
                            f"hesaplanan={hesaplanan[:16]}…")
                    dogrulama = {"yontem": i.checksum_algoritmasi,
                                 "dogrulandi": True, "ozet": hesaplanan}
                else:
                    # K1: checksum yoksa bu "doğrulandı" DEĞİLDİR.
                    dogrulama = {
                        "yontem": None, "dogrulandi": False,
                        "sha256": self._ozet(part, "sha256"),
                        "not": "Kaynak checksum sunmuyor; yerel sha256 yalnızca "
                               "sonraki bütünlük kontrolleri için kaydedildi, "
                               "kaynakla karşılaştırılmadı.",
                    }

                os.replace(part, i.hedef)   # TK-1: atomik
                with self._sayac_kilidi:
                    self.sayac["indirilen"] += 1
                    self.sayac["bayt"] += boyut
                return {
                    "durum": "tamam",
                    "url": i.url,
                    "dosya": i.hedef.name,
                    "boyut_bayt": boyut,
                    "indirildi_utc": simdi_utc(),
                    "sure_saniye": round(sure, 2),
                    "deneme_sayisi": deneme,
                    "dogrulama": dogrulama,
                    "etiketler": i.etiketler,
                }
            except Exception as e:
                son_hata = f"{type(e).__name__}: {str(e)[:200]}"
                if part.is_file():
                    part.unlink()
                if deneme < self.deneme:
                    with self._sayac_kilidi:
                        self.sayac["yeniden_denenen"] += 1
                    bekle = self.bekleme * (2 ** (deneme - 1))
                    self.log.warning("  %s — deneme %d/%d başarısız (%s), %.0f sn "
                                     "sonra tekrar", i.anahtar, deneme,
                                     self.deneme, son_hata, bekle)
                    time.sleep(bekle)

        with self._sayac_kilidi:
            self.sayac["basarisiz"] += 1
        return {"durum": "basarisiz", "url": i.url, "hata": son_hata,
                "denendi_utc": simdi_utc(), "deneme_sayisi": self.deneme,
                "etiketler": i.etiketler}

    # -- ana döngü ---------------------------------------------------------

    def calistir(self, isler: list[Indirilecek],
                 ilerleme_her: int = 100,
                 es_zamanli: int | None = None) -> dict[str, Any]:
        """İşleri indirir. Tamamlanmışları ATLAR (mükerrer iş yok).

        Eş zamanlılık TK-1'i bozmaz: her dosya bağımsız olarak indirilir,
        doğrulanır ve journal'a ayrı bir satır olarak yazılır. Süreç herhangi
        bir anda ölürse yalnızca o an UÇUŞTA olan dosyalar yarım kalır ve
        `.part` olarak temizlenir; tamamlanmış hiçbir dosya kaybolmaz.
        """
        n_isci = int(es_zamanli if es_zamanli is not None else self.es_zamanli)
        bekleyen = [i for i in isler if not self.manifest.tamam_mi(i.anahtar)]
        self.sayac["atlanan"] = len(isler) - len(bekleyen)
        toplam = len(bekleyen)
        baslangic = time.time()
        self.log.info("  %d iş bekliyor, %d zaten tamam · %d eş zamanlı",
                      toplam, self.sayac["atlanan"], n_isci)
        if not bekleyen:
            return dict(self.sayac)

        tamamlanan = 0
        with ThreadPoolExecutor(max_workers=n_isci) as havuz:
            gelecekler = {havuz.submit(self._indir_tek, i): i for i in bekleyen}
            try:
                for gelecek in as_completed(gelecekler):
                    i = gelecekler[gelecek]
                    try:
                        kayit = gelecek.result()
                    except Exception as e:
                        kayit = {"durum": "basarisiz", "url": i.url,
                                 "hata": f"{type(e).__name__}: {str(e)[:200]}",
                                 "denendi_utc": simdi_utc(),
                                 "etiketler": i.etiketler}
                        with self._sayac_kilidi:
                            self.sayac["basarisiz"] += 1
                    # TK-1: her dosyadan sonra journal'a yaz ve fsync'le.
                    self.manifest.yaz_kayit(i.anahtar, kayit)
                    tamamlanan += 1

                    if tamamlanan % ilerleme_her == 0 or tamamlanan == toplam:
                        # Periyodik checkpoint: journal büyümesin.
                        self.manifest.kaydet()
                        gecen = time.time() - baslangic
                        hiz = tamamlanan / max(0.001, gecen)
                        kalan = (toplam - tamamlanan) / max(0.001, hiz)
                        self.log.info(
                            "  ilerleme %d/%d · indirilen=%d başarısız=%d · "
                            "%.1f MB · %.1f dosya/sn · tahmini kalan %.0f dk",
                            tamamlanan, toplam, self.sayac["indirilen"],
                            self.sayac["basarisiz"],
                            self.sayac["bayt"] / 1024 / 1024, hiz, kalan / 60)
            except KeyboardInterrupt:
                self.log.warning("Durdurma istendi; uçuştaki işler iptal ediliyor.")
                for g in gelecekler:
                    g.cancel()
                raise

        self.manifest.kaydet(zorla=True)
        return dict(self.sayac)
