"""Todas las pruebas usan un directorio temporal y cuentas sintéticas."""

import csv
import io
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app, db, FIELDS

A = "compras@uno.example"
B = "compras@dos.example"
R = "lectura@uno.example"


class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        settings = dict(PULSO_SECRET=secrets.token_urlsafe(40), PULSO_DATA=cls.scratch.name)
        with patch.dict(os.environ, settings):
            cls.app = create_app()
        cls.app.config.update(TESTING=True, SERVER_NAME="privado.example", PREFERRED_URL_SCHEME="https")
        cls.runner = cls.app.test_cli_runner()
        cls.password = secrets.token_urlsafe(30)
        cls.file = Path(cls.scratch.name) / "lote.csv"
        cls.cli("init")
        for who, client in [(A, "Uno"), (B, "Dos"), (R, "Uno")]:
            cls.cli("admin", "cuenta", who, client, secret=True)
        cls.pa = cls.cli("admin", "proyecto", "Uno", "C-10", "Presa")
        cls.pb = cls.cli("admin", "proyecto", "Dos", "C-10", "Proyecto exclusivo")
        cls.pc = cls.cli("admin", "proyecto", "Uno", "C-11", "Proyecto confidencial")
        for who, proj, role in [
            (A, cls.pa, "informes"),
            (B, cls.pb, "informes"),
            (R, cls.pa, "consulta"),
        ]:
            cls.cli("admin", "permiso", who, proj, role)
        cls.sample = (
            ";".join(FIELDS) + "\n"
            "2024-06-03;08:15;Norte;maquina;EX-04;90.00;T-101;R-40;Conforme;\n"
            "2024-06-03;09:05;Norte;maquina;EX-12;145,00;T-102;R-40;;\n"
            "2024-06-03;14:30;Sur;tanque;TK-02;400,00;T-103;R-41;;\n"
        )
        cls.file.write_text(cls.sample)
        cls.cli("admin", "cargar", cls.pa, str(cls.file))
        cls.file.write_text(cls.sample.replace("Norte", "Reservado"))
        cls.cli("admin", "cargar", cls.pb, str(cls.file))
        pdf = Path(cls.scratch.name) / "muestra.pdf"
        pdf.write_bytes(b"%PDF-1.4 muestra-local")
        cls.cli("admin", "adjuntar", cls.pa, "T-101", str(pdf))
        with cls.app.app_context():
            (cls.rid,) = (
                db()
                .execute("SELECT id FROM deliveries WHERE pid=? AND ticket='T-101'", (cls.pa,))
                .fetchone()
            )

    @classmethod
    def cli(cls, *args, secret=False, ok=True):
        result = cls.runner.invoke(args=args, input=(cls.password + "\n") * 2 if secret else "")
        if (result.exit_code == 0) != ok:
            raise AssertionError((args, result.exception, result.output))
        return result.output.strip()

    def login(self, who=A):
        client = self.app.test_client()
        self.assertEqual(client.get("/acceso").status_code, 200)
        with client.session_transaction() as session:
            token = session["csrf"]
        response = client.post("/acceso", data={"email": who, "password": self.password, "csrf": token})
        self.assertEqual(response.status_code, 303)
        return client

    def test_flujo(self):
        client = self.login()
        projects = client.get("/proyectos")
        self.assertIn("Presa", projects.text)
        self.assertNotIn("exclusivo", projects.text)
        self.assertNotIn("confidencial", projects.text)
        self.assertIn("no-store", projects.headers["Cache-Control"])
        self.assertIn("635,00", client.get("/entregas?proyecto=" + self.pa).text)
        self.assertIn("235,00", client.get(f"/informes?proyecto={self.pa}&frente=Norte").text)
        self.assertIn("Sin entregas", client.get(f"/informes?proyecto={self.pa}&destino=EX-99").text)
        self.assertEqual(client.get(f"/informes?proyecto={self.pa}&desde=2024-02-30").status_code, 400)
        detail = client.get(f"/entregas/{self.rid}?proyecto={self.pa}")
        self.assertIn("Conforme", detail.text)
        pdf = client.get(f"/entregas/{self.rid}/soporte?proyecto={self.pa}")
        self.assertTrue(pdf.data.startswith(b"%PDF-"))
        self.assertEqual(client.get(f"/informes/exportar?proyecto={self.pa}&version=0").status_code, 409)
        report = client.get(
            f"/informes/exportar?proyecto={self.pa}&destino=EX-04&modalidad=maquina&version=1"
        )
        rows = list(csv.reader(io.StringIO(report.text), delimiter=";"))
        self.assertEqual(len(rows), 2)
        self.assertIn("90,00", rows[1])
        self.assertIn("T-101", rows[1])
        self.assertNotIn("Reservado", report.text)
        with self.app.app_context():
            self.assertTrue(db().execute("SELECT 1 FROM events WHERE action='exportar'").fetchone())

    def test_aislamiento(self):
        self.cli("admin", "permiso", A, self.pb, "informes", ok=False)
        client = self.login()
        for path in [
            "/informes",
            "/informes/exportar",
            "/entregas",
            f"/entregas/{self.rid}",
            f"/entregas/{self.rid}/soporte",
        ]:
            for pid in (self.pb, self.pc):
                self.assertEqual(client.get(path + "?proyecto=" + pid).status_code, 404)
        other = self.login(B)
        for suffix in ("", "/soporte"):
            self.assertEqual(
                other.get(f"/entregas/{self.rid}{suffix}?proyecto={self.pb}").status_code, 404
            )
        self.assertNotIn("Presa", other.get("/proyectos").text)

    def test_rol(self):
        client = self.login(R)
        self.assertEqual(client.get(f"/entregas/{self.rid}?proyecto={self.pa}").status_code, 200)
        self.assertEqual(client.get(f"/entregas/{self.rid}/soporte?proyecto={self.pa}").status_code, 403)
        self.assertEqual(client.get(f"/informes/exportar?proyecto={self.pa}").status_code, 403)

    def test_expiracion_y_revocacion(self):
        client = self.login(R)
        with self.app.app_context(), db() as conn:
            conn.execute("UPDATE sessions SET touched=0")
        self.assertEqual(client.get("/proyectos").status_code, 302)
        client = self.login(R)
        self.cli("admin", "retirar", R, self.pa)
        self.assertEqual(client.get(f"/entregas?proyecto={self.pa}").status_code, 302)
        self.assertIn("aún no tiene proyectos", self.login(R).get("/proyectos").text)
        self.cli("admin", "permiso", R, self.pa, "consulta")
        client = self.login(R)
        self.cli("admin", "baja", R)
        self.assertEqual(client.get("/proyectos").status_code, 302)
        self.cli("admin", "alta", R)

    def test_salir(self):
        guest = self.app.test_client()
        self.assertEqual(guest.get(f"/entregas/{self.rid}/soporte?proyecto={self.pa}").status_code, 302)
        self.assertEqual(guest.post("/acceso").status_code, 400)
        client = self.login()
        self.assertEqual(client.post("/salir").status_code, 400)
        with client.session_transaction() as session:
            token = session["csrf"]
        self.assertEqual(client.post("/salir", data={"csrf": token}).status_code, 303)
        self.assertEqual(client.get("/proyectos").status_code, 302)

    def test_control_acceso(self):
        client = self.app.test_client()
        self.assertEqual(client.get("/acceso/").status_code, 200)
        with client.session_transaction() as session:
            token = session["csrf"]
        for attempt in range(8):
            status = client.post(
                "/acceso",
                data={"email": "usuario@nada.example", "password": self.password, "csrf": token},
            ).status_code
            self.assertEqual(status, 401 if attempt < 7 else 429)
        self.assertEqual(client.get("/informes").status_code, 302)
        self.assertEqual(client.get("/assets/reservado.pdf").status_code, 404)

    def test_lotes_rechazados(self):
        for wrong in [
            self.sample.replace("T-101", "T-110"),
            self.sample.replace("T-102", "T-101"),
            self.sample.replace("145,00", "145,007"),
            self.sample.replace("Norte", "=SUM(1)"),
        ]:
            self.file.write_text(wrong)
            self.cli("admin", "cargar", self.pa, str(self.file), ok=False)
        with self.app.app_context():
            self.assertEqual(
                db().execute("SELECT COUNT(*) FROM deliveries WHERE pid=?", (self.pa,)).fetchone()[0], 3
            )
            self.assertEqual(
                db().execute("SELECT revision FROM projects WHERE id=?", (self.pa,)).fetchone()[0], 1
            )


if __name__ == "__main__":
    unittest.main()
