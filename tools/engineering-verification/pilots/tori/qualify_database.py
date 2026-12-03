"""Run a fixed two-tenant database control on the Supabase Postgres 17 image.
No Tori code or migrations are executed. No external connections or exposed ports.
"""
import hashlib,json,re,subprocess,sys,time
from db_contract import validate

def call(args,*,data=None,timeout=20):
    p=subprocess.run(["docker",*args],input=data,capture_output=True,timeout=timeout)
    if len(p.stdout)+len(p.stderr)>262144:raise RuntimeError("OUTPUT_LIMIT")
    return p
def good(args,**kwargs):
    p=call(args,**kwargs)
    if p.returncode:raise RuntimeError("DOCKER_COMMAND_FAILED "+p.stderr[-2000:].decode(errors="replace"))
    return p.stdout
def sql(name,statement):
    return call(["exec","-i","--user","postgres",name,"psql","-X","-qAt","-v","ON_ERROR_STOP=1","-h","/tmp","-d","postgres"],data=statement.encode())
def read(name,statement):
    p=sql(name,statement)
    if p.returncode:raise RuntimeError("SQL_FAILED "+p.stderr[-2000:].decode(errors="replace"))
    return p.stdout.decode().strip()
SETUP="""CREATE EXTENSION pgtap;
CREATE ROLE eos_tenant_a NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE eos_tenant_b NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE SCHEMA eos_fixture;
CREATE TABLE eos_fixture.bookings(id int PRIMARY KEY, tenant text NOT NULL);
INSERT INTO eos_fixture.bookings VALUES (101,'eos_tenant_a'),(201,'eos_tenant_b');
ALTER TABLE eos_fixture.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE eos_fixture.bookings FORCE ROW LEVEL SECURITY;
GRANT USAGE ON SCHEMA eos_fixture TO eos_tenant_a,eos_tenant_b;
GRANT SELECT ON eos_fixture.bookings TO eos_tenant_a,eos_tenant_b;
CREATE POLICY tenant_read ON eos_fixture.bookings FOR SELECT TO eos_tenant_a,eos_tenant_b USING (tenant=current_user::text);
"""
TAP="""BEGIN;
SELECT plan(2);
SET ROLE eos_tenant_a;
SELECT count(*) AS a FROM eos_fixture.bookings
\\gset
RESET ROLE;
SET ROLE eos_tenant_b;
SELECT count(*) AS b FROM eos_fixture.bookings
\\gset
RESET ROLE;
SELECT is(:a::int,1,'tenant a sees own only');
SELECT is(:b::int,1,'tenant b sees own only');
SELECT * FROM finish();
ROLLBACK;
"""
def main(image,name):
    if not re.fullmatch(r"(?:docker.io/)?supabase/postgres@sha256:[a-f0-9]{64}",image) or not re.fullmatch(r"eos-tori-db-[0-9]+",name):raise ValueError("FIXED_SCOPE")
    try:
        good(["run","-d","--name",name,"--network","none","--user","postgres","--cap-drop","ALL","--security-opt","no-new-privileges","--read-only","--memory","2g","--cpus","2","--pids-limit","128","--tmpfs","/data:rw,nosuid,nodev,size=512m,mode=1777","--tmpfs","/tmp:rw,nosuid,nodev,size=128m,mode=1777","--tmpfs","/var/run/postgresql:rw,nosuid,nodev,size=16m,mode=1777","--entrypoint","/bin/bash",image,"-ec","initdb -D /data/db --auth=trust --no-locale >/tmp/init.log; exec postgres -D /data/db -c listen_addresses= -c unix_socket_directories=/tmp"],timeout=30)
        for i in range(60):
            p=call(["exec","--user","postgres",name,"pg_isready","-h","/tmp","-d","postgres"])
            if p.returncode==0:break
            time.sleep(1)
        else:raise RuntimeError("DB_NOT_READY")
        ins=json.loads(good(["inspect",name]))[0];h=ins["HostConfig"]
        boundary={"network_none":h["NetworkMode"]=="none","no_published_ports":not h.get("PortBindings"),"read_only_root":h["ReadonlyRootfs"] is True,"nonroot_user":ins["Config"]["User"]=="postgres","no_caps":h["CapDrop"]==["ALL"],"no_new_privileges":any(x.startswith("no-new-privileges") for x in h["SecurityOpt"]),"not_privileged":h["Privileged"] is False,"limits":h["Memory"]==2147483648 and h["PidsLimit"]==128,"no_host_bind":not h.get("Binds"),"db_socket_only":read(name,"SHOW listen_addresses;")==""}
        if not all(boundary.values()):raise RuntimeError("BOUNDARY "+repr(boundary))
        version=read(name,"SHOW server_version_num;")
        if not version.startswith("17"):raise RuntimeError("PG_VERSION")
        read(name,SETUP)
        roles=read(name,"SELECT rolname||':'||rolsuper||':'||rolbypassrls FROM pg_roles WHERE rolname IN ('eos_tenant_a','eos_tenant_b') ORDER BY rolname;").splitlines()
        if roles!=["eos_tenant_a:false:false","eos_tenant_b:false:false"]:raise RuntimeError("ROLE_SCOPE")
        rows=[]
        for mode in ("clean","leak"):
            if mode=="leak":read(name,"ALTER POLICY tenant_read ON eos_fixture.bookings USING (true);")
            p=sql(name,TAP);raw=p.stdout.decode()
            verdict=validate(mode,raw,p.returncode)
            observed=[read(name,"SET ROLE eos_tenant_"+t+"; SELECT string_agg(id::text,',' ORDER BY id) FROM eos_fixture.bookings;") for t in ("a","b")]
            expected=["101","201"] if mode=="clean" else ["101,201","101,201"]
            if verdict!=("FIXTURE_PASS" if mode=="clean" else "FIXTURE_FAIL") or observed!=expected:raise RuntimeError("ORACLE "+repr((mode,verdict,observed,raw,p.stderr[-2000:])))
            rows.append({"scenario":mode,"status":verdict,"native_exit":p.returncode,"tap":raw,"tap_sha256":hashlib.sha256(p.stdout).hexdigest(),"independent_observed_rows":observed})
        result={"status":"FIXTURE_VERIFIED","scope":"Supabase PostgreSQL 17 pgTAP isolated two-tenant fixture only","image":image,"boundary":boundary,"server_version_num":version,"pgtap":read(name,"SELECT extversion FROM pg_extension WHERE extname='pgtap';"),"roles":roles,"cases":rows,"target_status":"NOT_TESTED","target_code_executed":False,"execution_authorized":False,"release_authorized":False}
    finally:
        good(["rm","-f","-v",name])
        if call(["inspect",name]).returncode==0:raise RuntimeError("CLEANUP_FAILED")
    result["container_removed"]=True
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main(*sys.argv[1:])
