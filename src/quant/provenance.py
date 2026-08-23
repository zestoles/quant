"""Kaynak künyesi (provenance).

Kabul kriteri: "Her çıktı dosyası hangi parametrelerle üretildiğini kendi içinde
belirtiyor." Bu modül onu sağlar.

Üretilen her dosyanın yanına `<dosya>.meta.json` yazılır ve içinde şunlar bulunur:
  - dosyayı üreten script ve komut satırı
  - git commit + çalışma ağacı temiz miydi
  - kullanılan yapılandırmanın tam kopyası
  - üretim anı (UTC)
  - Python / platform / paket sürümleri
  - girdi dosyalarının sha256'ları
  - çıktı dosyasının sha256'sı ve boyutu

Parquet dosyalarında aynı künye ayrıca dosyanın şema metadatasına gömülür,
böylece .meta.json kaybolsa bile künye dosyanın içinde kalır.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import KOK

META_SURUM = 1

# Penceresiz çalıştırma (pythonw/görev zamanlayıcı): konsol uygulamaları
# (git vb.) başlatılırken siyah pencere belirmemesi için.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---------------------------------------------------------------------------
#  Yardımcılar
# ---------------------------------------------------------------------------

def simdi_utc() -> str:
    """ISO 8601, UTC, saniye hassasiyetinde."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_dosya(yol: str | Path, blok: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        while parca := f.read(blok):
            h.update(parca)
    return h.hexdigest()


def sha256_metin(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def _git(*args: str) -> str | None:
    """Depoda git komutu çalıştırır; git yoksa veya depo değilse None döner."""
    try:
        cikti = subprocess.run(
            ["git", *args],
            cwd=KOK,
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if cikti.returncode != 0:
        return None
    # DİKKAT: sadece satır sonları kırpılır, baştaki boşluk KIRPILMAZ.
    # `git status --porcelain` durum kodunu ilk iki sütunda taşır ve bunlar
    # boşluk olabilir (" M dosya"); strip() ilk satırın yolunu bozar.
    return cikti.stdout.rstrip("\r\n")


def git_durumu() -> dict[str, Any]:
    commit = _git("rev-parse", "HEAD")
    if commit is None:
        return {"mevcut": False, "not": "git deposu bulunamadı veya commit yok"}
    commit = commit.strip()
    dal = _git("rev-parse", "--abbrev-ref", "HEAD")
    kirli = _git("status", "--porcelain") or ""
    # porcelain biçimi: iki karakter durum kodu + boşluk + yol
    kirli_dosyalar = [
        {"durum": s[:2], "yol": s[3:]}
        for s in kirli.splitlines() if s.strip()
    ]
    return {
        "mevcut": True,
        "commit": commit,
        "dal": dal.strip() if dal else None,
        "calisma_agaci_temiz": not kirli_dosyalar,
        "kirli_dosyalar": kirli_dosyalar,
    }


def ortam_bilgisi() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "makine": platform.machine(),
        "islemci_sayisi": os.cpu_count(),
    }


def paket_surumleri(paketler: list[str] | None = None) -> dict[str, str]:
    """Belirtilen paketlerin kurulu sürümleri. Boşsa proje ana bağımlılıkları."""
    from importlib.metadata import PackageNotFoundError, version

    if paketler is None:
        paketler = ["requests", "PyYAML", "pandas", "pyarrow", "ccxt", "matplotlib", "psutil"]
    sonuc: dict[str, str] = {}
    for p in paketler:
        try:
            sonuc[p] = version(p)
        except PackageNotFoundError:
            sonuc[p] = "kurulu değil"
    return sonuc


# ---------------------------------------------------------------------------
#  Künye üretimi
# ---------------------------------------------------------------------------

def kunye(
    *,
    script: str,
    aciklama: str,
    parametreler: dict[str, Any],
    girdiler: list[str | Path] | None = None,
    cikti: str | Path | None = None,
    ek: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Bir çıktı dosyasının künyesini üretir.

    parametreler: bu çıktıyı üreten TÜM etkili parametreler (config'den okunanlar
                  dâhil). Buraya konmayan bir parametre, sonradan sonucu yeniden
                  üretmeyi imkânsız kılar — cömert davran.
    """
    k: dict[str, Any] = {
        "meta_surum": META_SURUM,
        "uretildi_utc": simdi_utc(),
        "script": script,
        "aciklama": aciklama,
        "komut_satiri": " ".join(sys.argv),
        "parametreler": parametreler,
        "git": git_durumu(),
        "ortam": ortam_bilgisi(),
        "paket_surumleri": paket_surumleri(),
    }

    if girdiler:
        k["girdiler"] = [
            {
                "yol": str(Path(g).resolve().relative_to(KOK))
                if Path(g).resolve().is_relative_to(KOK)
                else str(Path(g).resolve()),
                "sha256": sha256_dosya(g) if Path(g).is_file() else None,
                "boyut_bayt": Path(g).stat().st_size if Path(g).is_file() else None,
            }
            for g in girdiler
        ]

    if cikti is not None and Path(cikti).is_file():
        k["cikti"] = {
            "yol": Path(cikti).name,
            "sha256": sha256_dosya(cikti),
            "boyut_bayt": Path(cikti).stat().st_size,
        }

    if ek:
        k["ek"] = ek
    return k


def kunye_yaz(hedef_dosya: str | Path, kunye_sozlugu: dict[str, Any]) -> Path:
    """`<hedef_dosya>.meta.json` yazar ve yolunu döndürür."""
    hedef_dosya = Path(hedef_dosya)
    meta_yolu = hedef_dosya.with_name(hedef_dosya.name + ".meta.json")
    metin = json.dumps(kunye_sozlugu, ensure_ascii=False, indent=2, sort_keys=False)
    atomik_yaz(meta_yolu, metin.encode("utf-8"))
    return meta_yolu


# ---------------------------------------------------------------------------
#  Güvenli yazma
# ---------------------------------------------------------------------------

def atomik_yaz(hedef: str | Path, icerik: bytes) -> None:
    """Önce .tmp'ye yazar, diske zorlar, sonra yerine taşır.

    Süreç yazma sırasında öldürülürse yarım dosya kalmaz; ya eski dosya
    ya da yeni dosya bulunur.
    """
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(hedef.name + ".tmp")
    with open(gecici, "wb") as f:
        f.write(icerik)
        f.flush()
        os.fsync(f.fileno())
    os.replace(gecici, hedef)  # aynı disk üzerinde atomik
