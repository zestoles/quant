"""Ölçüm kaydı: append-only JSONL, süreç öldürülmesine dayanıklı.

Kabul kriteri: "Ölçüm scriptleri öldürülüp yeniden başlatıldığında veri kaybı
olmuyor." Bunu sağlayan üç kural:

  1. Dosya yalnızca sona eklenerek yazılır; hiçbir zaman yeniden yazılmaz.
  2. Her satırdan sonra flush + os.fsync yapılır — satır işletim sistemi
     tamponunda değil, fiilen disktedir. Süreç bir sonraki mikrosaniyede
     öldürülse bile yazılan satır kayıp değildir.
  3. Yeniden başlatıldığında dosya silinmez, sonuna eklenmeye devam edilir;
     her satır kendi `tur` numarasını ve `oturum_id`sini taşır, böylece
     kesintinin nerede olduğu sonradan tam olarak görülebilir.

fsync her satırda diske gidiş demektir; saniyede binlerce satır için uygun
değildir. Bizim ölçüm aralıklarımız saniyeler mertebesinde olduğu için
maliyeti önemsiz, kazancı büyüktür.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any, Iterator


class JsonlKaydedici:
    """Sona eklemeli, her satırda diske zorlayan JSONL yazıcı."""

    def __init__(self, yol: str | Path, oturum_id: str | None = None):
        self.yol = Path(yol)
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        # Yeni bir çalıştırma = yeni oturum. Aynı dosyadaki eski oturumlar korunur.
        self.oturum_id = oturum_id or uuid.uuid4().hex[:12]
        self._onceki_satir_sayisi = self._satirlari_say()
        self._yazilan = 0
        self._f = open(self.yol, "ab", buffering=0)

    # -- durum -------------------------------------------------------------

    def _satirlari_say(self) -> int:
        if not self.yol.is_file():
            return 0
        with open(self.yol, "rb") as f:
            return sum(1 for _ in f)

    @property
    def onceki_satir_sayisi(self) -> int:
        """Bu oturum başlamadan önce dosyada kaç satır vardı."""
        return self._onceki_satir_sayisi

    @property
    def yazilan_satir(self) -> int:
        return self._yazilan

    # -- yazma -------------------------------------------------------------

    def yaz(self, kayit: dict[str, Any]) -> None:
        kayit.setdefault("oturum_id", self.oturum_id)
        satir = json.dumps(kayit, ensure_ascii=False, separators=(",", ":")) + "\n"
        self._f.write(satir.encode("utf-8"))
        self._f.flush()
        os.fsync(self._f.fileno())
        self._yazilan += 1

    def kapat(self) -> None:
        try:
            self._f.flush()
            os.fsync(self._f.fileno())
        finally:
            self._f.close()

    def __enter__(self) -> "JsonlKaydedici":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.kapat()


def oku(yol: str | Path, bozuk_satirlari_atla: bool = True) -> Iterator[dict[str, Any]]:
    """JSONL dosyasını satır satır okur.

    Süreç tam bir satırın ortasında öldürülmüşse (fsync'e rağmen, örneğin
    elektrik kesintisinde) son satır yarım kalabilir. Bu durumu gizlemek yerine
    sayıp raporlayabilmek için bozuk satırlar ayrıca işaretlenir.
    """
    with open(yol, "r", encoding="utf-8") as f:
        for no, satir in enumerate(f, start=1):
            satir = satir.strip()
            if not satir:
                continue
            try:
                yield json.loads(satir)
            except json.JSONDecodeError:
                if bozuk_satirlari_atla:
                    yield {"_bozuk_satir": True, "_satir_no": no, "_ham": satir[:500]}
                else:
                    raise
