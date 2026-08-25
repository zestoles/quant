"""V2 — Forward kanıt değişmezliği (Campaign-8 §9).

append_hashed : satırı önceki satır METNİNİN sha256'sı ile zincirler.
audit_chain   : zinciri baştan sona doğrular; kopukluk FAIL + konum döner.
Zincir kopması asla sessizce 'onarılmaz' — raporlanır.
"""

from __future__ import annotations

import hashlib
import json
import os


def _sha(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def son_satir_metni(yol: str) -> str | None:
    if not os.path.exists(yol):
        return None
    son = None
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            s = satir.rstrip("\n")
            if s.strip():
                son = s
    return son


def append_hashed(yol: str, satir: dict) -> str:
    """prev_sha zincirli append; bu satırın içerik sha'sını döndürür.

    Her satırdan sonra `os.fsync` çağrılır. Gerekçe: TK-1 uyarınca bu makine
    medyan 4,32 saatte bir uyarısız ölüyor; işletim sistemi tamponunda
    bekleyen bir kanıt satırı bu ölümde kaybolur ve zincirden sessizce bir
    gözlem eksilir. `kayit.py` bu güvenceyi baştan beri veriyordu; forward
    kanıt zinciri vermiyordu — yani en kritik dosya en zayıf halkaydı.
    """
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    onceki = son_satir_metni(yol)
    satir["prev_sha"] = _sha(onceki) if onceki else "GENESIS"
    metin = json.dumps(satir, ensure_ascii=False, default=str)
    with open(yol, "a", encoding="utf-8") as f:
        f.write(metin + "\n")
        f.flush()
        os.fsync(f.fileno())
    return _sha(metin)


def audit_chain(yol: str) -> dict:
    """Zincir doğrulaması. Dönüş: durum OK / OK_LEGACY / FAIL_*, satır sayıları."""
    if not os.path.exists(yol):
        return {"dosya": yol, "durum": "YOK", "satir": 0}
    onceki_metin = None
    n = 0
    legacy = 0
    with open(yol, encoding="utf-8") as f:
        for i, ham in enumerate(f, 1):
            s = ham.rstrip("\n")
            if not s.strip():
                continue
            try:
                o = json.loads(s)
            except Exception:
                return {"dosya": yol, "durum": "FAIL_BOZUK_JSON", "satir": i}
            n += 1
            p = o.get("prev_sha")
            if p is None:
                legacy += 1                     # mühür öncesi kayıt
            elif p == "GENESIS" and onceki_metin is None:
                pass                            # ilk zincirli kayıt
            elif p != (_sha(onceki_metin) if onceki_metin else "GENESIS"):
                return {"dosya": yol, "durum": "FAIL_ZINCIR_KOPUK",
                        "satir": i}
            onceki_metin = s
    return {"dosya": yol,
            "durum": ("OK" if legacy == 0 else "OK_LEGACY_VAR"),
            "satir": n, "legacy_satir": legacy}
