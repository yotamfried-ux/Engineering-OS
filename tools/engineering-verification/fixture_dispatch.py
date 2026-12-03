from research_api import _reply
from http import HTTPStatus
class DispatchStore:
    def __init__(self,path):pass
    def claim(self,*,now):return None
def dispatch_api(store,credentials,*,clock):
    def app(environ,start_response):
        return _reply(start_response,HTTPStatus.NOT_FOUND,{"error":"NOT_IMPLEMENTED"})
    return app
def run_one(store,*,runner,clock):return False
