"""V2 — Dashboard V2 sunucusu (hafif HTTP).

`/api/v2` → JSON snapshot (v2.panel_verisi.snapshot).
`/`       → basit HTML panel.

Bağımsız çalışır; mevcut 40_panel_sunucu.py ile ÇAKIŞMAZ (farklı port).
Borsaya GİTMEZ; yalnızca ölçüm dosyalarını okur.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from quant import config as konfig
from quant.v2 import panel_verisi as pv


PANEL_HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>QUANT V2 Panel</title><style>body{font-family:monospace;background:#0b0e14;color:#cdd6f4;padding:1rem}
h1{color:#89b4fa}.k{color:#94e2d5}.w{color:#f38ba8}.o{color:#fab387}
table{border-collapse:collapse}td{padding:.2rem .6rem;border-bottom:1px solid #313244}</style>
</head><body><h1>QUANT V2 — Canlı Panel</h1>
<div id="app">yükleniyor…</div>
<script>
async function y(){const r=await fetch('/api/v2');const d=await r.json();
const g=d.guvenlik||{};const p=d.portfoy||{};const u=d.uzlasma||{};
const cls=x=>x==='BELIRSIZ'?'w':(x==='TAMAM'?'k':'o');
const row=(k,v)=>`<tr><td>${k}</td><td>${v}</td></tr>`;
document.getElementById('app').innerHTML=`<table>
${row('Process',d.process_alive?'<span class=k>CANLI</span>':'<span class=w>KOPUK</span>')}
${row('Testnet Kilitli',g.testnet_kilitli?'<span class=k>EVET (güvenli)</span>':'<span class=w>HAYIR!</span>')}
${row('Gizli Sızıntısı',g.gizli_sizintisi?'<span class=w>VAR!</span>':'<span class=k>yok</span>')}
${row('Çalışma Değeri',(p.calisma_deger_usdt??0).toFixed(2)+' USDT')}
${row('Pozisyon',p.pozisyon??'?')}
${row('İşlem Sayısı',p.islem_sayisi??'?')}
${row('Uzlaşma',`<span class=${cls(u.sinif)}>${u.sinif||'-'}</span>`)}
${row('Pipeline Edge',d.pipeline&&d.pipeline.robust_kenar?'<span class=k>ROBUST</span>':'<span class=o>NO ROBUST EDGE</span>')}
</table>`;}
setInterval(y,3000);y();
</script></body></html>"""


def _handler_factory(kalp, durum, gunluk, faz6):
    class H(BaseHTTPRequestHandler):
        def _snapshot(self):
            return pv.snapshot(kalp_yolu=kalp, durum_yolu=durum,
                               gunluk_yolu=gunluk, faz6_config=faz6)

        def do_GET(self):
            if self.path.startswith("/api/v2"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(self._snapshot(),
                                            ensure_ascii=False).encode("utf-8"))
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(PANEL_HTML.encode("utf-8"))

        def log_message(self, *a):
            return
    return H


def main(port: int = 8086) -> None:
    cfg = konfig.yukle()
    f6 = cfg.get("faz6", {})
    kok = Path(cfg.get("measurements_kok", "measurements"))
    kalp = str(kok / "faz6" / "kalp_atisi.json")
    durum = str(kok / "faz6" / "durum.json")
    gunluk = str(kok / "faz6" / "emir_gunlugu.jsonl")
    srv = HTTPServer(("127.0.0.1", port), _handler_factory(kalp, durum, gunluk, f6))
    print(f"V2 Panel dinleniyor: http://127.0.0.1:{port}/  (Ctrl+C ile dur)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    import sys
    p = int(sys.argv[1]) if len(sys.argv) > 1 else 8086
    main(p)
