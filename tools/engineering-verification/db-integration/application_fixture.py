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

from openapi_core import OpenAPI
from openapi_core.contrib.werkzeug import WerkzeugOpenAPIRequest, WerkzeugOpenAPIResponse
from openapi_core.exceptions import OpenAPIError
from werkzeug.wrappers import Request, Response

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
_DOCUMENT = Path(__file__).with_name("application-openapi.json")
_OPENAPI_REJECTIONS = {
    "missing_token": "SecurityValidationError",
    "unauthenticated_write": "SecurityValidationError",
    "extra_field": "InvalidRequestBody",
    "wrong_type": "InvalidRequestBody",
    "empty_note": "InvalidRequestBody",
    "long_note": "InvalidRequestBody",
    "malformed_json": "RequestBodyValidationError",
    "oversize_body": "RequestBodyValidationError",
    "wrong_media": "RequestBodyValidationError",
}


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
            if status == 401:
                self.send_header("WWW-Authenticate", "Bearer")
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
    headers = {"Content-Type": media} if body is not None else {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    path = f"/v1/bookings/{booking}"
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        response_body = response.read()
        request = WerkzeugOpenAPIRequest(
            Request.from_values(path=path, method=method, headers=headers, data=body,
                                base_url=f"http://127.0.0.1:{port}")
        )
        observed = WerkzeugOpenAPIResponse(
            Response(response_body, status=response.status, headers=response.getheaders())
        )
        return request, observed
    finally:
        connection.close()


def _validate_exchange(contract, label, request, response):
    try:
        contract.validate_request(request)
    except OpenAPIError as error:
        request_result = type(error).__name__
    else:
        request_result = "valid"
    if request_result != _OPENAPI_REJECTIONS.get(label, "valid"):
        raise ValueError(f"OPENAPI_REQUEST_MISMATCH {label} {request_result}")
    try:
        contract.validate_response(request, response)
    except OpenAPIError:
        raise ValueError(f"OPENAPI_RESPONSE_MISMATCH {label}") from None
    return request_result


def _response_drift_controls(contract, request, observed):
    original = json.loads(observed.data)
    controls = [
        ("undeclared_status", original, 201, "application/json"),
        ("wrong_media_type", original, 200, "text/plain"),
        ("unexpected_field", {**original, "unexpected": True}, 200, "application/json"),
        ("invalid_booking_id", {**original, "booking_id": 0}, 200, "application/json"),
        ("invalid_note", {**original, "note": "line\n"}, 200, "application/json"),
    ]
    rejected = {}
    for label, payload, status, media in controls:
        response = WerkzeugOpenAPIResponse(
            Response(json.dumps(payload), status=status, content_type=media)
        )
        try:
            contract.validate_response(request, response)
        except OpenAPIError as error:
            rejected[label] = type(error).__name__
        else:
            raise ValueError(f"OPENAPI_MISSED_RESPONSE_DRIFT {label}")
    return rejected


def _exercise(container, passwords, tokens):
    contract = OpenAPI.from_file_path(str(_DOCUMENT))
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
        ("wrong_type", "PATCH", 1, first, b'{"note":42}', 400, "invalid_body"),
        ("empty_note", "PATCH", 1, first, b'{"note":""}', 400, "invalid_body"),
        ("long_note", "PATCH", 1, first, json.dumps({"note": "x" * 81}).encode(), 400, "invalid_body"),
        ("oversize_body", "PATCH", 1, first, b'x' * (_MAX_BODY + 1), 413, "body_too_large"),
        ("wrong_media", "PATCH", 1, first, update_body, 415, "unsupported_media_type"),
        ("first_own_write", "PATCH", 1, first, update_body, 200, updated),
        ("first_updated_read", "GET", 1, first, None, 200, updated),
        ("second_unmodified_read", "GET", 2, second, None, 200, "initial"),
    ]
    statuses = {}
    request_contracts = {}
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
                request, response = _request(server.server_port, method, booking, token, body, media)
                request_contracts[label] = _validate_exchange(contract, label, request, response)
                payload = {"booking_id": booking, "note": value} if status == 200 else {"error": value}
                if (response.status_code, json.loads(response.data)) != (status, payload):
                    raise ValueError(f"HTTP_CONTROL_FAILED {label}")
                statuses[label] = response.status_code
                if label == "first_own_read":
                    rejected_drift = _response_drift_controls(contract, request, response)
        finally:
            server.shutdown()
            worker.join()

    rows = json.loads(_query(container, "postgres", _SNAPSHOT))
    expected = [[role, booking, note] for role, booking, note in
                zip(passwords, (1, 2), (updated, "initial"))]
    if rows != expected:
        raise ValueError("HTTP_DATABASE_SNAPSHOT_MISMATCH")
    return {"status": "FIXTURE_HTTP_RLS_OBSERVED", "checks": statuses,
            "openapi": {"request_results": request_contracts, "responses_conforming": len(statuses),
                        "response_drift_rejections": rejected_drift},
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
