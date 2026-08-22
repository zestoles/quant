"""Faz 5 CANLI izleme sunucusu — localhost paneli.

Statik panelin (`reports/faz5_panel.html`) canlı karşılığı: ölçüm dosyalarını
DOĞRUDAN okur, sayfa 30 saniyede bir kendini yeniler; yenile düğmesi de var.
Harici paket YOKTUR — yalnızca standart kütüphane + mevcut quant modülleri.

Uçlar:
  GET /                  → panel (HTML+CSS+JS gömülü)
  GET /api/ozet          → portföy durumu, makine/sonda durumu, tazelik
  GET /api/egri?ad=...   → tur equity serisi (yeniden oynatma, önbellekli)
  GET /api/olaylar       → son emirler + oturum özetleri
  GET /api/sim           → tam geçmiş simülasyonu (varsa)
  GET /api/funding       → §3.9 ölçümü (varsa)

Çalıştırma:
    .venv\\Scripts\\python.exe scripts\\41_faz5_panel_sunucu.py
    (--port ile config dışına çıkılabilir; tarayıcı kendiliğinden açılır)

Durdurma: Ctrl+C. Sunucu yalnızca OKUR — hiçbir dosyayı yazmaz/değiştirmez.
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
    kayit = CACHE.get(anahtar)
    if kayit and time.time() - kayit[0] < CACHE_TTL:
        return kayit[1]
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

    return {
        "sunucu_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "tur_baslangici": f5["tur_baslangici_utc"],
        "sermaye": sermaye,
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
 :root{--bg:#0b1020;--kart:#141a30;--cizgi:#232b4d;--metin:#e8ecff;
       --soluk:#8a93bd;--yesil:#22c55e;--kirmizi:#ef4444;--vurgu:#6366f1}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--metin);
      font-family:'Segoe UI',system-ui,sans-serif;padding:18px}
 .baslik{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
 h1{font-size:1.25rem;margin:0} .rozet{background:#1e293b;border:1px solid #334155;
      padding:3px 10px;border-radius:99px;font-size:.75rem;color:#94a3b8}
 .rozet.kirmizi{border-color:#7f1d1d;color:#fca5a5}
 button{background:var(--vurgu);color:#fff;border:none;border-radius:8px;
        padding:8px 16px;font-weight:600;cursor:pointer;margin-left:auto}
 button:hover{filter:brightness(1.15)}
 .izgara{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));
         gap:12px;margin:16px 0}
 .kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;
       padding:14px 16px}
 .kart h3{margin:0 0 6px;font-size:.85rem;color:var(--soluk);font-weight:500}
 .buyuk{font-size:1.55rem;font-weight:700}
 .pozitif{color:var(--yesil)} .negatif{color:var(--kirmizi)}
 .rozet-poz{display:inline-block;padding:2px 10px;border-radius:99px;font-size:.72rem;
       font-weight:700;background:#052e16;color:#4ade80;border:1px solid #14532d}
 .rozet-duz{background:#1e1b4b;color:#a5b4fc;border-color:#3730a3}
 section{margin-top:26px}
 h2{font-size:1rem;color:#cbd5f5;border-bottom:1px solid var(--cizgi);
    padding-bottom:6px;font-weight:600}
 table{width:100%;border-collapse:collapse;font-size:.88rem;background:var(--kart);
       border-radius:10px;overflow:hidden}
 th{color:var(--soluk);text-align:right;font-weight:500;font-size:.78rem;
    text-transform:uppercase;letter-spacing:.04em}
 td{text-align:right;padding:7px 10px;border-bottom:1px solid var(--cizgi)}
 th:first-child,td:first-child{text-align:left}
 tr:last-child td{border-bottom:none}
 svg polyline{fill:none;stroke-width:2}
 .not{color:var(--soluk);font-size:.8rem;line-height:1.5}
 .sekme{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
 .sekme label{background:var(--kart);border:1px solid var(--cizgi);padding:5px 12px;
       border-radius:8px;cursor:pointer;font-size:.82rem}
 .sekme input{display:none}
 .sekme input:checked+span{color:#fff;font-weight:600}
 .uyari{color:#fbbf24;font-size:.8rem;display:none}
</style></head><body>

<div class="baslik">
 <h1>FAZ 5 · Canlı İzleme</h1>
 <span class="rozet">SANAL PARA — gerçek değil</span>
 <span class="rozet" id="saat">—</span>
 <button onclick="hepsiniYenile()">⟳ Yenile</button>
</div>
<p class="not" id="ust"></p>

<section><h2>Portföyler</h2><div class="izgara" id="kartlar">yükleniyor…</div></section>

<section><h2>Tur eğrileri <span class="not">(tur başlangıcından beri)</span></h2>
 <div class="sekme" id="sekmeler"></div>
 <div class="kart"><div id="grafik"></div>
   <div class="not" id="grNot"></div></div></section>

<section><h2>Tam geçmiş simülasyonu <span class="not">(2017→bugün · sabit noktalar · slipaj yok)</span></h2>
 <table id="simTablo"><thead><tr><th>portföy</th><th>getiri</th><th>yıllık</th>
   <th>maksDD</th><th>işlem</th><th>vs al-tut</th></tr></thead><tbody></tbody></table>
 <p class="not">Geçmiş sonuçlar Faz 3 eşiklerinden bağımsızdır — tek-blok
 yoğunluğu ölçülmeden yorumlanmaz.</p></section>

<section><h2>§3.9 Funding harvesting — AİLE KAPANDI</h2>
 <table id="funTablo"><thead><tr><th>sembol</th><th>yıllık net</th><th>E1 ≥%8</th>
   <th>E2 ≥%0</th><th>E3 ≤4/ay</th></tr></thead><tbody></tbody></table>
 <p class="not">E2 (rejim dayanıklılığı) her iki sembolde kaldı → önceden
 sabitlenen kurala göre aile kapandı. Eşiğe yakınlık gevşetme gerekçesi değildir.</p></section>

<section><h2>Son emirler</h2>
 <table id="emirTablo"><thead><tr><th>zaman</th><th>portföy</th><th>yön</th>
   <th>fiyat</th><th>miktar</th><th>ücret</th></tr></thead><tbody></tbody></table></section>

<section><h2>Makine & ölçüm</h2><div class="izgara" id="makineKartlar"></div>
 <p class="not">Karar kayıtları: PROJE_KURALLARI §3.8 (kâğıt ticaret turu),
 §3.9 (funding) · repo kilidi §6.1 geçerli · eşikler sonuçtan önce sabitlenmiştir (K9).</p></section>

<script>
const $=id=>document.getElementById(id);
function fmt(x){return x==null?'—':Number(x).toLocaleString('tr-TR',{maximumFractionDigits:2})}
function sinif(v){return v>=0?'pozitif':'negatif'}
function saat(){ $('saat').textContent=new Date().toLocaleTimeString('tr-TR'); }
setInterval(saat,1000); saat();

async function jget(u){const r=await fetch(u);if(!r.ok)throw new Error(await r.text());return r.json()}

let secili=null;

async function ozetCek(){
 const o=await jget('/api/ozet');
 $('ust').innerHTML=`Tur başlangıcı <b>${o.tur_baslangici}</b> · sermaye ${fmt(o.sermaye)} USDT/portföy · sunucu ${o.sunucu_utc} UTC`+
   (o.veri_eski_saat>48?` · <span style="color:#fbbf24">⚠ veri eski (${o.veri_eski_saat.toFixed(0)} sa)</span>`:'');
 $('kartlar').innerHTML=o.portfoyler.map(p=>{
   const fark=p.vs_altut_pp==null?'':`<div class="not">vs al-tut:
     <span class="${sinif(p.vs_altut_pp)}">${p.vs_altut_pp>=0?'+':''}${fmt(p.vs_altut_pp)} pp</span></div>`;
   const rozet=p.pozisyon===1?'<span class="rozet-poz">POZİSYONDA</span>'
                             :'<span class="rozet-poz rozet-duz">DÜZ</span>';
   return `<div class="kart"><h3>${p.ad}</h3>${rozet}
     <div class="buyuk ${sinif(p.getiri_yuzde)}">${p.getiri_yuzde>=0?'+':''}${fmt(p.getiri_yuzde)}%</div>
     <div class="not">equity ${fmt(p.equity)} USDT</div>
     <div class="not">${p.islem_sayisi} işlem · ücret ${fmt(p.toplam_ucret)}</div>${fark}</div>`;
 }).join('');

 // sekmeler
 if(!secili && o.portfoyler.length) secili=o.portfoyler[0].ad;
 $('sekmeler').innerHTML=o.portfoyler.map(p=>
  `<label><input type="radio" name="sk" value="${p.ad}" ${p.ad===secili?'checked':''}
    onchange="secili='${p.ad}';egriCek()"><span>${p.ad}</span></label>`).join('');

 // makine kartları
 const m=o.makine;
 $('makineKartlar').innerHTML=[
  ['Sonda süreci', m.pid_goruntu==='python.exe'?`çalışıyor (PID ${m.pid})`:(m.pid?`BİLİNMEYEN (${m.pid_goruntu})`:'kapalı')],
  ['Son ölçüm kaydı', m.son_kayit_dk==null?'—':`${fmt(m.son_kayit_dk)} dk önce`],
  ['Ölçüm penceresi', m.pencere_bitti?'DOLDU':`bitiş: ${m.pencere_bitis_utc}`],
  ['Veri yaşı', `${fmt(o.veri_eski_saat)} saat`],
 ].map(([a,b])=>`<div class="kart"><h3>${a}</h3><div>${b}</div></div>`).join('');
}

async function egriCek(){
 if(!secili)return;
 const e=await jget('/api/egri?ad='+encodeURIComponent(secili));
 const q=e.equity||[]; if(q.length<2){$('grafik').textContent='veri yok';return}
 const w=820,h=180,min=Math.min(...q),max=Math.max(...q),rg=(max-min)||1;
 const pts=q.map((v,i)=>`${(i/(q.length-1)*w).toFixed(1)},${(h-8-(v-min)/rg*(h-20)).toFixed(1)}`).join(' ');
 const son=q[q.length-1], ilk=q[0];
 const renk=son>=ilk?'#22c55e':'#ef4444';
 $('grafik').innerHTML=`<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}">
   <line x1="0" x2="${w}" y1="${h-8-((ilk-min)/rg*(h-20))}" y2="${h-8-((ilk-min)/rg*(h-20))}"
     stroke="#334155" stroke-dasharray="4 4"/>
   <polyline points="${pts}" stroke="${renk}"/></svg>`;
 $('grNot').textContent=`başlangıç ${fmt(ilk)} → şimdi ${fmt(son)} USDT · ${q.length} gün/bar`;
}

function tabloDoldur(id,satirlar){
 $(id).querySelector('tbody').innerHTML=satirlar.join('')||'<tr><td colspan="6">—</td></tr>';
}

async function digerleriniCek(){
 const sim=(await jget('/api/sim')).sonuclar||[];
 tabloDoldur('simTablo',sim.map(r=>`<tr><td>${r.etiket}</td><td class="${sinif(r.getiri_yuzde)}">${r.getiri_yuzde}%</td>
   <td>${r.yillik_getiri_yuzde}%</td><td>${r.maks_dusus_yuzde}%</td><td>${r.islem_sayisi}</td>
   <td>${r.vs_altut_puan!=null?(r.vs_altut_puan>=0?'+':'')+r.vs_altut_puan+' pp':'taban'}</td></tr>`));
 const fn=(await jget('/api/funding')).sonuclar||[];
 tabloDoldur('funTablo',fn.map(r=>{
   const i=(ok)=>ok?'✓':'✗'; const c=(ok)=>ok?'pozitif':'negatif';
   return `<tr><td>${r.sembol}</td><td class="${sinif(r.yillik_net_yuzde)}">${r.yillik_net_yuzde}%</td>
     <td class="${c(r.esik_gecer.E1_ge8)}">${i(r.esik_gecer.E1_ge8)} (${r.E1_medyan_365g_yuzde}%)</td>
     <td class="${c(r.esik_gecer.E2_ge0)}">${i(r.esik_gecer.E2_ge0)} (${r.E2_enkotu_90g_yuzde}%)</td>
     <td class="${c(r.esik_gecer.E3_le4)}">${i(r.esik_gecer.E3_le4)} (${r.E3_degisim_per_ay}/ay)</td></tr>`}));
 const ev=await jget('/api/olaylar');
 tabloDoldur('emirTablo',(ev.emirler||[]).map(o=>`<tr><td>${o.zaman??'-'}</td><td>${o.portfoy}</td>
   <td class="${o.yon==='AL'?'pozitif':'negatif'}">${o.yon}</td><td>${fmt(o.fiyat)}</td>
   <td>${fmt(o.miktar)}</td><td>${fmt(o.ucret)}</td></tr>`));
}

function hepsiniYenile(){Promise.allSettled([ozetCek(),egriCek(),digerleriniCek()])}
hepsiniYenile();
setInterval(hepsiniYenile,30000);
</script></body></html>"""


def main() -> int:
    aparat = argparse.ArgumentParser(description="Faz 5 canlı izleme sunucusu")
    aparat.add_argument("--port", type=int, default=None)
    args = aparat.parse_args()

    cfg = konfig.yukle()
    port = args.port or int(cfg.al("faz5.panel_port", 8765))
    adres = ("127.0.0.1", port)
    sunucu = ThreadingHTTPServer(adres, Panel)
    url = f"http://127.0.0.1:{port}"
    print(f"Faz 5 canlı panel: {url}  (Ctrl+C ile durdur)")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
