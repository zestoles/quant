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


class _GizliMaskeleyici(logging.Filter):
    """Log kaydındaki API anahtarı/gizli değerleri maskeler.

    2026-08-26'da fiilen sızıntı bulundu: `ccxt` DEBUG seviyesinde her HTTP
    isteğinin TAM başlığını yazıyor ve `'X-MBX-APIKEY': '<gerçek anahtar>'`
    diske düşüyordu. `loglama.dosya_seviye: DEBUG` olduğu için 200 MB log
    içinde gerçek bir API anahtarı düz metin duruyordu.

    Filtre KÖK logger'a takılır: seviye ne olursa olsun, hangi handler olursa
    olsun, kayıt diske/konsola çıkmadan önce maskelenir. Tek bir handler'ı
    yamamak yetmezdi — yeni bir handler eklendiğinde açık geri gelirdi.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            from .v2.guvenlik import maskele
        except Exception:                    # güvenlik modülü yoksa engelleme
            return True
        try:
            if isinstance(record.msg, str):
                record.msg = maskele(record.msg)
            if record.args:
                if isinstance(record.args, dict):
                    record.args = {k: (maskele(v) if isinstance(v, str) else v)
                                   for k, v in record.args.items()}
                else:
                    record.args = tuple(
                        maskele(a) if isinstance(a, str) else a
                        for a in record.args)
        except Exception:
            # Maskeleme kendi başına loglamayı KIRAMAZ; kırarsa kayıt yerine
            # açık bir uyarı bırakılır.
            record.msg = "***MASKELEME HATASI — kayit bastirildi***"
            record.args = ()
        return True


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

    # Gizli maskeleme HER HANDLER'a ayrı takılır.
    #
    # DİKKAT: filtreyi kök LOGGER'a takmak YETMEZ. `logging.Filter` bir
    # logger'a takıldığında yalnızca o logger'a DOĞRUDAN yazılan kayıtlara
    # uygulanır; alt logger'lardan (`ccxt.base.exchange` gibi) yayılan kayıtlar
    # `callHandlers` yoluyla parent'ın filtrelerini ATLAR. İlk denemede tam
    # olarak bu oldu ve gerçek anahtar log dosyasına düştü. Handler filtreleri
    # ise kayda ulaşan her satırda çalışır.
    for h in (konsol, dosya):
        h.addFilter(_GizliMaskeleyici())

    # Üçüncü taraf kütüphanelerin DEBUG gürültüsü, kendi loglarımızı okunamaz
    # hale getiriyor: her HTTP isteği için urllib3 bir satır yazıyor ve uzun
    # ölçümlerde bu, log dosyasının neredeyse tamamını dolduruyor.
    # WARNING ve üstü korunur — gerçek bir ağ sorunu hâlâ görünür.
    #
    # `ccxt` bu listeye 2026-08-26'da eklendi: HTTP başlık/gövde dökümü hem
    # kimlik bilgisi sızdırıyordu hem de tek başına ~20 MB/5 saat üretiyordu
    # (logs/ dizininin %96'sı).
    for gurultulu in ("urllib3", "requests", "charset_normalizer", "matplotlib",
                      "ccxt", "ccxt.base.exchange"):
        logging.getLogger(gurultulu).setLevel(logging.WARNING)

    logger = logging.getLogger(script_adi)
    logger.info("Loglama kuruldu · log dosyası: %s", log_dosyasi)
    logger.info("Yapılandırma kaynağı: %s", cfg.kaynak_dosya)
    return logger
