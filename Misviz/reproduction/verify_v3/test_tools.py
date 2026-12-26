from measure import *
from axis_fit import fit
from unittest.mock import patch
import unittest
class Tools(unittest.TestCase):
    def test_axis(self):
        for xs,want in [([100,200,300],True),([100,200,500],False)]:
            self.assertEqual(axes([[str(t),x,550,1] for t,x in zip([2000,2001,2004],xs)])[0]['uneven'],want)
        self.assertTrue(axes([['0',50,100,1],['5',50,200,1],['10',50,300,1]])[0]['reverse'])
    def test_fit(self):
        self.assertTrue(fit([dict(label=x,length=5*(x-30)) for x in [40,50,60,70]])['possible_offset'])
    def test_rect(self):
        for direction in ['h','v']:
            img=np.full((200,400,3),170,np.uint8)
            for y,l in [(40,30),(100,60),(160,90)]:
                img[y-10:y+10,80:80+l]=[240,0,0]
                img[y-10:y+10,80+l:200]=255
            v=direction=='v'
            if v:img=img.transpose(1,0,2)[::-1]
            d=dict(direction=direction,track=True,bars=[[25*j,300*j-100,800 if v else 200,800-75*j if v else 200+75*j,500] for j in [1,2,3]])
            self.assertEqual([x['fill_pct'] for x in bars(img,d)['rectangles']],[25,50,75])
    def test_api_offline(self):
        import qwen_check as q
        with patch.dict(q.os.environ,{'DASHSCOPE_WORKSPACE_ID':'ws-demo','DASHSCOPE_API_KEY':'fake'}),patch.object(q.requests,'post') as post:
            post.return_value.status_code=200
            post.return_value.json.return_value={'model':'mock','choices':[{'message':{'content':'red'}}]}
            q.main()
            self.assertTrue(post.call_args.args[0].startswith('https://ws-demo.cn-beijing.maas.aliyuncs.com/'))
if __name__=='__main__':unittest.main()
