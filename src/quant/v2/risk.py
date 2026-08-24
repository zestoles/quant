"""V2-C — Sermaye & portföy risk katmanı (tek deterministik RiskCore).

LIVE AI BOUNDARY: Bu modül, canlıya emir göndermeden önce GEÇİLMESİ ZORUNLU
tek kapıdır. Hiçbir ajan/LLM bu kararı geçiştiremez; tüm girdiler sayısal ve
deterministiktir (K6 — rastgelelik yok, bilinen-cevap testleriyle doğrulanır).
Modül ağa GİTMEZ, yalnızca kendisine verilen sayılarla karar verir.

Tutarlılık: Matematik, mevcut `quant.faz6.risk_yoneticisi` ile aynı sonucu verir;
V2-C bu mantığı TEK bir denetim noktasına (RiskCore) toplar.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RiskKarar:
    izin: bool
    sebep: str
    tur: str = "OK"  # KILL | KAP | MIN | OK


def kill_switch_gerekli(giris_degeri: float, suanki_deger: float,
                        dusus_yuzde: float) -> bool:
    """Toplam değer girişten itibaren `dusus_yuzde` kadar düştüyse True.

    Sınır DAHİL: tam −%40 ilk ihmal anında tetiklenir (>=; yuvarlamada
    geç değil erken tetiklenir — güvenli taraf).
    """
    if giris_degeri <= 0:
        raise ValueError("giriş değeri pozitif olmalı")
    if dusus_yuzde <= 0 or dusus_yuzde >= 100:
        raise ValueError("düşüş yüzdesi (0,100) aralığında olmalı")
    dusus = (giris_degeri - suanki_deger) / giris_degeri * 100.0
    return bool(dusus >= dusus_yuzde)


def aylik_islem_hakki(son_ay_islem: int, maks_islem_per_ay: int) -> RiskKarar:
    if son_ay_islem >= maks_islem_per_ay:
        return RiskKarar(
            False,
            f"aylık işlem limiti dolu ({son_ay_islem}/{maks_islem_per_ay} — §6.2 S4)",
            "KAP")
    return RiskKarar(True, "aylık işlem hakkı var", "OK")


def emir_izni(*, emir_usdt: float, min_emir_usdt: float,
              emir_miktar: float | None = None,
              min_miktar_borsa: float = 0.0) -> RiskKarar:
    if emir_usdt < min_emir_usdt:
        return RiskKarar(
            False,
            f"emir büyüklüğü minimum notional'ın altında "
            f"({emir_usdt:.2f} < {min_emir_usdt:.2f} USDT)",
            "MIN")
    if emir_miktar is not None and emir_miktar < min_miktar_borsa:
        return RiskKarar(
            False,
            f"emir miktarı borsa minimumunun altında "
            f"({emir_miktar} < {min_miktar_borsa})",
            "MIN")
    return RiskKarar(True, "izni var", "OK")


def pozisyon_boyutu(calisma_usdt: float, risk_yuzde: float, fiyat: float,
                    min_notional: float, hassasiyet: int,
                    min_miktar: float = 0.0) -> float:
    """Kullanılabilir sermayenin `risk_yuzde`'siyle alınabilecek taban miktar.

    Garantiler (spot, kaldıraç YOK):
      * maliyet = miktar * fiyat <= calisma_usdt * risk_yuzde/100 (bütçe aşılmaz).
      * min_notional'a uyumlu (gerekiyorsa sıfır döner — emir kurulmaz).
      * borsa hassasiyetine AŞAĞI yuvarlanır (fazla emir reddedilmesin).
    """
    if fiyat <= 0:
        raise ValueError("fiyat pozitif olmalı")
    if not 0.0 < risk_yuzde <= 100.0:
        raise ValueError("risk_yuzde (0,100] aralığında olmalı")
    butce = calisma_usdt * risk_yuzde / 100.0
    if butce < min_notional:
        return 0.0  # bütçe yetersiz → pozisyon SIFIR (fail-safe, emir yok)
    ham = butce / fiyat
    carpan = 10 ** hassasiyet
    miktar = float(int(ham * carpan)) / carpan
    if miktar < min_miktar:
        return 0.0
    return miktar


class RiskCore:
    """Tek denetim noktası: 42 bu sınıfı kullanır; ajanlar bypass edemez."""

    def __init__(self, *, maks_islem_per_ay: int, kill_switch_dusus_yuzde: float,
                 min_emir_usdt: float, islem_ucreti_yuzde: float = 0.1,
                 risk_yuzde: float = 100.0) -> None:
        self.maks_islem_per_ay = maks_islem_per_ay
        self.kill_switch_dusus_yuzde = kill_switch_dusus_yuzde
        self.min_emir_usdt = min_emir_usdt
        self.islem_ucreti_yuzde = islem_ucreti_yuzde
        self.risk_yuzde = risk_yuzde

    def kill_switch(self, giris_degeri: float, suanki_deger: float) -> bool:
        return kill_switch_gerekli(giris_degeri, suanki_deger,
                                   self.kill_switch_dusus_yuzde)

    def aylik_kap(self, son_ay_islem: int) -> RiskKarar:
        return aylik_islem_hakki(son_ay_islem, self.maks_islem_per_ay)

    def izin(self, *, emir_usdt: float, emir_miktar: float | None = None,
             min_miktar_borsa: float = 0.0) -> RiskKarar:
        return emir_izni(emir_usdt=emir_usdt,
                         min_emir_usdt=self.min_emir_usdt,
                         emir_miktar=emir_miktar,
                         min_miktar_borsa=min_miktar_borsa)

    def boyut(self, calisma_usdt: float, fiyat: float, min_notional: float,
              hassasiyet: int, min_miktar: float = 0.0) -> float:
        return pozisyon_boyutu(calisma_usdt, self.risk_yuzde, fiyat,
                               min_notional, hassasiyet, min_miktar)
