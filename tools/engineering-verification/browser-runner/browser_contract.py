def classify(report, exit_code, run_id, expected):
    def result(status): return {'status':status,'release_authorized':False}
    if type(exit_code) is not int or exit_code not in (0,1): return result('ERROR')
    if not isinstance(report,dict) or not isinstance(report.get('cases'),list): return result('ERROR')
    if report.get('run_id')!=run_id: return result('BLOCKED')
    cases=report['cases']
    if any(not isinstance(c,dict) or not isinstance(c.get('id'),str) or c.get('status') not in ('PASS','FAIL','SKIPPED','ERROR') for c in cases): return result('ERROR')
    if any(c['status']=='ERROR' for c in cases): return result('ERROR')
    ids=[c['id'] for c in cases]
    if len(ids)!=len(set(ids)) or set(ids)!=set(expected) or any(c['status']=='SKIPPED' for c in cases): return result('BLOCKED')
    failed=any(c['status']=='FAIL' for c in cases)
    if exit_code!=int(failed): return result('ERROR')
    return result('FAIL' if failed else 'PASS')
