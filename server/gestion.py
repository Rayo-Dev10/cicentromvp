"""Operaciones locales. Ejecutar desde la raíz del proyecto con python -m server.gestion."""
import argparse
import csv
import json
import os
import secrets
import smtplib
import sqlite3
import ssl
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from email.message import EmailMessage

from .app import FIELDS, FLAGS, STAGES, connect, directory


def iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def cell(text):
    if isinstance(text, bool):
        return "Sí" if text else "No"
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def export(db, stage=None, reference=None):
    name = directory() / f"solicitudes-{secrets.token_hex(6)}.csv"
    query = """SELECT * FROM solicitudes WHERE (? IS NULL OR stage=?)
               AND (? IS NULL OR reference=?) ORDER BY created DESC"""
    with open(name, "x", encoding="utf-8-sig", newline="") as out:
        os.chmod(name, 0o600)
        writer = csv.writer(out, delimiter=";", quoting=csv.QUOTE_ALL)
        writer.writerow(["referencia", "ingreso_utc", "actualizacion_utc", "estado", *FIELDS, *FLAGS])
        for item in db.execute(query, (stage, stage, reference, reference)):
            payload = json.loads(item["payload"])
            writer.writerow([item["reference"], iso(item["created"]), iso(item["updated"]), item["stage"],
                             *(cell(payload[k]) for k in (*FIELDS, *FLAGS))])
    return name


def smtp(reference):
    msg = EmailMessage()
    msg["From"] = os.environ["CI_SMTP_FROM"]
    msg["To"] = os.environ["CI_SMTP_TO"]
    msg["Subject"] = "Nueva solicitud de suministro " + reference
    msg.set_content(f"Consulte la referencia {reference} en el registro comercial interno.")
    with smtplib.SMTP_SSL(os.environ["CI_SMTP_HOST"], int(os.environ.get("CI_SMTP_PORT", "465")),
                          timeout=15, context=ssl.create_default_context()) as client:
        client.login(os.environ["CI_SMTP_USER"], os.environ["CI_SMTP_PASSWORD"])
        client.send_message(msg)


def notify(db):
    if os.environ.get("CI_NOTIFY") != "1" or os.environ.get("CI_LIVE") != "1":
        return 0, 0
    if not all(os.environ.get("CI_SMTP_" + k) for k in ("FROM", "TO", "HOST", "USER", "PASSWORD")):
        raise ValueError()
    failed = sent = 0
    for _ in range(20):
        now = int(time.time())
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT reference,attempts FROM solicitudes
                                WHERE next_notice <= ? AND notified IS NULL ORDER BY next_notice LIMIT 1""",
                             (now,)).fetchone()
            if not row:
                break
            key = row["reference"]
            db.execute("UPDATE solicitudes SET next_notice=?,attempts=attempts+1 WHERE reference=?",
                       (now + 300, key))
        try:
            smtp(key)
        except (OSError, ValueError, smtplib.SMTPException):
            failed += 1
            delay = min(3600, 60 * 2 ** min(row["attempts"], 6))
            with db:
                db.execute("UPDATE solicitudes SET next_notice=? WHERE reference=?", (now + delay, key))
        else:
            sent += 1
            with db:
                db.execute("UPDATE solicitudes SET notified=?,next_notice=NULL WHERE reference=?", (now, key))
    return sent, failed


def main():
    parser = argparse.ArgumentParser(description="Registro de solicitudes de C.I. Centro")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listar").add_argument("--estado", choices=STAGES)
    command = sub.add_parser("estado")
    command.add_argument("referencia")
    command.add_argument("nuevo", choices=STAGES)
    report = sub.add_parser("exportar")
    report.add_argument("--estado", choices=STAGES)
    report.add_argument("--referencia")
    sub.add_parser("notificar")
    args = parser.parse_args()
    with closing(connect()) as db:
        if args.cmd == "listar":
            for row in db.execute("""SELECT reference,created,stage,next_notice FROM solicitudes
                                     WHERE (? IS NULL OR stage=?) ORDER BY created DESC""",
                                  (args.estado, args.estado)):
                print(row["reference"], iso(row["created"]), row["stage"],
                      "aviso pendiente" if row["next_notice"] else "")
        elif args.cmd == "estado":
            with db:
                count = db.execute("UPDATE solicitudes SET stage=?,updated=? WHERE reference=?",
                                   (args.nuevo, int(time.time()), args.referencia)).rowcount
                if not count:
                    raise SystemExit("No se ubicó la referencia.")
        elif args.cmd == "exportar":
            print("Exportación privada en CI_DATA_DIR /", export(db, args.estado, args.referencia).name)
        else:
            sent, failed = notify(db)
            print("Avisos enviados", sent, "pendientes de reintento", failed)
            return 1 if failed else 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, sqlite3.Error, KeyError):
        sys.exit("Revise la configuración y los permisos del servicio.")
