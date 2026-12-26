"""Das Tor zwischen Hermes und den kostenlosen Gehirnen (25.12.2026). Läuft in einer eigenen kleinen Kiste im Linux.

Hermes hat kein Internet und kennt keinen Schlüssel. Er erreicht nur dieses Tor, und das leitet ausschließlich Gespräche an
OpenRouter weiter – nur an kostenlose Gehirne (:free) und nur eine begrenzte Zahl. Ist eines überlastet, kommt das nächste dran.
"""
import http.client
import json
import ssl
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ERLAUBT = ("messages", "tools", "tool_choice", "parallel_tool_calls", "stream", "stream_options", "temperature", "top_p", "stop",
           "max_tokens", "max_completion_tokens", "reasoning", "response_format")      # nichts, was Geld kosten könnte (z. B. plugins)
MAX_BYTES = 8 * 2**20


class Tor:
    def __init__(self, schluessel, modelle, grenze=80, pausen=(0, 8, 20)):
        self.schluessel, self.pausen, self.grenze = schluessel, pausen, grenze
        self.modelle = [m for m in modelle if str(m).endswith(":free")]
        self.anfragen, self.benutzt, self.lock = 0, [], threading.Lock()

    def darf(self):
        with self.lock:
            self.anfragen += 1
            return self.anfragen <= self.grenze

    def senden(self, koerper):
        c = http.client.HTTPSConnection("openrouter.ai", timeout=240, context=ssl.create_default_context())
        c.request("POST", "/api/v1/chat/completions", json.dumps(koerper).encode("utf-8"),
                  {"Authorization": "Bearer " + self.schluessel, "Content-Type": "application/json"})
        return c.getresponse()

    def fragen(self, wunsch):
        """-> Antwort des ersten Gehirns, das kann, oder (Status, Text)"""
        koerper = {k: wunsch[k] for k in ERLAUBT if k in wunsch}
        letzter = (503, "Kein kostenloses Gehirn eingerichtet.")
        for pause in self.pausen:
            time.sleep(pause)
            for m in list(self.modelle):
                if not self.darf():
                    return 402, "Grenze für diese Aufgabe erreicht."
                try:
                    r = self.senden({**koerper, "model": m})
                except OSError as e:
                    letzter = (502, type(e).__name__)
                    continue
                if r.status == 200:
                    with self.lock:                                # wer antwortet, bleibt vorn
                        self.modelle.remove(m) if m in self.modelle else None
                        self.modelle.insert(0, m)
                        if m not in self.benutzt:
                            self.benutzt.append(m); print("GEHIRN " + m, flush=True)
                    return r
                text = r.read(2000).decode("utf-8", "replace")
                letzter = (r.status, text)
                print(f"NEIN {m} {r.status}", flush=True)
                if r.status == 401:
                    return letzter
        return letzter


def bediener(tor):
    class B(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, *a):
            pass

        def _json(self, status, d):
            b = json.dumps(d).encode("utf-8")
            self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            if self.path.rstrip("/") == "/v1/models":
                return self._json(200, {"object": "list", "data": [{"id": "werkstatt", "object": "model", "context_length": 128000}]})
            self._json(404, {"error": {"message": "gibt es nicht"}})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if self.path.rstrip("/") != "/v1/chat/completions" or not 0 < n <= MAX_BYTES:
                return self._json(404, {"error": {"message": "gibt es nicht"}})
            try:
                wunsch = json.loads(self.rfile.read(n))
                assert isinstance(wunsch, dict)
            except (ValueError, AssertionError):
                return self._json(400, {"error": {"message": "unlesbar"}})
            r = tor.fragen(wunsch)
            if isinstance(r, tuple):
                return self._json(r[0], {"error": {"message": r[1][:1500], "code": r[0]}})
            self.send_response(200); self.send_header("Content-Type", r.getheader("Content-Type") or "application/json"); self.end_headers()
            try:
                while stueck := r.read1(65536):
                    self.wfile.write(stueck); self.wfile.flush()
            except OSError:
                pass
    return B


if __name__ == "__main__":
    a = json.load(open(sys.argv[1], encoding="utf-8"))
    s = ThreadingHTTPServer(("0.0.0.0", 8080), bediener(Tor(a["schluessel"], a["modelle"], a["grenze"])))
    print("BEREIT", flush=True)
    s.serve_forever()
