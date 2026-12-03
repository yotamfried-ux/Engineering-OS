"""Loopback-only research dispatch launcher and one-shot operator worker.

Credentials are SHA-256 fingerprints loaded from protected operator configuration.
The HTTP process never invokes Docker. The separately launched worker only
executes the repository-owned compile fixture; no caller-provided command.
Not a deployed or production-qualified service.
"""
import argparse,json,os,re,sys,time
from pathlib import Path
from wsgiref.simple_server import make_server
from research_server import _directory,_read,_database,_QuietHandler,ConfigurationError,_pairs
from fixture_dispatch import DispatchStore,dispatch_api,dispatch_run_id,run_one

def configuration(path):
    directory=_directory(path.parent)
    raw=_read(directory/path.name)
    data=json.loads(raw,object_pairs_hook=_pairs)
    if type(data) is not dict or set(data)!={"schema_version","dispatchers"} or type(data["schema_version"]) is not int or data["schema_version"]!=1:
        raise ConfigurationError("INVALID_DISPATCH_CONFIGURATION")
    entries=data["dispatchers"]
    if type(entries) is not dict or not entries or len(entries)>32:raise ConfigurationError("INVALID_DISPATCH_CONFIGURATION")
    if any(not re.fullmatch(r"[a-f0-9]{64}",k) or type(v) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}",v) for k,v in entries.items()):
        raise ConfigurationError("INVALID_DISPATCH_CONFIGURATION")
    return entries

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("serve","work-once","check"))
    p.add_argument("--database",type=Path,required=True)
    p.add_argument("--config",type=Path)
    p.add_argument("--port",type=int,default=0)
    a=p.parse_args()
    os.umask(0o077)
    try:
        database=_database(a.database)
        if not 0<=a.port<=65535:raise ConfigurationError("INVALID_PORT")
        if a.mode in ("serve","check"):
            if a.config is None:raise ConfigurationError("CONFIG_REQUIRED")
            credentials=configuration(a.config)
            if a.mode=="check":
                print(json.dumps({"status":"CONFIG_VALID"}));return 0
            store=DispatchStore(database)
            with make_server("127.0.0.1",a.port,dispatch_api(store,credentials,clock=time.time),handler_class=_QuietHandler) as server:
                print(json.dumps({"status":"SERVING","host":"127.0.0.1","port":server.server_port}),flush=True)
                server.serve_forever()
        else:
            if a.config is not None:raise ConfigurationError("WORKER_DOES_NOT_ACCEPT_HTTP_CREDENTIALS")
            from isolated_fixture import run_fixture
            store=DispatchStore(database)
            worked=run_one(store,runner=lambda job:run_fixture(run_id=dispatch_run_id(job),tenant=job["tenant"]),clock=time.time)
            print(json.dumps({"status":"CLAIM_HANDLED" if worked else "NO_JOB","release_authorized":False}),flush=True)
        return 0
    except (ValueError,OSError,RuntimeError):
        print("DISPATCH_SERVICE_UNAVAILABLE",file=sys.stderr);return 2
    except KeyboardInterrupt:return 0

if __name__=="__main__":sys.exit(main())
