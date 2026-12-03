"""Research-only plan-bound reporting contract; implementation pending."""
class ReportBlocked(ValueError):
    pass

def accept_fixture(*args, **kwargs):
    return {"status":"NOT_IMPLEMENTED","release_authorized":False}

def build_report(*args, **kwargs):
    return {"decision":"NO_GO","release_authorized":False,"counts":{"target_not_tested":0,"fixture_observations":0},"checks":[]}
