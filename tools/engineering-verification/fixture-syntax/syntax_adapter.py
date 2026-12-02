"""Fixture-only Python compiler adapter. Never executes source code."""
import hashlib
import sys
import warnings

MAX_BYTES = 65536


def scan(source: bytes) -> dict:
    """Return sanitized evidence; no source text, path, or exception message."""
    result = {
        "adapter_id": "python-syntax",
        "tool_version": sys.version.split()[0],
        "release_authorized": False,
        "executed": 0,
        "failed": 0,
        "skipped": 0,
        "line": None,
    }
    if type(source) is not bytes or not source or len(source) > MAX_BYTES:
        return dict(result, status="BLOCKED", reason="INPUT_LIMIT")
    result.update(source_sha256=hashlib.sha256(source).hexdigest(), executed=1)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(source, "<fixture>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        return dict(result, status="FAIL", reason="SYNTAX_ERROR", failed=1, line=exc.lineno)
    except (ValueError, UnicodeError):
        return dict(result, status="FAIL", reason="INVALID_SOURCE", failed=1)
    except Exception:
        return dict(result, status="ERROR", reason="COMPILER_ERROR")
    return dict(result, status="PASS", reason="COMPILED_NOT_EXECUTED")
