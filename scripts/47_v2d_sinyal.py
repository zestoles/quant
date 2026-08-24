"""V2-D bilinen-cevap testleri — deterministik sinyal birleştirme (ensembli + çok-zaman).

Ağ GEREKTİRMEZ. Tüm doğrulamalar sabit girdi/sabit çıktı (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/47_v2d_sinyal.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import sinyal as sy


class _Sonuc:
    def __init__(self) -> None:
        self.gecen = 0
        self.hatalar: list[str] = []

    def ok(self, ad: str, kosul: bool, detay: str = "") -> None:
        if kosul:
            self.gecen += 1
            print(f"  ✓ {ad}")
        else:
            self.hatalar.append(f"{ad} :: {detay}")
            print(f"  ✗ {ad} :: {detay}")

    @property
    def toplam(self) -> int:
        return self.gecen + len(self.hatalar)


def main() -> int:
    s = _Sonuc()

    # D1 — basit çoğunluk
    s.ok("D1 iki AL → AL", sy.birlestir({"a": sy.AL, "b": sy.AL}) == sy.AL)
    s.ok("D1 iki SAT → SAT", sy.birlestir({"a": sy.SAT, "b": sy.SAT}) == sy.SAT)
    s.ok("D1 AL+SAT beraber → YOK", sy.birlestir({"a": sy.AL, "b": sy.SAT}) == sy.YOK)
    s.ok("D1 boş → YOK", sy.birlestir({}) == sy.YOK)
    s.ok("D1 nötr yok sayılır", sy.birlestir({"a": sy.AL, "b": sy.YOK}) == sy.AL)

    # D2 — ağırlıklı oy
    s.ok("D2 ağırlık 2:1 AL kazanır",
         sy.birlestir({"a": sy.AL, "b": sy.SAT},
                      {"a": 2.0, "b": 1.0}) == sy.AL)
    s.ok("D2 ağırlık 1:2 SAT kazanır",
         sy.birlestir({"a": sy.AL, "b": sy.SAT},
                      {"a": 1.0, "b": 2.0}) == sy.SAT)
    s.ok("D2 tam denge → YOK",
         sy.birlestir({"a": sy.AL, "b": sy.SAT},
                      {"a": 1.0, "b": 1.0}) == sy.YOK)

    # D3 — çok-zaman çerçevesi (aynı birleştirici)
    s.ok("D3 1h+4h AL, 1d SAT → AL",
         sy.cok_zaman({"1h": sy.AL, "4h": sy.AL, "1d": sy.SAT}) == sy.AL)
    s.ok("D3 ağırlıklı çok-zaman",
         sy.cok_zaman({"1h": sy.AL, "1d": sy.SAT},
                      {"1h": 1.0, "1d": 3.0}) == sy.SAT)

    # D4 — ensembli (aday sinyalleri)
    s.ok("D4 ensembli AL çoğunluk",
         sy.ensembli({"trend": sy.AL, "momentum": sy.AL, "kırılım": sy.SAT}) == sy.AL)

    # D5 — metin
    s.ok("D5 metin AL", sy.sinyal_metni(sy.AL) == "AL")
    s.ok("D5 metin SAT", sy.sinyal_metni(sy.SAT) == "SAT")
    s.ok("D5 metin YOK", sy.sinyal_metni(sy.YOK) == "YOK")

    # D6 — aday kaydı (araştırma hattı)
    def sahte_adan(seri, params):  # noqa: ANN001
        return int(params.get("sinyal", 0))
    sy.aday_kaydet("sahte", sahte_adan)
    s.ok("D6 kayıt var", "sahte" in sy.tum_adaylar())
    s.ok("D6 aday sinyali", sy.aday_sinyali("sahte", None, {"sinyal": 1}) == sy.AL)
    try:
        sy.aday_sinyali("yok", None, {})
        s.ok("D6 bilinmeyen aday hata", False, "KeyError yok")
    except KeyError:
        s.ok("D6 bilinmeyen aday hata", True)

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
