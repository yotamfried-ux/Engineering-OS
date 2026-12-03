"""Exercise an authenticated loopback HTTP fixture backed by real PostgreSQL RLS."""

import hmac
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import secrets
import sys
from threading import Thread

from login_controls import _query, fixture_passwords, observe


_ROUTE = re.compile(r"/v1/bookings/([1-9][0-9]{0,8})")
_PROJECTION = "json_build_object('booking_id', booking_id, 'note', note)"
_TABLE = "verification_fixture.session_bookings"
_READ = f"SELECT {_PROJECTION} FROM {_TABLE} WHERE booking_id=:'booking_id'::integer;"
_WRITE = (f"UPDATE {_TABLE} SET note=:'note' WHERE booking_id=:'booking_id'::integer "
          f"RETURNING {_PROJECTION};")
_SETUP = f"""
ALTER TABLE {_TABLE} ADD COLUMN note text NOT NULL DEFAULT 'initial'
    CHECK (length(note) BETWEEN 1 AND 80);
GRANT UPDATE (note) ON {_TABLE} TO fixture_login_a, fixture_login_b;
"""
_SNAPSHOT = f"""
SELECT json_agg(json_build_array(tenant, booking_id, note) ORDER BY booking_id)
FROM {_TABLE};
"""
_MAX_BODY = 1024


def _note(body):
    fields = json.loads(body.decode("utf-8"), object_pairs_hook=list)
    if (not isinstance(fields, list) or len(fields) != 1 or not isinstance(fields[0], tuple)
            or fields[0][0] != "note" or not isinstance(fields[0][1], str)):
        raise ValueError("INVALID_FIELDS")
    note = fields[0][1]
    if not re.fullmatch(r"[ -~]{1,80}", note):
        raise ValueError("INVALID_NOTE")
    return note


def _handler(container, passwords, tokens):
    class Bookings(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def _respond(self, status, body):
            payload = json.dumps(body, sort_keys=True).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _authenticate(self):
            actual = self.headers.get_all("Authorization", [])
            if len(actual) != 1:
                return None
            credential = actual[0].encode("latin-1")
            return next((role for role, token in tokens.items()
                         if hmac.compare_digest(credential, f"Bearer {token}".encode())), None)

        def _apply(self, statement):
            role = self._authenticate()
            if role is None:
                return self._respond(401, {"error": "unauthorized"})
            match = _ROUTE.fullmatch(self.path)
            if not match:
                return self._respond(404, {"error": "not_found"})
            variables = {"booking_id": match[1]}
            if self.command == "PATCH":
                if self.headers.get_content_type() != "application/json":
                    return self._respond(415, {"error": "unsupported_media_type"})
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
                    return self._respond(400, {"error": "invalid_length"})
                size = int(lengths[0])
                if size > _MAX_BODY:
                    return self._respond(413, {"error": "body_too_large"})
                try:
                    variables["note"] = _note(self.rfile.read(size))
                except (ValueError, RecursionError):
                    return self._respond(400, {"error": "invalid_body"})
            output = _query(container, role, statement, passwords[role], variables)
            if not output:
                return self._respond(404, {"error": "not_found"})
            return self._respond(200, json.loads(output))

        def do_GET(self):
            self._apply(_READ)

        def do_PATCH(self):
            self._apply(_WRITE)

    return Bookings


def _request(port, method, booking, token, body, media):
    connection = HTTPConnection("127.0.0.1", port, timeout=8)
    headers = {"Content-Type": media}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    try:
        connection.request(method, f"/v1/bookings/{booking}", body=body, headers=headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def _exercise(container, passwords, tokens):
    first, second = tokens.values()
    updated = "Guest's room \\ north"
    update_body = json.dumps({"note": updated}).encode()
    cases = [
        ("missing_token", "GET", 1, None, None, 401, "unauthorized"),
        ("invalid_token", "GET", 1, "invalid", None, 401, "unauthorized"),
        ("first_own_read", "GET", 1, first, None, 200, "initial"),
        ("second_own_read", "GET", 2, second, None, 200, "initial"),
        ("first_foreign_read", "GET", 2, first, None, 404, "not_found"),
        ("second_foreign_read", "GET", 1, second, None, 404, "not_found"),
        ("missing_row", "GET", 3, first, None, 404, "not_found"),
        ("first_foreign_write", "PATCH", 2, first, update_body, 404, "not_found"),
        ("second_foreign_write", "PATCH", 1, second, update_body, 404, "not_found"),
        ("unauthenticated_write", "PATCH", 1, None, update_body, 401, "unauthorized"),
        ("duplicate_field", "PATCH", 1, first, b'{"note":"a","note":"b"}', 400, "invalid_body"),
        ("extra_field", "PATCH", 1, first, b'{"note":"a","tenant":"b"}', 400, "invalid_body"),
        ("malformed_json", "PATCH", 1, first, b'{', 400, "invalid_body"),
        ("oversize_body", "PATCH", 1, first, b'x' * (_MAX_BODY + 1), 413, "body_too_large"),
        ("wrong_media", "PATCH", 1, first, update_body, 415, "unsupported_media_type"),
        ("first_own_write", "PATCH", 1, first, update_body, 200, updated),
        ("first_updated_read", "GET", 1, first, None, 200, updated),
        ("second_unmodified_read", "GET", 2, second, None, 200, "initial"),
    ]
    statuses = {}
    with HTTPServer(("127.0.0.1", 0), _handler(container, passwords, tokens)) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            for label, method, booking, token, body, status, value in cases:
                if label == "first_own_write":
                    denied_rows = json.loads(_query(container, "postgres", _SNAPSHOT))
                    if denied_rows != [[role, row, "initial"] for row, role in enumerate(passwords, 1)]:
                        raise ValueError("DENIED_HTTP_REQUEST_CHANGED_DATABASE")
                media = "text/plain" if label == "wrong_media" else "application/json"
                observed = _request(server.server_port, method, booking, token, body, media)
                payload = {"booking_id": booking, "note": value} if status == 200 else {"error": value}
                if observed != (status, payload):
                    raise ValueError(f"HTTP_CONTROL_FAILED {label}")
                statuses[label] = observed[0]
        finally:
            server.shutdown()
            worker.join()

    rows = json.loads(_query(container, "postgres", _SNAPSHOT))
    expected = [[role, booking, note] for role, booking, note in
                zip(passwords, (1, 2), (updated, "initial"))]
    if rows != expected:
        raise ValueError("HTTP_DATABASE_SNAPSHOT_MISMATCH")
    return {"status": "FIXTURE_HTTP_RLS_OBSERVED", "checks": statuses,
            "database_rows_after_denials": denied_rows,
            "independent_database_rows": rows, "address": "127.0.0.1",
            "release_authorized": False}


def run(container, directory):
    passwords = fixture_passwords()
    login = observe(container, passwords=passwords)
    _query(container, "postgres", _SETUP)
    tokens = {role: secrets.token_hex(24) for role in passwords}
    application = _exercise(container, passwords, tokens)
    for filename, result in (("login.json", login), ("application-api.json", application)):
        (directory / filename).write_text(json.dumps(result, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
