"""Run Vitest on bounded, self-authored booking fixtures only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from vitest_adapter import normalize

NAMES=("allows available slot","rejects overlapping slot","rejects invalid duration")
BASE="""export function available(start, end, busyStart, busyEnd) {
  return start < end && (end <= busyStart || start >= busyEnd)
}
"""
TEST="""import { test, expect } from 'vitest'
import { available } from './booking.js'
test('allows available slot', () => expect(available(8, 9, 9, 10)).toBe(true))
test('rejects overlapping slot', () => expect(available(9, 11, 10, 12)).toBe(false))
test('rejects invalid duration', () => expect(available(9, 9, 10, 12)).toBe(false))
"""
def main():
    root=Path(sys.argv[1]).resolve(strict=True)
    out=Path(sys.argv[2])
    exe=root/"node_modules/.bin/vitest"
    env={"PATH":os.environ["PATH"],"HOME":str(root),"CI":"true","NO_COLOR":"1","TMPDIR":str(root)}
    version=subprocess.check_output([str(exe),"--version"],cwd=root,env=env,text=True,timeout=15).strip()
    if "vitest/5.0.4" not in version: raise SystemExit("unexpected version")
    cases=[
      ("baseline",BASE,TEST,"PASS",[]),
      ("overlap-mutant",BASE.replace("end <= busyStart || start >= busyEnd","end <= busyStart || end >= busyStart"),TEST,"FAIL",["rejects overlapping slot"]),
      ("duration-mutant",BASE.replace("start < end","start <= end"),TEST,"FAIL",["rejects invalid duration"]),
      ("skipped-assertion",BASE,TEST.replace("test('rejects overlapping","test.skip('rejects overlapping"),"BLOCKED",[]),
      ("missing-assertion",BASE,"\n".join(TEST.splitlines()[:-1])+"\n","BLOCKED",[]),
    ]
    # Preserve both independent tests in the missing-assertion case.
    cases[-1]=("missing-assertion",BASE,"\n".join(TEST.strip().splitlines()[:-1])+"\n","BLOCKED",[])
    rows=[]
    for name,source,test,expected,failed in cases:
        (root/"booking.js").write_text(source)
        (root/"booking.test.js").write_text(test)
        report=root/"report.json"
        report.unlink(missing_ok=True)
        try:
            cp=subprocess.run([str(exe),"run","booking.test.js","--reporter=json","--outputFile="+str(report),
              "--maxWorkers=1","--testTimeout=2000"],cwd=root,env=env,capture_output=True,timeout=30)
            raw=report.read_bytes() if report.is_file() and report.stat().st_size<=1048576 else b""
            result=normalize(cp.returncode,raw,NAMES)
            result["exit_code"]=cp.returncode
            if result["status"]=="ERROR":
                print("fixture diagnostic",name,cp.stderr.decode(errors="replace")[-1000:])
                if raw: print("report schema diagnostic",raw.decode(errors="replace")[:1500])
        except (OSError,subprocess.TimeoutExpired):
            result={"status":"ERROR","reason":"TOOL_EXECUTION","release_authorized":False}
        rows.append({"case":name,"expected":expected,"expected_failed_tests":failed,
          "matched":result.get("status")==expected and (expected!="FAIL" or result.get("failed_tests")==failed),
          "source_sha256":hashlib.sha256(source.encode()).hexdigest(),"test_sha256":hashlib.sha256(test.encode()).hexdigest(),"result":result})
    payload={"scope":"self-authored unit-test fixtures; not target project testing","tool":"vitest","version":version,
       "lock_sha256":hashlib.sha256((root/"package-lock.json").read_bytes()).hexdigest(),
       "revision":os.environ.get("GITHUB_SHA","local"),"run_id":os.environ.get("GITHUB_RUN_ID","local"),
       "cases":rows,"passed":sum(r["matched"] for r in rows),"total":len(rows),"release_authorized":False}
    out.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    print(json.dumps(payload,sort_keys=True))
    if not all(r["matched"] for r in rows): raise SystemExit("fixture controls failed")
if __name__=="__main__": main()
