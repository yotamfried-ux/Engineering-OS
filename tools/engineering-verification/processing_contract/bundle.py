"""Verify admitted historical fixture packages; never run media tooling."""
import base64
import binascii
import hashlib
import json
from pathlib import Path

from .accounting import _id
from .media_observation import evaluate_media, observe_tool_output

ADAPTER_ID = "processing-media-fixture"
_SCOPE = "self-authored media fixture only"
_FIELDS = {"schema_version","scope","tool_version","source","complete","events","outputs","observations"}
_OBSERVATION = {"output_id","artifact_b64","probe_stdout_b64","probe_exit_code"}


def _unique(pairs):
    data=dict(pairs)
    if len(data)!=len(pairs):
        raise ValueError("DUPLICATE_FIELD")
    return data


def _decode(data,limit):
    if type(data) is not str or not 1<=len(data)<=4*((limit+2)//3):
        raise ValueError("INVALID_BASE64")
    result=base64.b64decode(data,validate=True)
    if not 1<=len(result)<=limit or base64.b64encode(result).decode("ascii")!=data:
        raise ValueError("INVALID_BASE64")
    return result


def adapter_digest():
    root=Path(__file__).resolve().parent
    h=hashlib.sha256(b"eve-media-fixture-adapter/v1\x00")
    for name in ("accounting.py","bundle.py","media_observation.py"):
        h.update(name.encode()+b"\x00"+hashlib.sha256((root/name).read_bytes()).digest())
    return h.hexdigest()


def classify_fixture(artifact,binding,exit_code):
    """Re-evaluate admitted exact bytes and reject incomplete or contradictory evidence."""
    try:
        if type(artifact) is not bytes or not 1<=len(artifact)<=512*1024:
            raise ValueError()
        package=json.loads(artifact.decode("utf-8"),object_pairs_hook=_unique)
        if (type(package) is not dict or set(package)!=_FIELDS
                or type(package["schema_version"]) is not int or package["schema_version"]!=1
                or package["scope"]!=_SCOPE or package["complete"] is not True
                or package["tool_version"]!=binding["tool_version"]
                or binding["adapter_sha256"]!=adapter_digest()
                or type(package["observations"]) is not list or not 1<=len(package["observations"])<=4):
            raise ValueError()
        source=package["source"]
        if type(source) is not dict or set(source)!={"oracle","duration_tolerance_ms"}:
            raise ValueError()
        expected=json.dumps(source,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        if hashlib.sha256(expected).hexdigest()!=binding["source_sha256"]:
            raise ValueError()
        observed={}
        for row in package["observations"]:
            if (type(row) is not dict or set(row)!=_OBSERVATION or not _id(row["output_id"])
                    or row["output_id"] in observed):
                raise ValueError()
            data=_decode(row["artifact_b64"],128*1024)
            stdout=_decode(row["probe_stdout_b64"],16*1024)
            observed[row["output_id"]]=observe_tool_output(data,stdout,row["probe_exit_code"])
        result=evaluate_media(source["oracle"],package["events"],package["outputs"],observed,
                              complete=True,duration_tolerance_ms=source["duration_tolerance_ms"])
        if result["blockers"]:
            raise ValueError()
        if (result["status"],exit_code)==("PASS",0) and result["native_duration_verified_count"]>=1:
            return "FIXTURE_PASS"
        if (result["status"],exit_code)==("FAIL",1):
            return "FIXTURE_FAIL"
        raise ValueError()
    except (ValueError,KeyError,TypeError,RecursionError,binascii.Error) as exc:
        raise ValueError("ARTIFACT_CONTRACT") from exc
