"""V2-B bilinen-cevap (known-answer) testleri — deterministik maliyet modeli.

Ağ GEREKTİRMEZ. Tüm doğrulamalar sabit girdi/sabit çıktı ile yapılır (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata. Hiçbir test zayıflatılmaz.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/45_v2b_maliyet.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import maliyet as ml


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


def _yak(x, y, tol=1e-9) -> bool:
    return abs(x - y) <= tol


def main() -> int:
    s = _Sonuc()

    # B1 — AL tam dolum, bilinen cevap
    r = ml.hesapla_piyasa_maliyeti("AL", 0.001, 100_000.0,
                                   ucret_yuzde=0.1, kayma_yuzde=0.0, dolum_yuzde=1.0)
    s.ok("B1 dolum_miktar", _yak(r.dolum_miktar, 0.001), str(r.dolum_miktar))
    s.ok("B1 etkin_fiyat", _yak(r.etkin_fiyat, 100_000.0), str(r.etkin_fiyat))
    s.ok("B1 brut", _yak(r.brut_deger, 100.0), str(r.brut_deger))
    s.ok("B1 ucret", _yak(r.ucret, 0.1), str(r.ucret))
    s.ok("B1 nakit(-100.1)", _yak(r.nakit_etkisi, -100.1), str(r.nakit_etkisi))

    # B2 — SAT tam dolum
    r = ml.hesapla_piyasa_maliyeti("SAT", 0.001, 100_000.0,
                                   ucret_yuzde=0.1, kayma_yuzde=0.0, dolum_yuzde=1.0)
    s.ok("B2 brut", _yak(r.brut_deger, 100.0), str(r.brut_deger))
    s.ok("B2 nakit(+99.9)", _yak(r.nakit_etkisi, 99.9), str(r.nakit_etkisi))

    # B3 — AL kayma deterministik
    r = ml.hesapla_piyasa_maliyeti("AL", 0.001, 100_000.0,
                                   ucret_yuzde=0.1, kayma_yuzde=0.05, dolum_yuzde=1.0)
    s.ok("B3 etkin(+0.05%)", _yak(r.etkin_fiyat, 100_050.0), str(r.etkin_fiyat))
    s.ok("B3 brut", _yak(r.brut_deger, 100.05), str(r.brut_deger))
    s.ok("B3 ucret", _yak(r.ucret, 0.10005), str(r.ucret))
    s.ok("B3 kayma_deger", _yak(r.kayma_deger, 0.05), str(r.kayma_deger))
    s.ok("B3 nakit(-100.15005)", _yak(r.nakit_etkisi, -100.15005), str(r.nakit_etkisi))

    # B4 — SAT kayma yatırımcı aleyhine
    r = ml.hesapla_piyasa_maliyeti("SAT", 0.001, 100_000.0,
                                   ucret_yuzde=0.1, kayma_yuzde=0.05, dolum_yuzde=1.0)
    s.ok("B4 etkin(-0.05%)", _yak(r.etkin_fiyat, 99_950.0), str(r.etkin_fiyat))
    s.ok("B4 nakit", _yak(r.nakit_etkisi, 99_950.0 * 0.001 - 0.09995), str(r.nakit_etkisi))

    # B5 — kısmi dolum
    r = ml.hesapla_piyasa_maliyeti("AL", 0.001, 100_000.0,
                                   ucret_yuzde=0.1, kayma_yuzde=0.0, dolum_yuzde=0.5)
    s.ok("B5 dolum_miktar", _yak(r.dolum_miktar, 0.0005), str(r.dolum_miktar))
    s.ok("B5 brut", _yak(r.brut_deger, 50.0), str(r.brut_deger))
    s.ok("B5 ucret", _yak(r.ucret, 0.05), str(r.ucret))
    s.ok("B5 nakit(-50.05)", _yak(r.nakit_etkisi, -50.05), str(r.nakit_etkisi))

    # B6 — döngü maliyeti
    s.ok("B6 dongu(0.1,0)=0.2", _yak(ml.dongu_maliyeti_yuzde(0.1, 0.0), 0.2), str(ml.dongu_maliyeti_yuzde(0.1, 0.0)))
    s.ok("B6 dongu(0.1,0.05)=0.3", _yak(ml.dongu_maliyeti_yuzde(0.1, 0.05), 0.3), str(ml.dongu_maliyeti_yuzde(0.1, 0.05)))
    s.ok("B6 dongu(0,0)=0", _yak(ml.dongu_maliyeti_yuzde(0.0, 0.0), 0.0), str(ml.dongu_maliyeti_yuzde(0.0, 0.0)))

    # B7 — bütçe aşımı
    s.ok("B7 askim(80>75)", ml.butce_askim_mi(80.0, 75.0) is True)
    s.ok("B7 askim(74<75)", ml.butce_askim_mi(74.0, 75.0) is False)
    s.ok("B7 sinir(75<=75)", ml.butce_askim_mi(75.0, 75.0) is False)

    # B8 — geçersiz girdiler
    try:
        ml.hesapla_piyasa_maliyeti("YANLIS", 0.001, 100.0)
        s.ok("B8 yon hata", False, "ValueError fırlatmadı")
    except ValueError:
        s.ok("B8 yon hata", True)
    try:
        ml.hesapla_piyasa_maliyeti("AL", 0.001, 100.0, dolum_yuzde=1.5)
        s.ok("B8 dolum_yuzde hata", False, "ValueError fırlatmadı")
    except ValueError:
        s.ok("B8 dolum_yuzde hata", True)
    try:
        ml.hesapla_piyasa_maliyeti("AL", -0.001, 100.0)
        s.ok("B8 negatif miktar hata", False, "ValueError fırlatmadı")
    except ValueError:
        s.ok("B8 negatif miktar hata", True)

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
