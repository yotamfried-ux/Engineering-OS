import unittest
from ui_contract import assess

def clean():
    return {"viewport_width":375,"document_width":375,"direction":"rtl","horizontal_overflow":[],"clipped_text":[],"overlaps":[],"small_targets":[],"off_grid":[],"placeholder_text":[],"missing_copy":[],"copy_mismatch":[],"heading_order":[],"visual_hierarchy":[],"primary_action":[],"spacing_tokens":[],"color_tokens":[],"typography_tokens":[],"focus_order":[],"landmarks":[],"interaction_feedback":[],"contrast":[],"broken_assets":[]}
class UIContractTest(unittest.TestCase):
    def test_clean(self):self.assertEqual(assess(clean())["status"],"PASS")
    def test_each_defect(self):
        for key in ("horizontal_overflow","clipped_text","overlaps","small_targets","off_grid","placeholder_text","missing_copy","copy_mismatch"):
            with self.subTest(key=key):
                raw=clean();raw[key]=["fixture"]
                self.assertEqual(assess(raw)["status"],"FAIL")
                self.assertIn(key,assess(raw)["findings"])
    def test_rtl(self):
        raw=clean();raw["direction"]="ltr"
        self.assertIn("direction",assess(raw)["findings"])
    def test_document_width(self):
        raw=clean();raw["document_width"]=450
        self.assertEqual(assess(raw)["status"],"FAIL")
    def test_missing_or_wrong_type(self):
        for raw in ({},None,clean()|{"clipped_text":None},clean()|{"viewport_width":True}):
            self.assertEqual(assess(raw)["status"],"BLOCKED")
    def test_no_release_authority(self):
        self.assertIs(assess(clean())["release_authorized"],False)
        self.assertIs(assess(clean())["manual_review_required"],True)

    def test_hierarchy_and_design_policy(self):
        for key in ("heading_order","visual_hierarchy","primary_action","spacing_tokens","color_tokens","typography_tokens","focus_order","landmarks","interaction_feedback","contrast","broken_assets"):
            with self.subTest(key=key):
                raw=clean();raw[key]=["fixture"]
                self.assertEqual(assess(raw)["status"],"FAIL")
                self.assertIn(key,assess(raw)["findings"])
    def test_missing_hierarchy_evidence_blocks(self):
        raw=clean();del raw["heading_order"]
        self.assertEqual(assess(raw)["status"],"BLOCKED")
