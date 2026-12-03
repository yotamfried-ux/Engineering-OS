import unittest
from engine import metrics, scan

class EngineTest(unittest.TestCase):
    def test_known_pixels_and_rects(self):
        s={'width':100,'height':100,'scrollWidth':100,'blocked':0,'surfaces':[[0,0,50,100,True],[50,0,50,100,False]],'media':[[0,0,50,50],[25,0,50,50]],'fonts':[[16,80],[32,20]],'overflow':0,'smallTargets':0,'targets':1}
        r=metrics(s)
        self.assertEqual(r['bordered_surface_share'],.5)
        self.assertEqual(r['media_fold_share'],.375)
        self.assertEqual(r['type_scale_ratio'],2)
        self.assertEqual(r['overflow_elements'],0)
        self.assertEqual(r['layout_gate'],'PASS')
    def test_no_data_and_blocked(self):
        s={'width':100,'height':100,'scrollWidth':100,'blocked':1,'surfaces':[],'media':[],'fonts':[],'overflow':0,'smallTargets':0,'targets':0}
        r=metrics(s)
        self.assertIsNone(r['bordered_surface_share']); self.assertIsNone(r['type_scale_ratio']);self.assertEqual(r['layout_gate'],'INCONCLUSIVE')
    def test_browser(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'fixture.html'
            p.write_text('<html dir="rtl"><style>body{margin:0;font:16px Arial}.panel{width:200px;height:100px;background:#abc;border:1px solid black}button{width:20px;height:20px}h1{font-size:32px}</style><h1>Title</h1><p>Some longer body text to establish the body font size.</p><div class="panel"></div><button>X</button>')
            a=scan(p,320,600); b=scan(p,320,600)
            self.assertEqual(a,b);self.assertEqual(a['layout_gate'],'PASS');self.assertGreaterEqual(a['small_targets'],1);self.assertEqual(a['type_scale_ratio'],2)
            p.write_text('<html><body style="margin:0"><div style="width:500px;height:40px">overflow</div></body></html>')
            r=scan(p,320,600); self.assertEqual(r['overflow_px'],180);self.assertEqual(r['layout_gate'],'FAIL')

if __name__=='__main__': unittest.main()
