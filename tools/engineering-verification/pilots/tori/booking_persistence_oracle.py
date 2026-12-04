"""Draft Tori oracle: compares independently captured synthetic DB snapshots.

This pure evaluator does not authenticate the observer, execute SQL, prove RLS,
or authorize the target. Protected runner and receipt admission are separate.
"""
from datetime import datetime
from uuid import UUID

FIELDS = frozenset({'business_id', 'resource_id', 'service_id', 'starts_at',
                    'ends_at', 'blocked_until', 'status', 'price_cents', 'currency'})
ROW_FIELDS = FIELDS | {'id', 'customer_id'}
MATCH = 'OBSERVED_MATCH'
MISMATCH = 'OBSERVED_MISMATCH'
BLOCKED = 'EVIDENCE_BLOCKED'


def _valid_uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value
    except ValueError:
        return False


def _valid_fields(row, keys):
    if type(row) is not dict or set(row) != keys:
        return False
    if not all(_valid_uuid(row[k]) for k in keys if k.endswith('_id') or k == 'id'):
        return False
    try:
        times = [datetime.strptime(row[k], '%Y-%m-%dT%H:%M:%SZ')
                 for k in ('starts_at', 'ends_at', 'blocked_until')]
    except (ValueError, TypeError):
        return False
    return (times[0] < times[1] <= times[2] and type(row['price_cents']) is int
            and row['price_cents'] >= 0 and type(row['status']) is str
            and bool(row['status']) and type(row['currency']) is str
            and len(row['currency']) == 3)


def _rows(snap):
    if type(snap) is not dict or set(snap) != {'transaction_read_only', 'appointments'}:
        return None
    rows = snap['appointments']
    if (snap['transaction_read_only'] != 'on' or type(rows) is not list
            or not all(_valid_fields(row, ROW_FIELDS) for row in rows)):
        return None
    if len({row['id'] for row in rows}) != len(rows):
        return None
    return sorted(rows, key=lambda row: row['id'])


def evaluate(expected, snapshots):
    checks = dict.fromkeys(('baseline', 'booking', 'duplicate', 'denied_write'), BLOCKED)

    def result():
        status = (BLOCKED if BLOCKED in checks.values() else
                  MISMATCH if MISMATCH in checks.values() else MATCH)
        return {'status': status, 'checks': checks, 'target_credit': False,
                'release_authorized': False}

    if (not _valid_fields(expected, FIELDS) or expected['status'] != 'confirmed'
            or type(snapshots) is not dict):
        return result()
    before = _rows(snapshots.get('before'))
    if before != []:  # dedicated fresh database: any initial appointment blocks this lane
        return result()
    checks['baseline'] = MATCH
    booked = _rows(snapshots.get('after_booking'))
    if booked is None:
        return result()
    checks['booking'] = (MATCH if len(booked) == 1 and
                         all(booked[0][key] == expected[key] for key in FIELDS)
                         else MISMATCH)
    for name, key in (('duplicate', 'after_duplicate'), ('denied_write', 'after_denied_write')):
        later = _rows(snapshots.get(key))
        if later is not None:
            checks[name] = MATCH if later == booked else MISMATCH
    return result()
