import base64,copy,unittest
from dependency_policy import validate_lock,DependencyBlocked
SRI="sha512-"+base64.b64encode(b"x"*64).decode()
def sample():
    return {"lockfileVersion":3,"packages":{"":{"name":"fixture","version":"1.0.0"},"node_modules/a":{"version":"1.0.0","resolved":"https://registry.npmjs.org/a/-/a-1.0.0.tgz","integrity":SRI,"bundleDependencies":["b"],"hasInstallScript":True},"node_modules/a/node_modules/b":{"version":"2.0.0","inBundle":True}}}
class DependencyPolicyTest(unittest.TestCase):
    def test_registry_and_bundled_dependency(self):
        self.assertEqual(validate_lock(sample()),{"registry_entries":1,"bundled_entries":1,"lifecycle_entries":1,"total_entries":2})
    def test_reject_untrusted_entries(self):
        for name,mutate in [
            ("foreign",lambda x:x["packages"]["node_modules/a"].update(resolved="https://example.com/a.tgz")),
            ("userinfo",lambda x:x["packages"]["node_modules/a"].update(resolved="https://registry.npmjs.org@evil.invalid/a.tgz")),
            ("http",lambda x:x["packages"]["node_modules/a"].update(resolved="http://registry.npmjs.org/a.tgz")),
            ("git",lambda x:x["packages"]["node_modules/a"].update(resolved="git+https://github.com/a/b.git")),
            ("missing digest",lambda x:x["packages"]["node_modules/a"].pop("integrity")),
            ("invalid digest",lambda x:x["packages"]["node_modules/a"].update(integrity="sha512-bad")),
            ("link",lambda x:x["packages"]["node_modules/a"].update(link=True)),
            ("traversal",lambda x:x["packages"].update({"node_modules/../evil":x["packages"]["node_modules/a"]})),
            ("bundle orphan",lambda x:x["packages"]["node_modules/a"].update(bundleDependencies=[])),
            ("bundle without parent integrity",lambda x:x["packages"]["node_modules/a"].pop("integrity")),
        ]:
            with self.subTest(name=name):
                x=sample();mutate(x)
                with self.assertRaises(DependencyBlocked):validate_lock(x)
if __name__=="__main__":unittest.main()
