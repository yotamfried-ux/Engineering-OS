"""Local-only qualification worker. Deployment and TLS/credentials need separate approval."""
import hmac, json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from engine import scan

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def reply(self, status, data):
        body=json.dumps(data,sort_keys=True).encode()
        self.send_response(status);self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        if self.path!='/v1/run': return self.reply(404,{'error':'not_found'})
        auth=self.headers.get('Authorization','').encode()
        if not hmac.compare_digest(auth,('Bearer '+self.server.token).encode()): return self.reply(401,{'error':'unauthorized'})
        if self.headers.get('Transfer-Encoding'): return self.reply(400,{'error':'unsupported_encoding'})
        try: n=int(self.headers.get('Content-Length','0'))
        except ValueError: return self.reply(400,{'error':'invalid_length'})
        if not 0<=n<=64: return self.reply(413,{'error':'invalid_length'})
        self.connection.settimeout(3)
        try:
            if json.loads(self.rfile.read(n) or b'{}')!={}: return self.reply(400,{'error':'fixed_fixture_only'})
        except (ValueError, OSError): return self.reply(400,{'error':'invalid_request'})
        try: result=scan(self.server.fixture,390,844)
        except Exception: return self.reply(500,{'error':'measurement_failed'})
        return self.reply(200,result)

def make_server(fixture,token,port=8080):
    if len(token)<32: raise ValueError('token must have at least 32 characters')
    s=HTTPServer(('127.0.0.1',port),Handler);s.token=token;s.fixture=Path(fixture);return s

if __name__=='__main__':
    with make_server(os.environ['UXQE_FIXTURE'],os.environ['UXQE_TOKEN']) as server: server.serve_forever()
