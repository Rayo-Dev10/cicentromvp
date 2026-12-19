"""Pruebas WSGI sin red, mensajes reales ni datos externos."""
import io
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from . import app, gestion

ORIGIN = "https://ejemplo.invalid"
BASE = dict(nombre="Prueba", empresa="Empresa de prueba", municipio="Manizales", departamento="Caldas",
            modalidad="maquina", sector="mineria", autorizacion=True, email="prueba@example.invalid",
            volumen="Por definir", notas="Texto de prueba\nSegunda línea")


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        settings = patch.dict(os.environ, {"CI_LIVE": "1", "CI_DATA_DIR": tmp.name, "CI_ORIGIN": ORIGIN}, clear=True)
        settings.start()
        self.addCleanup(settings.stop)

    def call(self, data=None, token=None, url="/api/solicitudes", **changes):
        body = json.dumps(BASE if data is None else data).encode()
        env = {"PATH_INFO": url, "REQUEST_METHOD": "POST", "HTTP_ORIGIN": ORIGIN,
               "HTTP_IDEMPOTENCY_KEY": token or str(uuid4()), "CONTENT_TYPE": "application/json; charset=UTF-8",
               "CONTENT_LENGTH": str(len(body)), "REMOTE_ADDR": "127.0.0.1", "wsgi.input": io.BytesIO(body)}
        env.update(changes)
        result = []
        def start(status, headers):
            result.extend([int(status[:3]), dict(headers)])
        raw = b"".join(app.application(env, start))
        return result[0], json.loads(raw) if result[1]["Content-Type"] == "application/json" else raw, result[1]

    def test_private_default_no_contact(self):
        os.environ.pop("CI_LIVE")
        self.assertEqual(self.call()[0], 503)
        self.assertEqual(list(self.path.iterdir()), [])

    def test_ok_retry_conflict(self):
        token = str(uuid4())
        status, obj, headers = self.call(token=token)
        self.assertEqual(status, 201)
        self.assertRegex(obj["reference"], r"^CI-[A-F0-9]{16}$")
        self.assertEqual(set(obj), {"reference"})
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(self.call(token=token)[:2], (200, obj))
        self.assertEqual(self.call({**BASE, "empresa":"Otra"}, token)[0], 409)

    def test_concurrent_retry(self):
        token = str(uuid4())
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.call(token=token), range(4)))
        self.assertEqual(sorted(r[0] for r in results), [200,200,200,201])
        self.assertEqual(len({r[1]["reference"] for r in results}), 1)

    def test_valid_unknown_location_and_phone(self):
        trial = dict(BASE, porConfirmar=True, municipio="", departamento="", email="", telefono="+57 300 000 0000")
        self.assertEqual(self.call(trial)[0], 201)

    def test_bad_fields(self):
        for change in [dict(nombre=" "),dict(empresa=""),dict(email="x"),dict(email=""),dict(telefono="abcd"),
                       dict(modalidad="otro"),dict(sector="invalido"),dict(interes="invalido"),dict(municipio=""),
                       dict(departamento=""),dict(fecha="2026-02-30"),dict(autorizacion=1),dict(autorizacion=False),
                       dict(notas="x"*501),dict(sede="x"*121),dict(otro="x")]:
            with self.subTest(keys=list(change)):
                self.assertEqual(self.call(dict(BASE, **change))[0], 400)

    def test_rejection(self):
        for changes, status in [({"REQUEST_METHOD":"GET"},405),({"HTTP_ORIGIN":"https://otro.invalid"},403),
                                ({"CONTENT_TYPE":"text/plain"},415),({"CONTENT_LENGTH":""},411),
                                ({"CONTENT_LENGTH":"16385"},413),({"HTTP_IDEMPOTENCY_KEY":"?"},400),
                                ({"wsgi.input":io.BytesIO(b"bad"),"CONTENT_LENGTH":"3"},400)]:
            self.assertEqual(self.call(**changes)[0], status)
        os.environ["CI_DATA_DIR"] = str(app.DIST)
        self.assertEqual(self.call()[0], 503)

    def test_rate_limit(self):
        with patch.object(app, "LIMIT", 1), patch.object(app.time, "time", return_value=300):
            self.assertEqual(self.call()[0], 201)
            self.assertEqual(self.call()[0], 429)
            self.assertEqual(self.call(REMOTE_ADDR="127.0.0.2")[0], 201)

    def test_csv_and_no_notification(self):
        self.call(dict(BASE, empresa="=1+2"))
        with closing(app.connect()) as db, patch.object(gestion, "smtp") as notify:
            csv = gestion.export(db)
            self.assertIn("'=1+2",csv.read_text())
            self.assertEqual(csv.stat().st_mode & 0o777,0o600)
            self.assertEqual(gestion.notify(db),(0,0))
            notify.assert_not_called()

    def test_retry_notification(self):
        os.environ["CI_NOTIFY"] = "1"
        for key in ("FROM","TO","HOST","USER","PASSWORD"):
            os.environ["CI_SMTP_"+key]="fake"
        with patch.object(app.time,"time",return_value=900):
            ref = self.call()[1]["reference"]
            with closing(app.connect()) as db, patch.object(gestion, "smtp", side_effect=OSError) as mock:
                self.assertEqual(gestion.notify(db),(0,1))
                mock.assert_called_once_with(ref)
                self.assertEqual(gestion.notify(db),(0,0))
                with patch.object(gestion.time,"time",return_value=961), patch.object(gestion,"smtp") as success:
                    self.assertEqual(gestion.notify(db),(1,0))
                    self.assertEqual(gestion.notify(db),(0,0))
                    success.assert_called_once_with(ref)

    def test_static_and_404(self):
        dist = self.path / "dist"
        (dist / "prueba").mkdir(parents=True)
        (dist / "prueba/index.html").write_text("sitio")
        (dist / "404.html").write_text("error")
        with patch.object(app,"DIST",dist):
            self.assertEqual(self.call(url="/prueba/",REQUEST_METHOD="GET")[:2],(200,b"sitio"))
            self.assertEqual(self.call(url="/prueba/",REQUEST_METHOD="HEAD")[:2],(200,b""))
            self.assertEqual(self.call(url="/prueba",REQUEST_METHOD="GET",QUERY_STRING="x=1")[2]["Location"],"/prueba/?x=1")
            self.assertEqual(self.call(url="/",REQUEST_METHOD="GET")[:2],(404,b"error"))
            self.assertEqual(self.call(url="/../archivo",REQUEST_METHOD="GET")[0],404)


if __name__ == "__main__":
    unittest.main()
