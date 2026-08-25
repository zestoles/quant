"""V2 — CAMPAIGN-8 §26: Command Center HTTP servisi (kalıcı).

http://127.0.0.1:8086/
  /                     -> docs/command_center.html (SPA)
  /research.json        -> araştırma sayfası verisi
  /api/snapshot.json    -> canlı durum snapshot'ı (UI 60 sn'de poll eder)
  /api/health           -> servis canlılık ping'i

Tek örnek: port meşgulse sessizce çık (zaten çalışan örnek var).
Her istek heartbeat dosyasını günceller (watchdog görünürlüğü).
Yalnızca localhost dinler; salt-okunur; emir gönderme yolu YOKTUR.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KOK = r"C:\quant"
DOCS = os.path.join(KOK, "docs")
MSR = os.path.join(KOK, "measurements")
HB = os.path.join(MSR, "shadow", "cc_server_heartbeat.json")


def beat():
    os.makedirs(os.path.dirname(HB), exist_ok=True)
    json.dump({"last_request_utc": datetime.now(timezone.utc).isoformat()},
              open(HB, "w", encoding="utf-8"))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):        # konsolu kirletme
        pass

    def _send(self, code, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        beat()
        yol = self.path.split("?")[0]
        if yol in ("/", "/index.html", "/command_center.html"):
            p = os.path.join(DOCS, "command_center.html")
            if os.path.exists(p):
                return self._send(200, open(p, "rb").read(), "text/html; charset=utf-8")
            return self._send(404, b"not generated yet", "text/plain")
        if yol == "/api/snapshot.json":
            p = os.path.join(MSR, "ui_snapshot.json")
            if os.path.exists(p):
                return self._send(200, open(p, "rb").read(),
                                  "application/json")
            return self._send(503, b"{}", "application/json")
        if yol == "/api/research.json":
            p = os.path.join(DOCS, "research.json")
            if os.path.exists(p):
                return self._send(200, open(p, "rb").read(),
                                  "application/json")
            return self._send(503, b"[]", "application/json")
        if yol == "/api/health":
            return self._send(200,
                              json.dumps({"ok": True, "service":
                                          "cc_server"}).encode(),
                              "application/json")
        if yol == "/api/alerts.json":
            p = os.path.join(MSR, "alerts", "unresolved.json")
            return self._send(200, open(p, "rb").read()
                              if os.path.exists(p) else b'{"alerts":[]}',
                              "application/json")
        if yol == "/api/integrity.json":
            p = os.path.join(MSR, "evidence_integrity.json")
            return self._send(200, open(p, "rb").read()
                              if os.path.exists(p) else b'{"pass":null}',
                              "application/json")
        if yol == "/api/canary.json":
            rk = os.path.join(KOK, "reports", "canary_rehearsal")
            if os.path.isdir(rk):
                son = max((os.path.join(rk, f) for f in os.listdir(rk)
                           if f.endswith(".json")),
                          key=os.path.getmtime, default=None)
                if son:
                    return self._send(200, open(son, "rb").read(),
                                      "application/json")
            return self._send(503, b'{"durum":"NOT RUN"}',
                              "application/json")
        if yol == "/api/reports.json":
            p = os.path.join(DOCS, "reports_index.json")
            if os.path.exists(p):
                return self._send(200, open(p, "rb").read(),
                                  "application/json")
            return self._send(503, b"{}", "application/json")
        # statik: research.json vb. docs içinden güvenli okuma
        guvenli = os.path.realpath(os.path.join(DOCS, yol.lstrip("/")))
        if guvenli.startswith(os.path.realpath(DOCS)) and \
                os.path.exists(guvenli):
            ct = ("application/json" if guvenli.endswith(".json")
                  else "text/html; charset=utf-8")
            return self._send(200, open(guvenli, "rb").read(), ct)
        return self._send(404, b"not found", "text/plain")


if __name__ == "__main__":
    class Sunucu(ThreadingHTTPServer):
        allow_reuse_address = False   # Windows çift-bind engeli
        daemon_threads = True

    try:
        srv = Sunucu(("127.0.0.1", 8086), H)
    except OSError:
        print("port 8086 zaten kullanımda — tek-örnek kuralı, çıkılıyor")
        raise SystemExit(0)
    print("Command Center: http://127.0.0.1:8086/")
    srv.serve_forever()
