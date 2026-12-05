"""Research-only fixed fixture job queue. HTTP has no command/target execution input.

A separate operator worker claims jobs; never automatically retry an ambiguous
RUNNING job. Result checksums detect corruption; old unsealed results are
never credited or retried. This queue grants no project execution or release
authority.
"""
from contextlib import closing
from http import HTTPStatus
import hashlib,hmac,json,re,sqlite3
from research_api import _reply,_configured_credentials,_authenticated_tenant,_unique_fields

_ROUTE=re.compile(r"/v1/fixture-jobs/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})(/cancel)?")
_FIXTURE="compile-controls-v1"
_WINDOW=300
_MAX_JOBS=100
_SCHEMA="""CREATE TABLE IF NOT EXISTS fixture_jobs(
 tenant TEXT NOT NULL, job_id TEXT NOT NULL, created INTEGER NOT NULL,
 state TEXT NOT NULL, claimed INTEGER, finished INTEGER, result BLOB,
 PRIMARY KEY(tenant,job_id))"""
_MAX_RESULT_BYTES=128*1024
_ROW=("tenant,job_id,created,state,claimed,finished,"
      "CASE WHEN length(result)<=131072 THEN result END,result_sha256")
_JOB="SELECT "+_ROW+" FROM fixture_jobs WHERE tenant=? AND job_id=?"

class DispatchBlocked(ValueError):pass

class StoredDispatchInvalid(ValueError):pass


class WorkerUncertain(RuntimeError):
    """A supervised worker ended without a verifiable outcome."""

def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)

def _result_digest(tenant,job,created,state,claimed,finished,raw):
    # Binds persisted context to exact result bytes. This is not a worker signature
    # or a defense against an operator who can rewrite both data and checksum.
    return hashlib.sha256(b"eve-fixed-fixture-result/v1\x00"+_canonical(
        [tenant,job,created,state,claimed,finished,raw]).encode()).hexdigest()

def _row(row):
    if row is None:return None
    tenant,job,created,state,claimed,finished,raw,digest=row
    try:
        needs_result=state in ("FIXTURE_VERIFIED","QUARANTINED")
        if (state not in ("QUEUED","RUNNING","CANCELLED","BLOCKED","QUARANTINED","FIXTURE_VERIFIED")
                or needs_result!=(raw is not None)
                or needs_result and digest is None
                or digest is not None and (state not in ("BLOCKED","QUARANTINED","FIXTURE_VERIFIED")
                    or type(digest) is not str
                    or not hmac.compare_digest(digest,_result_digest(
                        tenant,job,created,state,claimed,finished,raw)))):
            raise ValueError()
        if raw is not None:
            if type(raw) is not str or len(raw.encode())>_MAX_RESULT_BYTES:
                raise ValueError()
            result=json.loads(raw,object_pairs_hook=_unique_fields)
            if _canonical(result)!=raw:
                raise ValueError()
            if state=="FIXTURE_VERIFIED" and not _validate_result(result,{
                    "tenant":tenant,"job_id":job,"claimed_at":claimed}):
                raise ValueError()
            if state=="QUARANTINED" and result!={"reason":"WORKER_OUTCOME_UNVERIFIED",
                    "cleanup_verified":False,"operator_review_required":True}:
                raise ValueError()
        else:
            result=None
    except (ValueError,TypeError,RecursionError) as exc:
        raise StoredDispatchInvalid("STORED_DISPATCH_INVALID") from exc
    return {"tenant":tenant,"job_id":job,"fixture":_FIXTURE,"created_at":created,
            "state":"BLOCKED" if state=="QUARANTINED" else state,"claimed_at":claimed,"finished_at":finished,
            "result":result,
            "scope":"FIXED_RESEARCH_FIXTURE_ONLY","target_status":"NOT_TESTED",
            "execution_authorized":False,"release_authorized":False,"decision":"NO_GO"}

