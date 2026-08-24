"""V2-E — Doğrulama & geriye-dönük test (backtest) motoru.

İlkeler (docs/PROJE_KURALLARI.md K6 — kesinlikle ÖN-GÖRÜM/look-ahead YOK):
  * Sinyal YALNIZCA geçmiş barlardan (strictly before current) hesaplanır.
  * Emir, sinyalin üretildiği barın KAPANIŞINDA gerçekleşir (bar içi
    bilgi sızıntısı yok).
  * Maliyet V2-B modeliyle uygulanır (komisyon + deterministik kayma).
  * Tüm sayaçlar deterministik; rastgelelik YOK → bilinen-cevap testi mümkün.

Bu modül borsaya GİTMEZ; yalnızca verilen seri + sinyal fonksiyonuyla
simülasyon yapar. Amaç "kâr bulmak" değil, varsa edge'i dürüstçe ölçmek —
NO ROBUST EDGE FOUND da geçerli bir sonuçtur.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from quant.v2 import maliyet as ml


AL = 1
SAT = -1
YOK = 0


@dataclass
class BacktestSonuc:
    islem_sayisi: int = 0
    baslangic_usdt: float = 0.0
    son_usdt: float = 0.0
    brut_kar: float = 0.0
    ucret_toplam: float = 0.0
    maks_dusuk_yuzde: float = 0.0
    equity: list[float] = field(default_factory=list)


def _maks_dusuk(equity: list[float]) -> float:
    if not equity:
        return 0.0
    tepe = equity[0]
    en_kotu = 0.0
    for v in equity:
        if v > tepe:
            tepe = v
        dus = (tepe - v) / tepe if tepe > 0 else 0.0
        if dus > en_kotu:
            en_kotu = dus
    return en_kotu * 100.0


def backtest_et(
    *,
    kapanislar: list[float],
    zamanlar_ms: list[int],
    sinyal_fn,
    baslangic_usdt: float = 75.0,
    miktar_fn=None,
    ucret_yuzde: float = 0.1,
    kayma_yuzde: float = 0.0,
    baslangic_pozisyon: int = 0,
) -> BacktestSonuc:
    """Tek pencerede geriye-dönük test (no look-ahead).

    sinyal_fn(gecmis_kapanislar, gecmis_zamanlar_ms) -> int | None
        Dönen: AL(1)/SAT(-1)/YOK(0) hedef pozisyon; None = "mevcut pozisyonu koru".
        Fonksiyon YALNIZCA kendisine verilen geçmiş dizilere bakabilir.
    miktar_fn(fiyat) -> float: her emirde kullanılacak taban miktar (deterministik).
        Verilmezse sabit 0.001 kullanılır.
    """
    n = len(kapanislar)
    if n < 2 or len(zamanlar_ms) != n:
        raise ValueError("kapanislar/zamanlar_ms en az 2 ve eşit uzunlukta olmalı")
    if miktar_fn is None:
        miktar_fn = lambda _f: 0.001

    nakit = float(baslangic_usdt)
    btc = 0.0
    pos = int(baslangic_pozisyon)
    islem = 0
    ucret_toplam = 0.0
    equity: list[float] = [baslangic_usdt]

    for i in range(1, n):
        fiyat = float(kapanislar[i])
        gecmis_k = kapanislar[:i]
        gecmis_z = zamanlar_ms[:i]
        hedef = sinyal_fn(gecmis_k, gecmis_z)
        if hedef is None:
            hedef = pos
        hedef = int(hedef)
        if hedef != pos:
            miktar = float(miktar_fn(fiyat))
            if hedef == AL:  # pozisyona gir (AL)
                mal = ml.hesapla_piyasa_maliyeti(
                    "AL", miktar, fiyat, ucret_yuzde=ucret_yuzde,
                    kayma_yuzde=kayma_yuzde, dolum_yuzde=1.0)
                nakit += mal.nakit_etkisi  # negatif
                btc += miktar
                ucret_toplam += mal.ucret
            else:  # pozisyondan çık (SAT)
                mal = ml.hesapla_piyasa_maliyeti(
                    "SAT", miktar, fiyat, ucret_yuzde=ucret_yuzde,
                    kayma_yuzde=kayma_yuzde, dolum_yuzde=1.0)
                nakit += mal.nakit_etkisi  # pozitif
                btc -= miktar
                ucret_toplam += mal.ucret
            islem += 1
            pos = hedef
        equity.append(nakit + btc * fiyat)

    son = nakit + btc * float(kapanislar[-1])
    return BacktestSonuc(
        islem_sayisi=islem,
        baslangic_usdt=float(baslangic_usdt),
        son_usdt=son,
        brut_kar=son - baslangic_usdt,
        ucret_toplam=ucret_toplam,
        maks_dusuk_yuzde=_maks_dusuk(equity),
        equity=equity,
    )


def yuruyen_pencere(
    *,
    kapanislar: list[float],
    zamanlar_ms: list[int],
    sinyal_fn,
    egitim_boyu: int,
    test_boyu: int,
    adim: int | None = None,
    **kwargs,
) -> list[BacktestSonuc]:
    """Walk-forward: eğitim+test pencerelerini kaydırarak OOS sonuçları döndürür.

    Her test penceresi YALNIZCA kendi geçmişiyle çalıştırılır (eğitim verisi
    teste SIZDIRILMAZ — sinyal_fn her çağrıda yalnızca o pencerenin geçmişini
    görür). Döndürülen liste her bir OOS test sonucudur.
    """
    n = len(kapanislar)
    if egitim_boyu < 2 or test_boyu < 1:
        raise ValueError("egitim_boyu>=2 ve test_boyu>=1 olmalı")
    adim = adim or test_boyu
    sonuclar: list[BacktestSonuc] = []
    bas = egitim_boyu
    while bas + test_boyu <= n:
        tk = kapanislar[bas:bas + test_boyu]
        tz = zamanlar_ms[bas:bas + test_boyu]
        sonuc = backtest_et(kapanislar=tk, zamanlar_ms=tz,
                            sinyal_fn=sinyal_fn, **kwargs)
        sonuclar.append(sonuc)
        bas += adim
    return sonuclar


def kenar_raporu(sonuclar: list[BacktestSonuc],
                 min_pencere: int = 2,
                 min_oos_getiri_yuzde: float = 0.0) -> dict:
    """OOS sonuçlarından dürüst kenar raporu.

    'robust_kenar' yalnızca şu koşullarda True:
      * en az `min_pencere` pencere var,
      * medyan OOS getiri (ücret sonrası) > min_oos_getiri_yuzde,
      * pencerelerin çoğu pozitif (tutarlılık).
    Aksi halde 'NO ROBUST EDGE FOUND' geçerli bir sonuçtur (sahte edge yok).
    """
    if not sonuclar:
        return {"robust_kenar": False, "neden": "pencere yok",
                "oos_getiri_yuzde": [], "medyan_yuzde": 0.0}
    getiriler = [(s.son_usdt - s.baslangic_usdt) / s.baslangic_usdt * 100.0
                 if s.baslangic_usdt else 0.0 for s in sonuclar]
    pozitif = sum(1 for g in getiriler if g > 0)
    sirali = sorted(getiriler)
    medyan = sirali[len(sirali) // 2] if sirali else 0.0
    robust = (len(sonuclar) >= min_pencere
              and medyan > min_oos_getiri_yuzde
              and pozitif >= (len(sonuclar) + 1) // 2)
    return {
        "robust_kenar": robust,
        "neden": ("kenar tutarlı ve ücret sonrası pozitif"
                  if robust else "NO ROBUST EDGE FOUND"),
        "oos_getiri_yuzde": getiriler,
        "medyan_yuzde": medyan,
        "pozitif_pencere": pozitif,
        "toplam_pencere": len(sonuclar),
    }
