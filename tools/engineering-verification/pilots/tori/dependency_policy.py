"""Strict acquisition-only npm lock policy. No dependency code is executed here."""
import base64,binascii,re
class DependencyBlocked(ValueError):pass
PART=r"(?:@[a-zA-Z0-9_.-]+/)?[a-zA-Z0-9_.-]+"
PATH=re.compile(r"node_modules/"+PART+r"(?:/node_modules/"+PART+r")*")
URL=re.compile(r"https://registry\.npmjs\.org/[A-Za-z0-9@._/-]+\.tgz")
def valid_registry(row):
    uri=row.get("resolved");sri=row.get("integrity")
    if type(uri) is not str or not URL.fullmatch(uri) or any(x in (".","..","") for x in uri[len("https://registry.npmjs.org/"):].split("/")):
        return False
    if type(sri) is not str or not sri.startswith("sha512-"):return False
    try:
        raw=base64.b64decode(sri[7:],validate=True)
        return len(raw)==64 and base64.b64encode(raw).decode()==sri[7:]
    except (ValueError,binascii.Error):return False
def validate_lock(lock):
    if type(lock) is not dict or lock.get("lockfileVersion")!=3 or type(lock.get("packages")) is not dict:
        raise DependencyBlocked("LOCK_SCHEMA")
    rows=lock["packages"]
    if "" not in rows or type(rows[""]) is not dict or not 1<len(rows)<=10000:raise DependencyBlocked("LOCK_ROOT")
    counts={"registry_entries":0,"bundled_entries":0,"lifecycle_entries":0,"total_entries":len(rows)-1}
    for path,row in rows.items():
        if not path:continue
        if type(path) is not str or not PATH.fullmatch(path) or any(x in (".","..") for x in path.split("/")) or type(row) is not dict or row.get("link") or type(row.get("version")) is not str:
            raise DependencyBlocked("PACKAGE_PATH_OR_LINK")
        if row.get("hasInstallScript") is True:counts["lifecycle_entries"]+=1
        if row.get("inBundle") is True:
            parent,sep,name=path.rpartition("/node_modules/")
            ancestor=rows.get(parent)
            if not sep or not isinstance(ancestor,dict) or ancestor.get("inBundle") or not valid_registry(ancestor) or type(ancestor.get("bundleDependencies")) is not list or name not in ancestor["bundleDependencies"] or "resolved" in row or "integrity" in row:
                raise DependencyBlocked("UNBOUND_BUNDLE")
            counts["bundled_entries"]+=1
        else:
            if not valid_registry(row):raise DependencyBlocked("UNPINNED_REGISTRY_ENTRY")
            counts["registry_entries"]+=1
    return counts
