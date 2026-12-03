"""Historical fixture admission (implementation pending)."""
class AdmissionBlocked(ValueError):
    pass
class FixtureAdmissions:
    def __init__(self,path,plans): pass
    def register(self,**kwargs): return {"state":"NOT_IMPLEMENTED"}
    def accept(self,**kwargs): return {"status":"NOT_IMPLEMENTED"}
