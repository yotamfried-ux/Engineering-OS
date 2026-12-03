from dataclasses import dataclass
@dataclass(frozen=True)
class Collector:
    identity:str
    public_keys:dict
    revoked:frozenset
def collector_api(app,admissions,ledger,collectors,*,clock):
    return app
