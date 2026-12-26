from agent import *
from routing import route
import unittest
from unittest.mock import patch
class Checks(unittest.TestCase):
    def test_spacing(self):
        for yrs,xs,want in [([1990,1991,2000],[20,40,60],True),([1990,1991,2000],[20,40,220],False),([1990,1995,2000],[20,40,60],False)]:
            self.assertEqual(year_check([[str(y),x,10,.99] for y,x in zip(yrs,xs)])['uneven_values_at_regular_spacing'],want)
    def test_request(self):
        p=payload('qwen',VIS,view(Image.new('RGB',(100,80))))
        self.assertEqual(len(p['messages'][0]['content']),4)
        self.assertNotIn('thinking',p)
        self.assertEqual(p['model'],'qwen3-vl-8b-instruct')
        with patch.dict(os.environ,{'DASHSCOPE_WORKSPACE_ID':'ws-test','DASHSCOPE_API_KEY':'fake'}):
            self.assertTrue(resolve('qwen')[2].startswith('https://ws-test.cn-beijing.maas.aliyuncs.com/'))
    def test_veto(self):
        d={k:{'status':'uncertain'} for k in CODES}
        self.assertEqual(decide({'after':['3d']},d),['3d'])
        d['O']['status']='high'
        self.assertEqual(decide({'after':['3d']},d),['3d',ORDER])
    def test_files(self):
        self.assertEqual(len(list(jobs())),40)
        for i,path,r in jobs():
            d=read(ROOT/'ds'/(i+'.result.json'))
            self.assertTrue(set(r['after'])<=set(d['v2']))
            self.assertLessEqual(len(d['v2']),3)
            self.assertTrue(path.exists())
if __name__=='__main__':unittest.main()
