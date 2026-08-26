"""V2 — MALİYET HATASI DENETİMİ: momentum motoru işlem maliyeti kesmiyordu.

Bulgu
-----
`79_c6_adjudicate.ha_kosu` (C6 rezidüel VE C7 plain momentum hakemliklerinin
ikisini de üreten motor) turnover'ı şöyle hesaplıyor:

    donusum = abs(sum(w_yeni.get(s, 0) - w.get(s, 0) for s in ...))
                  ^^^^^^^^^^ toplamın MUTLAĞI

Ağırlıklar her zaman 1'e toplandığı için bu fark **her tam rebalansta 0**'dır:

    {A:.35, B:.35, C:.30} -> {D:.35, E:.35, F:.30}
    abs(sum(...)) = |1 - 1| = 0        -> kesilen maliyet %0
    sum(abs(...)) = 2.0                -> olması gereken %0.30

Doğrusu `sum(abs(...))`'dır. Sonuç: ~9 yıllık, haftalık rebalanslı backtest
boyunca toplam **%0.15** komisyon kesilmiş — yani yalnızca ilk giriş.

Neden fark edilmedi
-------------------
Hata ORANDA değil FORMÜLDE olduğu için maliyet duyarlılık analizi de boştu:
`cf` 10 katına çıkarıldığında sonuç bit değişmiyor. Yani kampanyanın
"breakeven >= 3.0x taban maliyet" iddiası, hiçbir bozulma gösteremeyecek bir
analizden çıkmıştı.

Etki
----
`ENGINE_B_PLAIN_MOMENTUM` "VALIDATED_FOR_SHADOW" statüsü, işlem maliyeti
FİİLEN kesilmemiş bir backtest'e dayanıyor. Sözleşmenin kendi red kriteri
(`breakeven < 2x`) doğru maliyetle uygulandığında motor REDDEDİLİR.

Carry motoru (`60_v2_kampanya2.carry_kosu2`) bu hatadan ETKİLENMEZ: o, durum
değişiminde `eq *= (1 - cf)` ile maliyeti doğrudan keser.

Bu script bulguyu deterministik olarak yeniden üretir. Hiçbir motora, kapıya
veya yapılandırmaya DOKUNMAZ — yalnızca ölçer ve raporlar.
"""

from __future__ import annotations

import importlib.util
import json
import os
from datetime import datetime, timezone

import numpy as np

KOK = r"C:\quant"
CIKTI = os.path.join(KOK, "measurements", "maliyet_hatasi_denetimi.json")
RAPOR = os.path.join(KOK, "reports", "maliyet_hatasi_denetimi.md")

