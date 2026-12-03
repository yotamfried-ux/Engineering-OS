"""Verify signed synthetic webhook deliveries and durable effects over real HTTP."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
from threading import Thread
import time

from lifecycle_controls import _finish, _observe_bool, _stop, admin_psql, require_fixture_container
from login_controls import _HBA, _client, _query, load_fixture_hba


_ROLE = "fixture_webhook"
_PATH = "/v1/fixture/credit-events"
_TEST_NOW = 1_800_000_000
_MAX_BODY = 1024
_HBA_WEBHOOK = _HBA.replace(b"local all all reject", b"local postgres fixture_webhook scram-sha-256\nlocal all all reject")
_APPLY = """
SET statement_timeout = '4s';
WITH claimed AS (
    INSERT INTO verification_fixture.webhook_deliveries(event_id, payload_hash)
    VALUES (:'event_id', :'payload_hash')
    ON CONFLICT (event_id) DO NOTHING
    RETURNING event_id
), credited AS (
    INSERT INTO verification_fixture.payment_credits(event_id, amount_minor, currency)
    SELECT event_id, :'amount'::integer, :'currency' FROM claimed
    RETURNING 1
)
SELECT count(*) FROM credited;
"""
_FIND_HASH = """
SELECT payload_hash FROM verification_fixture.webhook_deliveries WHERE event_id = :'event_id';
"""
_SNAPSHOT = """
SELECT json_build_object(
    'deliveries', ARRAY(SELECT event_id FROM verification_fixture.webhook_deliveries ORDER BY event_id),
    'credits', coalesce((SELECT json_agg(json_build_array(event_id, amount_minor, currency) ORDER BY event_id)
                        FROM verification_fixture.payment_credits), '[]'::json),
    'total_minor', (SELECT coalesce(sum(amount_minor), 0) FROM verification_fixture.payment_credits)
);
"""
_LOCK = """
SET application_name = 'eos-webhook-lock-observer';
SET idle_in_transaction_session_timeout = '8s';
BEGIN;
LOCK TABLE verification_fixture.webhook_deliveries IN ACCESS EXCLUSIVE MODE;
"""
_LOCK_HELD = """
SELECT EXISTS (SELECT FROM pg_stat_activity WHERE application_name = 'eos-webhook-lock-observer'
  AND state = 'idle in transaction' AND query LIKE 'LOCK TABLE verification_fixture.webhook_deliveries%');
"""
_BOTH_WAITING = """
SELECT count(*) = 2 FROM pg_stat_activity AS writer
WHERE writer.usename = 'fixture_webhook' AND writer.wait_event_type = 'Lock'
  AND EXISTS (SELECT FROM pg_stat_activity AS observer
    WHERE observer.application_name = 'eos-webhook-lock-observer'
      AND observer.pid = ANY(pg_blocking_pids(writer.pid)));
