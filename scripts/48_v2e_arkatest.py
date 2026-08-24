"""V2-E bilinen-cevap + arıza (fault) testleri — backtest motoru.

Ağ GEREKTİRMEZ. Look-ahead YOKTur; tüm PnL'ler el hesabıyla sabit (K6).
Çıkış: 0 = tümü geçti, 1 = en az bir hata.

Çalıştırma:
    C:\\quant\\.venv\\Scripts\\python.exe scripts/48_v2e_arkatest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quant.v2 import arkatest as bt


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


def _yak(x, y, tol=1e-6) -> bool:
    return abs(x - y) <= tol


def main() -> int:
    s = _Sonuc()

    # E1 — alçak al, yüksek sat: tam PnL + look-ahead yok (bar i kapanışı)
    k = [100.0, 100.0, 100.0, 200.0, 200.0]
    z = [0, 1, 2, 3, 4]
    def takvim(past_k, past_z):  # idx1→AL, idx3→SAT, diğer→hold
        idx = len(past_k) - 1
        if idx == 1:
            return bt.AL
        if idx == 3:
            return bt.SAT
        return None
    r = bt.backtest_et(kapanislar=k, zamanlar_ms=z, sinyal_fn=takvim,
                       baslangic_usdt=75.0)
    s.ok("E1 işlem=2", r.islem_sayisi == 2, str(r.islem_sayisi))
    s.ok("E1 son=75.0997", _yak(r.son_usdt, 75.0997), str(r.son_usdt))
    s.ok("E1 brut_kar=0.0997", _yak(r.brut_kar, 0.0997), str(r.brut_kar))
    s.ok("E1 ücret=0.0003", _yak(r.ucret_toplam, 0.0003), str(r.ucret_toplam))
    # look-ahead kanıtı: ilk mümkün bar (i=1) işLEM YOK (geçmiş yetersiz);
    # alım yalnızca i=2'de, yalnızca past[:2] (bar 0,1) kullanılarak gerçekleşir.
    s.ok("E1 equity[1]=75.0 (henüz işlem yok)", _yak(r.equity[1], 75.0), str(r.equity[1]))
    s.ok("E1 equity[2]=74.9999 (alım sonrası)", _yak(r.equity[2], 74.9999), str(r.equity[2]))

    # E2 — determinizm (aynı girdi → aynı çıktı)
    r2 = bt.backtest_et(kapanislar=k, zamanlar_ms=z, sinyal_fn=takvim,
                        baslangic_usdt=75.0)
    s.ok("E2 deterministik", _yak(r2.son_usdt, r.son_usdt)
         and r2.islem_sayisi == r.islem_sayisi)

    # E3 — ters senaryo: zarar + ücret (negatif PnL, yine kesin)
    k3 = [200.0, 200.0, 200.0, 100.0, 100.0]
    r3 = bt.backtest_et(kapanislar=k3, zamanlar_ms=z, sinyal_fn=takvim,
                        baslangic_usdt=75.0)
    s.ok("E3 son=74.8997", _yak(r3.son_usdt, 74.8997), str(r3.son_usdt))
    s.ok("E3 brut_kar=-0.1003", _yak(r3.brut_kar, -0.1003), str(r3.brut_kar))
    s.ok("E3 işlem=2", r3.islem_sayisi == 2)

    # E4 — walk-forward: iki bağımsız pencere, sızıntı yok.
    # Her 4-bar pencerede: idx1'de AL (p1), idx3'te SAT (p3). Bu yüzden
    # pencere1'de p1<p3 (kâr), pencere2'de p1>p3 (zarar) kurulur.
    k4 = [0.0, 0.0, 100.0, 100.0, 150.0, 200.0, 200.0, 200.0, 150.0, 100.0]
    z4 = list(range(len(k4)))
    sonuclar = bt.yuruyen_pencere(
        kapanislar=k4, zamanlar_ms=z4, sinyal_fn=takvim,
        egitim_boyu=2, test_boyu=4, adim=4)
    s.ok("E4 iki pencere", len(sonuclar) == 2, str(len(sonuclar)))
    s.ok("E4 pencere1 kârlı", sonuclar[0].brut_kar > 0, str(sonuclar[0].brut_kar))
    s.ok("E4 pencere2 zarar", sonuclar[1].brut_kar < 0, str(sonuclar[1].brut_kar))

    # E5 — kenar raporu: tutarlı pozitif → robust; düz → NO ROBUST EDGE
    rap1 = bt.kenar_raporu([sonuclar[0]])
    s.ok("E5 tek pencere robust değil", rap1["robust_kenar"] is False)
    # iki pozitif pencere yapay olarak: E1 sonucunu iki kez ver
    rap2 = bt.kenar_raporu([r, r])
    s.ok("E5 iki pozitif → robust", rap2["robust_kenar"] is True,
         str(rap2))
    # düz seri (işlem yok) → NO ROBUST EDGE
    def yatay(_pk, _pz):
        return 0
    rd = bt.backtest_et(kapanislar=[100.0] * 5, zamanlar_ms=list(range(5)),
                       sinyal_fn=yatay, baslangic_usdt=75.0)
    rap3 = bt.kenar_raporu([rd, rd])
    s.ok("E5 düz → NO ROBUST EDGE", rap3["robust_kenar"] is False
         and "NO ROBUST EDGE" in rap3["neden"], str(rap3))

    print(f"\nTOPLAM {s.toplam} · GEÇEN {s.gecen} · HATA {len(s.hatalar)}")
    return 1 if s.hatalar else 0


if __name__ == "__main__":
    raise SystemExit(main())
