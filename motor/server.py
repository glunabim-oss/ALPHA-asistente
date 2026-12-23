"""Transporte HTTP de bucle local. Sin decisiones de negocio en las rutas."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sys
import threading
import uuid

from .blackbox import note as note_fail
from .contracts import File, Problem
from .harness import Harness

WEB = Path(__file__).resolve().parent.parent / "ui"
# La pantalla es la cara. El panel de antes (proyectos, reuniones, ajustes)
# sigue entero, detras de /panel.
FILES = {"/": ("index.html", "text/html"), "/cara.css": ("cara.css", "text/css"),
         "/cara.js": ("cara.js", "text/javascript"),
         "/puente.js": ("puente.js", "text/javascript"),
         "/rostro.jpg": ("rostro.jpg", "image/jpeg"),
         "/cerrados.jpg": ("cerrados.jpg", "image/jpeg"),
         "/boca1.jpg": ("boca1.jpg", "image/jpeg"),
         "/boca2.jpg": ("boca2.jpg", "image/jpeg"),
         "/panel": ("panel.html", "text/html"), "/ui.css": ("ui.css", "text/css"),
         "/alpha.js": ("alpha.js", "text/javascript"), "/voice.js": ("voice.js", "text/javascript"),
         "/talk.js": ("talk.js", "text/javascript"),
         "/meeting.js": ("meeting.js", "text/javascript"),
         "/icono.svg": ("icono.svg", "image/svg+xml")}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class LocalServer(ThreadingHTTPServer):
    def __init__(self, harness: Harness):
        self.harness = harness
        self.key = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", 0), Handler)
        self.authority = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.authority

    @property
    def link(self):
        return self.origin + "/#" + self.key

    def handle_error(self, request, client_address):
        """Una ventana cerrada a mitad de una operación no es un fallo que informar."""
        kind = sys.exc_info()[0]
        if kind is None or not issubclass(kind, (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: LocalServer
    timeout = 30
    server_version = "ALPHA"
    sys_version = ""

    def log_message(self, *args):
        pass

    def reply(self, data, status=200, mime="application/json; charset=utf-8", run_id=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                         "form-action 'none'; media-src blob:; object-src 'none'")
        if run_id:
            self.send_header("X-Alpha-Run", run_id)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        return self.headers.get_all("Host") == [self.server.authority]

    def do_GET(self):
        if not self.valid_host() or self.path not in FILES:
            self.reply({}, 404)
            return
        file, mime = FILES[self.path]
        # Una imagen no lleva juego de caracteres: decirlo seria mentir sobre lo que es.
        text = not mime.startswith("image/") or mime == "image/svg+xml"
        self.reply((WEB / file).read_bytes(), mime=mime + ("; charset=utf-8" if text else ""))

    def do_POST(self):
        if (not self.valid_host() or self.headers.get_all("Origin") != [self.server.origin]
                or not secrets.compare_digest(self.headers.get("X-Alpha", "").encode(),
                                              self.server.key.encode())
                or not self.path.startswith("/api/")):
            self.reply({"error": "Abre la ventana desde el iniciador de ALPHA."}, 403)
            return
        action = self.path[5:]
        run_id = uuid.uuid4().hex
        lengths = self.headers.get_all("Content-Length", [])
        size = -1
        if (not self.headers.get_all("Transfer-Encoding") and len(lengths) == 1
                and lengths[0].isascii() and lengths[0].isdigit() and len(lengths[0]) <= 10):
            size = int(lengths[0])
        try:
            result = self.server.harness.run(run_id, action, size, self.rfile.read)
        except Problem as exc:
            # El motivo vivia solo en la pantalla y se perdia. Aqui queda, unido
            # a la bitacora por el run_id, para poder contarlo despues.
            note_fail(run_id, action, exc.code, str(exc), exc.status)
            self.reply({"error": str(exc), "code": exc.code, "run_id": run_id},
                       exc.status, run_id=run_id)
        else:
            try:
                if isinstance(result, File):
                    self.reply(result.data, mime=result.mime, run_id=run_id)
                else:
                    self.reply(result, run_id=run_id)
            finally:
                if action == "quit":
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
