import hashlib
import io
import json
import unittest
import zipfile
from archive_verifier import verify

NAME = 'eos-fixture-summary.json'
EXPECTED = {'run_id': '123', 'release_authorized': False, 'passed': 4, 'total': 4}

def pack(data=None, name=NAME, extra=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, json.dumps(EXPECTED).encode() if data is None else data)
        if extra:
            z.writestr('extra.txt', 'extra')
    return b.getvalue()

class ArchiveTests(unittest.TestCase):
    def check(self, raw, reason, digest=None, size=None, expected=EXPECTED):
        result = verify(raw, hashlib.sha256(raw).hexdigest() if digest is None else digest,
                        len(raw) if size is None else size, expected)
        self.assertEqual(result['reason'], reason)
        self.assertIs(result['release_authorized'], False)
        self.assertEqual(result['decision'], 'NO_GO')
        return result

    def test_valid(self):
        self.assertIs(self.check(pack(), 'MATCH')['archive_bytes_verified'], True)

    def test_hash(self):
        self.check(pack(), 'DIGEST', digest='0'*64)

    def test_size(self):
        self.check(pack(), 'SIZE', size=10)

    def test_invalid_zip(self):
        self.check(b'not a zip', 'ZIP')

    def test_extra(self):
        self.check(pack(extra=True), 'MEMBER')

    def test_traversal(self):
        self.check(pack(name='../'+NAME), 'MEMBER')

    def test_large_member(self):
        self.check(pack(b' '*16385), 'MEMBER')

    def test_bad_json(self):
        self.check(pack(b'{'), 'JSON')

    def test_duplicate_key(self):
        self.check(pack(b'{"run_id":"123","run_id":"123"}'), 'JSON')

    def test_modified_summary(self):
        self.check(pack(json.dumps(dict(EXPECTED, passed=3)).encode()), 'SUMMARY')

    def test_type_confusion(self):
        self.check(pack(json.dumps(dict(EXPECTED, release_authorized=0)).encode()), 'SUMMARY')

    def test_missing_expected(self):
        self.check(pack(), 'SUMMARY', expected=None)

    def test_authority_claim(self):
        value=dict(EXPECTED, release_authorized=True)
        self.check(pack(json.dumps(value).encode()), 'SUMMARY', expected=value)

if __name__ == '__main__':
    unittest.main()
