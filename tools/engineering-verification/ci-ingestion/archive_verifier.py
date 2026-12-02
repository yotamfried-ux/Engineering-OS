"""Verify a bounded fixture ZIP against independently supplied expected metadata.
Never extract files, execute source, or grant release authority.
"""
import hashlib
import hmac
import io
import json
import re
import stat
import zipfile

NAME = 'eos-fixture-summary.json'
MAX_ARCHIVE = 65536
MAX_MEMBER = 16384


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def verify(raw, digest, size, expected):
    def fail(reason):
        return dict(reason=reason, decision='NO_GO', release_authorized=False,
                    archive_bytes_verified=False)

    if type(raw) is not bytes or type(size) is not int or not 0 < size <= MAX_ARCHIVE or len(raw) != size:
        return fail('SIZE')
    if type(digest) is not str or re.fullmatch('[0-9a-f]{64}', digest) is None:
        return fail('DIGEST')
    actual = hashlib.sha256(raw).hexdigest()
    if not hmac.compare_digest(actual, digest):
        return fail('DIGEST')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members = z.infolist()
            if len(members) != 1:
                return fail('MEMBER')
            info = members[0]
            mode = (info.external_attr >> 16) & 0xffff
            if (info.filename != NAME or info.is_dir() or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                    or info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or not 0 < info.file_size <= MAX_MEMBER):
                return fail('MEMBER')
            with z.open(info) as stream:
                data = stream.read(MAX_MEMBER + 1)
            if len(data) != info.file_size or len(data) > MAX_MEMBER:
                return fail('MEMBER')
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, EOFError):
        return fail('ZIP')
    try:
        summary = json.loads(data.decode('utf-8'), object_pairs_hook=unique_pairs)
        normalized = canonical(summary)
    except (ValueError, UnicodeError, RecursionError):
        return fail('JSON')
    try:
        if (type(expected) is not dict or type(summary) is not dict
                or summary.get('release_authorized') is not False
                or canonical(expected) != normalized):
            return fail('SUMMARY')
    except (TypeError, ValueError, RecursionError):
        return fail('SUMMARY')
    return dict(reason='MATCH', state='FIXTURE_ARCHIVE_MATCH', decision='NO_GO',
                release_authorized=False, archive_bytes_verified=True,
                archive_sha256=actual, member_sha256=hashlib.sha256(data).hexdigest(),
                archive_bytes=size, member_bytes=len(data))
