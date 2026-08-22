"""Faz 6 — risk yöneticisi: kill-switch ve emir izin kuralları.

Kurallar `docs/PROJE_KURALLARI.md` §6.2 S4/S5'ten gelir; parametreler
`config/config.yaml` `faz6:` bölümündedir. Bu modül SAFTIR — ağa gitmez,
yalnızca verilen sayılarla karar verir; K6 testleri el hesabıyla doğrular.
"""

from __future__ import annotations

from typing import Any


def kill_switch_gerekli(giris_degeri: float, suanki_deger: float,
                        dusus_yuzde: float) -> bool:
    """Toplam değer, girişten itibaren `dusus_yuzde` kadar düştüyse True.

    Sınır DAHİL değildir: tam −%40 ilk ihmal anında tetiklenir (>= karşılaştırması
    yüzdesel hesapla yapılır; yuvarlama hatasında erken değil geç tetiklenir).
    """
    if giris_degeri <= 0:
        raise ValueError("giriş değeri pozitif olmalı")
    if dusus_yuzde <= 0 or dusus_yuzde >= 100:
        raise ValueError("düşüş yüzdesi (0,100) aralığında olmalı")
    dusus = (giris_degeri - suanki_deger) / giris_degeri * 100.0
    return bool(dusus >= dusus_yuzde)


def emir_izni(*, son_ay_islem: int, maks_islem_per_ay: int,
              emir_usdt: float, min_emir_usdt: float,
              min_miktar_borsa: float = 0.0,
              emir_miktar: float | None = None) -> tuple[bool, str]:
    """Emir kurulabilir mi? (True, sebep) döndürür. Sessiz red YOKTUR."""
    if son_ay_islem >= maks_islem_per_ay:
        return False, (f"aylık işlem limiti dolu "
                       f"({son_ay_islem}/{maks_islem_per_ay} — §6.2 S4)")
    if emir_usdt < min_emir_usdt:
        return False, (f"emir büyüklüğü minimum notional'ın altında "
                       f"({emir_usdt:.2f} < {min_emir_usdt:.2f} USDT)")
    if emir_miktar is not None and emir_miktar < min_miktar_borsa:
        return False, (f"emir miktarı borsa minimumunun altında "
                       f"({emir_miktar} < {min_miktar_borsa})")
    return True, "izni var"


def hedef_miktar(nakit_usdt: float, fiyat: float, ucret_orani: float,
                 hassasiyet: int) -> float:
    """Nakdin tamamıyla alınabilecek taban varlık miktarı (ücret düşülmüş,
    borsa hassasiyetine AŞAĞI yuvarlanmış). Yuvarlama her zaman güvenli
    yöndedir: fazla emir reddedilmesin diye asla yukarı yuvarlanmaz."""
    if fiyat <= 0:
        raise ValueError("fiyat pozitif olmalı")
    ham = nakit_usdt / (fiyat * (1.0 + ucret_orani))
    carpan = 10 ** hassasiyet
    return float(int(ham * carpan) / carpan)
