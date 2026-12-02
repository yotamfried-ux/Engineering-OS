import tempfile, threading, unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from worker import make_server

class WorkerTest(unittest.TestCase):
    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fixture.html';p.write_text('<html><body>synthetic fixture</body></html>')
            token='fixture-token-not-a-secret-1234567890'
            with make_server(p,token,0) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                url=f'http://127.0.0.1:{s.server_port}/v1/run'
                def request(body,auth): return urlopen(Request(url,data=body,headers={'Authorization':auth}),timeout=10)
                try:
                    with self.assertRaises(HTTPError) as e: request(b'{}','')
                    self.assertEqual(e.exception.code,401)
                    with self.assertRaises(HTTPError) as e: request(b'{"url":"http://example.com"}','Bearer '+token)
                    self.assertEqual(e.exception.code,400)
                    with request(b'{}','Bearer '+token) as r:
                        import json
                        report=json.load(r);self.assertEqual(report['layout_gate'],'PASS');self.assertEqual(report['aesthetic_quality'],'NOT_CALIBRATED');self.assertEqual(report['width'],390)
                finally: s.shutdown();t.join()

if __name__=='__main__': unittest.main()