class DispatchStore:
    def __init__(self,path):
        self.path=path
        with closing(self.connect()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            c.execute(_SCHEMA)
            if "result_sha256" not in {row[1] for row in c.execute("PRAGMA table_info(fixture_jobs)")}:
                c.execute("ALTER TABLE fixture_jobs ADD COLUMN result_sha256 TEXT")
    def connect(self):return sqlite3.connect(self.path,timeout=5)
    def get(self,tenant,job):
        with closing(self.connect()) as c:return _row(c.execute(_JOB,(tenant,job)).fetchone())
    def submit(self,tenant,job,*,now):
        with closing(self.connect()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute(_JOB,(tenant,job)).fetchone()
            if row is not None:return _row(row)
            if c.execute("SELECT COUNT(*) FROM fixture_jobs WHERE tenant=?",(tenant,)).fetchone()[0]>=_MAX_JOBS:raise DispatchBlocked("QUEUE_LIMIT")
            c.execute("INSERT INTO fixture_jobs(tenant,job_id,created,state,claimed,finished,result,result_sha256) VALUES(?,?,?,'QUEUED',NULL,NULL,NULL,NULL)",(tenant,job,now))
            return _row(c.execute(_JOB,(tenant,job)).fetchone())
    def claim(self,*,now):
        with closing(self.connect()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE fixture_jobs SET state='BLOCKED',finished=? WHERE state='QUEUED' AND created<=?",(now,now-_WINDOW))
            # One global worker claim, with an operator hold for uncertain teardown.
            if c.execute("SELECT 1 FROM fixture_jobs WHERE state IN ('RUNNING','QUARANTINED') LIMIT 1").fetchone():return None
            row=c.execute("SELECT "+_ROW+" FROM fixture_jobs WHERE state='QUEUED' AND created<=? ORDER BY created,tenant,job_id LIMIT 1",(now,)).fetchone()
            if row is None:return None
            c.execute("UPDATE fixture_jobs SET state='RUNNING',claimed=? WHERE tenant=? AND job_id=?",(now,row[0],row[1]))
            return _row(c.execute(_JOB,row[:2]).fetchone())
    def cancel(self,tenant,job,*,now):
        with closing(self.connect()) as c,c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute(_JOB,(tenant,job)).fetchone()
            if row is None:return None
            if row[3]=="RUNNING":raise DispatchBlocked("RUNNING_REQUIRES_OPERATOR")
            if row[3]=="QUEUED":c.execute("UPDATE fixture_jobs SET state='CANCELLED',finished=? WHERE tenant=? AND job_id=?",(now,tenant,job))
            return _row(c.execute(_JOB,(tenant,job)).fetchone())
    def finish(self,job,state,result,*,now):
        if state not in ("BLOCKED","FIXTURE_VERIFIED","QUARANTINED"):raise DispatchBlocked("INVALID_STATE")
        raw=_canonical(result) if result is not None else None
        if raw is not None and len(raw.encode())>_MAX_RESULT_BYTES:raise DispatchBlocked("RESULT_LIMIT")
        checksum=_result_digest(job["tenant"],job["job_id"],job["created_at"],state,job["claimed_at"],now,raw)
        with closing(self.connect()) as c,c:
            changed=c.execute("UPDATE fixture_jobs SET state=?,finished=?,result=?,result_sha256=? WHERE tenant=? AND job_id=? AND state='RUNNING' AND claimed=? AND created=?",
                              (state,now,raw,checksum,job["tenant"],job["job_id"],job["claimed_at"],job["created_at"])).rowcount
            if changed!=1:raise DispatchBlocked("STALE_CLAIM")

def dispatch_run_id(job):
    raw=json.dumps([job["tenant"],job["job_id"],job["claimed_at"]],separators=(",",":")).encode()
    return "dispatch-"+hashlib.sha256(raw).hexdigest()[:48]

def _validate_result(result,job):
    # Only the existing native isolated compile fixture can be selected by the operator worker.
    if type(result) is not dict or result.get("scope")!="self-authored isolated compile fixture" or result.get("release_authorized") is not False or result.get("run_id")!=dispatch_run_id(job):return False
    cases=result.get("cases")
    return (type(cases) is list and len(cases)==2 and
        all(type(c) is dict and c.get("case")==case and c.get("status")==status
            and c.get("exit_code")==exit_code and c.get("container_removed") is True
            and c.get("release_authorized") is False and c.get("execution_authorized") is False
            and type(c.get("host")) is dict and set(c["host"])=={"pinned_image","nonroot_user","network_disabled","read_only_root","not_privileged","capabilities_dropped","no_new_privileges","resource_limits_configured","only_fixture_bind"} and all(v is True for v in c["host"].values())
            and type(c.get("worker")) is dict and set(c["worker"])=={"nonroot","loopback_only","no_new_privileges","no_effective_capabilities","daemon_socket_absent"} and all(v is True for v in c["worker"].values())
            and type(c.get("binding")) is dict and c["binding"].get("tenant")==job["tenant"] and c["binding"].get("run_id")==dispatch_run_id(job)
            and c["binding"].get("check_id")==".:syntax-"+case
            for c,(case,status,exit_code) in zip(cases,[("clean","FIXTURE_PASS",0),("syntax-error","FIXTURE_FAIL",1)])))

def run_one(store,*,runner,clock):
    job=store.claim(now=int(clock()))
    if job is None:return False
    try:
        result=runner(job)
        if not _validate_result(result,job):raise DispatchBlocked("INVALID_FIXTURE_RESULT")
        terminal="FIXTURE_VERIFIED"
    except WorkerUncertain:
        terminal="QUARANTINED"
        result={"reason":"WORKER_OUTCOME_UNVERIFIED","cleanup_verified":False,"operator_review_required":True}
    except Exception:
        terminal="BLOCKED"
        result=None
    store.finish(job,terminal,result,now=int(clock()))
    return True

def dispatch_api(store,credentials,*,clock):
    credentials=_configured_credentials(credentials)
    if any(type(t) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}",t) for _,t in credentials):raise ValueError("INVALID_DISPATCH_IDENTITY")
    def app(env,start):
        def reply(status,data,headers=()):return _reply(start,HTTPStatus(status),data,headers)
        tenant=_authenticated_tenant(env,credentials)
        if tenant is None:return reply(401,{"error":"UNAUTHORIZED"},(("WWW-Authenticate","Bearer"),))
        m=_ROUTE.fullmatch(env.get("PATH_INFO",""))
        if m is None:return reply(404,{"error":"NOT_FOUND"})
        if env.get("QUERY_STRING"):return reply(400,{"error":"INVALID_REQUEST"})
        method=env.get("REQUEST_METHOD")
        if method not in (("POST",) if m[2] else ("POST","GET")):return reply(405,{"error":"METHOD_NOT_ALLOWED"})
        try:
            if method=="GET":job=store.get(tenant,m[1])
            else:
                if env.get("CONTENT_TYPE","").split(";")[0].strip().lower()!="application/json":return reply(415,{"error":"JSON_REQUIRED"})
                size=env.get("CONTENT_LENGTH","")
                if not re.fullmatch(r"[0-9]{1,9}",size) or env.get("HTTP_TRANSFER_ENCODING"):return reply(411,{"error":"CONTENT_LENGTH_REQUIRED"})
                if int(size)>1024:return reply(413,{"error":"REQUEST_TOO_LARGE"})
                raw=env["wsgi.input"].read(int(size))
                try:
                    body=json.loads(raw.decode(),object_pairs_hook=_unique_fields)
                    if len(raw)!=int(size) or body!=({} if m[2] else {"fixture":_FIXTURE}):raise ValueError()
                except (ValueError,RecursionError):return reply(400,{"error":"INVALID_REQUEST"})
                job=store.cancel(tenant,m[1],now=int(clock())) if m[2] else store.submit(tenant,m[1],now=int(clock()))
            if job is None:return reply(404,{"error":"NOT_FOUND"})
            return reply(202 if method=="POST" and job["state"]=="QUEUED" else 200,job)
        except DispatchBlocked as exc:return reply(409,{"error":str(exc)})
        except StoredDispatchInvalid as exc:return reply(503,{"error":str(exc)})
        except (sqlite3.Error,ValueError):return reply(503,{"error":"DISPATCH_UNAVAILABLE"})
    return app
