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
import time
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
    """İndirme durumunun kalıcı kaydı. TK-1 gereği her değişiklikte diske yazar."""

    SURUM = 1

    def __init__(self, yol: Path):
        self.yol = Path(yol)
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        if self.yol.is_file():
            veri = json.loads(self.yol.read_text(encoding="utf-8"))
            self.kayitlar: dict[str, dict[str, Any]] = veri.get("kayitlar", {})
            self.olusturuldu = veri.get("olusturuldu_utc", simdi_utc())
        else:
            self.kayitlar = {}
            self.olusturuldu = simdi_utc()
        self._kirli = False

    def durum(self, anahtar: str) -> dict[str, Any] | None:
        return self.kayitlar.get(anahtar)

    def tamam_mi(self, anahtar: str) -> bool:
        k = self.kayitlar.get(anahtar)
        return bool(k and k.get("durum") == "tamam")

    def yaz_kayit(self, anahtar: str, kayit: dict[str, Any]) -> None:
        self.kayitlar[anahtar] = kayit
        self._kirli = True

    def kaydet(self, zorla: bool = False) -> None:
        if not (self._kirli or zorla):
            return
        atomik_yaz(self.yol, json.dumps({
            "manifest_surumu": self.SURUM,
            "olusturuldu_utc": self.olusturuldu,
            "guncellendi_utc": simdi_utc(),
            "kayit_sayisi": len(self.kayitlar),
            "kayitlar": self.kayitlar,
        }, ensure_ascii=False, indent=1).encode("utf-8"))
        self._kirli = False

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
            if not k or k.get("durum") != "tamam":
                continue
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

        if duzeltilen:
            log.warning("Mutabakat: %d kayıt diskle uyuşmuyordu, yeniden "
                        "indirilecek: %s", len(duzeltilen), duzeltilen[:5])
        if artik_part:
            log.info("Mutabakat: %d artık .part dosyası temizlendi", len(artik_part))
        self.kaydet()
        return {"duzeltilen": duzeltilen, "silinen_part": artik_part}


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
        self.sayac = {"indirilen": 0, "atlanan": 0, "basarisiz": 0,
                      "yeniden_denenen": 0, "bayt": 0}

    # -- yardımcılar -------------------------------------------------------

    def _ozet(self, yol: Path, alg: str) -> str:
        h = hashlib.new(alg)
        with open(yol, "rb") as f:
            while p := f.read(1 << 20):
                h.update(p)
        return h.hexdigest()

    def _checksum_bekleneni(self, url: str) -> str | None:
        """Checksum dosyasını çeker. K5: kodlama açıkça belirtilir."""
        try:
            r = self.S.get(url, timeout=self.zaman_asimi)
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
                with self.S.get(i.url, timeout=self.zaman_asimi, stream=True) as r:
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
                    self.sayac["yeniden_denenen"] += 1
                    bekle = self.bekleme * (2 ** (deneme - 1))
                    self.log.warning("  %s — deneme %d/%d başarısız (%s), %.0f sn "
                                     "sonra tekrar", i.anahtar, deneme,
                                     self.deneme, son_hata, bekle)
                    time.sleep(bekle)

        self.sayac["basarisiz"] += 1
        return {"durum": "basarisiz", "url": i.url, "hata": son_hata,
                "denendi_utc": simdi_utc(), "deneme_sayisi": self.deneme,
                "etiketler": i.etiketler}

    # -- ana döngü ---------------------------------------------------------

    def calistir(self, isler: list[Indirilecek],
                 ilerleme_her: int = 25,
                 dur_kontrol: Callable[[], bool] | None = None) -> dict[str, Any]:
        """İşleri sırayla indirir. Tamamlanmışları ATLAR (mükerrer iş yok)."""
        toplam = len(isler)
        baslangic = time.time()

        for n, i in enumerate(isler, start=1):
            if dur_kontrol and dur_kontrol():
                self.log.warning("Durdurma istendi, %d/%d işte kesiliyor", n, toplam)
                break

            if self.manifest.tamam_mi(i.anahtar):
                self.sayac["atlanan"] += 1
                continue

            kayit = self._indir_tek(i)
            self.manifest.yaz_kayit(i.anahtar, kayit)
            # TK-1: her dosyadan sonra diske yaz. Süreç şimdi ölse bile
            # bu dosya bir daha indirilmez.
            self.manifest.kaydet()

            if self.min_ara:
                time.sleep(self.min_ara)

            if n % ilerleme_her == 0 or n == toplam:
                gecen = time.time() - baslangic
                self.log.info("  ilerleme %d/%d · indirilen=%d atlanan=%d "
                              "başarısız=%d · %.1f MB · %.0f sn",
                              n, toplam, self.sayac["indirilen"],
                              self.sayac["atlanan"], self.sayac["basarisiz"],
                              self.sayac["bayt"] / 1024 / 1024, gecen)

        self.manifest.kaydet(zorla=True)
        return dict(self.sayac)
