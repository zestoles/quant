"""V2-B — Gerçekçi emir maliyet/fill modeli (deterministik, bilinen-cevap).

Tasarım ilkeleri (docs/PROJE_KURALLARI.md K6):
  * RASTGELELIK YOK — kayma (slippage) deterministik uygulanır; sonuçlar
    bilinen-cevap testleriyle tam doğrulanabilir.
  * Kısmi dolum (partial fill) birinci sınıf vatandaş: `dolum_yuzde` ile
    modellenir; bu, V2-A mutabakatının kısmi dolumları doğru toplamasını sağlar.
  * Bu modül YALNIZCA maliyeti hesaplar; asla emir göndermez (canlı AI sınırı).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MaliyetSonucu:
    yon: str
    miktar: float
    dolum_yuzde: float
    dolum_miktar: float
    etkin_fiyat: float
    brut_deger: float
    ucret: float
    kayma_deger: float
    nakit_etkisi: float  # imzalı: BUY negatif (nakit azalır), SAT pozitif
    borsa_ucreti: float = 0.0  # borsanın döndürdüğü gerçek ücret (canlı dolumda)

    @property
    def toplam_maliyet(self) -> float:
        """Pozisyon için ödenen/alinan mutlak nakit (pozitif)."""
        return abs(self.nakit_etkisi)


def hesapla_piyasa_maliyeti(
    yon: str,
    miktar: float,
    fiyat: float,
    *,
    ucret_yuzde: float = 0.1,
    kayma_yuzde: float = 0.0,
    dolum_yuzde: float = 1.0,
) -> MaliyetSonucu:
    """Piyasa emri maliyetini deterministik olarak hesapla.

    Args:
        yon: "AL" veya "SAT".
        miktar: Emir büyüklüğü (base varlık).
        fiyat: Referans/ticker fiyatı.
        ucret_yuzde: Takas (taker) komisyonu yüzdesi (vars. 0.1).
        kayma_yuzde: Deterministik kayma yüzdesi (vars. 0). AL'da fiyat ARTAR,
            SAT'da AZALIR (yatırımcı aleyhine).
        dolum_yuzde: Kısmi dolum oranı 0..1 (vars. 1.0 = tam dolum).
    """
    if yon not in ("AL", "SAT"):
        raise ValueError(f"yon 'AL'/'SAT' olmalı, alındı: {yon!r}")
    if not 0.0 <= dolum_yuzde <= 1.0:
        raise ValueError(f"dolum_yuzde 0..1 arası olmalı, alındı: {dolum_yuzde}")
    if miktar < 0 or fiyat < 0 or ucret_yuzde < 0 or kayma_yuzde < 0:
        raise ValueError("miktar/fiyat/ucret_yuzde/kayma_yuzde negatif olamaz")

    dolum_miktar = miktar * dolum_yuzde
    yon_katsayi = 1.0 if yon == "AL" else -1.0
    etkin_fiyat = fiyat * (1.0 + yon_katsayi * kayma_yuzde / 100.0)
    brut_deger = dolum_miktar * etkin_fiyat
    ucret = brut_deger * ucret_yuzde / 100.0
    kayma_deger = dolum_miktar * (etkin_fiyat - fiyat)

    # Nakit etkisi: BUY → nakit çıkışı (negatif), SAT → nakit girişi (pozitif).
    if yon == "AL":
        nakit_etkisi = -(brut_deger + ucret)
    else:
        nakit_etkisi = +(brut_deger - ucret)

    return MaliyetSonucu(
        yon=yon,
        miktar=miktar,
        dolum_yuzde=dolum_yuzde,
        dolum_miktar=dolum_miktar,
        etkin_fiyat=etkin_fiyat,
        brut_deger=brut_deger,
        ucret=ucret,
        kayma_deger=kayma_deger,
        nakit_etkisi=nakit_etkisi,
    )


def dongu_maliyeti_yuzde(ucret_yuzde: float, kayma_yuzde: float = 0.0) -> float:
    """AL+SAT turunun toplam maliyet yüzdesi (komisyon ve kayma çift yönlü).

    Yaklaşım: her yönde ucret_yuzde komisyon + kayma_yuzde yayılımı.
    Örnek: (0.1, 0.0) -> 0.2%, (0.1, 0.05) -> 0.3%.
    """
    return 2.0 * ucret_yuzde + 2.0 * kayma_yuzde


def butce_askim_mi(harcama: float, kalan_butce: float, tolerans: float = 1e-9) -> bool:
    """Bir harcama kalan bütçeyi aşıyor mu? (deterministik risk yardımcısı)."""
    return harcama > kalan_butce + tolerans
