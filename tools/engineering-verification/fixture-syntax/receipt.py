"""Fixture-only receipt verification; no release or dispatch authority."""
import hashlib
import hmac
import json
import re
import sqlite3

BINDINGS = ('job_id', 'run_id', 'check_id', 'repository', 'commit_sha', 'tree_sha',
            'policy_hash', 'plan_hash', 'adapter_id', 'adapter_digest',
            'source_sha256', 'tool_version', 'issuer')
RECEIPT_FIELDS = set(BINDINGS) | {'receipt_id', 'issued_at', 'artifact_sha256', 'status'}
ARTIFACT_FIELDS = {'adapter_id', 'tool_version', 'release_authorized', 'executed',
                   'failed', 'skipped', 'line', 'source_sha256', 'status', 'reason'}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate key')
        obj[key] = value
    return obj


def hex_digest(value, length=64):
    return type(value) is str and len(value) == length and re.fullmatch('[0-9a-f]+', value) is not None


def verify(receipt, signature, artifact, expected, key, now, db_path):
    """Verify bounded fixture evidence against caller-independent expected bindings.

    Artifacts are JSON encoded as UTF-8 without a byte-order mark.
    Key, clock, expected bindings and ledger path are trusted local test inputs.
    This HMAC experiment does not establish production issuer isolation.
    """
    def blocked(reason):
        return dict(decision='BLOCKED', reason=reason, release_authorized=False)

    if type(expected) is not dict or set(expected) != set(BINDINGS):
        return blocked('SCHEMA')
    if type(receipt) is not dict or set(receipt) != RECEIPT_FIELDS:
        return blocked('SCHEMA')
    if any(type(receipt[k]) is not str or not 0 < len(receipt[k]) <= 256
           for k in RECEIPT_FIELDS - {'issued_at'}):
        return blocked('SCHEMA')
    if any(receipt[k] != expected[k] for k in BINDINGS):
        return blocked('BINDING')
    if any(not hex_digest(receipt[k], 40) for k in ('commit_sha', 'tree_sha')) or any(
            not hex_digest(receipt[k]) for k in ('policy_hash', 'plan_hash', 'adapter_digest', 'source_sha256', 'artifact_sha256')):
        return blocked('SCHEMA')
    if receipt['adapter_id'] != 'python-syntax' or receipt['status'] not in ('PASS', 'FAIL'):
        return blocked('SCHEMA')
    if type(now) is not int or type(receipt['issued_at']) is not int or not 0 <= now - receipt['issued_at'] <= 300:
        return blocked('TIME')
    if type(key) is not bytes or len(key) < 32 or not hex_digest(signature):
        return blocked('SIGNATURE')
    calculated = hmac.new(key, canonical(receipt), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, signature):
        return blocked('SIGNATURE')
    if type(artifact) is not bytes or not 0 < len(artifact) <= 16384:
        return blocked('ARTIFACT_LIMIT')
    if hashlib.sha256(artifact).hexdigest() != receipt['artifact_sha256']:
        return blocked('ARTIFACT_DIGEST')
    try:
        result = json.loads(artifact.decode('utf-8'), object_pairs_hook=unique_object)
        if type(result) is not dict or set(result) != ARTIFACT_FIELDS:
            return blocked('ARTIFACT_CONTRACT')
        if any(result[k] != receipt[k] for k in ('adapter_id', 'tool_version', 'source_sha256', 'status')):
            return blocked('ARTIFACT_CONTRACT')
        if result['release_authorized'] is not False or any(type(result[k]) is not int for k in ('executed', 'failed', 'skipped')):
            return blocked('ARTIFACT_CONTRACT')
        if result['executed'] != 1 or result['skipped'] != 0:
            return blocked('ARTIFACT_CONTRACT')
        if result['status'] == 'PASS':
            if result['failed'] != 0 or result['reason'] != 'COMPILED_NOT_EXECUTED' or result['line'] is not None:
                return blocked('ARTIFACT_CONTRACT')
        elif result['failed'] != 1 or result['reason'] not in ('SYNTAX_ERROR', 'INVALID_SOURCE') or (
                result['line'] is not None and (type(result['line']) is not int or result['line'] < 1)):
            return blocked('ARTIFACT_CONTRACT')
    except (ValueError, TypeError, RecursionError):
        return blocked('ARTIFACT_CONTRACT')
    try:
        with sqlite3.connect(db_path, timeout=5) as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS consumed (issuer TEXT NOT NULL, receipt_id TEXT NOT NULL, job_id TEXT NOT NULL, run_id TEXT NOT NULL, check_id TEXT NOT NULL, PRIMARY KEY (issuer, receipt_id), UNIQUE (job_id, run_id, check_id))')
            conn.execute('INSERT INTO consumed VALUES (?, ?, ?, ?, ?)', tuple(receipt[k] for k in ('issuer', 'receipt_id', 'job_id', 'run_id', 'check_id')))
    except sqlite3.IntegrityError:
        return blocked('REPLAY')
    except (sqlite3.Error, TypeError, ValueError):
        return blocked('LEDGER_ERROR')
    return dict(decision='FIXTURE_' + receipt['status'], reason='VERIFIED', release_authorized=False)
