"""V2-I — Uyarı yöneticisi (öncelik + soğutma/tekrar azaltma). Deterministik.

Aynı kodla kısa sürede ardışık uyarıları SOĞUTMA penceresinde bastırır
(deterministik; simdi_sn girdi olarak verilir). Kritik (oncelik>=2) uyarılar
soğutmaya TABİ KİLDETMEZ — her zaman geçer.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _Kayit:
    son_sn: float
    sayi: int


class UyariYonetici:
    def __init__(self, sogutma_sn: float = 300.0) -> None:
        self.sogutma_sn = float(sogutma_sn)
        self._son: dict[str, _Kayit] = {}

    def gonder(self, kod: str, mesaj: str, simdi_sn: float,
               oncelik: int = 1) -> bool:
        """Uyarıyı gönderir mi? (True=gönder, False=bastırıldı).

        Kritik (oncelik >= 2) her zaman gönderilir.
        """
        simdi = float(simdi_sn)
        onceki = self._son.get(kod)
        if oncelik >= 2:
            self._son[kod] = _Kayit(son_sn=simdi, sayi=(onceki.sayi + 1 if onceki else 1))
            return True
        if onceki is not None and (simdi - onceki.son_sn) < self.sogutma_sn:
            return False  # soğutma içinde → bastır
        self._son[kod] = _Kayit(son_sn=simdi, sayi=(onceki.sayi + 1 if onceki else 1))
        return True

    def sayi(self, kod: str) -> int:
        return self._son.get(kod, _Kayit(0.0, 0)).sayi
