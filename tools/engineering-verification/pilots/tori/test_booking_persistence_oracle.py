import copy
import unittest

from booking_persistence_oracle import evaluate

EXPECTED = {
    'business_id': '00000000-0000-4000-8000-000000000001',
    'resource_id': '00000000-0000-4000-8000-000000000002',
    'service_id': '00000000-0000-4000-8000-000000000003',
    'starts_at': '2027-01-05T08:00:00Z',
    'ends_at': '2027-01-05T08:30:00Z',
    'blocked_until': '2027-01-05T08:40:00Z',
    'status': 'confirmed', 'price_cents': 5000, 'currency': 'ILS',
}
ROW = dict(EXPECTED, id='00000000-0000-4000-8000-000000000004',
           customer_id='00000000-0000-4000-8000-000000000005')


def snapshot(*rows):
    return {'transaction_read_only': 'on', 'appointments': list(rows)}


def clean():
    return {'before': snapshot(), 'after_booking': snapshot(dict(ROW)),
            'after_duplicate': snapshot(dict(ROW)), 'after_denied_write': snapshot(dict(ROW))}


class PersistenceOracleTest(unittest.TestCase):
    def test_exact_one_and_stable_after_negative_controls(self):
        r = evaluate(EXPECTED, clean())
        self.assertEqual(r['status'], 'OBSERVED_MATCH')
        self.assertEqual(set(r['checks'].values()), {'OBSERVED_MATCH'})
        self.assertFalse(r['target_credit'])

    def test_no_booking_despite_ui_success(self):
        s = clean(); s['after_booking'] = snapshot()
        self.assertEqual(evaluate(EXPECTED, s)['checks'].get('booking'), 'OBSERVED_MISMATCH')

    def test_wrong_tenant_or_duplicate_rows(self):
        for rows in ([dict(ROW, business_id='00000000-0000-4000-8000-000000000099')],
                     [ROW, dict(ROW, id='00000000-0000-4000-8000-000000000099')]):
            with self.subTest(rows=rows):
                s = clean(); s['after_booking'] = snapshot(*rows)
                self.assertEqual(evaluate(EXPECTED, s)['status'], 'OBSERVED_MISMATCH')

    def test_duplicate_or_denied_write_mutates_state(self):
        for key, check in [('after_duplicate', 'duplicate'), ('after_denied_write', 'denied_write')]:
            with self.subTest(key=key):
                s = clean(); s[key] = snapshot(dict(ROW, status='cancelled_by_business'))
                self.assertEqual(evaluate(EXPECTED, s)['checks'].get(check), 'OBSERVED_MISMATCH')

    def test_missing_snapshot_or_read_write_observer_is_blocked(self):
        for value in (None, {'transaction_read_only': 'off', 'appointments': [ROW]},
                      snapshot(dict(ROW, price_cents=True)), snapshot({'id': ROW['id']})):
            with self.subTest(value=value):
                s = clean(); s['after_duplicate'] = value
                self.assertEqual(evaluate(EXPECTED, s)['status'], 'EVIDENCE_BLOCKED')

    def test_nonempty_baseline_blocks_lane(self):
        s = clean(); s['before'] = snapshot(ROW)
        self.assertEqual(evaluate(EXPECTED, s)['status'], 'EVIDENCE_BLOCKED')

    def test_missing_expected_plan_is_blocked(self):
        expected = copy.deepcopy(EXPECTED); del expected['service_id']
        self.assertEqual(evaluate(expected, clean())['status'], 'EVIDENCE_BLOCKED')

    def test_failure_preserved_when_another_observation_missing(self):
        s = clean(); s['after_duplicate'] = snapshot(); del s['after_denied_write']
        r = evaluate(EXPECTED, s)
        self.assertEqual(r['status'], 'EVIDENCE_BLOCKED')
        self.assertEqual(r['checks'].get('duplicate'), 'OBSERVED_MISMATCH')
        self.assertEqual(r['checks'].get('denied_write'), 'EVIDENCE_BLOCKED')


if __name__ == '__main__':
    unittest.main()
