"""Require complete positive and negative fixed Next build evidence."""
def evaluate(rows):
    expected=[("build-clean",0,True,False),("build-invalid",1,False,True)]
    if type(rows) is not list or len(rows)!=2:return "BLOCKED"
    for row,(case,exit_code,artifact,diagnostic) in zip(rows,expected):
        if type(row) is not dict or set(row)!={"case","exit","artifact","diagnostic"} or row["case"]!=case or type(row["exit"]) is not int or row["exit"]!=exit_code or row["artifact"] is not artifact or row["diagnostic"] is not diagnostic:return "BLOCKED"
    return "FIXTURE_VERIFIED"
