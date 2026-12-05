import unittest
from feedback_contract.observation import normalize, candidate_state

def example():
    return {"schema_version":1,"event_kind":"SOURCE_FINDING","tenant":"research",
        "target":{"repository":"org/repo","commit":"a"*40,"tree":"b"*40},
        "scope":"static","check_id":"migration-name-uniqueness","finding_code":"DUPLICATE_MIGRATION_VERSION",
        "engine_sha":"c"*40,"policy_sha256":"d"*64,"adapter_sha256":"e"*64,
        "evidence_sha256":"f"*64,"run_id":"69143","report_version":"eve-static-lane-v3",
        "locator_sha256":"1"*64,"severity":"UNKNOWN","label":"PENDING_REVIEW"}

class FeedbackTest(unittest.TestCase):
    def test_identity_and_cluster_are_stable_and_distinct(self):
        p=example()
        a=normalize(p)
        self.assertEqual(a,normalize(dict(reversed(list(p.items())))))
        b=normalize({**p,"run_id":"69144","evidence_sha256":"0"*64})
        self.assertNotEqual(a["event_id"],b["event_id"])
        self.assertEqual(a["fingerprint"],b["fingerprint"])
        self.assertNotEqual(a["fingerprint"],normalize({**p,"tenant":"other"})["fingerprint"])

    def test_free_form_or_confirmation_not_accepted(self):
        for q in [{**example(),"notes":"raw diagnostic"},
                  {**example(),"label":"CONFIRMED"},
                  {**example(),"evidence_sha256":"missing"},
                  {**example(),"target":{**example()["target"],"url":"https://example.net"}},
                  {**example(),"finding_code":"line with source"},
                  {**example(),"schema_version":True}]:
            with self.assertRaises(ValueError):normalize(q)

    def test_judgment_is_not_inferred(self):
        a=normalize(example())
        self.assertEqual(candidate_state(a),"HOLD_FOR_INDEPENDENT_REVIEW")
        self.assertFalse(a["release_authorized"])

    def test_different_revision_separates_case_groups(self):
        p=example()
        self.assertNotEqual(normalize(p)["fingerprint"],
            normalize({**p,"target":{**p["target"],"commit":"c"*40}})["fingerprint"])
