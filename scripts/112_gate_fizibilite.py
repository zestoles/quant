"""V2 — KAPI FİZİBİLİTESİ: donmuş eşikler 30 günlük pencerede geçilebilir mi?

Neden bu çalışma
----------------
Kullanıcı "30 gün beklemek şart mı, daha kısa olmaz mı" diye sordu. Takvimi
kısaltmak **eşik gevşetmektir** ve K9 bunu yasaklar (sonuç görüldükten sonra
eşik değiştirilemez). Ama sorulacak daha önemli bir soru var:

    30 gün beklesek bile bu kapı GEÇİLEBİLİR mi?

Eğer donmuş eşikler tarihsel veride bile neredeyse hiç sağlanmıyorsa, beklemek
sonuç üretmez; o zaman mesele takvim değil, eşiklerin kendisidir — ve bu bir
İNSAN KARARIDIR (eşik gevşetmek değil, eşiğin uygulanabilirliğini raporlamak).

Yöntem
------
Donmuş motorun **kendi kodunu** (79.ha_kosu kontrol=True = PLAIN) ve pasif
kıyas basketini (79.ew_passive) OOS döneminde koşturur; ardından kayan
30 günlük pencerelerde kapının ölçülebilir eşiklerini uygular ve her eşiğin
geçme oranını raporlar.

Bu bir eşik değişikliği DEĞİLDİR; hiçbir yapılandırma dosyasına dokunmaz.
Yalnızca ölçer ve raporlar.
"""

from __future__ import annotations

import importlib.util
import json
import os
from datetime import datetime, timezone

import numpy as np
import yaml

KOK = r"C:\quant"
CIKTI = os.path.join(KOK, "measurements", "gate_fizibilite.json")
RAPOR = os.path.join(KOK, "reports", "gate_fizibilite.md")
GUN_MS = 86_400_000