"""


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _unique_fields(pairs):
    document = dict(pairs)
    _require(len(document) == len(pairs), "DUPLICATE_EVENT_FIELD")
    return document


def _event(raw):
    payload = json.loads(raw.decode(), object_pairs_hook=_unique_fields)
    _require(isinstance(payload, dict) and set(payload) == {"event_id", "type", "amount_minor", "currency"},
             "INVALID_EVENT_FIELDS")
    identifier = payload["event_id"]
    amount = payload["amount_minor"]
    _require(isinstance(identifier, str) and re.fullmatch(r"evt_[a-z]{1,24}", identifier)
             and payload["type"] == "fixture.credit_requested" and payload["currency"] == "USD"
             and type(amount) is int and 1 <= amount <= 999999, "INVALID_EVENT_VALUES")
    return payload


def _mac(key, timestamp, raw):
    return hmac.digest(key, timestamp.encode("ascii") + b"." + raw, "sha256").hex()


def _valid_signature(key, headers, raw, now):
    if len(headers) != 1:
        return False
    match = re.fullmatch(r"t=([0-9]{10}),v1=([a-f0-9]{64})", headers[0])
    return bool(match and abs(now - int(match[1])) <= 300
                and hmac.compare_digest(match[2], _mac(key, match[1], raw)))


def _apply(container, password, event, payload_hash):
    variables = {"event_id": event["event_id"], "amount": event["amount_minor"],
                 "currency": event["currency"], "payload_hash": payload_hash}
    result = _client(container, _ROLE, _APPLY, password, variables)
    if (result.returncode == 3 and "23514:" in result.stderr
            and '"fixture_credit_amount_range"' in result.stderr and not result.stdout):
        return 422, "credit_constraint"
    _require(result.returncode == 0, "WEBHOOK_TRANSACTION_FAILED")
    count = result.stdout.strip()
    if count == "1":
        return 202, "applied"
    _require(count == "0", "WEBHOOK_CREDIT_COUNT_INVALID")
    # A separate statement sees the winner's committed row after a unique constraint wait.
    prior = _query(container, _ROLE, _FIND_HASH, password, {"event_id": event["event_id"]})
    _require(re.fullmatch(r"[a-f0-9]{64}", prior), "WEBHOOK_PRIOR_DELIVERY_MISSING")
    if hmac.compare_digest(prior, payload_hash):
        return 200, "duplicate"
    return 409, "event_identity_conflict"


def _handler(container, password, key, clock):
    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def _reply(self, status, outcome):
            payload = json.dumps({"outcome": outcome}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            self.connection.settimeout(3)
            if self.path != _PATH:
                return self._reply(404, "not_found")
            if self.headers.get_content_type() != "application/json":
                return self._reply(415, "unsupported_media")
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0]):
                return self._reply(400, "invalid_length")
            length = int(lengths[0])
            if length > _MAX_BODY:
                return self._reply(413, "body_too_large")
            raw = self.rfile.read(length)
            if len(raw) != length:
                return self._reply(400, "invalid_length")
            if not _valid_signature(key, self.headers.get_all("Fixture-Signature", []), raw, clock()):
                return self._reply(401, "invalid_signature")
            try:
                event = _event(raw)
            except (ValueError, RecursionError):
                return self._reply(400, "invalid_event")
            return self._reply(*_apply(container, password, event, hashlib.sha256(raw).hexdigest()))

    return Receiver


def _send(port, raw, signature, media="application/json"):
    connection = HTTPConnection("127.0.0.1", port, timeout=7)
    headers = {"Content-Type": media}
    if signature is not None:
        headers["Fixture-Signature"] = signature
    try:
        connection.request("POST", _PATH, raw, headers)
        reply = connection.getresponse()
        _require(reply.getheader("Content-Type") == "application/json", "WEBHOOK_RESPONSE_MEDIA_MISMATCH")
        return reply.status, json.loads(reply.read())["outcome"]
    finally:
        connection.close()


def _body(identifier, amount):
    return json.dumps({"event_id": identifier, "type": "fixture.credit_requested",
                       "amount_minor": amount, "currency": "USD"}, sort_keys=True).encode()


def _signature(key, raw, timestamp=_TEST_NOW):
    timestamp = str(timestamp)
    return f"t={timestamp},v1={_mac(key, timestamp, raw)}"


def _snapshot(container, expected):
    resulting = json.loads(_query(container, "postgres", _SNAPSHOT))
    _require(resulting == {"deliveries": [row[0] for row in expected], "credits": expected,
                            "total_minor": sum(row[1] for row in expected)}, "WEBHOOK_BACKEND_MISMATCH")
    return resulting


def _race(container, port, key):
    psql = admin_psql(container)
    raw = _body("evt_race", 175)
    signature = _signature(key, raw)
    blocker = subprocess.Popen(psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        blocker.stdin.write(_LOCK)
        blocker.stdin.flush()
        _observe_bool(psql, _LOCK_HELD, "WEBHOOK_LOCK_UNOBSERVED")
        with ThreadPoolExecutor(max_workers=2) as callers:
            results = [callers.submit(_send, port, raw, signature) for _ in range(2)]
            try:
                _observe_bool(psql, _BOTH_WAITING, "WEBHOOK_CONCURRENT_REQUESTS_UNOBSERVED")
                blocker.stdin.write("COMMIT;\n")
                _finish(blocker)
            finally:
                _stop(blocker)
            return sorted(result.result() for result in results)
    finally:
        _stop(blocker)


def _exercise(container, port, key):
    candidate = _body("evt_rejected", 100)
    bad_event = b'{"event_id":"evt_bad","event_id":"evt_other"}'
    negative = [
        ("missing_signature", candidate, None, "application/json", (401, "invalid_signature")),
        ("invalid_signature", candidate, _signature(secrets.token_bytes(32), candidate), "application/json", (401, "invalid_signature")),
        ("altered_body", candidate + b" ", _signature(key, candidate), "application/json", (401, "invalid_signature")),
        ("expired_signature", candidate, _signature(key, candidate, _TEST_NOW - 301), "application/json", (401, "invalid_signature")),
        ("future_signature", candidate, _signature(key, candidate, _TEST_NOW + 301), "application/json", (401, "invalid_signature")),
        ("signed_duplicate_fields", bad_event, _signature(key, bad_event), "application/json", (400, "invalid_event")),
        ("unsupported_media", candidate, _signature(key, candidate), "text/plain", (415, "unsupported_media")),
        ("oversize_body", b"x" * 1025, None, "application/json", (413, "body_too_large")),
    ]
    checks = {}
    for label, payload, signature, media, expected in negative:
        observed = _send(port, payload, signature, media)
        _require(observed == expected, f"WEBHOOK_CONTROL_FAILED {label}")
        checks[label] = observed[0]

    def check(label, raw, expected, timestamp=_TEST_NOW):
        observed = _send(port, raw, _signature(key, raw, timestamp))
        _require(observed == expected, f"WEBHOOK_CONTROL_FAILED {label}")
        checks[label] = observed[0]

    after_rejections = _snapshot(container, [])
    first = _body("evt_first", 125)
    check("first_delivery", first, (202, "applied"), _TEST_NOW - 300)
    check("retry_with_new_signature", first, (200, "duplicate"), _TEST_NOW + 300)
    check("same_id_changed_body", _body("evt_first", 126), (409, "event_identity_conflict"))
    check("business_constraint", _body("evt_recovered", 100001), (422, "credit_constraint"))
    after_failed_transaction = _snapshot(container, [["evt_first", 125, "USD"]])
    check("new_delivery_after_rollback", _body("evt_recovered", 50), (202, "applied"))
    race = _race(container, port, key)
    _require(race == [(200, "duplicate"), (202, "applied")], "WEBHOOK_CONCURRENT_RESULT_MISMATCH")
    final = _snapshot(container, [["evt_first", 125, "USD"], ["evt_race", 175, "USD"],
                                  ["evt_recovered", 50, "USD"]])
    return {"http_checks": checks, "race_http_statuses": [status for status, _ in race],
            "both_writers_observed_blocked": True, "database_after_rejections": after_rejections,
            "database_after_failed_transaction": after_failed_transaction, "database_final": final}


def run(container):
    require_fixture_container(container)
    password = secrets.token_hex(24)
    role_sql = f"SET password_encryption = 'scram-sha-256'; CREATE ROLE {_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{password}';"
    schema = Path(__file__).with_name("webhook_setup.sql").read_text(encoding="utf-8")
    _query(container, "postgres", role_sql + "\n" + schema)
    load_fixture_hba(container, _HBA_WEBHOOK)
    until = time.monotonic() + 4
    while True:
        login = _client(container, _ROLE, "SELECT current_user;", password)
        if login.returncode == 0:
            _require(login.stdout.strip() == _ROLE, "WEBHOOK_WRITER_IDENTITY_MISMATCH")
            break
        _require(time.monotonic() < until, "WEBHOOK_WRITER_LOGIN_FAILED")
        time.sleep(0.05)
    denied = {
        "booking_read": "SELECT booking_id FROM verification_fixture.session_bookings;",
        "credit_update": "UPDATE verification_fixture.payment_credits SET amount_minor = 1;",
    }
    for label, statement in denied.items():
        result = _client(container, _ROLE, statement, password)
        _require(result.returncode == 3 and not result.stdout and "42501:" in result.stderr,
                 f"WEBHOOK_WRITER_SCOPE_MISMATCH {label}")

    key = secrets.token_bytes(32)
    with ThreadingHTTPServer(("127.0.0.1", 0), _handler(container, password, key, lambda: _TEST_NOW)) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            result = _exercise(container, server.server_port, key)
        finally:
            server.shutdown()
            worker.join()
    return {"status": "FIXTURE_SIGNED_WEBHOOK_OBSERVED", "writer_scope_denials": list(denied),
            **result, "release_authorized": False}


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True))
