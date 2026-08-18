"""LICENSES.md üretir — tüm bağımlılıkların lisansları (kabul kriteri #4).

Doğrudan ve geçişli (transitive) bağımlılıkları ayırarak listeler.
Yeniden üretmek için:
    .venv\\Scripts\\python.exe scripts\\01_lisans_listesi.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from quant import config as konfig
from quant import logging_setup, provenance

SCRIPT_ADI = "01_lisans_listesi"


def dogrudan_bagimliliklar(req_dosyasi: Path) -> set[str]:
    """requirements.txt'ten paket adlarını çeker (yorum ve boş satırlar hariç)."""
    adlar: set[str] = set()
    for satir in req_dosyasi.read_text(encoding="utf-8").splitlines():
        satir = satir.split("#")[0].strip()
        if not satir:
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)", satir)
        if m:
            adlar.add(m.group(1).lower().replace("_", "-"))
    return adlar


def _metadata_ile_tamamla(ad: str, log) -> dict:
    """pip-licenses'in listelemediği bir paketin bilgilerini metadata'dan okur."""
    from importlib.metadata import PackageNotFoundError, metadata, version

    try:
        m = metadata(ad)
        lisans = m.get("License-Expression") or m.get("License") or "UNKNOWN"
        # Bazı paketler License alanına lisans metninin tamamını koyar; kısalt.
        if len(lisans) > 60:
            siniflar = [c for c in m.get_all("Classifier", []) if c.startswith("License ::")]
            lisans = siniflar[-1].split("::")[-1].strip() if siniflar else "UNKNOWN"
        return {
            "Name": m["Name"],
            "Version": version(ad),
            "License": lisans,
            "Author": m.get("Author") or "UNKNOWN",
            "URL": m.get("Home-page") or "UNKNOWN",
        }
    except PackageNotFoundError:
        log.error("Doğrudan bağımlılık kurulu değil: %s", ad)
        return {"Name": ad, "Version": "KURULU DEĞİL", "License": "UNKNOWN",
                "Author": "UNKNOWN", "URL": "UNKNOWN"}