def _mod(yol, ad):
    spec = importlib.util.spec_from_file_location(ad, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def yukle():
    k79 = _mod(os.path.join(KOK, "scripts", "79_c6_adjudicate.py"), "k79f")
    k83 = _mod(os.path.join(KOK, "scripts", "83_c7_adjudicate.py"), "k83f")
    m74 = _mod(os.path.join(KOK, "scripts", "74_pit_universe.py"), "k74f")
    H = k83.k75_yukle(m74)
    return k79, H


def pencere_analizi(gun_getiri_kitap, gun_getiri_ew, takvim,
                    pencere_gun: int, gate: dict, model_secim_yillik: float):
    """Kayan pencerelerde kapının ölçülebilir eşiklerini uygular."""
    t = gate["thresholds"]
    n = len(gun_getiri_kitap)
    sonuc = []
    for i in range(0, n - pencere_gun):
        rk = np.asarray(gun_getiri_kitap[i:i + pencere_gun], dtype="float64")
        re = np.asarray(gun_getiri_ew[i:i + pencere_gun], dtype="float64")
        if not (np.isfinite(rk).all() and np.isfinite(re).all()):
            continue
        eq = np.cumprod(1.0 + rk)
        zirve = np.maximum.accumulate(eq)
        dd = float(np.max((zirve - eq) / zirve) * 100.0)

        kitap_top = float(eq[-1] - 1.0)
        ew_top = float(np.prod(1.0 + re) - 1.0)
        secim = (kitap_top - ew_top) * 100.0                 # pencere içi pp
        yil_kat = 365.0 / pencere_gun
        secim_yillik = secim * yil_kat

        # Eşiğin iki olası okuması var; İKİSİ DE ölçülür, biri seçilmez:
        #  (a) YILLIKLANDIRILMIŞ — carry kapısının aynı eşiği açıkça böyle
        #      tanımlıyor ("|beklenen - gerceklesen YILLIK carry| puan").
        #  (b) PENCERE-İÇİ — modelin o pencere için beklediği getiri ile
        #      gerçekleşen pencere getirisi.
        sapma = abs(model_secim_yillik - secim_yillik)
        model_pencere_pp = model_secim_yillik / yil_kat
        sapma_pencere = abs(model_pencere_pp - secim)
        sonuc.append({
            "i": i,
            "secim_pencere_pp": secim,
            "secim_yillik_pp": secim_yillik,
            "kitap_pencere_pct": kitap_top * 100.0,
            "ew_pencere_pct": ew_top * 100.0,
            "dd_pct": dd,
            "model_sapma_pp": sapma,
            "model_sapma_pencere_pp": sapma_pencere,
            "gecer_secim_pozitif": secim > 0,
            "gecer_dd": dd <= t["max_forward_drawdown_pct"],
            "gecer_benchmark_floor": kitap_top >= t.get(
                "benchmark_relative_floor", 0.8) * ew_top,
            "gecer_model_sapma": sapma <= t["max_model_vs_forward_deviation_pp"],
            "gecer_model_sapma_pencere":
                sapma_pencere <= t["max_model_vs_forward_deviation_pp"],
        })
    return sonuc


def main() -> int:
    gate = yaml.safe_load(open(os.path.join(KOK, "config",
                                            "C7_GATE_PLAIN.yaml"),
                               encoding="utf-8"))
    c7 = json.load(open(os.path.join(KOK, "measurements", "campaign7.json"),
                        encoding="utf-8"))
    model_plain = c7["PLAIN"]["oos_cagr_pct"]
    model_ew = c7["EW_PASSIVE"]["oos_cagr_pct"]
    model_secim_yillik = model_plain - model_ew

    k79, H = yukle()
    PLAIN = k79.ha_kosu(H, kontrol=True)
    EW = k79.ew_passive(H)
    rk, re = list(PLAIN["r"]), list(EW["r"])
    n = min(len(rk), len(re))
    rk, re = rk[:n], re[:n]

    # OOS dilimi: hakemlikle aynı bölme (%60 eğitim / %40 OOS)
    split = int(n * 0.6)
    rk_oos, re_oos = rk[split:], re[split:]

    out = {
        "uretim_utc": datetime.now(timezone.utc).isoformat(),
        "model_beklenen_secim_yillik_pp": model_secim_yillik,
        "model_plain_oos_cagr_pct": model_plain,
        "model_ew_oos_cagr_pct": model_ew,
        "oos_gun": len(rk_oos),
        "esikler": gate["thresholds"],
        "pencereler": {},
        "not": ("Eşik DEĞİŞTİRİLMEDİ; yalnızca donmuş eşiklerin tarihsel OOS "
                "verisinde ne sıklıkla sağlandığı ölçüldü."),
    }

    for pencere in (14, 30, 60, 90, 180):
        if len(rk_oos) <= pencere + 1:
            continue
        an = pencere_analizi(rk_oos, re_oos, None, pencere, gate,
                             model_secim_yillik)
        if not an:
            continue
        k = len(an)

        def oran(alan):
            return round(sum(1 for a in an if a[alan]) / k * 100.0, 1)

        hepsi = sum(1 for a in an
                    if a["gecer_secim_pozitif"] and a["gecer_dd"]
                    and a["gecer_benchmark_floor"] and a["gecer_model_sapma"])
        hepsi_pencere = sum(1 for a in an
                            if a["gecer_secim_pozitif"] and a["gecer_dd"]
                            and a["gecer_benchmark_floor"]
                            and a["gecer_model_sapma_pencere"])
        out["pencereler"][str(pencere)] = {
            "pencere_sayisi": k,
            "gecme_orani_pct": {
                "secim>0": oran("gecer_secim_pozitif"),
                "dd<=esik": oran("gecer_dd"),
                "benchmark_floor": oran("gecer_benchmark_floor"),
                "model_sapma<=5pp_YILLIK": oran("gecer_model_sapma"),
                "model_sapma<=5pp_PENCERE": oran("gecer_model_sapma_pencere"),
                "HEPSI_BIRDEN_yillik_okuma": round(hepsi / k * 100.0, 1),
                "HEPSI_BIRDEN_pencere_okuma": round(
                    hepsi_pencere / k * 100.0, 1),
            },
            "secim_yillik_pp": {
                "medyan": round(float(np.median(
                    [a["secim_yillik_pp"] for a in an])), 1),
                "p10": round(float(np.percentile(
                    [a["secim_yillik_pp"] for a in an], 10)), 1),
                "p90": round(float(np.percentile(
                    [a["secim_yillik_pp"] for a in an], 90)), 1),
            },
            "model_sapma_pp_medyan": round(float(np.median(
                [a["model_sapma_pp"] for a in an])), 1),
        }

    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())

    # --- insan okuyacak rapor ---------------------------------------------
    L = ["# Kapı fizibilitesi — donmuş eşikler geçilebilir mi?", "",
         f"**Üretim:** {out['uretim_utc']} · **OOS gün:** {out['oos_gun']}", "",
         "Eşikler DEĞİŞTİRİLMEDİ. Bu çalışma yalnızca donmuş eşiklerin",
         "tarihsel OOS verisinde ne sıklıkla sağlandığını ölçer.", "",
         f"Model beklentisi (donmuş): PLAIN %{model_plain:.1f} − "
         f"EW %{model_ew:.1f} = **{model_secim_yillik:.1f} pp/yıl** seçim değeri",
         "",
         "| Pencere | n | seçim>0 | DD | benchmark | sapma≤5pp (yıllık) | sapma≤5pp (pencere) | **HEPSİ (yıllık)** | **HEPSİ (pencere)** |",
         "|---|---|---|---|---|---|---|---|---|"]
    for p, v in out["pencereler"].items():
        g = v["gecme_orani_pct"]
        L.append(f"| {p} gün | {v['pencere_sayisi']} | %{g['secim>0']} | "
                 f"%{g['dd<=esik']} | %{g['benchmark_floor']} | "
                 f"%{g['model_sapma<=5pp_YILLIK']} | "
                 f"%{g['model_sapma<=5pp_PENCERE']} | "
                 f"**%{g['HEPSI_BIRDEN_yillik_okuma']}** | "
                 f"**%{g['HEPSI_BIRDEN_pencere_okuma']}** |")
    L += ["", "## Seçim değeri dağılımı (yıllıklandırılmış pp)", "",
          "| Pencere | p10 | medyan | p90 | model sapma medyanı |",
          "|---|---|---|---|---|"]
    for p, v in out["pencereler"].items():
        s = v["secim_yillik_pp"]
        L.append(f"| {p} gün | {s['p10']} | {s['medyan']} | {s['p90']} | "
                 f"{v['model_sapma_pp_medyan']} |")
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    open(RAPOR, "w", encoding="utf-8").write("\n".join(L) + "\n")

    print(f"model beklenen secim: {model_secim_yillik:.1f} pp/yil")
    for p, v in out["pencereler"].items():
        g = v["gecme_orani_pct"]
        print(f"  {p:>3}g: HEPSI yillik-okuma %{g['HEPSI_BIRDEN_yillik_okuma']:<5} "
              f"| HEPSI pencere-okuma %{g['HEPSI_BIRDEN_pencere_okuma']:<5} "
              f"| secim>0 %{g['secim>0']:<5} dd %{g['dd<=esik']:<5} "
              f"sapma(y) %{g['model_sapma<=5pp_YILLIK']} "
              f"sapma(p) %{g['model_sapma<=5pp_PENCERE']}")
    print("rapor ->", RAPOR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
