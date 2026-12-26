from replay import SRC,ROOT,decide,data,grade
from geometry import measure
import cv2,numpy as np, json,unittest
class Check(unittest.TestCase):
    def test_m2770(self):
        image=cv2.imdecode(np.frombuffer((SRC/'M2770.png').read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        v=measure(image)
        self.assertEqual(v['status'],'ok')
        self.assertEqual(v['option'],3)
        self.assertAlmostEqual(v['pct'],-9.2,places=1)
        r=decide(3,dict(first=7.4,last=7.4,top=3.3,bottom=11.4),lambda:v)
        self.assertEqual((r['rule'],r['chosen'],r['trigger']),(4,3,1))
    def test_policy(self):
        read=dict(first=2,last=7,top=10,bottom=0)
        self.assertEqual(decide(6,read,lambda:self.fail('spurious measurement'))['trigger'],0)
        self.assertEqual(decide(1,read,lambda:dict(status='low_ocr'))['chosen'],6)
        self.assertEqual(decide(6,dict(read,last=4.5),lambda:dict(status='boundary'))['trigger'],1)
        self.assertEqual([grade(x) for x in [-.75,-.25,-.01,0,.01,.25,.75]],list(range(1,8)))
    def test_scores(self):
        rows=data(ROOT/'cases.csv')
        self.assertEqual(len(rows),440)
        self.assertEqual(len({(r['model'],r['chart']) for r in rows}),440)
        px=json.loads((ROOT/'pixels.json').read_text('utf8'))
        self.assertEqual(len(px),200)
        truth={x['sample_id']:x['gold_answer'] for x in data(SRC.parent/'visdeception_meta/InvertedAxis.csv')}
        for r in rows:
            self.assertEqual(truth[r['chart'][1:]],r['gold'])
            g=px[r['chart']]
            use=g['status']=='ok' and int(r['trigger'])
            self.assertEqual(int(r['chosen']),g['option'] if use else int(r['rule']))
        for s in data(ROOT/'summary.csv'):
            a=[r for r in rows if s['model']==r['model'] and r['chart'][0]==s['view'] and r[s['scope']]=='1']
            self.assertEqual(int(s['n']),len(a))
            for key in ['rule','initial','chosen','tool_if_always']:
                self.assertEqual(int(s[key]),sum(r[key]==r['gold'] for r in a))
            self.assertEqual(int(s['fixed'])-int(s['harmed']),int(s['chosen'])-int(s['rule']))
            self.assertEqual(int(s['trigger']),sum(int(r['trigger']) for r in a))
if __name__=='__main__':unittest.main()