REBAL, L, TOP_N, CAP_W = 7, 21, 3, 0.35
TABAN_CF = 0.15
CARPANLAR = (0.5, 1.0, 1.5, 2.0, 3.0)
SOZLESME_RED_BREAKEVEN = 2.0      # C7_CONTRACT_PLAIN.yaml: "breakeven < 2x"
KAMPANYA_IDDIASI = 3.0


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def hazirla():
    k79 = _mod(os.path.join(KOK, "scripts", "79_c6_adjudicate.py"), "k79m")
    k83 = _mod(os.path.join(KOK, "scripts", "83_c7_adjudicate.py"), "k83m")
    m74 = _mod(os.path.join(KOK, "scripts", "74_pit_universe.py"), "k74m")
    H = k83.k75_yukle(m74)
    tk = H["takvim"]
    S = [s for s, d in H["seriler"].items() if d["spot"] is not None]
    R = {s: k79.getiriler(H["seriler"][s]["spot"]) for s in S}
    n = len(tk)

    def aktif(t, s):
        d = H["seriler"][s]
        a, b = d["life"]
        return a <= tk[t] < b and np.isfinite(d["spot"][t])

    def gecmis(t, s):
        a, _ = H["seriler"][s]["life"]
        return max(0, min(t, int((tk[t] - a) // 86_400_000)))

    idx = np.zeros(n)
    for t in range(n):
        v = [R[s][t] for s in S if aktif(t, s)]
        if v:
            idx[t] = float(np.mean(v))
    return k79, H, S, R, n, aktif, gecmis, idx


def kosu(S, R, n, aktif, gecmis, idx, formul: str, cf: float):
    """`79.ha_kosu(kontrol=True)` ile BİREBİR aynı; tek değişken turnover formülü.

    Sadakat `dogrula()` ile kanıtlanır: `formul="orijinal"` çalıştırıldığında
    orijinal fonksiyonla aynı OOS CAGR çıkmalıdır.
    """
    eq, w, son, ucret = [1.0], {}, -10**9, 0.0
    for t in range(120, n):
        if t % REBAL == 0 and t - son >= REBAL:
            adaylar = []
            for s in S:
                if not aktif(t, s) or gecmis(t, s) < 180:
                    continue
                y, x = [], []
                for i in range(max(0, t - 90), t):
                    if aktif(i, s):
                        y.append(R[s][i])
                        x.append(idx[i])
                if len(y) < 30 or np.var(x) == 0:
                    continue
                adaylar.append((s, float(np.sum(
                    [R[s][i] for i in range(max(0, t - L), t) if aktif(i, s)]))))
            sec = [s for s, _ in sorted(adaylar, key=lambda z: z[1],
                                        reverse=True)[:TOP_N]]
            w_yeni, kalan = {}, 1.0
            for s in sec:
                wi = min(CAP_W, kalan)
                w_yeni[s] = wi
                kalan -= wi
            if formul == "orijinal":
                don = abs(sum(w_yeni.get(s, 0) - w.get(s, 0)
                              for s in set(w) | set(w_yeni)))
            else:
                don = sum(abs(w_yeni.get(s, 0) - w.get(s, 0))
                          for s in set(w) | set(w_yeni))
            uc = don * cf / 100.0
            ucret += uc * 100
            eq[-1] *= (1 - uc)
            w, son = w_yeni, t
        brut = sum(wi * R[s][t] for s, wi in w.items()
                   if np.isfinite(R[s][t]))
        eq.append(eq[-1] * (1 + brut))
    e = np.asarray(eq)
    r = np.diff(e) / e[:-1]
    oos = r[int(len(r) * 0.6):]
    cagr = (float(np.prod(1 + oos)) ** (365 / len(oos)) - 1) * 100
    return {"oos_cagr_pct": cagr, "toplam_ucret_pct": ucret}


def main() -> int:
    k79, H, S, R, n, aktif, gecmis, idx = hazirla()

    # --- 1) SADAKAT: yeniden yazım motoru birebir üretiyor mu? ------------
    #
    # Motor 2026-08-26'da DÜZELTİLDİ (79'daki turnover formülü). Bu yüzden
    # referans koşusu artık `duzeltilmis` formülle eşleşmelidir. Script her
    # iki formülü de dener ve hangisinin motorla eşleştiğini RAPORLAR; hiçbiri
    # eşleşmiyorsa sayı üretmez (K6: aracına güvenmeden ölçme).
    P = k79.ha_kosu(H, kontrol=True)
    r = P["r"]
    oos = r[int(len(r) * 0.6):]
    ref = (float(np.prod(1 + oos)) ** (365 / len(oos)) - 1) * 100
    farklar = {}
    for f_ in ("orijinal", "duzeltilmis"):
        farklar[f_] = abs(ref - kosu(S, R, n, aktif, gecmis, idx,
                                     f_, TABAN_CF)["oos_cagr_pct"])
    eslesen = min(farklar, key=farklar.get)
    fark = farklar[eslesen]
    if fark > 0.01:
        print(f"SADAKAT BASARISIZ: en yakin {eslesen} farki {fark:.6f} puan "
              "— sayı raporlanmaz")
        return 1
    print(f"motorun mevcut formulu: {eslesen} (fark {fark:.6f} puan)")

    # --- 2) maliyet duyarlılığı: ORİJİNAL formül (boş olmalı) ------------
    orijinal_duyarlilik = {}
    for m_ in CARPANLAR:
        o = kosu(S, R, n, aktif, gecmis, idx, "orijinal", TABAN_CF * m_)
        orijinal_duyarlilik[f"{m_}x"] = o
    cagr_kumesi = {round(v["oos_cagr_pct"], 6)
                   for v in orijinal_duyarlilik.values()}
    duyarlilik_bos = len(cagr_kumesi) == 1

    # --- 3) maliyet duyarlılığı: DÜZELTİLMİŞ formül ----------------------
    duzeltilmis = {}
    onceki, breakeven = None, None
    for m_ in CARPANLAR:
        d = kosu(S, R, n, aktif, gecmis, idx, "duzeltilmis", TABAN_CF * m_)
        duzeltilmis[f"{m_}x"] = d
        c = d["oos_cagr_pct"]
        if onceki and onceki[1] > 0 >= c:
            breakeven = onceki[0] + (m_ - onceki[0]) * onceki[1] / (onceki[1] - c)
        onceki = (m_, c)

    red = (breakeven is not None and breakeven < SOZLESME_RED_BREAKEVEN)
    out = {
        "uretim_utc": datetime.now(timezone.utc).isoformat(),
        "sadakat_farki_puan": fark,
        "motorun_mevcut_formulu": eslesen,
        "motor_duzeltildi": eslesen == "duzeltilmis",
        "orijinal_formul": "abs(sum(w_yeni - w_eski))",
        "dogru_formul": "sum(abs(w_yeni - w_eski))",
        "orijinal_maliyet_duyarliligi": orijinal_duyarlilik,
        "orijinal_duyarlilik_bos": duyarlilik_bos,
        "duzeltilmis_maliyet_duyarliligi": duzeltilmis,
        "gercek_breakeven_carpan": breakeven,
        "kampanya_iddiasi_breakeven": KAMPANYA_IDDIASI,
        "sozlesme_red_esigi": SOZLESME_RED_BREAKEVEN,
        "sozlesme_kendi_kriteriyle_RED": red,
        "etkilenen_motorlar": ["ENGINE_B_PLAIN_MOMENTUM (C7)",
                               "C6 rezidüel momentum (aynı ha_kosu)"],
        "etkilenmeyen": "carry (carry_kosu2 maliyeti doğrudan keser)",
    }
    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())

    L_ = ["# Maliyet hatası denetimi — momentum motoru komisyon kesmiyordu", "",
          f"**Üretim:** {out['uretim_utc']}", "",
          f"Sadakat farkı: **{fark:.6f}** puan (yeniden yazım orijinali birebir "
          "üretiyor; tek değişken turnover formülü)", "",
          "## Formül", "",
          "```python",
          "# motorda olan  (her tam rebalansta 0 verir, ağırlıklar 1'e toplanır)",
          "don = abs(sum(w_yeni.get(s,0) - w.get(s,0) for s in ...))",
          "# olması gereken",
          "don = sum(abs(w_yeni.get(s,0) - w.get(s,0)) for s in ...)",
          "```", "",
          "## Maliyet duyarlılığı — ORİJİNAL formül", "",
          "| çarpan | OOS CAGR | toplam ücret |", "|---|---|---|"]
    for k, v in orijinal_duyarlilik.items():
        L_.append(f"| {k} | %{v['oos_cagr_pct']:.2f} | %{v['toplam_ucret_pct']:.2f} |")
    L_ += ["", f"Tüm çarpanlarda sonuç **aynı** mı: **{duyarlilik_bos}** — "
           "aynıysa duyarlılık analizi hiçbir bozulma gösteremezdi, yani "
           f"\"breakeven >= {KAMPANYA_IDDIASI}x\" iddiası boştur.", "",
           "## Maliyet duyarlılığı — DÜZELTİLMİŞ formül", "",
           "| çarpan | OOS CAGR | toplam ücret |", "|---|---|---|"]
    for k, v in duzeltilmis.items():
        L_.append(f"| {k} | %{v['oos_cagr_pct']:.2f} | %{v['toplam_ucret_pct']:.2f} |")
    L_ += ["", f"**Gerçek breakeven: ~{breakeven:.2f}x** taban maliyet."
           if breakeven else "", "",
           f"Sözleşme red kriteri: `breakeven < {SOZLESME_RED_BREAKEVEN}x` -> "
           f"**{'REDDEDİLİR' if red else 'reddedilmez'}**", "",
           "## Kapsam", "",
           "* Etkilenen: C7 plain momentum ve C6 rezidüel momentum "
           "(ikisi de `ha_kosu`).",
           "* Etkilenmeyen: carry (`carry_kosu2` maliyeti durum değişiminde "
           "doğrudan keser)."]
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    open(RAPOR, "w", encoding="utf-8").write("\n".join(L_) + "\n")

    print(f"sadakat farki      : {fark:.6f} puan")
    print(f"orijinal duyarlilik BOS mu: {duyarlilik_bos}")
    print(f"gercek breakeven   : {breakeven:.2f}x "
          f"(kampanya iddiasi >={KAMPANYA_IDDIASI}x)")
    print(f"SOZLESME KENDI KRITERIYLE RED: {red}")
    print("rapor ->", RAPOR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