def main() -> int:
    cfg = konfig.yukle()
    log = logging_setup.kur(cfg, SCRIPT_ADI)
    kok = konfig.KOK

    pip_licenses = Path(sys.executable).with_name("pip-licenses.exe")
    if not pip_licenses.is_file():
        pip_licenses = Path(sys.executable).with_name("pip-licenses")

    cikti = subprocess.run(
        [str(pip_licenses), "--format=json", "--with-authors", "--with-urls"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    paketler = json.loads(cikti.stdout)

    # Projenin kendisi bir bağımlılık değil; editable kurulum yüzünden listede
    # (bazen iki kez) görünür. Çıkar.
    kendi_adi = "quant-faz0"
    onceki = len(paketler)
    paketler = [p for p in paketler
                if p["Name"].lower().replace("_", "-") != kendi_adi]
    if onceki != len(paketler):
        log.info("Projenin kendi paketi listeden çıkarıldı (%d kayıt)",
                 onceki - len(paketler))
    log.info("%d bağımlılık paketi bulundu", len(paketler))

    dogrudan = dogrudan_bagimliliklar(kok / "requirements.txt")
    log.info("Doğrudan bağımlılık sayısı: %d", len(dogrudan))

    # pip-licenses kendisini ve pip/setuptools'u varsayılan olarak listelemez.
    # Eksik kalan doğrudan bağımlılıkları gizlemek yerine metadata'dan tamamla.
    listede = {p["Name"].lower().replace("_", "-") for p in paketler}
    eksik = sorted(dogrudan - listede)
    for ad in eksik:
        paketler.append(_metadata_ile_tamamla(ad, log))
    if eksik:
        log.warning("pip-licenses'in atladığı doğrudan bağımlılıklar metadata'dan "
                    "tamamlandı: %s", eksik)

    def anahtar(p: dict) -> str:
        return p["Name"].lower().replace("_", "-")

    d_liste = sorted((p for p in paketler if anahtar(p) in dogrudan), key=anahtar)
    g_liste = sorted((p for p in paketler if anahtar(p) not in dogrudan), key=anahtar)

    # Lisansı belirsiz olanları gizlemeden işaretle
    supheli = [p for p in paketler if p["License"].strip().lower() in
               ("unknown", "", "unknown license")]

    def tablo(liste: list[dict]) -> str:
        satirlar = ["| Paket | Sürüm | Lisans | Proje adresi |",
                    "|---|---|---|---|"]
        for p in liste:
            url = p.get("URL", "UNKNOWN")
            url_h = f"[{url}]({url})" if url.startswith("http") else "—"
            satirlar.append(f"| `{p['Name']}` | {p['Version']} | {p['License']} | {url_h} |")
        return "\n".join(satirlar)

    lisans_sayimi: dict[str, int] = {}
    for p in paketler:
        lisans_sayimi[p["License"]] = lisans_sayimi.get(p["License"], 0) + 1
    sayim_tablosu = "\n".join(
        f"| {lis} | {adet} |" for lis, adet in
        sorted(lisans_sayimi.items(), key=lambda x: -x[1])
    )

    icerik = f"""# BAĞIMLILIK LİSANSLARI

> ## ⚠️ BU DOSYA VERİYİ KAPSAMAZ
>
> Aşağıdaki liste yalnızca **yazılım bağımlılıklarının** lisanslarıdır.
>
> **İndirilen piyasa verisinin lisansı yoktur.** Adım 2 araştırması, kullanılan
> beş veri arşivinin hiçbirinin arşivin yanında bir lisans veya kullanım şartı
> yayınlamadığını tespit etti (`reports/01_veri_kaynaklari.md` §7). Hiçbir
> kaynağın kullanım şartlarını karşıladığımız **doğrulanmış değildir**.
>
> Bu yüzden kural: **veri yeniden dağıtılmaz.** Yalnızca yerel araştırma için
> kullanılır. Proje paylaşılırsa yalnızca kod paylaşılır, veri paylaşılmaz.
> (`config/config.yaml` → `veri.yeniden_dagitim.izin: false`)
>
> Not: `binance/binance-public-data` deposu MIT lisanslıdır, ancak bu lisans o
> deponun **indirme scriptlerini** kapsar — verinin kendisini değil.

Bu dosya `scripts/01_lisans_listesi.py` tarafından üretilir; elle düzenlenmez.
Üretim anı (UTC): **{provenance.simdi_utc()}**
Toplam paket: **{len(paketler)}** (doğrudan: {len(d_liste)}, geçişli: {len(g_liste)})

Sürüm bilgisi `requirements.txt` (doğrudan) ve `requirements.lock.txt` (tam ortam)
dosyalarıyla birebir aynı ortamdan okunmuştur.

## Lisans türü dağılımı

| Lisans | Paket sayısı |
|---|---|
{sayim_tablosu}

{"" if not supheli else
 "> **DİKKAT:** Lisansı otomatik tespit edilemeyen paketler var, aşağıda `UNKNOWN` olarak görünüyorlar: "
 + ", ".join("`" + p["Name"] + "`" for p in supheli) + ". Bunlar elle doğrulanmalıdır.\\n"}
## Doğrudan bağımlılıklar

Projenin kodunun doğrudan `import` ettiği paketler.

{tablo(d_liste)}

## Geçişli bağımlılıklar

Yukarıdakilerin gerektirdiği paketler. Kod bunları doğrudan kullanmaz.

{tablo(g_liste)}

---
*Yeniden üretmek için:* `.venv\\Scripts\\python.exe scripts\\01_lisans_listesi.py`
"""

    hedef = kok / "LICENSES.md"
    provenance.atomik_yaz(hedef, icerik.encode("utf-8"))
    provenance.kunye_yaz(
        hedef,
        provenance.kunye(
            script=SCRIPT_ADI,
            aciklama="Tüm bağımlılıkların lisans listesi",
            parametreler={
                "requirements_dosyasi": "requirements.txt",
                "paket_sayisi": len(paketler),
                "dogrudan_sayisi": len(d_liste),
            },
            girdiler=[kok / "requirements.txt", kok / "requirements.lock.txt"],
            cikti=hedef,
        ),
    )
    log.info("Yazıldı: %s", hedef)
    if supheli:
        log.warning("Lisansı belirsiz %d paket var: %s",
                    len(supheli), [p["Name"] for p in supheli])
    else:
        log.info("Lisansı belirsiz paket yok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
