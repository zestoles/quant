"""Yapılandırılmış loglama.

Her satır: UTC zaman damgası · seviye · kaynak · mesaj
Aynı anda iki yere yazar:
  - konsol (insan okuması için)
  - logs/<script_adi>.log (dönen dosya, denetim için)

Zaman damgaları istisnasız UTC'dir; makine yerel saati hiçbir yerde kullanılmaz.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
import time
from pathlib import Path

from .config import Config

BICIM = "%(asctime)sZ | %(levelname)-8s | %(name)-22s | %(message)s"
TARIH_BICIMI = "%Y-%m-%dT%H:%M:%S"


def kur(cfg: Config, script_adi: str) -> logging.Logger:
    """Kök logger'ı kurar ve script'e ait logger'ı döndürür.

    Aynı süreçte iki kez çağrılırsa mevcut kurulumu bozmadan aynı logger'ı verir.
    """
    log_klasoru: Path = cfg.yol("loglar")
    log_dosyasi = log_klasoru / f"{script_adi}.log"

    kok_logger = logging.getLogger()
    kok_logger.setLevel(logging.DEBUG)  # süzme handler seviyesinde yapılır

    # Tekrar çağrıda handler yığılmasını önle
    for h in list(kok_logger.handlers):
        kok_logger.removeHandler(h)

    bicimlendirici = logging.Formatter(BICIM, datefmt=TARIH_BICIMI)
    bicimlendirici.converter = time.gmtime  # UTC

    konsol = logging.StreamHandler(sys.stdout)
    konsol.setLevel(getattr(logging, cfg.al("loglama.konsol_seviye", "INFO")))
    konsol.setFormatter(bicimlendirici)
    kok_logger.addHandler(konsol)

    dosya = logging.handlers.RotatingFileHandler(
        log_dosyasi,
        maxBytes=int(cfg.al("loglama.max_dosya_mb", 20)) * 1024 * 1024,
        backupCount=int(cfg.al("loglama.yedek_sayisi", 10)),
        encoding="utf-8",
    )
    dosya.setLevel(getattr(logging, cfg.al("loglama.dosya_seviye", "DEBUG")))
    dosya.setFormatter(bicimlendirici)
    kok_logger.addHandler(dosya)

    # Üçüncü taraf kütüphanelerin DEBUG gürültüsü, kendi loglarımızı okunamaz
    # hale getiriyor: her HTTP isteği için urllib3 bir satır yazıyor ve uzun
    # ölçümlerde bu, log dosyasının neredeyse tamamını dolduruyor.
    # WARNING ve üstü korunur — gerçek bir ağ sorunu hâlâ görünür.
    for gurultulu in ("urllib3", "requests", "charset_normalizer", "matplotlib"):
        logging.getLogger(gurultulu).setLevel(logging.WARNING)

    logger = logging.getLogger(script_adi)
    logger.info("Loglama kuruldu · log dosyası: %s", log_dosyasi)
    logger.info("Yapılandırma kaynağı: %s", cfg.kaynak_dosya)
    return logger
