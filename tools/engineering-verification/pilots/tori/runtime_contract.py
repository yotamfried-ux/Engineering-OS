"""Strict status contract for the fixed native toolchain controls."""
EXPECTED=[("types-clean",0),("types-invalid",2),("lint-clean",0),("lint-invalid",1),("unit-clean",0),("unit-mutant",1)]
def summarize(rows):
    if type(rows) is not list or len(rows)!=len(EXPECTED):return "BLOCKED"
    for row,(case,exit_code) in zip(rows,EXPECTED):
        if type(row) is not dict or set(row)!={"case","exit","diagnostic"} or row["case"]!=case or type(row["exit"]) is not int or row["exit"]!=exit_code or row["diagnostic"] is not True:
            return "BLOCKED"
    return "FIXTURE_VERIFIED"
