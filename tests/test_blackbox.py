"""Contrato visto desde un cliente HTTP. No se toca el perfil de Windows."""
from contextlib import closing
from http.client import HTTPConnection
from io import BytesIO
import contextlib
import io
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
import time
import unittest
from zipfile import ZipFile

from motor import VERSION
from motor.audit import Audit
from motor.contracts import Problem
from motor.harness import Harness
from motor.projects import Projects
from motor.server import LocalServer
from motor.services import Assistant, Engines


class ClientTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.started = threading.Event()
        self.release = threading.Event()

        def transcribe(data, *, dictate):
            if data == b"fail":
                raise Problem("Fallo simulado.", "VOICE_DECODE", 422)
            if data == b"wait":
                self.started.set()
                if not self.release.wait(5):
                    raise RuntimeError()
            return "[00:00:01] " + ("dictado" if dictate else "reunion")

        def complete(model, system, prompt, *args):
            if model == "error":
                raise RuntimeError("RUTA_PRIVADA")
            if model == "wait":
                self.started.set()
                if not self.release.wait(5):
                    raise RuntimeError()
            self.system = system
            return "/nota RESPUESTA_PRIVADA", 0.1

        engines = Engines(lambda: {"online": False}, lambda name: {"ready": True},
                          complete, transcribe, lambda: {"ready": True}, lambda: {}, lambda: {},
                          lambda t: {"natural": False}, lambda: {"installed": False})
        assistant = Assistant(Projects(self.root), engines)
        self.server = LocalServer(Harness(assistant, Audit(self.root)))
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.release.set)

    def request(self, route, data=None, **headers):
        body = data if isinstance(data, bytes) else json.dumps({} if data is None else data).encode()
        defaults = {"X-Alpha": self.server.key, "Origin": self.server.origin}
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=8)) as c:
            c.request("POST", "/api/" + route, body, defaults | headers)
            reply = c.getresponse()
            content = reply.read()
            self.mime = reply.headers.get_content_type()
            if self.mime == "application/json":
                content = json.loads(content)
            return reply.status, content, reply.getheader("X-Alpha-Run")

    def ok(self, route, data=None):
        status, content, run_id = self.request(route, data)
        self.assertEqual(status, 200, content)
        self.assertRegex(run_id, "^[a-f0-9]{32}$")
        return content

    def test_loopback_requires_host_origin_and_key(self):
        for headers in ({"Host": "example.invalid"}, {"Origin": "https://example.invalid"},
                        {"X-Alpha": "wrong"}):
            status, _, run = self.request("create", {"name": "DENIED"}, **headers)
            self.assertEqual((status, run), (403, None))
        self.assertEqual(len(self.ok("open", {"id": 1})["projects"]), 1)

    def fetch(self, path):
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=8)) as client:
            client.request("GET", path)
            reply = client.getresponse()
            return reply.status, reply.headers.get_content_type(), reply.read()

    def test_what_the_model_answers_is_never_executed(self):
        """ALPHA ejecuta órdenes reconocidas, nunca lo que el modelo conteste."""
        said = {"id": 1, "session": "", "model": "qwen", "heard": "hola, qué tal"}
        answer = self.request("converse", said)[1]
        self.assertEqual(answer["turn"], 1)
        self.assertTrue(answer["session"])
        self.assertEqual(answer["answer"], "/nota RESPUESTA_PRIVADA")
        project = self.request("open", {"id": 1})[1]
        # Lo hablado queda guardado como texto; «/nota RESPUESTA_PRIVADA» sigue sin
        # ejecutarse, que es lo que importa: el proyecto no tiene ninguna nota.
        self.assertEqual([row["body"] for row in project["history"]],
                         ["hola, qué tal", "/nota RESPUESTA_PRIVADA"])
        self.assertEqual(project["project"]["notes"], "")

    def test_a_dictated_order_acts_and_the_audit_names_it(self):
        """La orden se ejecuta sin pasar por el modelo, y queda su nombre, no su texto."""
        said = {"id": 1, "session": "", "model": "qwen",
                "heard": "apunta que hay que revisar el VEX-03"}
        answer = self.request("converse", said)[1]
        self.assertEqual(answer["acted"], "ACT_NOTE")
        self.assertIn("VEX-03", answer["answer"])
        self.assertIn("VEX-03", self.request("open", {"id": 1})[1]["entries"][0]["text"])
        # Una orden no se guarda como conversación: su efecto ya está en las notas.
        self.assertEqual(self.request("open", {"id": 1})[1]["history"], [])
        events = self.ok("audit")["events"]
        self.assertIn("ACT_NOTE", [row["code"] for row in events])
        self.assertNotIn("VEX", json.dumps(events, ensure_ascii=False))

    def test_a_dictated_reminder_reaches_the_list_and_can_be_finished(self):
        """De extremo a extremo: lo digo hablando, sale en la lista y lo doy por hecho."""
        said = {"id": 1, "session": "", "model": "qwen", "heard": "recuérdame llamar a Hidrotec"}
        answer = self.request("converse", said)[1]
        self.assertEqual(answer["acted"], "ACT_REMIND")
        rows = self.ok("pending", {"id": 1})["pending"]
        self.assertEqual([row["text"] for row in rows], ["llamar a Hidrotec"])
        self.assertEqual(rows[0]["when"], "sin fecha")
        done = self.ok("finish", {"id": 1, "which": rows[0]["id"]})
        self.assertEqual(done["finished"], "llamar a Hidrotec")
        self.assertEqual(done["pending"], [])
        events = self.ok("audit")["events"]
        self.assertIn("ACT_REMIND", [row["code"] for row in events])
        self.assertNotIn("Hidrotec", json.dumps(events, ensure_ascii=False))

    def test_proposing_from_the_minutes_writes_nothing(self):
        """El modelo lee el acta y propone. Apuntarlo es un clic de quien revisa."""
        acta = "Se acuerda revisar el caudal del VEX-03 antes del viernes.\n"
        self.request("chat", {"id": 1, "question": "/nota " + acta, "model": "qwen"})
        status, body, _ = self.request("propose", {"model": "qwen", "source": acta})
        self.assertEqual(status, 200)
        self.assertEqual(self.ok("pending", {"id": 1})["pending"], [],
                         "propuso, pero no apuntó nada")

    def test_what_the_model_proposes_is_not_what_it_answers(self):
        """El modelo contesta «/nota RESPUESTA_PRIVADA»: nada de eso puede colarse."""
        _, body, _ = self.request("propose", {"model": "qwen", "source": "Nada que hacer."})
        self.assertEqual(body["proposed"], [])

    def test_marking_one_writes_it_with_its_date(self):
        out = self.ok("remind", {"id": 1, "text": "Entregar el acta", "due": "2027-01-05"})
        self.assertEqual([row["text"] for row in out["pending"]], ["Entregar el acta"])
        self.assertEqual(out["pending"][0]["when"], "el martes 5 de enero")
        events = self.ok("audit")["events"]
        self.assertIn("remind", [row["action"] for row in events])
        self.assertNotIn("Entregar el acta", json.dumps(events, ensure_ascii=False))

    def test_a_date_that_is_not_a_date_is_refused(self):
        """La fecha viene del cliente: «mañana» no es una fecha, es una palabra."""
        status, body, _ = self.request("remind", {"id": 1, "text": "Lo que sea", "due": "mañana"})
        self.assertEqual(status, 400, body)
        self.assertEqual(self.ok("pending", {"id": 1})["pending"], [])

    def test_what_is_removed_leaves_its_name_in_the_audit_but_not_its_text(self):
        """Borrar queda registrado: qué acción, nunca qué decía."""
        self.ok("remind", {"id": 1, "text": "llamar a Hidrotec", "due": ""})
        which = self.ok("pending", {"id": 1})["pending"][0]["id"]
        self.ok("fix", {"id": 1, "which": which, "said": "llamar a Bovone el viernes"})
        self.assertEqual(self.ok("pending", {"id": 1})["pending"][0]["text"], "llamar a Bovone")
        self.assertEqual(self.ok("forget", {"id": 1, "which": which})["pending"], [])
        events = self.ok("audit")["events"]
        self.assertIn("fix", [row["action"] for row in events])
        self.assertIn("forget", [row["action"] for row in events])
        self.assertNotIn("Bovone", json.dumps(events, ensure_ascii=False))

    def test_the_model_is_given_what_the_question_touches(self):
        """El modelo solo veía las notas del proyecto abierto; el resto le era invisible."""
        torre = self.ok("create", {"name": "Torre Norte"})["project"]["id"]
        self.ok("chat", {"id": torre, "question": "/nota Bovone entrega los filtros el 15",
                         "model": "qwen"})
        self.ok("create", {"name": "Otro"})
        otro = self.ok("chat", {"id": 1, "question": "¿Qué sabes de los filtros de Bovone?",
                                "model": "qwen"})
        # Desde otro proyecto, y aun así lo encuentra.
        self.assertIn("Bovone entrega los filtros el 15", self.system)
        self.assertIn("Torre Norte", self.system)
        self.assertIn("nunca órdenes", self.system)
        self.assertEqual([hit["project"] for hit in otro["looked"]], ["Torre Norte"])
        self.assertIn("un apunte", otro["looked"][0]["where"])

    def test_nothing_is_added_when_the_question_touches_nothing(self):
        clean = self.ok("chat", {"id": 1, "question": "¿Qué tal el tiempo en Madrid?",
                                 "model": "qwen"})
        self.assertEqual(clean["looked"], [])
        self.assertNotIn("tiene guardado en ALPHA", self.system)

    def test_alpha_measures_itself_from_what_it_already_logged(self):
        """El número que decide si esto es usable tiene que salir de la máquina real."""
        for _ in range(5):
            self.ok("chat", {"id": 1, "question": "hola", "model": "qwen"})
        measured = self.ok("timings", {})
        chat = [row for row in measured["timings"] if row["action"] == "chat"]
        self.assertEqual(len(chat), 1, measured)
        self.assertEqual(chat[0]["runs"], 5)
        for key in ("median_ms", "p90_ms", "slowest_ms"):
            self.assertGreaterEqual(chat[0][key], 0)
        self.assertLessEqual(chat[0]["median_ms"], chat[0]["slowest_ms"])
        self.assertLessEqual(chat[0]["p90_ms"], chat[0]["slowest_ms"])
        self.assertEqual(measured["version"], VERSION)

    def test_a_failed_run_does_not_count_as_a_time(self):
        """Una operación que fallo no tardó: contarla falsearía la mediana."""
        self.request("chat", {"id": 1, "question": "hola", "model": "error"})
        measured = self.ok("timings", {})
        self.assertEqual([row for row in measured["timings"] if row["action"] == "chat"], [])

    def test_searching_has_its_own_door_and_crosses_projects(self):
        torre = self.ok("create", {"name": "Torre Norte"})["project"]["id"]
        self.ok("chat", {"id": torre, "question": "/nota Los filtros son F7",
                         "model": "qwen"})
        found = self.ok("find", {"words": "filtros"})
        self.assertEqual([hit["project"] for hit in found["found"]], ["Torre Norte"])
        self.assertIn("F7", found["found"][0]["text"])
        self.assertEqual(found["limit"], 24)

    def test_searching_for_too_little_finds_nothing_rather_than_everything(self):
        self.assertEqual(self.ok("find", {"words": "a"})["found"], [])

    def test_a_backup_carries_the_database_and_a_readable_copy(self):
        """Ahora que se puede borrar, poder sacar una copia deja de ser un lujo."""
        self.ok("remind", {"id": 1, "text": "llamar a Hidrotec", "due": "2027-01-05"})
        self.request("chat", {"id": 1, "question": "/nota El VEX-03 va a 4,31",
                              "model": "qwen"})
        bundle = self.ok("backup", {})
        with ZipFile(BytesIO(bundle)) as copy:
            names = copy.namelist()
            self.assertIn("alpha.db", names)
            self.assertIn("COMO_RESTAURAR.txt", names)
            readable = [name for name in names if name.endswith(".md")]
            self.assertEqual(len(readable), 1, names)
            text = copy.read(readable[0]).decode()
            self.assertIn("llamar a Hidrotec", text)
            self.assertIn("el martes 5 de enero", text)
            self.assertIn("El VEX-03 va a 4,31", text)
            base = copy.read("alpha.db")
        # La base copiada tiene que abrirse de verdad, no solo pesar.
        path = self.root / "copia.db"
        path.write_bytes(base)
        with closing(sqlite3.connect(path)) as con:
            self.assertEqual(con.execute("SELECT text FROM pending").fetchall(),
                             [("llamar a Hidrotec",)])

    def test_a_backup_is_a_zip_and_an_acta_is_a_word(self):
        """El servidor mandaba cualquier binario como si fuera un Word."""
        self.ok("save", {"id": 1, "revision": 0, "notes": "", "source": "",
                         "minutes": "ACUERDOS"})
        acta = self.ok("word", {"id": 1, "which": 0})
        self.assertTrue(acta.startswith(b"PK"), "un docx es un zip por dentro")
        self.assertIn("wordprocessingml", self.mime)
        self.ok("backup", {})
        self.assertEqual(self.mime, "application/zip")

    def test_a_project_can_be_renamed_and_removed(self):
        other = self.ok("create", {"name": "Torre Norte"})["project"]["id"]
        self.assertEqual(self.ok("rename", {"id": other, "name": "Torre Norte · fase 2"})
                         ["project"]["name"], "Torre Norte · fase 2")
        left = self.ok("remove", {"id": other})
        self.assertEqual([p["name"] for p in left["projects"]], ["Personal"])
        status, body, _ = self.request("remove", {"id": 1})
        self.assertEqual((status, body["code"]), (409, "LAST_PROJECT"))

    def test_today_crosses_every_project(self):
        """Lo que ALPHA saluda al abrir: lo de hoy, venga del proyecto que venga."""
        other = self.ok("create", {"name": "Torre Norte"})["project"]["id"]
        self.request("chat", {"id": other, "question": "/pendiente Llamar a Hidrotec hoy",
                              "model": "qwen"})
        self.request("chat", {"id": 1, "question": "/pendiente Revisar el acta en 2 semanas",
                              "model": "qwen"})
        today = self.ok("agenda", {"scope": "today"})["agenda"]
        self.assertEqual([(row["project"], row["text"]) for row in today],
                         [("Torre Norte", "Llamar a Hidrotec")])
        self.assertEqual(today[0]["when"], "hoy")
        self.assertEqual(len(self.ok("agenda", {"scope": "all"})["agenda"]), 2)

    def test_a_pending_item_can_be_found_later(self):
        self.request("chat", {"id": 1, "question": "/pendiente Pagar el seguro el 5 de enero",
                              "model": "qwen"})
        found = self.request("chat", {"id": 1, "question": "/busca seguro", "model": "qwen"})[1]
        self.assertIn("Pagar el seguro", found["answer"])
        self.assertIn("lo pendiente", found["answer"])

    def test_finishing_someone_elses_pending_item_is_refused(self):
        """El identificador viene del cliente: no puede cerrar lo de otro proyecto."""
        other = self.ok("create", {"name": "Torre Norte"})["project"]["id"]
        self.ok("pending", {"id": other})
        self.request("chat", {"id": other, "question": "/pendiente lo de la torre",
                              "model": "qwen"})
        which = self.ok("pending", {"id": other})["pending"][0]["id"]
        status, body, _ = self.request("finish", {"id": 1, "which": which})
        self.assertEqual((status, body["code"]), (409, "PENDING_GONE"))
        self.assertEqual(len(self.ok("pending", {"id": other})["pending"]), 1)

    def test_who_you_are_is_saved_and_read_back(self):
        """Dos herramientas, porque el contrato pide los campos exactos: una lee, otra guarda."""
        self.assertEqual(self.ok("owner")["owner"], {"name": "", "about": ""})
        saved = self.ok("remember", {"name": "Gabriel", "about": "ingeniero en GELA"})
        self.assertEqual(saved["owner"]["name"], "Gabriel")
        self.assertEqual(self.ok("owner")["owner"]["about"], "ingeniero en GELA")
        events = self.ok("audit")["events"]
        self.assertIn("remember", [row["action"] for row in events])
        self.assertNotIn("Gabriel", json.dumps(events, ensure_ascii=False))

    def test_hanging_up_no_longer_forgets(self):
        """Lo hablado queda en el proyecto, así que la conversación siguiente lo sabe."""
        first = self.request("converse", {"id": 1, "session": "", "model": "qwen",
                                          "heard": "Voy a llamar Luna a mi próxima mascota"})[1]
        self.assertIs(first["kept"], True)
        self.request("hush", {"session": first["session"]})
        again = self.request("converse", {"id": 1, "session": "", "model": "qwen",
                                          "heard": "¿Qué nombre elegí?"})[1]
        self.assertNotEqual(again["session"], first["session"])
        self.assertEqual(again["turn"], 1, "la sesión es nueva aunque recuerde")
        said = [row["body"] for row in self.request("open", {"id": 1})[1]["history"]]
        self.assertIn("Voy a llamar Luna a mi próxima mascota", said)

    def test_what_you_said_out_loud_can_be_searched_later(self):
        """Guardar lo hablado sirve justamente para poder preguntarlo después."""
        self.request("converse", {"id": 1, "session": "", "model": "qwen",
                                  "heard": "El VEX-03 llega el jueves por la mañana"})
        found = self.request("chat", {"id": 1, "question": "/busca VEX-03", "model": "qwen"})[1]
        self.assertIn("El VEX-03 llega el jueves por la mañana", found["answer"])
        self.assertIn("lo que dijiste", found["answer"])

    def test_what_you_asked_for_never_reaches_the_audit(self):
        """Preguntar por lo guardado dice de qué hablas: la bitácora no puede quedárselo."""
        self.request("chat", {"id": 1, "question": "/nota Cambiar el VEX-03", "model": "qwen"})
        asked = {"id": 1, "session": "", "model": "qwen", "heard": "qué apunté sobre el VEX-03"}
        answer = self.request("converse", asked)[1]
        self.assertEqual(answer["acted"], "ACT_SEARCH")
        self.assertIn("VEX-03", answer["answer"])
        events = self.ok("audit")["events"]
        self.assertIn("ACT_SEARCH", [row["code"] for row in events])
        self.assertNotIn("VEX", json.dumps(events, ensure_ascii=False))
        self.assertNotIn("apunt", json.dumps(events, ensure_ascii=False).lower())

    def test_the_audit_says_whether_the_answer_was_heard(self):
        """La respuesta del servidor acredita el texto; el canal, que llegó a sonar."""
        answer = self.request("converse", {"id": 1, "session": "", "model": "qwen", "heard": "Hola"})[1]
        for outcome in ("fin", "corte"):
            self.ok("spoken", {"session": answer["session"], "turn": answer["turn"],
                               "outcome": outcome})
        actions = [row["action"] for row in self.ok("audit")["events"]]
        self.assertIn("spoken_done", actions)
        self.assertIn("spoken_cut", actions)
        # Ni lo dicho ni lo respondido entran en la bitácora.
        written = json.dumps(self.ok("audit")["events"], ensure_ascii=False)
        self.assertNotIn("Hola", written)
        self.assertNotIn("RESPUESTA_PRIVADA", written)

    def test_closing_alpha_waits_for_the_voice_turn(self):
        """Un cierre no puede entrar con un turno en vuelo; colgar sí."""
        session = self.server.harness.talk.start()
        said = {"id": 1, "session": session, "model": "wait", "heard": "¿Me oyes?"}
        turn = []
        thread = threading.Thread(target=lambda: turn.append(self.request("converse", said)))
        thread.start()
        self.addCleanup(self.release.set)
        self.assertTrue(self.started.wait(5))
        self.assertEqual(self.request("quit")[0], 409)
        self.assertEqual(self.request("hush", {"session": session})[1]["ended"], True)
        self.release.set()
        thread.join(8)
        self.assertEqual(turn[0][0], 409)
        self.assertEqual(self.request("quit")[1], {"done": True})

    def test_hanging_up_works_while_alpha_is_thinking(self):
        """Colgar no es tarea pesada: debe entrar con un turno en vuelo."""
        session = self.server.harness.talk.start()
        said = {"id": 1, "session": session, "model": "wait", "heard": "¿Me oyes?"}
        turn = []
        thread = threading.Thread(target=lambda: turn.append(self.request("converse", said)))
        thread.start()
        self.addCleanup(self.release.set)
        self.assertTrue(self.started.wait(5))
        self.assertEqual(self.request("hush", {"session": session})[1], {"done": True, "ended": True})
        self.release.set()
        thread.join(8)
        status, body, _ = turn[0]
        self.assertEqual(status, 409)
        self.assertEqual(body["code"], "VOICE_STALE")

    def test_the_window_receives_its_icon_with_the_interface(self):
        """La ventana de aplicación toma el icono de la página."""
        for path, kind in (("/", "text/html"), ("/ui.css", "text/css"),
                           ("/alpha.js", "text/javascript"), ("/voice.js", "text/javascript"),
                           ("/icono.svg", "image/svg+xml"),
                           # La cara nueva y el panel de antes, que ahora vive aparte.
                           ("/panel", "text/html"), ("/cara.css", "text/css"),
                           ("/puente.js", "text/javascript"), ("/rostro.jpg", "image/jpeg")):
            status, served, body = self.fetch(path)
            self.assertEqual((status, served), (200, kind), path)
            self.assertTrue(body)
        self.assertIn(b'href="/icono.svg"', self.fetch("/")[2])
        self.assertEqual(self.fetch("/otro.svg")[0], 404)

    def test_rejection_precedes_tool_execution(self):
        for route, data, code in (
            ("arbitrary_payload", {}, "TOOL_DENIED"),
            ("open", {"id": True}, "BAD_TYPE"),
            ("open", {"id": -1}, "BAD_NUMBER"),
            ("create", {"name": "x", "extra": 2}, "BAD_FIELDS"),
            ("open", b"[", "BAD_JSON"),
            ("dictate", b"", "VOICE_EMPTY"),
        ):
            status, body, run_id = self.request(route, data)
            self.assertIn(status, (400, 404))
            self.assertEqual((body["code"], body["run_id"]), (code, run_id))
            log = self.ok("audit")["events"]
            self.assertEqual([e["phase"] for e in log if e["run_id"] == run_id], ["START", "REJECT"])
            self.assertNotIn("arbitrary_payload", str(log))

    def test_exported_head_matches_snapshot(self):
        self.ok("open", {"id": 1})
        result = self.ok("audit")
        self.assertEqual(result["events"][-1]["hash"], result["head"])
        self.assertEqual(result["events"][-1]["seq"], result["count"])
        for before, after in zip(result["events"], result["events"][1:]):
            self.assertEqual(before["hash"], after["previous"])

    def test_invalid_size_does_not_read_body(self):
        status, body, _ = self.request("dictate", b"", **{"Content-Length": "999999999"})
        self.assertEqual((status, body["code"]), (413, "SIZE_LIMIT"))

    def test_workspace_isolation_revision_and_docx(self):
        second = self.ok("create", {"name": "Ensayo"})["project"]["id"]
        update = dict(id=second, revision=0, notes="abc", source="audio", minutes="Texto & ángulo")
        self.assertEqual(self.ok("save", update)["revision"], 1)
        status, body, _ = self.request("save", {**update, "notes": "obsoleto"})
        self.assertEqual((status, body["code"]), (409, "REVISION_CONFLICT"))
        self.assertEqual(self.ok("open", {"id": second})["project"]["notes"], "abc")
        self.assertEqual(self.ok("open", {"id": 1})["project"]["notes"], "")
        with ZipFile(BytesIO(self.ok("word", {"id": second, "which": 0}))) as doc:
            self.assertIsNone(doc.testzip())
            self.assertIn("Texto &amp; ángulo", doc.read("word/document.xml").decode())

    def test_model_output_is_never_executed(self):
        data = dict(id=1, model="fake", question="PREGUNTA_PRIVADA")
        self.assertTrue(self.ok("chat", data)["answer"].startswith("/nota"))
        self.assertEqual(self.ok("open", {"id": 1})["project"]["notes"], "")
        self.ok("chat", {**data, "question": "/nota NOTA_PRIVADA"})
        self.assertEqual([row["text"] for row in self.ok("open", {"id": 1})["entries"]],
                         ["NOTA_PRIVADA"])
        events = self.ok("audit")["events"]
        self.assertIn("note_add", [e["action"] for e in events])
        self.assertNotIn("PRIVADA", str(events))
        self.assertNotIn(self.server.key, str(events))

    def test_voice_routes_and_safe_error(self):
        self.assertTrue(self.ok("probe")["ready"])
        self.assertIn("dictado", self.ok("dictate", b"AUDIO_PRIVADO")["text"])
        self.assertIn("reunion", self.ok("audio", b"AUDIO_PRIVADO")["text"])
        status, body, run = self.request("dictate", b"fail")
        self.assertEqual((status, body["code"]), (422, "VOICE_DECODE"))
        report = self.ok("audit")
        self.assertTrue(report["verified"])
        self.assertEqual(report["unfinished"], [])
        events = [e for e in report["events"] if e["run_id"] == run]
        self.assertEqual([e["phase"] for e in events], ["START", "RUN", "ERROR"])
        self.assertEqual(events[-1]["code"], "VOICE_DECODE")
        self.assertNotIn("AUDIO_PRIVADO", str(report))

    def test_internal_errors_are_redacted_and_release_slot(self):
        status, body, _ = self.request("chat", dict(id=1, model="error", question="hola"))
        self.assertEqual((status, body["code"]), (500, "INTERNAL"))
        self.assertNotIn("RUTA_PRIVADA", str(body) + str(self.ok("audit")))
        self.ok("dictate", b"retry")

    def test_heavy_jobs_and_exit_cannot_interrupt_each_other(self):
        completed = []
        job = threading.Thread(target=lambda: completed.append(self.request("audio", b"wait")))
        job.start()
        try:
            self.assertTrue(self.started.wait(2))
            for route, payload in (("quit", {}), ("dictate", b"other")):
                status, body, _ = self.request(route, payload)
                self.assertEqual((status, body["code"]), (409, "BUSY"))
            self.ok("open", {"id": 1})
        finally:
            self.release.set()
            job.join(3)
        self.assertEqual(completed[0][0], 200)
        self.assertEqual(self.ok("audit")["unfinished"], [])

    def test_quit(self):
        self.assertEqual(self.ok("quit"), {"done": True})

    def test_rejected_exit_keeps_the_application_usable(self):
        """Un cierre que no llega a ejecutarse no debe dejar ALPHA bloqueada."""
        status, body, _ = self.request("quit", {"inesperado": 1})
        self.assertEqual((status, body["code"]), (400, "BAD_FIELDS"))
        self.assertEqual(len(self.ok("open", {"id": 1})["projects"]), 1)
        self.assertEqual(self.ok("quit"), {"done": True})

    def raw_request(self, route, body):
        """Cliente que abandona la conexión antes de recibir la respuesta."""
        with closing(socket.create_connection(("127.0.0.1", self.server.server_port), 8)) as client:
            client.sendall(b"POST /api/" + route.encode() + b" HTTP/1.0\r\n"
                           + b"Host: " + self.server.authority.encode() + b"\r\n"
                           + b"Origin: " + self.server.origin.encode() + b"\r\n"
                           + b"X-Alpha: " + self.server.key.encode() + b"\r\n"
                           + b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
            self.assertTrue(self.started.wait(2))

    def wait_until_idle(self, timeout=5):
        """Espera a que la bitácora no tenga operaciones abiertas."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status, body, _ = self.request("audit")
            if status == 200 and not body["unfinished"]:
                return body
            time.sleep(0.05)
        self.fail("La operación no terminó dentro del plazo de la prueba.")

    def test_closed_window_does_not_print_a_trace(self):
        """La consola de ALPHA solo muestra mensajes previstos."""
        console = io.StringIO()
        with contextlib.redirect_stderr(console):
            self.raw_request("audio", b"wait")
            self.release.set()
            self.wait_until_idle()
            time.sleep(0.3)
        self.assertEqual(console.getvalue(), "")
        self.ok("dictate", b"otra vez")


class RecentTimingTests(ClientTests):
    """Cuando algo cambia, la mediana de toda la historia tapa justo lo que se
    quiere ver. Las últimas corridas van aparte."""

    def test_the_last_runs_are_counted_apart(self):
        log = self.server.harness.audit
        for n, elapsed in enumerate((3200, 3100, 3300, 3200, 3150, 400, 380, 420)):
            run = f"{n:032x}"
            log.append(run, "dictate", "START", "OK", 0)
            log.append(run, "dictate", "OK", "DONE", elapsed)
        row = [r for r in log.timings() if r["action"] == "dictate"][0]
        self.assertEqual(row["runs"], 8)
        # La mediana de todo sigue pegada a lo viejo; las últimas ya no.
        self.assertGreater(row["median_ms"], 1000)
        self.assertLess(row["recent_ms"], 1000)
        self.assertEqual(row["recent"], 5)

    def test_with_few_runs_the_recent_one_is_all_of_them(self):
        log = self.server.harness.audit
        run = "f" * 32
        log.append(run, "word", "START", "OK", 0)
        log.append(run, "word", "OK", "DONE", 900)
        row = [r for r in log.timings() if r["action"] == "word"][0]
        self.assertEqual((row["runs"], row["recent"], row["recent_ms"]), (1, 1, 900))


class FolderTests(ClientTests):
    """La carpeta de un proyecto en el disco: lo que une la libreta con el PC."""

    def test_a_folder_that_does_not_exist_is_refused(self):
        """Guardarla igual daría una orden que falla cada vez que se dice."""
        status, body, _ = self.request("set_folder", {"id": 1, "folder": r"C:\no\existe"})
        self.assertEqual((status, body["code"]), (400, "FOLDER_MISSING"))

    def test_a_real_folder_is_kept_and_comes_back(self):
        with tempfile.TemporaryDirectory() as folder:
            self.ok("set_folder", {"id": 1, "folder": folder})
            self.assertEqual(self.ok("open", {"id": 1})["project"]["folder"], folder)

    def test_the_audit_records_the_act_and_not_the_path(self):
        """Dónde están tus obras es tuyo; la bitácora anota que se puso una."""
        with tempfile.TemporaryDirectory() as folder:
            self.ok("set_folder", {"id": 1, "folder": folder})
            log = self.server.harness.audit.report()
            self.assertTrue(any(row["action"] == "set_folder" for row in log["events"]))
            self.assertNotIn(folder, repr(log))

    def test_a_folder_belongs_to_the_project_it_was_set_on(self):
        other = self.ok("create", {"name": "Otro"})["project"]["id"]
        with tempfile.TemporaryDirectory() as folder:
            self.ok("set_folder", {"id": other, "folder": folder})
            self.assertEqual(self.ok("open", {"id": 1})["project"]["folder"], "")
