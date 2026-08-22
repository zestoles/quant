"""Faz 5 izleme paneli — TEK SAYFA, kendi kendine yeten HTML.

İçerik: güncel kâğıt ticaret durumu (K8 kıyaslı), tam geçmiş simülasyonu
sonuçları, §3.9 funding ölçümü kararı, son olaylar. Tarayıcıda açılır;
harici bağımlılık YOKTUR (inline SVG).

Üretim: scripts/36_gunluk_bakim.py zincirinden çağrılabilir ya da tek başına:
    .venv\\Scripts\\python.exe scripts\\38_faz5_panel.py
Çıktı: reports/faz5_panel.html
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone

import numpy as np

from quant import config as konfig
from quant.arastirma import veri_erisimi
from quant.faz5 import motor


def _utc_iso(ms: int | None) -> str:
    if ms is None:
        return "-"
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def _svg(equity: np.ndarray, genislik: int = 560, yukseklik: int = 90,
         renk: str = "#2563eb") -> str:
    if len(equity) < 2 or not np.all(np.isfinite(equity)) or equity.max() <= 0:
        return "<svg width='%d' height='%d'></svg>" % (genislik, yukseklik)
    d = (equity - equity.min()) / max(equity.max() - equity.min(), 1e-12)
    x = np.linspace(0, genislik, len(d))
    noktalar = " ".join(f"{x:.1f},{yukseklik - 4 - v * (yukseklik - 8):.1f}"
                        for v, x in zip(d, x))
    return (f"<svg width='{genislik}' height='{yukseklik}'>"
            f"<polyline points='{noktalar}' fill='none' stroke='{renk}' "
            f"stroke-width='1.6'/></svg>")


def main() -> int:
    cfg = konfig.yukle()
    f5 = cfg["faz5"]
    ucret = float(f5["taker_ucret_orani"])
    sermaye = float(f5["sanal_sermaye_usdt"])
    olcum = cfg.yol("olcumler")
    portfoy_kok = olcum / "faz5" / "portfoy"

    # --- 1. Güncel durum + tur eğrileri (belirleyici yeniden oynatma) ---
    satirlar, egiler = [], []
    altut_getiri = {}
    for p in f5["portfoyler"]:
        seri = veri_erisimi.yukle(p["sembol"], p["zaman_dilimi"],
                                  kaynak=f5["kaynak"], piyasa=f5["piyasa"])
        baslangic_ms = int(datetime.strptime(f5["tur_baslangici_utc"], "%Y-%m-%d")
                           .replace(tzinfo=timezone.utc).timestamp() * 1000)
        maske = seri.zaman_ms >= baslangic_ms
        z = seri.zaman_ms[maske]
        d = motor.durum_oku(portfoy_kok / f"{p['ad']}.json") \
            or motor.yeni_durum(p["ad"], sermaye)
        wm = d.get("son_islenmis_zaman_ms")
        if wm:
            m = z > wm
            z2 = z[m]
            a = seri.acilis[maske][m]
            k = seri.kapanis[maske][m]
        else:
            a, k = seri.acilis[maske], seri.kapanis[maske]
            z2 = z
        if p["tip"] == "al_tut":
            karar = np.ones(len(z2))
        else:
            continue  # strateji eğrisi aşağıda ayrıca üretilir
        izi: list[float] = []
        motor.islem(dict(d), z2, a, k, karar, ucret, equity_izi=izi)
        g = (izi[-1] / sermaye - 1) * 100 if izi else 0.0
        anahtar = p["sembol"] + "|" + p["zaman_dilimi"]
        altut_getiri[anahtar] = g
        egiler.append((p["ad"], _svg(np.asarray(izi)), f"{g:+.2f}%"))

    for p in f5["portfoyler"]:
        if p["tip"] != "strateji":
            continue
        seri = veri_erisimi.yukle(p["sembol"], p["zaman_dilimi"])
        maske = seri.zaman_ms >= int(datetime.strptime(
            f5["tur_baslangici_utc"], "%Y-%m-%d").replace(
            tzinfo=timezone.utc).timestamp() * 1000)
        d = motor.durum_oku(portfoy_kok / f"{p['ad']}.json")
        if d is None:
            continue
        from quant.strateji.aileler import trend_takibi
        s = trend_takibi.varyant(p["varyant"])
        params = dict(p["parametreler"])
        karar_full = np.asarray(s.durum(seri, params))
        wm = d.get("son_islenmis_zaman_ms")
        z = seri.zaman_ms[maske]
        m = z > wm if wm else np.ones(len(z), dtype=bool)
        izi: list[float] = []
        motor.islem(dict(d), z[m], seri.acilis[maske][m],
                    seri.kapanis[maske][m], karar_full[maske][m],
                    ucret, equity_izi=izi)
        g = (izi[-1] / sermaye - 1) * 100 if izi else 0.0
        fark = g - altut_getiri.get(p["sembol"] + "|" + p["zaman_dilimi"], 0.0)
        renk = "#16a34a" if fark >= 0 else "#dc2626"
        egiler.append((p["ad"] + f" · al-tut'a göre {fark:+.1f} pp",
                       _svg(np.asarray(izi), renk=renk), f"{g:+.2f}%"))

    # --- 2. Tam geçmiş simülasyonu ---
    sim_yolu = olcum / "faz5" / "tam_gecmis_simulasyonu.json"
    sim_satirlar = []
    if sim_yolu.is_file():
        sim = json.loads(sim_yolu.read_text(encoding="utf-8"))["sonuclar"]
        for r in sim:
            fark = r.get("vs_altut_puan", "taban")
            sim_satirlar.append(
                f"<tr><td>{html.escape(r['etiket'])}</td><td>{r['getiri_yuzde']}%</td>"
                f"<td>{r['yillik_getiri_yuzde']}%</td><td>{r['maks_dusus_yuzde']}%</td>"
                f"<td>{r['islem_sayisi']}</td><td>{fark}</td></tr>")

    # --- 3. §3.9 funding kararı ---
    fun_yolu = olcum / "faz5" / "funding_tasima_olcumu.json"
    fun_bolum = "<p>Ölçüm bulunamadı.</p>"
    if fun_yolu.is_file():
        fun = json.loads(fun_yolu.read_text(encoding="utf-8"))["sonuclar"]
        tr = fun
        fun_bolum = "".join(
            f"<div class='kart'><b>{r['sembol']}</b> · yıllık %{r['yillik_net_yuzde']} · "
            f"E1 {r['E1_medyan_365g_yuzde']}% "
            f"({'✓' if r['esik_gecer']['E1_ge8'] else '✗'}) · "
            f"E2 {r['E2_enkotu_90g_yuzde']}% "
            f"({'✓' if r['esik_gecer']['E2_ge0'] else '✗'}) · "
            f"E3 {r['E3_degisim_per_ay']}/ay "
            f"({'✓' if r['esik_gecer']['E3_le4'] else '✗'})</div>"
            for r in tr)

    # --- 4. Son olaylar ---
    olaylar_html = ""
    olay_yolu = olcum / "faz5" / "olaylar.jsonl"
    if olay_yolu.is_file():
        kayitlar = list(json.loads(s) for s in
                        olay_yolu.read_text(encoding="utf-8").splitlines()
                        if s.strip())[-400:]
        emirler = [k for k in kayitlar if k.get("oturum_tur") == "emir"][-12:]
        ozetler = [k for k in kayitlar if k.get("oturum_tur") == "ozet"][-5:]
        emir_html = "".join(
            f"<tr><td>{_utc_iso(o.get('zaman_ms'))}</td><td>{html.escape(str(o.get('portfoy')))}</td>"
            f"<td>{o.get('yon')}</td><td>{o.get('fiyat')}</td>"
            f"<td>{o.get('ucret')}</td></tr>" for o in reversed(emirler))
        olaylar_html = ("<table class='tablo'><tr><th>zaman</th><th>portföy</th>"
                        "<th>yön</th><th>fiyat</th><th>ücret</th></tr>"
                        f"{emir_html}</table>"
                        "<h3>Son oturum özetleri</h3><ul>" +
                        "".join(f"<li>{_utc_iso(o.get('son_bar_ms'))} · "
                                f"{html.escape(str(o.get('portfoy')))} · "
                                f"equity={o.get('equity'):.2f}</li>"
                                for o in reversed(ozetler)) + "</ul>")

    egi_html = "".join(
        f"<div class='kart'><div class='bas'>{html.escape(ad)} "
        f"<span class='sag'>{deg}</span></div>{svg}</div>"
        for ad, svg, deg in egiler)

    sim_html = ("<p>Tam geçmiş simülasyonu henüz koşulmadı.</p>"
                if not sim_satirlar else
                "<table class='tablo'><tr><th>portföy</th><th>getiri</th>"
                "<th>yıllık</th><th>maksDD</th><th>işlem</th><th>vs al-tut</th></tr>"
                + "".join(sim_satirlar) + "</table>"
                "<p class='not'>Slipaj yoktur — iyimser üst sınır. "
                "Tam geçmiş sonuçlar Faz 3 eşiklerinden BAĞIMSIZDIR; "
                "tek-blok yoğunluğu ölçülmeden yorumlanmaz.</p>")

    su_an = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    dokuman = f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8">
<title>Faz 5 İzleme Paneli</title>
<style>
 body{{font-family:Segoe UI,system-ui,sans-serif;max-width:900px;margin:24px auto;
      color:#111;padding:0 12px;background:#fafafa}}
 h1{{font-size:1.4em}} h2{{font-size:1.1em;border-bottom:2px solid #ddd;padding-bottom:4px}}
 .kart{{background:#fff;border:1px solid #e5e5e5;border-radius:8px;
       padding:10px 14px;margin:10px 0}}
 .bas{{font-weight:600;margin-bottom:6px}} .sag{{float:right;color:#555}}
 .tablo{{border-collapse:collapse;width:100%;font-size:.92em;background:#fff}}
 .tablo td,.tablo th{{border:1px solid #e5e5e5;padding:4px 8px;text-align:right}}
 .tablo th:first-child,.tablo td:first-child{{text-align:left}}
 .not{{color:#666;font-size:.85em}} .ust{{color:#444;font-size:.9em}}
</style></head><body>
<h1>Faz 5 İzleme Paneli <span class="ust">· {su_an} UTC · SANAL PARA</span></h1>
<p class="ust">Karar kaydı §3.8/§3.9 · repo kilidi §6.1 geçerli ·
eşikler sonuçtan önce sabitlenmiştir (K9).</p>

<h2>Kâğıt ticaret turu ({html.escape(str(f5['tur_baslangici_utc']))}'den beri)</h2>
{egi_html}

<h2>Tam geçmiş simülasyonu (2017→bugün, sabit noktalar)</h2>
{sim_html}

<h2>§3.9 Funding harvesting kararı</h2>
{fun_bolum}
<p class="not">E2 başarısızsa aile KAPANIR — eşikten küçük farklar
gevşetme gerekçesi değildir (K9).</p>

<h2>Son emirler ve oturumlar</h2>
{olaylar_html}
</body></html>"""

    cikti = cfg.yol("raporlar") / "faz5_panel.html"
    from quant.provenance import atomik_yaz
    atomik_yaz(cikti, dokuman.encode("utf-8"))
    print(f"Panel yazıldı: {cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
