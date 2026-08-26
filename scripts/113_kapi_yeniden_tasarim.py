"""V2 — KAPI YENİDEN TASARIMI: ön-kayıtlı, istatistiksel olarak türetilmiş.

Neden
-----
`112_gate_fizibilite.py` donmuş C7 kapısının pratikte geçilemez olduğunu
ölçtü: tarihsel OOS'ta 30 günlük pencerelerin yalnızca %1.8–%14'ü geçiyor ve
**beklemek durumu iyileştirmiyor, kötüleştiriyor**.

Kök hata: `max_model_vs_forward_deviation_pp` 30 günlük bir getiriyi
YILLIKLANDIRIP model tahminiyle karşılaştırıyor. 30 gün → yıl çarpanı ~12,
yani gürültü de 12 katına çıkıyor. Bir stratejinin "yıllık %23.5 seçim değeri"
tahmininden 30 günlük pencerede ±5 puan sapmaması, madeni paranın kenarına
düşmesini beklemekle aynı şey.

Karar (insan, 2026-08-26): kapı yeniden tasarlanacak.

Bu meşrudur çünkü **forward sonuç henüz YOK** (momentum 1 gün). Eşik, sonuç
görülmeden önce yeniden yazılıyor — K9'un yasakladığı şey sonucu görüp
gevşetmektir.

Tasarım ilkeleri
----------------
1. **Yıllıklandırma yok.** Ölçüt pencere-içidir.
2. **Eşik keyfi seçilmez, TÜRETİLİR.** Beceriksiz seçimin (rastgele top-3)
   Monte Carlo dağılımından, yanlış-pozitif oranı hedeflenen seviyede
   kalacak şekilde.
3. **Güç raporlanır.** Strateji tarihsel gibi davranırsa geçme olasılığı
   nedir? Geçilemeyen bir kapı işe yaramaz; geçilmesi kolay olan da.
4. **Pencere uzunluğu türetilir**, tahmin edilmez: yeterli güce ulaşan EN KISA
   pencere seçilir. "30 gün" bir varsayımdı; burada ölçülür.
5. Mekanik, donmuş motorla **birebir aynı** olmak zorundadır; bu dosya kendi
   koşusunu `79.ha_kosu` çıktısına karşı DOĞRULAR, sonra kullanır.

Çıktı: config/C9_GATE_MOMENTUM.yaml (yeni, ön-kayıtlı) + türetim kaydı.
Hiçbir mevcut kapıya DOKUNMAZ.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from datetime import datetime, timezone

import numpy as np

KOK = r"C:\quant"
GATE_YOL = os.path.join(KOK, "config", "C9_GATE_MOMENTUM.yaml")
TUREV = os.path.join(KOK, "measurements", "c9_gate_turetim.json")
RAPOR = os.path.join(KOK, "reports", "c9_kapi_tasarimi.md")

REBAL = 7
L = 21
TOP_N = 3
CAP_W = 0.35
CF = 0.15          # bacak başı tur maliyeti %
MC_SAYISI = 400    # null Monte Carlo tekrar sayısı
HEDEF_BOYUT = 0.05     # yanlış-pozitif üst sınırı (beceriksiz seçim geçmesin)
HEDEF_GUC = 0.70       # tarihsel gibi davranırsa geçme olasılığı alt sınırı


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def veri_hazirla():
    k79 = _mod(os.path.join(KOK, "scripts", "79_c6_adjudicate.py"), "k79r")
    k83 = _mod(os.path.join(KOK, "scripts", "83_c7_adjudicate.py"), "k83r")
    m74 = _mod(os.path.join(KOK, "scripts", "74_pit_universe.py"), "k74r")
    H = k83.k75_yukle(m74)
    tk = H["takvim"]
    S = [s for s, d in H["seriler"].items() if d["spot"] is not None]
    n = len(tk)
    R = np.zeros((len(S), n))
    AKTIF = np.zeros((len(S), n), dtype=bool)
    for i, s in enumerate(S):
        d = H["seriler"][s]
        r = k79.getiriler(d["spot"])
        R[i] = np.nan_to_num(np.asarray(r, dtype="float64"))
        a, b = d["life"]
        gec = np.asarray([a <= t < b for t in tk])
        AKTIF[i] = gec & np.isfinite(np.asarray(d["spot"], dtype="float64"))
    return k79, H, S, R, AKTIF, n


def agirliklar(k: int) -> np.ndarray:
    w, kalan = [], 1.0
    for _ in range(k):
        wi = min(CAP_W, kalan)
        w.append(wi)
        kalan -= wi
    return np.asarray(w)


def kosu(R, AKTIF, n, secim_fn, rng=None):
    """Donmuş mekanik: rebal 7, top_n 3, açgözlü tavan, %0.15/bacak turnover."""
    eq = [1.0]
    w_onceki: dict[int, float] = {}
    cf = 2 * CF / 100.0
    for t in range(120, n):
        if t % REBAL == 0:
            uygun = np.where(AKTIF[:, t])[0]
            if len(uygun) >= TOP_N:
                sec = secim_fn(t, uygun, rng)
                ww = agirliklar(len(sec))
                w_yeni = {int(i): float(x) for i, x in zip(sec, ww)}
            else:
                w_yeni = {}
            donusum = sum(abs(w_yeni.get(i, 0.0) - w_onceki.get(i, 0.0))
                          for i in set(w_yeni) | set(w_onceki))
            eq[-1] *= (1.0 - donusum * cf / 2.0)
            w_onceki = w_yeni
        brut = sum(wi * R[i, t] for i, wi in w_onceki.items())
        eq.append(eq[-1] * (1.0 + brut))
    e = np.asarray(eq)
    return np.diff(e) / e[:-1]


def secim_momentum(R):
    def f(t, uygun, rng):
        skor = R[uygun, max(0, t - L):t].sum(axis=1)
        return uygun[np.argsort(skor)[::-1][:TOP_N]]
    return f


def secim_rastgele(t, uygun, rng):
    return rng.choice(uygun, size=TOP_N, replace=False)


def ew_kosu(R, AKTIF, n):
    def f(t, uygun, rng):
        return uygun
    eq = [1.0]
    w_onceki: dict[int, float] = {}
    cf = 2 * CF / 100.0
    for t in range(120, n):
        if t % REBAL == 0:
            uygun = np.where(AKTIF[:, t])[0]
            w_yeni = ({int(i): 1.0 / len(uygun) for i in uygun}
                      if len(uygun) else {})
            donusum = sum(abs(w_yeni.get(i, 0.0) - w_onceki.get(i, 0.0))
                          for i in set(w_yeni) | set(w_onceki))
            eq[-1] *= (1.0 - donusum * cf / 2.0)
            w_onceki = w_yeni
        brut = sum(wi * R[i, t] for i, wi in w_onceki.items())
        eq.append(eq[-1] * (1.0 + brut))
    e = np.asarray(eq)
    return np.diff(e) / e[:-1]


def pencere_istatistigi(rk, re, W):
    """Pencere-içi seçim değeri (pp) ve kitap düşüşü (%). Yıllıklandırma YOK."""
    out = []
    for i in range(0, len(rk) - W):
        a = rk[i:i + W]
        b = re[i:i + W]
        eq = np.cumprod(1.0 + a)
        zirve = np.maximum.accumulate(eq)
        dd = float(np.max((zirve - eq) / zirve) * 100.0)
        secim = float((eq[-1] - np.prod(1.0 + b)) * 100.0)
        out.append((secim, dd))
    return np.asarray(out)
