"""Publicación del directorio dist y recepción opcional de solicitudes por WSGI."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import date
from http import HTTPStatus
from pathlib import Path
from urllib.parse import quote, urlsplit
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
MAX_BYTES = 16384
WINDOW, LIMIT = 600, 25
FIELDS = ("municipio departamento sede acceso modalidad sector interes volumen "
          "frecuencia fecha notas empresa nombre email telefono").split()
FLAGS = ("porConfirmar", "variasSedes", "autorizacion")
STAGES = ("recibida", "viabilidad", "en_gestion", "propuesta", "ganada", "descartada")
PICKS = {
    "modalidad": {"maquina", "tanque", "asesoria", "ingenieria", "respaldo"},
    "sector": {"mineria", "infraestructura", "industria", "otro"},
    "interes": {"", "pulso"},
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS solicitudes (
  reference TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
  created INTEGER NOT NULL, updated INTEGER NOT NULL, stage TEXT NOT NULL DEFAULT 'recibida',
  attempts INTEGER NOT NULL DEFAULT 0, next_notice INTEGER, notified INTEGER
);
CREATE TABLE IF NOT EXISTS limites (
  window INTEGER NOT NULL, source TEXT NOT NULL, hits INTEGER NOT NULL,
  PRIMARY KEY (window, source)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def directory():
    path = Path(os.environ.get("CI_DATA_DIR", ""))
    if not path.is_absolute():
        raise ValueError("CI_DATA_DIR debe ser absoluta")
    path = path.resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("El directorio de datos debe estar fuera del proyecto")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_mode & 0o077:
        raise ValueError("Use un directorio de datos con permisos 0700")
    return path


def connect():
    path = directory() / "comercial.sqlite3"
    db = sqlite3.connect(path, timeout=4)
    try:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        with db:
            db.execute("INSERT OR IGNORE INTO settings VALUES ('salt', ?)", (secrets.token_hex(32),))
        return db
    except Exception:
        db.close()
        raise


def allowed(db, remote, now):
    """Retiene un alias de dirección distinto en cada ventana de diez minutos."""
    ip = ipaddress.ip_address(remote)
    bucket = now // WINDOW
    key = bytes.fromhex(db.execute("SELECT value FROM settings WHERE key='salt'").fetchone()[0])
    alias = hmac.new(key, f"{bucket}/{ip}".encode(), hashlib.sha256).hexdigest()
    with db:
        db.execute("DELETE FROM limites WHERE window < ?", (bucket,))
        db.execute("""INSERT INTO limites VALUES (?, ?, 1)
                      ON CONFLICT(window, source) DO UPDATE SET hits=hits+1""", (bucket, alias))
        hits = db.execute("SELECT hits FROM limites WHERE window=? AND source=?", (bucket, alias)).fetchone()[0]
    return hits <= LIMIT


def validate(raw):
    if not isinstance(raw, dict) or set(raw).difference(FIELDS, FLAGS):
        raise ValueError()
    doc = {}
    for key in FIELDS:
        value = raw.get(key, "")
        size = {"notas": 500, "email": 254}.get(key, 120)
        if not isinstance(value, str) or len(value) > size:
            raise ValueError()
        if key == "notas":
            value = value.replace("\r\n", "\n").replace("\r", "\n")
        if any(not ch.isprintable() and not (key == "notas" and ch == "\n") for ch in value):
            raise ValueError()
        doc[key] = value.strip()
    for key in FLAGS:
        flag = raw.get(key, False)
        if not isinstance(flag, bool):
            raise ValueError()
        doc[key] = flag
    if any(doc[key] not in choices for key, choices in PICKS.items()):
        raise ValueError()
    if not (doc["autorizacion"] and doc["nombre"] and doc["empresa"]):
        raise ValueError()
    if not doc["porConfirmar"] and not (doc["municipio"] and doc["departamento"]):
        raise ValueError()
    email, phone = doc["email"], doc["telefono"]
    if not (email or phone):
        raise ValueError()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
        raise ValueError()
    if phone and (not re.fullmatch(r"\+?[0-9 ().-]+", phone) or not 7 <= sum(s.isdigit() for s in phone) <= 15):
        raise ValueError()
    if doc["fecha"] and date.fromisoformat(doc["fecha"]).isoformat() != doc["fecha"]:
        raise ValueError()
    return json.dumps(doc, ensure_ascii=False, sort_keys=True)


def receive(db, token, payload, now):
    with db:
        db.execute("BEGIN IMMEDIATE")
        item = db.execute("SELECT reference,payload FROM solicitudes WHERE token=?", (token,)).fetchone()
        if item:
            if item["payload"] != payload:
                return 409, {"error": "Se modificó una solicitud ya recibida. Inicie una nueva."}
            return 200, {"reference": item["reference"]}
        reference = "CI-" + secrets.token_hex(8).upper()
        notify_at = now if os.environ.get("CI_NOTIFY") == "1" else None
        db.execute("""INSERT INTO solicitudes(reference,token,payload,created,updated,next_notice)
                      VALUES (?,?,?,?,?,?)""", (reference, token, payload, now, now, notify_at))
    return 201, {"reference": reference}


def api(env):
    if env["REQUEST_METHOD"] != "POST":
        return 405, {"error": "Método no admitido."}
    origin = os.environ.get("CI_ORIGIN", "").rstrip("/")
    host = urlsplit(origin)
    if os.environ.get("CI_LIVE") != "1" or host.scheme != "https" or not host.hostname or host.path or host.query or host.fragment:
        return 503, {"error": "La recepción está deshabilitada."}
    if env.get("HTTP_ORIGIN") != origin:
        return 403, {"error": "Origen no admitido."}
    if env.get("CONTENT_TYPE", "").split(";")[0].strip().lower() != "application/json":
        return 415, {"error": "Se requiere JSON."}
    length = env.get("CONTENT_LENGTH", "")
    if not length or not length.isascii() or not length.isdigit():
        return 411, {"error": "Falta el tamaño de la solicitud."}
    if len(length) > 6 or int(length) > MAX_BYTES:
        return 413, {"error": "Solicitud demasiado extensa."}
    now = int(time.time())
    remote = env.get("HTTP_X_REAL_IP") if os.environ.get("CI_TRUST_PROXY") == "1" else env.get("REMOTE_ADDR")
    with closing(connect()) as db:
        if not allowed(db, remote, now):
            return 429, {"error": "Demasiados intentos. Espere diez minutos."}
        try:
            key = env.get("HTTP_IDEMPOTENCY_KEY", "")
            token = UUID(key)
            if not token.int or str(token) != key.lower():
                raise ValueError()
            body = env["wsgi.input"].read(int(length))
            if len(body) != int(length):
                raise ValueError()
            payload = validate(json.loads(body.decode("utf-8")))
        except (ValueError, RecursionError):
            return 400, {"error": "Revise los datos, el medio de contacto y la autorización."}
        return receive(db, str(token), payload, now)


def application(env, start_response):
    path, method = env.get("PATH_INFO", "/"), env["REQUEST_METHOD"]
    headers = [("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "strict-origin-when-cross-origin"),
               ("X-Frame-Options", "SAMEORIGIN")]
    def reply(status, data, mime="text/plain; charset=utf-8"):
        start_response(f"{status} {HTTPStatus(status).phrase}",
                       headers + [("Content-Type", mime), ("Content-Length", str(len(data)))])
        return [b"" if method == "HEAD" else data]

    if path == "/api/solicitudes":
        headers.append(("Cache-Control", "no-store"))
        try:
            status, obj = api(env)
        except (OSError, sqlite3.Error, ValueError):
            status, obj = 503, {"error": "Recepción no disponible. Conserve los datos e inténtelo de nuevo."}
        if status == 429:
            headers.append(("Retry-After", str(WINDOW)))
        if status == 405:
            headers.append(("Allow", "POST"))
        return reply(status, json.dumps(obj).encode(), "application/json")
    if method not in ("GET", "HEAD"):
        headers.append(("Allow", "GET, HEAD"))
        return reply(405, b"Metodo no admitido")
    if os.environ.get("CI_LIVE") != "1":
        headers.append(("X-Robots-Tag", "noindex, nofollow"))
    try:
        if path.startswith("/") and not path.startswith("//") and "\\" not in path and not any(
                part.startswith(".") for part in path.split("/")):
            target = (DIST / path.lstrip("/")).resolve()
            if target.is_relative_to(DIST):
                if target.is_dir():
                    if not path.endswith("/"):
                        query = quote(env.get("QUERY_STRING", ""), safe="=&%+,/-._~")
                        headers.append(("Location", quote(path) + "/" + ("?" + query if query else "")))
                        return reply(308, b"")
                    target = (target / "index.html").resolve()
                if target.is_relative_to(DIST) and target.is_file():
                    mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                    if mime.startswith("text/"):
                        mime += "; charset=utf-8"
                    return reply(200, target.read_bytes(), mime)
        fallback = (DIST / "404.html").resolve()
        if fallback.is_relative_to(DIST) and fallback.is_file():
            return reply(404, fallback.read_bytes(), "text/html; charset=utf-8")
    except (OSError, ValueError):
        pass
    return reply(404, b"Pagina no encontrada")
