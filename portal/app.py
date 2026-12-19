"""CI Pulso. Origen independiente de la demostración pública."""

import csv
import io
import os
import re
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import click
from flask import (
    Flask,
    Response,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

HOME = Path(__file__).resolve().parent
BOGOTA = ZoneInfo("America/Bogota")
IDLE = 1800
LIFETIME = 8 * 3600
FIELDS = "fecha;hora;frente;modalidad;destino;galones;tirilla;remision;calidad;novedad".split(";")
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
 id TEXT PRIMARY KEY, client TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
 password TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS projects(
 id TEXT PRIMARY KEY, client TEXT NOT NULL, contract TEXT NOT NULL, name TEXT NOT NULL,
 revision INTEGER DEFAULT 0, cutoff TEXT, UNIQUE(client,contract,name));
CREATE TABLE IF NOT EXISTS grants(
 uid TEXT REFERENCES accounts(id), pid TEXT REFERENCES projects(id),
 role TEXT CHECK(role IN ('consulta','informes')), PRIMARY KEY(uid,pid));
CREATE TABLE IF NOT EXISTS sessions(
 sid TEXT PRIMARY KEY, uid TEXT REFERENCES accounts(id), started INTEGER, touched INTEGER);
CREATE TABLE IF NOT EXISTS attempts(k TEXT, ts INTEGER);
CREATE INDEX IF NOT EXISTS throttle ON attempts(k,ts);
CREATE TABLE IF NOT EXISTS deliveries(
 id TEXT PRIMARY KEY, pid TEXT NOT NULL REFERENCES projects(id), day TEXT NOT NULL,
 hour TEXT NOT NULL, front TEXT NOT NULL, mode TEXT NOT NULL, target TEXT NOT NULL,
 hundredths INTEGER NOT NULL, ticket TEXT NOT NULL, dispatch TEXT NOT NULL,
 quality TEXT NOT NULL, issue TEXT NOT NULL, revision INTEGER NOT NULL,
 UNIQUE(pid,ticket));
CREATE INDEX IF NOT EXISTS by_day ON deliveries(pid,day,hour);
CREATE TABLE IF NOT EXISTS documents(
 delivery TEXT PRIMARY KEY REFERENCES deliveries(id), content BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS events(ts INTEGER,uid TEXT,action TEXT,pid TEXT,object_id TEXT);
"""
ACCESS = """SELECT p.*,a.role FROM projects p
 JOIN grants a ON a.pid=p.id JOIN accounts u ON u.id=a.uid AND u.client=p.client
 WHERE a.uid=? AND u.active=1"""


def key():
    return secrets.token_urlsafe(22)


def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


def log(action, pid=None, obj=None, uid=None):
    db().execute(
        "INSERT INTO events VALUES(?,?,?,?,?)", (int(time.time()), uid or g.get("uid"), action, pid, obj)
    )


def volume(value):
    return f"{value//100:,}".replace(",", ".") + f",{value%100:02}"


def safe_text(value, limit=120, required=True):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or value != value.strip()
        or (required and not value)
        or not value.isprintable()
        or value.startswith(("=", "+", "@", "-"))
    ):
        raise ValueError("Texto no válido")
    return value


def import_csv(pid, path):
    # El operador administrativo asigna el proyecto, nunca una columna del CSV.
    project = db().execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not project:
        raise ValueError("Proyecto inexistente")
    version = project["revision"] + 1
    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=";", strict=True)
        if next(reader, None) != FIELDS:
            raise ValueError("Encabezado no válido")
        n = 0
        for n, row in enumerate(reader, 1):
            try:
                if n > 50000:
                    raise ValueError("Divida el archivo en cortes de hasta 50.000 entregas")
                day, hour, front, mode, target, amount, ticket, dispatch, quality, issue = row
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", day + " " + hour):
                    raise ValueError
                stamp = datetime.strptime(day + " " + hour, "%Y-%m-%d %H:%M").replace(tzinfo=BOGOTA)
                if stamp > datetime.now(BOGOTA) or mode not in ("maquina", "tanque"):
                    raise ValueError
                if not re.fullmatch(r"[0-9]{1,7}[.,][0-9]{2}", amount):
                    raise ValueError
                units = int(amount[:-3]) * 100 + int(amount[-2:])
                if not units:
                    raise ValueError
                for text in (front, target, ticket, dispatch):
                    safe_text(text)
                safe_text(quality, 200, False)
                safe_text(issue, 250, False)
                db().execute(
                    "INSERT INTO deliveries VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        key(),
                        pid,
                        day,
                        hour,
                        front,
                        mode,
                        target,
                        units,
                        ticket,
                        dispatch,
                        quality,
                        issue,
                        version,
                    ),
                )
            except (ValueError, sqlite3.IntegrityError) as err:
                raise ValueError(f"Fila {reader.line_num} inválida o tirilla repetida") from err
        if not n:
            raise ValueError("Archivo vacío")
    db().execute(
        "UPDATE projects SET revision=?,cutoff=? WHERE id=?",
        (version, datetime.now(BOGOTA).strftime("%Y-%m-%d %H:%M"), pid),
    )
    log("importar", pid, str(version))
    return n


def cli(app):
    @app.cli.command("init")
    def init():
        db().executescript(SCHEMA)

    @app.cli.command("admin")
    @click.argument(
        "action",
        type=click.Choice(
            [
                "cuenta",
                "proyecto",
                "listar",
                "clave",
                "baja",
                "alta",
                "permiso",
                "retirar",
                "cargar",
                "adjuntar",
            ]
        ),
    )
    @click.argument("args", nargs=-1)
    def admin(action, args):
        digest = None
        if action in ("cuenta", "clave"):
            password = click.prompt("Nueva contraseña", hide_input=True, confirmation_prompt=True)
            if not 14 <= len(password) <= 256:
                raise click.ClickException("Use entre 14 y 256 caracteres")
            digest = generate_password_hash(password)
        conn = db()
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                if action == "listar":
                    for table, fields in [
                        ("accounts", "id,client,email,active"),
                        ("projects", "id,client,contract,name,revision"),
                        ("grants", "uid,pid,role"),
                    ]:
                        for record in conn.execute(f"SELECT {fields} FROM {table}"):
                            click.echo(table + "  " + " | ".join(map(str, record)))
                    return
                if action == "proyecto":
                    client, contract, name = map(safe_text, args)
                    pid = key()
                    conn.execute(
                        "INSERT INTO projects(id,client,contract,name) VALUES(?,?,?,?)",
                        (pid, client, contract, name),
                    )
                    log(action, pid)
                    click.echo(pid)
                    return
                if action == "cargar":
                    pid, path = args
                    click.echo(f"{import_csv(pid,path)} entregas")
                    return
                if action == "adjuntar":
                    pid, ticket, path = args
                    row = conn.execute(
                        "SELECT id FROM deliveries WHERE pid=? AND ticket=?", (pid, ticket)
                    ).fetchone()
                    with open(path, "rb") as stream:
                        content = stream.read(5_000_001)
                    if not row or len(content) > 5_000_000 or not content.startswith(b"%PDF-"):
                        raise ValueError
                    conn.execute("INSERT INTO documents VALUES(?,?)", (row["id"], content))
                    log(action, pid, row["id"])
                    return
                email = safe_text(args[0], 254).lower()
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    raise ValueError
                user = conn.execute("SELECT * FROM accounts WHERE email=?", (email,)).fetchone()
                if action == "cuenta":
                    if user or len(args) != 2:
                        raise ValueError
                    uid = key()
                    conn.execute(
                        "INSERT INTO accounts(id,client,email,password) VALUES(?,?,?,?)",
                        (uid, safe_text(args[1]), email, ""),
                    )
                else:
                    if not user:
                        raise ValueError
                    uid = user["id"]
                pid = None
                if action in ("cuenta", "clave"):
                    conn.execute("UPDATE accounts SET password=? WHERE id=?", (digest, uid))
                elif action in ("baja", "alta"):
                    conn.execute("UPDATE accounts SET active=? WHERE id=?", (action == "alta", uid))
                elif action in ("permiso", "retirar"):
                    pid = args[1]
                    if not conn.execute(
                        "SELECT 1 FROM projects WHERE id=? AND client=?", (pid, user["client"])
                    ).fetchone():
                        raise ValueError
                    conn.execute("DELETE FROM grants WHERE uid=? AND pid=?", (uid, pid))
                    if action == "permiso":
                        conn.execute("INSERT INTO grants VALUES(?,?,?)", (uid, pid, args[2]))
                conn.execute("DELETE FROM sessions WHERE uid=?", (uid,))
                log(action, pid, uid=uid)
        except (ValueError, IndexError, OSError, sqlite3.IntegrityError, csv.Error) as err:
            reason = (
                str(err)
                if str(err).startswith(("Fila ", "Archivo vacío", "Encabezado "))
                else "Revise datos, permisos y duplicados."
            )
            raise click.ClickException(reason + " No se aplicaron cambios.") from err


def create_app():
    app = Flask(__name__)
    app.url_map.strict_slashes = False
    secret = os.environ.get("PULSO_SECRET", "")
    data = Path(os.environ.get("PULSO_DATA", ""))
    if len(secret) < 40 or not data.is_absolute() or data.resolve().is_relative_to(HOME.parent):
        raise RuntimeError("Configure PULSO_SECRET y PULSO_DATA fuera del sitio.")
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    if data.stat().st_mode & 0o077:
        raise RuntimeError("El directorio de datos requiere modo 0700.")
    app.config.update(
        SECRET_KEY=secret,
        DATABASE=data / "pulso.sqlite3",
        SESSION_COOKIE_NAME="__Host-cipulso",
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=8192,
        PERMANENT_SESSION_LIFETIME=timedelta(seconds=LIFETIME),
    )
    dummy = generate_password_hash(key())
    cli(app)
    app.add_template_filter(volume, "gal")

    @app.teardown_appcontext
    def close(exc):
        if g.get("db") is not None:
            g.db.close()

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Robots-Tag": "noindex, nofollow",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
            }
        )
        return response

    @app.before_request
    def guard():
        if request.endpoint in ("static", "asset", None):
            return
        now = int(time.time())
        if request.method == "POST":
            expected = session.get("csrf")
            if not expected or not secrets.compare_digest(
                expected.encode(), request.form.get("csrf", "").encode()
            ):
                abort(400)
        session.setdefault("csrf", key())
        sid = session.get("sid")
        if sid:
            with db() as conn:
                row = conn.execute(
                    """SELECT a.id FROM sessions s JOIN accounts a ON a.id=s.uid
                   WHERE sid=? AND active=1 AND touched>? AND started>?""",
                    (sid, now - IDLE, now - LIFETIME),
                ).fetchone()
                if row:
                    g.uid = row["id"]
                    conn.execute("UPDATE sessions SET touched=? WHERE sid=?", (now, sid))
                else:
                    session.clear()
                    session["csrf"] = key()
        if not g.get("uid") and request.endpoint != "login":
            return redirect(url_for("login"))

    @app.get("/assets/<name>")
    def asset(name):
        if name not in ("ranita.webp", "regular.ttf", "bold.ttf"):
            abort(404)
        return send_from_directory(HOME.parent / "dist" / "assets", name)

    @app.errorhandler(409)
    @app.errorhandler(404)
    @app.errorhandler(403)
    @app.errorhandler(400)
    def error(err):
        return (
            render_template(
                "portal.html",
                title="El corte cambió" if err.code == 409 else "Consulta no disponible",
                error=True,
            ),
            err.code,
        )

    @app.route("/acceso", methods=["GET", "POST"])
    def login():
        if g.get("uid"):
            return redirect("/proyectos")
        failed = False
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            now = int(time.time())
            bucket = sha256(email.encode()).hexdigest()
            with db() as conn:
                conn.execute("DELETE FROM attempts WHERE ts<=?", (now - 600,))
                conn.execute(
                    "DELETE FROM sessions WHERE touched<=? OR started<=?", (now - IDLE, now - LIFETIME)
                )
                if conn.execute("SELECT COUNT(*) FROM attempts WHERE k=?", (bucket,)).fetchone()[0] >= 7:
                    return render_template("portal.html", title="Acceso de clientes", blocked=True), 429
                conn.execute("INSERT INTO attempts VALUES(?,?)", (bucket, now))
            user = db().execute("SELECT * FROM accounts WHERE email=? AND active=1", (email,)).fetchone()
            if (
                len(password) <= 256
                and check_password_hash(user["password"] if user else dummy, password)
                and user
            ):
                sid = key()
                with db() as conn:
                    conn.execute("DELETE FROM attempts WHERE k=?", (bucket,))
                    if not conn.execute(
                        """INSERT INTO sessions SELECT ?,id,?,? FROM accounts
                        WHERE id=? AND password=? AND active=1""",
                        (sid, now, now, user["id"], user["password"]),
                    ).rowcount:
                        abort(403)
                    log("acceso", uid=user["id"])
                session.clear()
                session.update(sid=sid, csrf=key())
                return redirect("/proyectos", 303)
            failed = True
        return render_template("portal.html", title="Acceso de clientes", failed=failed), (
            401 if failed else 200
        )

    @app.post("/salir")
    def logout():
        with db() as conn:
            conn.execute("DELETE FROM sessions WHERE sid=?", (session["sid"],))
            log("salir")
        session.clear()
        return redirect("/acceso", 303)

    @app.get("/")
    @app.get("/proyectos")
    def projects():
        allowed = []
        for project in db().execute(ACCESS + " ORDER BY p.name", (g.uid,)):
            pid = project["id"]
            span = (
                db()
                .execute("SELECT MIN(day),MAX(day),COUNT(*) FROM deliveries WHERE pid=?", (pid,))
                .fetchone()
            )
            allowed.append((project, span))
        return render_template("portal.html", title="Mis proyectos", projects=allowed)

    def authorized(pid):
        project = db().execute(ACCESS + " AND p.id=?", (g.uid, pid)).fetchone()
        if not project:
            abort(404)
        return project

    @app.get("/entregas/<rid>")
    @app.get("/entregas/<rid>/soporte")
    def detail(rid):
        p = authorized(request.args.get("proyecto"))
        attachment = request.path.rstrip("/").endswith("/soporte")
        pid = p["id"]
        record = (
            db()
            .execute(
                """SELECT d.*, EXISTS(SELECT 1 FROM documents WHERE delivery=d.id)
                 AS attached FROM deliveries d WHERE d.id=? AND d.pid=?""",
                (rid, pid),
            )
            .fetchone()
        )
        if not record:
            abort(404)
        if attachment:
            if not record["attached"]:
                abort(404)
            if p["role"] != "informes":
                abort(403)
            data = (
                db()
                .execute(
                    """SELECT content FROM documents f JOIN deliveries d ON d.id=f.delivery
                            WHERE d.id=? AND d.pid=?""",
                    (rid, pid),
                )
                .fetchone()
            )
            with db():
                log("soporte", pid, rid)
            return Response(
                data["content"],
                mimetype="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="soporte-{rid}.pdf"'},
            )
        with db():
            log("detalle", pid, rid)
        return render_template("portal.html", title="Detalle de entrega", p=p, d=record)

    @app.get("/entregas")
    @app.get("/informes")
    @app.get("/informes/exportar")
    def records():
        report = request.path.startswith("/informes")
        export = request.path.rstrip("/").endswith("exportar")
        raw = request.args
        if not raw.get("proyecto"):
            if export:
                abort(400)
            return redirect("/proyectos")
        pid = raw["proyecto"]
        conn = db()
        conn.execute("BEGIN")
        p = authorized(pid)
        if export and p["role"] != "informes":
            abort(403)
        if export and raw.get("version") != str(p["revision"]):
            abort(409)
        terms = ["pid=?"]
        values = [pid]
        query = {"proyecto": pid}
        for arg, test in [
            ("desde", "day>="),
            ("hasta", "day<="),
            ("frente", "front="),
            ("modalidad", "mode="),
            ("destino", "target="),
            ("tirilla", "ticket="),
        ]:
            value = raw.get(arg, "").strip()
            if not value:
                continue
            try:
                safe_text(value)
                if arg in ("desde", "hasta") and date.fromisoformat(value).isoformat() != value:
                    abort(400)
                if arg == "modalidad" and value not in ("maquina", "tanque"):
                    abort(400)
            except ValueError:
                abort(400)
            query[arg] = value
            terms.append(test + "?")
            values.append(value)
        if query.get("desde", "") > query.get("hasta", "9999-12-31"):
            abort(400)
        sql = " FROM deliveries WHERE " + " AND ".join(terms)
        order = " ORDER BY day DESC,hour DESC,ticket"
        count, total = conn.execute(
            "SELECT count(*),coalesce(sum(hundredths),0)" + sql, values
        ).fetchone()
        if export:
            if not count or count > 50000:
                abort(400)
            output = io.StringIO()
            writer = csv.writer(output, delimiter=";")
            writer.writerow(["proyecto", "contrato", "version_corte", *FIELDS])
            for r in conn.execute("SELECT *" + sql + order, values):
                writer.writerow(
                    [
                        p["name"],
                        p["contract"],
                        p["revision"],
                        r["day"],
                        r["hour"],
                        r["front"],
                        r["mode"],
                        r["target"],
                        volume(r["hundredths"]).replace(".", ""),
                        r["ticket"],
                        r["dispatch"],
                        r["quality"],
                        r["issue"],
                    ]
                )
            log("exportar", pid, f'v{p["revision"]}/{count}')
            conn.commit()
            return Response(
                "\ufeff" + output.getvalue(),
                mimetype="text/csv",
                headers={"Content-Disposition": 'attachment; filename="entregas.csv"'},
            )
        page = request.args.get("pagina", 1, type=int)
        last = max(1, (count + 24) // 25)
        if page < 1 or page > last:
            abort(400)
        deliveries = conn.execute(
            "SELECT *" + sql + order + " LIMIT 25 OFFSET ?", [*values, (page - 1) * 25]
        ).fetchall()
        fronts = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT front FROM deliveries WHERE pid=? ORDER BY front", (pid,)
            )
        ]
        if "frente" in query and query["frente"] not in fronts:
            abort(400)
        by_mode = conn.execute(
            "SELECT mode, count(*) qty, sum(hundredths) amount" + sql + " GROUP BY mode", values
        ).fetchall()
        return render_template(
            "portal.html",
            by_mode=by_mode,
            title="Informe de entregas" if report else "Entregas",
            p=p,
            report=report,
            rows=deliveries,
            query=query,
            total=total,
            count=count,
            page=page,
            last=last,
            fronts=fronts,
        )

    return app
