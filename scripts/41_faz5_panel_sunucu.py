"""Faz 5 CANLI izleme sunucusu — localhost paneli.

Ölçüm dosyalarını DOĞRUDAN okur; harici paket yoktur (yalnızca standart
kütüphane + mevcut quant modülleri). Sunucu YALNIZCA OKUR.

Uçlar:
  GET /                  → panel (HTML+CSS+JS gömülü)
  GET /api/ozet          → portföy durumu, makine/sonda durumu, tazelik
  GET /api/egri?ad=...   → tur equity serisi (baştan oynatma + tutarlılık denetimi)
  GET /api/olaylar       → son emirler + oturum özetleri
  GET /api/sim           → tam geçmiş simülasyonu (varsa)
  GET /api/funding       → §3.9 ölçümü (varsa)

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\41_faz5_panel_sunucu.py
    veya masaüstündeki "Faz 5 Panel" kısayolu (panel_baslat.vbs).
Durdurma: Ctrl+C (pythonw ile çalışıyorsa süreçten düşürmek yeterli).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from quant import config as konfig
from quant import kayit
from quant.arastirma import veri_erisimi
from quant.faz5 import motor

CACHE: dict[str, tuple[float, object]] = {}
CACHE_TTL = 60.0          # saniye — parquet okumalarını yumuşatır
MAKS_KAYIT_YASI_DK = 90


def _utc_iso(ms: int | None) -> str | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def _onbellekten(anahtar: str):
    kayit_ = CACHE.get(anahtar)
    if kayit_ and time.time() - kayit_[0] < CACHE_TTL:
        return kayit_[1]
    return None


def _onbellege(anahtar: str, deger) -> None:
    CACHE[anahtar] = (time.time(), deger)


# ---------------------------------------------------------------------------
#  Veri üreticileri
# ---------------------------------------------------------------------------

def _tur_egrisi(cfg, p_cfg: dict) -> dict:
    """Tur başlangıcından itibaren equity serisi (belirleyici yeniden oynatma).

    Kayıtlı durumdaki su izi KULLANILMAZ: motor deterministik olduğu için
    baştan oynatmanın sonu kayıtlı `son_equity` ile birebir uyuşmalıdır —
    uyuşmazsa panel bunu `tutarli` bayrağıyla bildirir (bedava sağlık kontrolü).
    """
    onb = _onbellekten(f"egri:{p_cfg['ad']}")
    if onb is not None:
        return onb

    from quant.strateji.aileler import trend_takibi
    f5 = cfg["faz5"]
    ucret = float(f5["taker_ucret_orani"])
    sermaye = float(f5["sanal_sermaye_usdt"])
    seri = veri_erisimi.yukle(p_cfg["sembol"], p_cfg["zaman_dilimi"],
                              kaynak=f5["kaynak"], piyasa=f5["piyasa"])
    bas_ms = int(datetime.strptime(f5["tur_baslangici_utc"], "%Y-%m-%d")
                 .replace(tzinfo=timezone.utc).timestamp() * 1000)
    maske = seri.zaman_ms >= bas_ms
    z = seri.zaman_ms[maske]
    a = seri.acilis[maske]
    k = seri.kapanis[maske]
    if p_cfg["tip"] == "al_tut":
        karar = np.ones(len(z))
    else:
        karar_full = np.asarray(trend_takibi.varyant(
            p_cfg["varyant"]).durum(seri, dict(p_cfg["parametreler"])))
        karar = karar_full[maske]

    izi: list[float] = []
    d = motor.yeni_durum(p_cfg["ad"], sermaye)
    motor.islem(d, z, a, k, karar, ucret, equity_izi=izi)

    kayitli = motor.durum_oku(cfg.yol("olcumler") / "faz5" / "portfoy"
                              / f"{p_cfg['ad']}.json")
    beklenen = kayitli.get("son_equity") if kayitli else None
    tutarli = beklenen is None or abs(d["son_equity"] - float(beklenen)) < 0.01

    sonuc = {"zaman": [_utc_iso(int(t)) for t in z],
             "equity": [round(v, 2) for v in izi],
             "son_equity": round(d["son_equity"], 2),
             "kayitli_equity": round(float(beklenen), 2) if beklenen is not None else None,
             "tutarli": bool(tutarli)}
    _onbellege(f"egri:{p_cfg['ad']}", sonuc)
    return sonuc


def ozet_topla() -> dict:
    cfg = konfig.yukle()
    f5 = cfg["faz5"]
    ucret = float(f5["taker_ucret_orani"])
    sermaye = float(f5["sanal_sermaye_usdt"])
    portfoy_kok = cfg.yol("olcumler") / "faz5" / "portfoy"

    portfoyler = []
    altut = {}
    for p in f5["portfoyler"]:
        seri = veri_erisimi.yukle(p["sembol"], p["zaman_dilimi"],
                                  kaynak=f5["kaynak"], piyasa=f5["piyasa"])
        son_kapanis = float(seri.kapanis[-1])
        d = motor.durum_oku(portfoy_kok / f"{p['ad']}.json")
        if d is None:
            continue
        g = motor.anlik_gorunum(d, son_kapanis)
        getiri = (g["equity"] / sermaye - 1) * 100
        satir = {
            "ad": p["ad"], "tip": p["tip"], "sembol": p["sembol"],
            "zaman_dilimi": p["zaman_dilimi"], "pozisyon": g["pozisyon"],
            "equity": round(g["equity"], 2), "getiri_yuzde": round(getiri, 2),
            "islem_sayisi": g["islem_sayisi"], "toplam_ucret": round(g["toplam_ucret"], 2),
            "son_bar_utc": _utc_iso(g["son_islenmis_zaman_ms"]),
            "bar_yasi_saat": round((datetime.now(timezone.utc).timestamp() * 1000
                                    - int(seri.zaman_ms[-1])) / 3_600_000, 1),
        }
        if p["tip"] == "al_tut":
            altut[p["sembol"] + "|" + p["zaman_dilimi"]] = getiri
        portfoyler.append(satir)
    for s in portfoyler:
        if s["tip"] != "al_tut":
            taban = altut.get(s["sembol"] + "|" + s["zaman_dilimi"])
            s["vs_altut_pp"] = round(s["getiri_yuzde"] - taban, 2) if taban is not None else None
            s["altut_ad"] = f"altut_{s['sembol'].lower()}_{s['zaman_dilimi']}"

    # --- makine/sonda sağlığı ---
    olcum = cfg.yol("olcumler")
    durum_yolu = olcum / "03_dayaniklilik_durum.json"
    makine: dict = {"pencere_bitti": True, "pid": None, "pid_goruntu": None,
                    "son_kayit_dk": None}
    if durum_yolu.is_file():
        dd = json.loads(durum_yolu.read_text(encoding="utf-8"))
        bitis = datetime.strptime(dd["planlanan_bitis_utc"], "%Y-%m-%dT%H:%M:%SZ") \
            .replace(tzinfo=timezone.utc)
        makine["pencere_bitis_utc"] = dd["planlanan_bitis_utc"]
        makine["pencere_bitti"] = datetime.now(timezone.utc) >= bitis
    pid_yolu = cfg.kok / "logs" / "03_pid.txt"
    if pid_yolu.is_file():
        try:
            pid = int(pid_yolu.read_text(encoding="ascii", errors="ignore").strip())
        except ValueError:
            pid = 0
        makine["pid"] = pid or None
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV"],
                           capture_output=True, text=True, timeout=30)
        satirlar = [s for s in (r.stdout or "").splitlines() if s.strip()]
        makine["pid_goruntu"] = satirlar[-1].split('","')[0].strip('"') \
            if len(satirlar) > 1 else None
    sonda_yolu = olcum / "03_dayaniklilik_sondalar.jsonl"
    if sonda_yolu.is_file():
        son_satir = ""
        with open(sonda_yolu, encoding="utf-8", errors="ignore") as fh:
            for son_satir in fh:
                pass
        try:
            zaman = json.loads(son_satir)["zaman_utc"]
            sonra = datetime.strptime(zaman, "%Y-%m-%dT%H:%M:%SZ") \
                .replace(tzinfo=timezone.utc)
            makine["son_kayit_dk"] = round((datetime.now(timezone.utc)
                                            - sonra).total_seconds() / 60)
        except Exception:
            pass
    saglikli = (makine.get("pid_goruntu") == "python.exe"
                and makine.get("son_kayit_dk") is not None
                and makine["son_kayit_dk"] < MAKS_KAYIT_YASI_DK)
    makine["sonda_saglikli"] = bool(saglikli)

    toplam = sum(s["equity"] for s in portfoyler)
    return {
        "sunucu_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "tur_baslangici": f5["tur_baslangici_utc"],
        "sermaye": sermaye,
        "toplam_equity": round(toplam, 2),
        "veri_eski_saat": max((s["bar_yasi_saat"] for s in portfoyler), default=None),
        "portfoyler": portfoyler,
        "makine": makine,
    }


def olaylari_okut(cfg, adet_emir: int = 15, adet_ozet: int = 8) -> dict:
    yol = cfg.yol("olcumler") / "faz5" / "olaylar.jsonl"
    if not yol.is_file():
        return {"emirler": [], "oturumlar": []}
    emirler, oturumlar = [], []
    for k in kayit.oku(yol):
        if k.get("_bozuk_satir"):
            continue
        if k.get("oturum_tur") == "emir":
            emirler.append(k)
        elif k.get("oturum_tur") == "ozet":
            oturumlar.append(k)
    return {
        "emirler": [{"zaman": _utc_iso(o.get("zaman_ms")),
                     "portfoy": o.get("portfoy"), "yon": o.get("yon"),
                     "fiyat": o.get("fiyat"), "miktar": o.get("miktar"),
                     "ucret": o.get("ucret")} for o in emirler[-adet_emir:]][::-1],
        "oturumlar": [{"son_bar_utc": _utc_iso(o.get("son_bar_ms")),
                       "portfoy": o.get("portfoy"), "equity": o.get("equity"),
                       "islenen_bar": o.get("islenen_bar"),
                       "uretilen_emir": o.get("uretilen_emir")}
                      for o in oturumlar[-adet_ozet:]][::-1],
    }


# ---------------------------------------------------------------------------
#  HTTP
# ---------------------------------------------------------------------------

def faz6_oku(cfg) -> dict:
    """Faz 6 mikro-canlı durumunu okur (yoksa aktif=False)."""
    olcum = cfg.yol("olcumler") / "faz6"
    durum_yolu = olcum / "durum.json"
    if not durum_yolu.is_file():
        return {"aktif": False}
    try:
        d = json.loads(durum_yolu.read_text(encoding="utf-8"))
    except Exception:
        return {"aktif": False}
    f6 = cfg["faz6"]
    emirler = []
    olay_yolu = olcum / "olaylar.jsonl"
    if olay_yolu.is_file():
        for k in kayit.oku(olay_yolu):
            if k.get("_bozuk_satir"):
                continue
            if k.get("oturum_tur") == "emir":
                emirler.append(k)
    gir = d.get("giris_toplam_deger_usdt")
    suan = d.get("toplam_deger_usdt")
    kz = round((float(suan) / float(gir) - 1) * 100, 2) \
        if gir and suan else None
    return {
        "aktif": True,
        "testnet": bool(f6.get("testnet", True)),
        "sembol": f6["sembol"],
        "pozisyon": d.get("pozisyon", 0),
        "durdu": bool(d.get("durdu", False)),
        "giris_usdt": gir,
        "deger_usdt": suan,
        "kar_zarar_yuzde": kz,
        "son_emirler": [{"zaman": _utc_iso(o.get("zaman_ms")),
                         "yon": o.get("yon"), "fiyat": o.get("fiyat"),
                         "miktar": o.get("miktar"),
                         "neden": o.get("neden")}
                        for o in emirler[-8:]][::-1],
    }


class Panel(BaseHTTPRequestHandler):

    def log_message(self, *a):   # konsolu kirletme
        pass

    def _json(self, veri: dict, kod: int = 200) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        try:
            if url.path == "/":
                sayfa = HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(sayfa)))
                self.end_headers()
                self.wfile.write(sayfa)
                return
            if url.path == "/api/ozet":
                self._json(ozet_topla())
                return
            if url.path == "/api/faz6":
                self._json(faz6_oku(konfig.yukle()))
                return
            if url.path == "/api/olaylar":
                self._json(olaylari_okut(konfig.yukle()))
                return
            if url.path == "/api/egri":
                cfg = konfig.yukle()
                ad = parse_qs(url.query).get("ad", [""])[0]
                for p in cfg["faz5"]["portfoyler"]:
                    if p["ad"] == ad:
                        self._json(_tur_egrisi(cfg, p) | {"ad": ad})
                        return
                self._json({"hata": "bilinmeyen portföy"}, 404)
                return
            if url.path == "/api/sim":
                yol = konfig.yukle().yol("olcumler") / "faz5" / \
                    "tam_gecmis_simulasyonu.json"
                self._json(json.loads(yol.read_text(encoding="utf-8"))
                           if yol.is_file() else {"sonuclar": []})
                return
            if url.path == "/api/funding":
                yol = konfig.yukle().yol("olcumler") / "faz5" / \
                    "funding_tasima_olcumu.json"
                self._json(json.loads(yol.read_text(encoding="utf-8"))
                           if yol.is_file() else {"sonuclar": []})
                return
            self._json({"hata": "bilinmeyen uç"}, 404)
        except Exception as e:  # sunucu asla düşmesin; hatayı JSON'a yaz
            try:
                self._json({"hata": f"{type(e).__name__}: {e}"}, 500)
            except Exception:
                pass


HTML = """<!doctype html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Faz 5 · Canlı İzleme</title>
<style>
 :root{--bg:#0a0e1a;--kart:#121933;--kart2:#182042;--cizgi:#25305c;
       --metin:#eaeefb;--soluk:#93a0cc;--yesil:#34d399;--kirmizi:#f87171;
       --sari:#fbbf24;--vurgu:#818cf8}
 *{box-sizing:border-box}
 body{margin:0;background:
      radial-gradient(1200px 500px at 70% -10%, #1b2452 0%, var(--bg) 55%);
      color:var(--metin);font-family:'Segoe UI',system-ui,sans-serif;
      padding:20px clamp(14px,4vw,44px)}
 header{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:4px}
 h1{font-size:1.35rem;margin:0;font-weight:700;letter-spacing:.02em}
 h1 span{color:var(--vurgu)}
 .rozet{background:#1a2347;border:1px solid var(--cizgi);padding:4px 12px;
        border-radius:99px;font-size:.74rem;color:var(--soluk)}
 .rozet.k{border-color:#7f1d1d;color:#fca5a5}
 .yenile{margin-left:auto;background:linear-gradient(135deg,#6366f1,#8b5cf6);
         color:#fff;border:none;border-radius:10px;padding:9px 18px;
         font-weight:600;cursor:pointer;box-shadow:0 4px 18px rgba(99,102,241,.35)}
 .yenile:hover{transform:translateY(-1px)}
 .altbaslik{color:var(--soluk);font-size:.86rem;margin:6px 0 0}
 /* --- KPI şeridi --- */
 .serit{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
        gap:12px;margin:18px 0 6px}
 .kpi{background:linear-gradient(160deg,var(--kart),var(--kart2));
      border:1px solid var(--cizgi);border-radius:14px;padding:14px 16px}
 .kpi h3{margin:0 0 4px;font-size:.72rem;color:var(--soluk);font-weight:600;
         text-transform:uppercase;letter-spacing:.06em}
 .kpi .deger{font-size:1.45rem;font-weight:700}
 .kpi .ek{font-size:.76rem;color:var(--soluk);margin-top:2px}
 .cubuk{height:8px;background:#1e274f;border-radius:99px;overflow:hidden;margin-top:8px}
 .cubuk i{display:block;height:100%;background:linear-gradient(90deg,#6366f1,#34d399);
          border-radius:99px}
 /* --- kartlar --- */
 .izgara{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));
         gap:12px;margin:14px 0}
 .kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:14px;
       padding:14px 16px;transition:.15s}
 .kart:hover{transform:translateY(-2px);border-color:#37477e}
 .kart.secili{border-color:var(--vurgu);cursor:pointer}
 .kart h3{margin:0;font-size:.95rem;font-weight:650}
 .alt{font-size:.72rem;color:var(--soluk);margin-top:2px}
 .buyuk{font-size:1.7rem;font-weight:750;margin-top:8px}
 .pozitif{color:var(--yesil)} .negatif{color:var(--kirmizi)}
 .rozet-poz,.rozet-duz{display:inline-block;padding:3px 11px;border-radius:99px;
   font-size:.7rem;font-weight:700;letter-spacing:.03em}
 .rozet-poz{background:rgba(52,211,153,.12);color:var(--yesil);
            border:1px solid rgba(52,211,153,.35)}
 .rozet-duz{background:rgba(129,140,248,.12);color:#a5b4fc;
            border:1px solid rgba(129,140,248,.35)}
 .chip{display:inline-block;padding:2px 9px;border-radius:8px;font-size:.75rem;
       font-weight:600;background:#1e274f}
 .satir{display:flex;justify-content:space-between;font-size:.82rem;color:var(--soluk);
        margin-top:5px}
 section{margin-top:30px}
 h2{font-size:1.02rem;color:#dbe2ff;border-bottom:1px solid var(--cizgi);
    padding-bottom:8px;font-weight:650;display:flex;gap:10px;align-items:center}
 h2 .not{font-weight:400;font-size:.78rem}
 table{width:100%;border-collapse:collapse;font-size:.88rem;background:var(--kart);
       border-radius:12px;overflow:hidden;border:1px solid var(--cizgi)}
 th{color:var(--soluk);text-align:right;font-weight:600;font-size:.74rem;
    text-transform:uppercase;letter-spacing:.05em;padding:9px 12px;background:var(--kart2)}
 td{text-align:right;padding:8px 12px;border-bottom:1px solid var(--cizgi)}
 tbody tr:last-child td{border-bottom:none}
 th:first-child,td:first-child{text-align:left}
 .grafik-kutu{background:var(--kart);border:1px solid var(--cizgi);border-radius:14px;padding:16px}
 .sekme{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
 .sekme button{background:var(--kart);border:1px solid var(--cizgi);color:var(--soluk);
        padding:6px 13px;border-radius:9px;cursor:pointer;font-size:.82rem;font-weight:600}
 .sekme button.on{background:rgba(129,140,248,.15);color:#fff;border-color:var(--vurgu)}
 .legend{display:flex;gap:18px;font-size:.78rem;color:var(--soluk);margin-top:8px}
 .legend i{display:inline-block;width:18px;height:3px;border-radius:2px;
           vertical-align:middle;margin-right:6px}
 details{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;
         padding:12px 16px;margin-top:10px;font-size:.86rem}
 summary{cursor:pointer;font-weight:600;color:#cbd5f5}
 details p{color:var(--soluk);line-height:1.65;margin:10px 0 2px}
 b.y{color:var(--yesil)} b.k{color:var(--kirmizi)}
</style></head><body>

<header>
 <h1>FAZ<span>5</span> · Canlı İzleme</h1>
 <span class="rozet">SANAL PARA — gerçek değil</span>
 <span class="rozet" id="saat">—</span>
 <button class="yenile" onclick="hepsiniYenile()">⟳ Yenile</button>
</header>
<p class="altbaslik">Bu sistem sanal parayla al-sat yaparak stratejileri gerçek
piyasada gözlemler. Hiçbir şey buradan gerçek hesaba bağlanmaz.</p>

<div class="serit" id="kpiSerit"></div>

<section id="faz6Bolum" style="display:none">
 <h2><span class="rozet k" id="faz6Mod">FAZ 6</span> Gerçek hesap akışı
  <span class="not" id="faz6Alt"></span></h2>
 <div class="izgara" id="faz6Kartlar"></div>
 <div class="kart"><h3>Son emirler (CANLI)</h3>
  <table><thead><tr><th>zaman (UTC)</th><th>yön</th><th>fiyat</th>
    <th>miktar</th><th>neden</th></tr></thead><tbody id="faz6EmirGovde"></tbody></table></div>
 <details><summary>Faz 6 nedir? (§6.2)</summary>
  <p>Gerçek borsa hesabıyla çalışan mikro deneme — şu an
  <b id="faz6Mod2">testnet</b>'te, yani para SAHTE. Başarı ölçütü kâr değil:
  sinyal → emir → mutabakat zincirinin hatasız akışı. Kill-switch: toplam
  değer girişten −%40 düşerse her şey kapatılır ve sistem durur.</p></details>
</section>

<section><h2>Portföyler
 <span class="not">— her biri bağımsız 10.000 USDT sanal hesap</span></h2>
 <div class="izgara" id="kartlar">yükleniyor…</div></section>

<section><h2>Eğri <span class="not">— seçili portföyün sanal değeri, gün barıyla</span></h2>
 <div class="sekme" id="sekmeler"></div>
 <div class="grafik-kutu"><div id="grafik"></div><div class="legend" id="legend"></div></div></section>

<section><h2>Tam geçmiş simülasyonu
 <span class="not">— aynı kurallarla 2017'den bugüne</span></h2>
 <table><thead><tr><th>portföy</th><th>getiri</th><th>yıllık</th><th>maks. düşüş</th>
   <th>işlem</th><th>vs al-tut</th></tr></thead><tbody id="simGovde"></tbody></table>
 <details><summary>Bu tabloyu nasıl okumalıyım?</summary>
  <p>"vs al-tut" kolonu en önemlisidir: strateji, <em>hiçbir şey yapmayıp
  tutmaya</em> karşı ne kadar fazla kazandırdığını gösterir. Ama dikkat — bu
  projenin kuralı gereği bir strateji ancak <b>yeterince çok bağımsız işlemle</b>
  ve <b>kazancın tek bir ralliye sıkışmadan</b> kanıtlanır; şu anki sabit
  noktaların hiçbiri bu iki kapıyı geçemedi. Bu yüzden tablo ilginç görünse de
  karar değişmedi.</p></details></section>

<section><h2>Funding harvesting kararı <span class="not">— §3.9 · AİLE KAPANDI</span></h2>
 <table><thead><tr><th>sembol</th><th>yıllık net</th><th>E1 ≥%8</th>
   <th>E2 (en kötü 90g) ≥%0</th><th>E3 ≤4 değişim/ay</th></tr></thead>
   <tbody id="funGovde"></tbody></table>
 <details><summary>Funding harvesting nediydi, neden kapandı?</summary>
  <p>Fikir şuydu: BTC al, aynı büyüklükte vadeli sat — piyasa yönü etkisi
  sıfırlanır, arada <em>funding geliri</em> kalır. Ölçüm: yıllık getiri eşikleri
  (<b class="y">E1 ✓</b>) ve işlem sıklığı (<b class="y">E3 ✓</b>) geçti ama
  <b class="k">en kötü 90 günlük pencerede zarar</b> (−%0,69 / −%1,20) eşiği
  geçemedi. "Neredeyse geçiyordu" geçmiş sayılmaz (K9): aile kapandı.</p></details></section>

<section><h2>Son emirler <span class="not">— sanal hesaplarda gerçekleşenler</span></h2>
 <table><thead><tr><th>zaman (UTC)</th><th>portföy</th><th>yön</th>
   <th>fiyat</th><th>miktar</th><th>ücret</th></tr></thead><tbody id="emirGovde"></tbody></table></section>

<section><h2>Makine & ölçüm sağlığı</h2><div class="izgara" id="makineSerit"></div>
 <details open><summary>Sistem nasıl çalışıyor?</summary>
  <p>Her <b>6 saatte</b> otomatik bakım koşuyor: yeni fiyat verisi indirilir →
  doğrulanıp parquet'e çevrilir → botlar yeni mumları işler → bu panel
  güncellenir. Saatlik bekçi, ölçüm sürecini düşürse yeniden başlatır.
  Bilgisayar kapansa bile hiçbir şey kaybolmaz; açılınca kaldığı yerden sürer.
  Karar kayıtları: PROJE_KURALLARI §3.8–§3.9 · repo kilidi §6.1 ·
  eşikler sonuçtan önce sabitlenir (K9).</p></details></section>

<script>
const $=id=>document.getElementById(id);
function fmt(x,hane=2){return x==null||isNaN(x)?'—':Number(x).toLocaleString('tr-TR',{maximumFractionDigits:hane})}
function snf(v){return v>=0?'pozitif':'negatif'}
function isaret(v){return v>=0?'+':''}
setInterval(()=>{$('saat').textContent=new Date().toLocaleTimeString('tr-TR')},1000);

async function jget(u){const r=await fetch(u);if(!r.ok)throw new Error(await r.text());return r.json()}

let secili=null;

function kpi(etiket,deger,ek,cubukYuzde){
 return `<div class="kpi"><h3>${etiket}</h3><div class="deger">${deger}</div>
   ${ek?`<div class="ek">${ek}</div>`:''}
   ${cubukYuzde!=null?`<div class="cubuk"><i style="width:${Math.max(2,Math.min(cubukYuzde,100))}%"></i></div>`:''}</div>`;
}

async function ozetCek(){
 const o=await jget('/api/ozet');
 const bas=new Date(o.tur_baslangici+'T00:00:00Z');
 const gun=Math.floor((Date.now()-bas.getTime())/86400000)+1;
 const turPct=Math.min(gun/90*100,100);
 const strat=o.portfoyler.filter(p=>p.tip!=='al_tut');
 const enIyi=[...o.portfoyler].sort((a,b)=>b.getiri_yuzde-a.getiri_yuzde)[0];
 const pozSayi=o.portfoyler.filter(p=>p.pozisyon===1).length;

 $('kpiSerit').innerHTML=
  kpi('Toplam sanal varlık', fmt(o.toplam_equity)+' USDT',
      `başlangıç ${fmt(o.portfoyler.length*o.sermaye)} · ${isaret(o.toplam_equity-o.portfoyler.length*o.sermaye)}${fmt(o.toplam_equity-o.portfoyler.length*o.sermaye)}`
      ,null)+
  kpi('Tur günü', `${gun}. gün`, 'değerlendirme hedefi: 90. gün', turPct)+
  kpi('Pozisyonda', `${pozSayi}/${o.portfoyler.length}`,
      strat.length?`en iyi: ${enIyi.ad} (${isaret(enIyi.getiri_yuzde)}${fmt(enIyi.getiri_yuzde)}%)`:'' ,null)+
  kpi('Veri yaşı',
      `${fmt(o.veri_eski_saat,0)} saat`,
      o.veri_eski_saat>48?'⚠ tazeleme bekliyor (bakım zinciri koşmalı)':'güncel ✓',
      null);

 $('ust') && ($('ust').textContent='');
 $('kartlar').innerHTML=o.portfoyler.map(p=>{
   const tut=p.pozisyon===1;
   const fark=p.vs_altut_pp==null?''
     :`<div class="satir"><span>al-tut'a göre</span>
        <span class="${snf(p.vs_altut_pp)} chip">${isaret(p.vs_altut_pp)}${fmt(p.vs_altut_pp)} pp</span></div>`;
   return `<div class="kart" style="cursor:default">
     <div style="display:flex;justify-content:space-between;align-items:flex-start">
       <div><h3>${p.sembol} · ${p.zaman_dilimi}</h3>
         <div class="alt">${p.tip==='al_tut'?'K8 tabanı (al-tut)':'gölge strateji'}</div></div>
       ${tut?'<span class="rozet-poz">TUTUYOR</span>':'<span class="rozet-duz">NAKİT</span>'}
     </div>
     <div class="buyuk ${snf(p.getiri_yuzde)}">${isaret(p.getiri_yuzde)}${fmt(p.getiri_yuzde)}%</div>
     <div class="satir"><span>değer</span><span>${fmt(p.equity)} USDT</span></div>
     <div class="satir"><span>işlem / ücret</span><span>${p.islem_sayisi} · ${fmt(p.toplam_ucret)}</span></div>
     ${fark}</div>`;
 }).join('');

 $('sekmeler').innerHTML=o.portfoyler.map(p=>
  `<button class="${p.ad===secili?'on':''}" onclick="sec('${p.ad}')">${p.ad}</button>`).join('');

 const m=o.makine;
 $('makineSerit').innerHTML=[
  ['Ölçüm süreci (sonda)', m.pid_goruntu==='python.exe'?`✓ çalışıyor (PID ${m.pid})`:(m.pid?`⚠ PID ${m.pid} — görüntü: ${m.pid_goruntu}`:'kapalı')],
  ['Son ölçüm kaydı', m.son_kayit_dk==null?'—':`${fmt(m.son_kayit_dk,0)} dk önce`],
  ['Ölçüm penceresi', m.pencere_bitti?'DOLDU':`bitiş: ${m.pencere_bitis_utc}`],
  ['Fiyat verisinin yaşı', `${fmt(o.veri_eski_saat,0)} saat`],
 ].map(([a,b])=>`<div class="kpi"><h3>${a}</h3><div class="deger" style="font-size:1rem">${b}</div></div>`).join('');
}

async function sec(ad){
 secili=ad;
 document.querySelectorAll('#sekmeler button').forEach(b=>{
   b.classList.toggle('on', b.textContent===ad)});
 egriCek();
}

async function egriCek(){
 if(!secili)return;
 const e=await jget('/api/egri?ad='+encodeURIComponent(secili));
 const q=e.equity||[]; if(q.length<2){$('grafik').textContent='veri yok';return}
 const o=await jget('/api/ozet');
 const benim=o.portfoyler.find(p=>p.ad===secili)||{};
 let ref=null;
 if(benim.tip!=='al_tut'&&benim.altut_ad){
   try{ref=(await jget('/api/egri?ad='+encodeURIComponent(benim.altut_ad))).equity}catch(_){}
 }
 const w=900,h=230,taban=q[0];
 const hepsi=ref?[...q,...ref]:q;
 const mn=Math.min(...hepsi),mx=Math.max(...hepsi),rg=(mx-mn)||1;
 const X=i=>(i/(q.length-1)*w).toFixed(1);
 const Y=v=>(h-26-(v-mn)/rg*(h-46)).toFixed(1);
 const cizgiler=[];
 cizgiler.push(`<line x1="0" x2="${w}" y1="${Y(taban)}" y2="${Y(taban)}"
   stroke="#3b4780" stroke-dasharray="5 5"/>
   <text x="6" y="${+Y(taban)-6}" fill="#93a0cc" font-size="11">başlangıç ${fmt(taban)}</text>`);
 // referans eğri (al-tut) — gri kesikli
 if(ref){
   const rp=ref.map((v,i)=>`${(i/(ref.length-1)*w).toFixed(1)},${Y(v)}`).join(' ');
   cizgiler.push(`<polyline points="${rp}" fill="none" stroke="#64748b"
     stroke-width="1.6" stroke-dasharray="6 5"/>`);
 }
 // ana eğri
 const pts=q.map((v,i)=>`${X(i)},${Y(v)}`).join(' ');
 const renk=q[q.length-1]>=taban?'#34d399':'#f87171';
 cizgiler.push(`<polyline points="${pts}" fill="none" stroke="${renk}" stroke-width="2.4"/>`);
 // uç nokta + değer etiketi
 cizgiler.push(`<circle cx="${w}" cy="${Y(q[q.length-1])}" r="4.5" fill="${renk}"/>
   <text x="${w-4}" y="${+Y(q[q.length-1])-10}" text-anchor="end" fill="${renk}"
     font-size="13" font-weight="700">${fmt(q[q.length-1])}</text>`);
 // ara nokta ipuçları
 const adim=Math.max(1,Math.floor(q.length/12));
 for(let i=0;i<q.length;i+=adim){
   cizgiler.push(`<circle cx="${X(i)}" cy="${Y(q[i])}" r="3" fill="#0a0e1a" stroke="#4b5894">
     <title>${e.zaman[i]} · ${fmt(q[i])} USDT</title></circle>`);
 }
 $('grafik').innerHTML=`<svg viewBox="0 0 ${w} ${h}" width="100%">
   ${cizgiler.join('')}
   <text x="0" y="${h-4}" fill="#93a0cc" font-size="11">${e.zaman[0]}</text>
   <text x="${w}" y="${h-4}" text-anchor="end" fill="#93a0cc" font-size="11">${e.zaman[e.zaman.length-1]}</text>
 </svg>`;
 $('legend').innerHTML=
  `<span><i style="background:${renk}"></i>${secili}</span>`+
  (ref?'<span><i style="background:#64748b"></i>al-tut tabanı (kesikli)</span>':'')+
  `<span style="margin-left:auto" class="${e.tutarli?'pozitif':'negatif'}">
     ${e.tutarli?'✓ kayıtla tutarlı':'⚠ kayıtla UYUŞMUYOR'}</span>`;
}

function tablo(id,satirlar,bos='—'){
 $(id).querySelector('tbody').innerHTML=satirlar.join('')||`<tr><td colspan="6">${bos}</td></tr>`;
}

async function digerleriniCek(){
 const sim=(await jget('/api/sim')).sonuclar||[];
 tablo('simGovde',sim.map(r=>`<tr><td>${r.etiket}</td>
   <td class="${snf(r.getiri_yuzde)}">${isaret(r.getiri_yuzde)}${r.getiri_yuzde}%</td>
   <td class="${snf(r.yillik_getiri_yuzde)}">${r.yillik_getiri_yuzde}%</td>
   <td class="negatif">${r.maks_dusus_yuzde}%</td><td>${r.islem_sayisi}</td>
   <td>${r.vs_altut_puan!=null?`<span class="chip ${snf(r.vs_altut_puan)}">${isaret(r.vs_altut_puan)}${r.vs_altut_puan} pp</span>`:'taban'}</td></tr>`));

 const fn=(await jget('/api/funding')).sonuclar||[];
 tablo('funGovde',fn.map(r=>{
   const i=ok=>ok?'✓ geçti':'✗ KALDI'; const c=ok=>ok?'pozitif':'negatif';
   return `<tr><td>${r.sembol}</td>
     <td class="${snf(r.yillik_net_yuzde)}">${isaret(r.yillik_net_yuzde)}${r.yillik_net_yuzde}%</td>
     <td class="${c(r.esik_gecer.E1_ge8)}">${i(r.esik_gecer.E1_ge8)}</td>
     <td class="${c(r.esik_gecer.E2_ge0)}">${i(r.esik_gecer.E2_ge0)}</td>
     <td class="${c(r.esik_gecer.E3_le4)}">${i(r.esik_gecer.E3_le4)}</td></tr>`}));

 const ev=await jget('/api/olaylar');
 tablo('emirGovde',(ev.emirler||[]).map(o=>`<tr><td>${o.zaman??'-'}</td>
   <td>${o.portfoy}</td>
   <td class="${o.yon==='AL'?'pozitif':'negatif'}">${o.yon}</td>
   <td>${fmt(o.fiyat)}</td><td>${fmt(o.miktar,6)}</td><td>${fmt(o.ucret)}</td></tr>`),
   'henüz emir yok');
}

async function faz6Cek(){
 const f=await jget('/api/faz6');
 const bolum=$('faz6Bolum');
 if(!f.aktif){bolum.style.display='none';return}
 bolum.style.display='block';
 $('faz6Mod').textContent=f.testnet?'FAZ 6 · TESTNET (para SAHTE)':'FAZ 6 · 🔴 CANLI';
 $('faz6Mod2').textContent=f.testnet?'testnet':'CANLI';
 $('faz6Alt').textContent=`${f.sembol} · §6.2`;
 const poz=f.pozisyon===1?`<span class="rozet-poz">BTC TUTUYOR</span>`
                          :'<span class="rozet-duz">NAKİT</span>';
 const durum=f.durdu?'<span class="rozet k">DURDU — kill-switch</span>':'';
 const kz=f.kar_zarar_yuzde==null?'—':`${isaret(f.kar_zarar_yuzde)}${fmt(f.kar_zarar_yuzde)}%`;
 $('faz6Kartlar').innerHTML=
  kpi('Hesap değeri', fmt(f.deger_usdt)+' USDT', `giriş referansı: ${fmt(f.giris_usdt)}`, null)+
  kpi('Kâr / Zarar', `<span class="${snf(f.kar_zarar_yuzde??0)}">${kz}</span>`, 'girişten beri', null)+
  kpi('Pozisyon', poz, durum||null, null);
 tablo('faz6EmirGovde',(f.son_emirler||[]).map(o=>`<tr><td>${o.zaman??'-'}</td>
   <td class="${o.yon==='AL'?'pozitif':'negatif'}">${o.yon}</td>
   <td>${fmt(o.fiyat)}</td><td>${fmt(o.miktar,6)}</td>
   <td>${o.neden?'kill-switch':'sinyal'}</td></tr>`),'henüz emir yok');
}

function hepsiniYenile(){Promise.allSettled([ozetCek(),egriCek(),digerleriniCek(),faz6Cek()])}
hepsiniYenile();
setInterval(hepsiniYenile,30000);
</script></body></html>"""


def main() -> int:
    import socket

    aparat = argparse.ArgumentParser(description="Faz 5 canlı izleme sunucusu")
    aparat.add_argument("--port", type=int, default=None)
    args = aparat.parse_args()

    cfg = konfig.yukle()
    port = args.port or int(cfg.al("faz5.panel_port", 8765))
    url = f"http://127.0.0.1:{port}"

    # ÇİFTE ÖRNEK KORUMASI: Windows'ta SO_REUSEADDR aynı porta ikinci
    # bağlanmayı SESSİZCE kabul eder; iki sunucu çakışıp istekleri rastgele
    # yanıtlardı (2026-08-22: 4 eşzamanlı örnek bulundu). Port dinliyorsa
    # yeni örnek AÇILMAZ, yalnızca tarayıcı açılır.
    s = socket.socket()
    s.settimeout(1.0)
    zaten_calisiyor = s.connect_ex(("127.0.0.1", port)) == 0
    s.close()
    if zaten_calisiyor:
        print(f"Panel zaten çalışıyor: {url} — tarayıcı açılıyor.")
        webbrowser.open(url)
        return 0

    adres = ("127.0.0.1", port)
    sunucu = ThreadingHTTPServer(adres, Panel)
    print(f"Faz 5 canlı panel: {url}  (Ctrl+C ile durdur)")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
