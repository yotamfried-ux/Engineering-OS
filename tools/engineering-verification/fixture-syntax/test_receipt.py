import copy
import hashlib
import hmac
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from syntax_adapter import scan
from receipt import verify

KEY = b'fixture-only-key-not-for-production-0001'
NOW = 1000
SOURCE = b'x = 1\n'

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def fixture(source=SOURCE):
    result = scan(source)
    raw = canon(result)
    expected = dict(job_id='job-1', run_id='run-1', check_id='syntax',
                    repository='fixture/python', commit_sha='a'*40, tree_sha='b'*40,
                    policy_hash='c'*64, plan_hash='d'*64, adapter_id='python-syntax',
                    adapter_digest='e'*64, source_sha256=hashlib.sha256(source).hexdigest(),
                    tool_version=result['tool_version'], issuer='fixture-collector')
    receipt = dict(expected, receipt_id='receipt-1', issued_at=990,
                   artifact_sha256=hashlib.sha256(raw).hexdigest(), status=result['status'])
    return expected, receipt, raw


def sign(receipt, key=KEY):
    return hmac.new(key, canon(receipt), hashlib.sha256).hexdigest()


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'ledger.sqlite'
        self.expected, self.receipt, self.raw = fixture()

    def check(self, reason, receipt=None, raw=None, sig=None, expected=None, now=NOW, db=None):
        r = self.receipt if receipt is None else receipt
        result = verify(r, sign(r) if sig is None else sig, self.raw if raw is None else raw,
                        self.expected if expected is None else expected, KEY, now, self.db if db is None else db)
        self.assertEqual(result['reason'], reason)
        self.assertFalse(result['release_authorized'])
        return result

    def test_valid_pass(self):
        self.assertEqual(self.check('VERIFIED')['decision'], 'FIXTURE_PASS')

    def test_valid_failure(self):
        e,r,a=fixture(b'def broken(:\n pass\n')
        self.assertEqual(self.check('VERIFIED', r,a,expected=e)['decision'], 'FIXTURE_FAIL')

    def test_changed_artifact(self):
        self.check('ARTIFACT_DIGEST', raw=self.raw+b' ')

    def test_wrong_key(self):
        self.check('SIGNATURE', sig=sign(self.receipt,b'another key'))

    def test_changed_signature(self):
        self.check('SIGNATURE', sig='0'*64)

    def test_wrong_binding(self):
        for field in ('job_id','run_id','check_id','repository','commit_sha','tree_sha','policy_hash','plan_hash','adapter_id','adapter_digest','source_sha256','tool_version','issuer'):
            with self.subTest(field=field):
                r=dict(self.receipt, **{field:'wrong'})
                self.check('BINDING',r)

    def test_expired(self):
        self.check('TIME',now=2000)

    def test_future(self):
        self.check('TIME',now=980)

    def test_extra_field(self):
        self.check('SCHEMA',dict(self.receipt, command='not allowed'))

    def test_malformed_signature(self):
        self.check('SIGNATURE',sig=None if False else 'bad')

    def test_replay_reopen(self):
        self.check('VERIFIED')
        self.check('REPLAY')

    def test_new_id_same_job_check(self):
        self.check('VERIFIED')
        self.check('REPLAY',dict(self.receipt,receipt_id='receipt-2'))

    def test_invalid_does_not_consume(self):
        self.check('SIGNATURE',sig='0'*64)
        self.check('VERIFIED')

    def test_concurrent_replay(self):
        def attempt(_):
            return verify(self.receipt,sign(self.receipt),self.raw,self.expected,KEY,NOW,self.db)['reason']
        with ThreadPoolExecutor(max_workers=4) as pool:
            reasons=list(pool.map(attempt,range(4)))
        self.assertEqual(sorted(reasons),['REPLAY']*3+['VERIFIED'])

    def test_store_failure(self):
        self.check('LEDGER_ERROR',db=Path(self.tmp.name)/'missing'/'ledger.sqlite')

    def mutated_artifact(self, reason, changes):
        obj=json.loads(self.raw);obj.update(changes);raw=canon(obj)
        r=dict(self.receipt,artifact_sha256=hashlib.sha256(raw).hexdigest())
        self.check(reason,r,raw)

    def test_contradictory_pass(self):
        self.mutated_artifact('ARTIFACT_CONTRACT',{'failed':1})

    def test_empty_execution(self):
        self.mutated_artifact('ARTIFACT_CONTRACT',{'executed':0})

    def test_artifact_wrong_source(self):
        self.mutated_artifact('ARTIFACT_CONTRACT',{'source_sha256':'f'*64})

    def test_artifact_release_claim(self):
        self.mutated_artifact('ARTIFACT_CONTRACT',{'release_authorized':True})

    def test_artifact_extra_raw(self):
        self.mutated_artifact('ARTIFACT_CONTRACT',{'stdout':'private-canary'})

    def test_duplicate_json_keys(self):
        raw=self.raw[:-1]+b',"status":"PASS"}'
        self.check('ARTIFACT_CONTRACT',dict(self.receipt,artifact_sha256=hashlib.sha256(raw).hexdigest()),raw)

    def test_artifact_requires_utf8_without_bom(self):
        artifact_text = self.raw.decode('utf-8')
        for encoding in ('utf-8-sig', 'utf-16', 'utf-16-le', 'utf-32', 'utf-32-le'):
            with self.subTest(encoding=encoding):
                raw = artifact_text.encode(encoding)
                receipt = dict(self.receipt, artifact_sha256=hashlib.sha256(raw).hexdigest())
                db = self.db.with_name(f'{encoding}.sqlite')
                self.assertEqual(self.check('ARTIFACT_CONTRACT', receipt, raw, db=db)['decision'],
                                 'BLOCKED')
                self.assertEqual(self.check('VERIFIED', db=db)['decision'], 'FIXTURE_PASS')

    def test_oversized_artifact(self):
        raw=b'x'*16385
        self.check('ARTIFACT_LIMIT',dict(self.receipt,artifact_sha256=hashlib.sha256(raw).hexdigest()),raw)

    def test_artifact_status_mismatch(self):
        self.check('ARTIFACT_CONTRACT',dict(self.receipt,status='FAIL'))

    def test_cross_run_receipt_id(self):
        self.check('VERIFIED')
        e=dict(self.expected,run_id='run-2',job_id='job-2')
        r=dict(self.receipt,run_id='run-2',job_id='job-2')
        self.check('REPLAY',r,expected=e)

if __name__=='__main__':
    unittest.main()
