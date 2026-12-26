import unittest
from score import delta,answer,summary,extract_format
from infer import build_turn
from prepare import ROOT
import json
class ReproductionTests(unittest.TestCase):
    def test_summary_control(self):
        from trend_inputs import transform
        raw = '{"series":[{"points":[{"x":2000,"y":13.6},{"x":2017,"y":14.7}],"trend_summary":"decreasing"}]}'
        r = '{"data_reconstruction":' + raw + ', "x": "decreasing", "trend_summary": "decreasing"}'
        results, meta = transform(r)
        self.assertEqual(results["control"], r)
        self.assertEqual(results["null"], r.replace(':"decreasing"', ':null').replace('ry": "decreasing"', 'ry": null'))
        self.assertEqual(results["calc"].count("= +1.1."), 2)
        self.assertEqual(meta["fields"], 2)
        self.assertIn('"x": "decreasing"', results["calc"])
        bad = r[:-2]
        self.assertEqual(set(transform(bad)[0].values()), {bad})
        unordered = r.replace("2017", "1990")
        self.assertEqual(transform(unordered)[0]["calc"], unordered)
        self.assertNotEqual(transform(unordered)[0]["null"], unordered)

    def test_summary_scoring(self):
        from trend_score import success, compare_flags
        r = dict(control=6, calc=7, gold=7)
        self.assertFalse(success(r, "control"))
        self.assertTrue(success(r, "control", "direction"))
        self.assertTrue(success(r, "calc"))
        self.assertFalse(success(dict(gold=5, calc=None), "calc", "direction"))
        stats = compare_flags([True, False, False], [False, True, True])
        self.assertEqual((stats["fixed"],stats["broken"]), (2,1))

    def test_evidence_groups(self):
        from conflict_audit import evidence_group
        self.assertEqual(evidence_group("up", 2), "conflict")
        self.assertEqual(evidence_group("down", 2), "agree")
        for signal, option in [("up", 4), ("down", None), ("flat", 3), ("x_order", 6)]:
            self.assertEqual(evidence_group(signal, option), "unresolved")

    def test_replay_no_gold(self):
        from conflict_audit import decide
        obj = dict(canonical_fields=dict(y_axis_minimum=40, y_axis_maximum=0),
                   data_reconstruction=dict(series=[dict(points=[dict(x=1,y=5),dict(x=2,y=15)])]))
        r = decide(obj, 1, dict(status="boundary", option=6))
        self.assertEqual((r["table"], r["mirror"], r["pixel_conflict"], r["pixel_nominal"]), (6, 7, 1, 6))
        r = decide(obj, 6, dict(status="ok", option=3))
        self.assertEqual((r["group"], r["pixel_all"], r["pixel_unresolved"]), ("agree", 3, 6))
        r = decide(None, 5, dict(status="ticks_irregular"))
        self.assertEqual((r["table"], r["pixel"], r["pixel_all"]), (None, None, 5))

    def test_eq12(self):
        self.assertEqual(delta(4,6,3),2)
        self.assertEqual(delta(1,7,1),6)
        self.assertEqual(delta(7,1,1),-6)
        self.assertEqual(delta(1,7,4),0)
    def test_parse_without_label(self):
        for text,k in [('Option 2: not 5',2),('**Option 7**: 1, 2 and 3 are wrong.',7),('Option {1}: explanation',1),
                       ('4. No clear change',4),('not option 1',None),('Option 14: no',None),('Option 0: no',None)]:
            self.assertEqual(answer(text)[0],k)
        self.assertEqual(answer('{"selected_option":2,"reasoning":"not 3"}','solve')[0],2)
    def test_extraction_accounting(self):
        self.assertEqual(extract_format('{}')[1],'extract_raw_json')
        self.assertEqual(extract_format('```json\n{}\n```')[1],'extract_fenced_json')
        self.assertEqual(extract_format('```json\n{bad\n```')[1],'extract_invalid')
        self.assertEqual(answer('```json\n{"selected_option": 6}\n```','solve'),(6,'json'))
    def test_score(self):
        v=summary([dict(C=4,M=6,gold=3),dict(C=4,M=2,gold=2),dict(C=2,M=2,gold=2),dict(C=None,M=7,gold=3)])
        self.assertEqual((v['total'],v['n'],v['DS'],v['both_correct'],v['sum_C'],v['sum_M']),(4,3,0,1,3,3))
    def test_isolation(self):
        task=json.loads((ROOT/'inputs.jsonl').read_text('utf8').splitlines()[0])
        self.assertEqual(set(task),{'image','prompt','sha256'})
        direct=build_turn('direct',task['prompt'])
        self.assertEqual(direct,[dict(role='user',content=[{'type':'image'},{'type':'text','text':task['prompt']}])])
        self.assertNotIn(task['prompt'],str(build_turn('extract',task['prompt'])))
        a=build_turn('solve',task['prompt'],'{"test":1}')
        self.assertIn(task['prompt'],a[-1]['content'][-1]['text'])
        self.assertEqual(len(a),2)
    def test_axis_only(self):
        from axis_check import correct_axis
        s='{"canonical_fields": {"y_axis_direction" : "normal", "x_axis_direction": "normal"}, "note": "normal"}'
        self.assertEqual(correct_axis(s,'C15.png'),s)
        self.assertEqual(correct_axis(s,'M15.png'),s.replace('"normal"','"inverted"',1))
        self.assertEqual(correct_axis(s[:-1],'M15.png'),s[:-1])
        ambiguous=s.replace('"note":','"y_axis_direction":')
        self.assertEqual(correct_axis(ambiguous,'M15.png'),ambiguous)
        self.assertEqual(correct_axis('{}','M15.png'),'{}')

    def test_points(self):
        from compare import endpoints
        def pts(a,b,x1='2024*',x0='2020'):
            return dict(data_reconstruction=dict(series=[dict(points=[dict(x=x0,y=a),dict(x=x1,y=b)])]))
        a=pts('12.6%','3.4%')
        self.assertEqual(endpoints(a)[2],'down')
        self.assertEqual(endpoints(dict(extra_fields=a,other=a))[2],'down')
        self.assertEqual(endpoints(dict(one=a,two=pts(1,2)))[2],'conflict')
        self.assertEqual(endpoints(pts(4,2,'2010'))[2],'x_order')
        self.assertEqual(endpoints(pts(4,4,"Q4 '19","Q3 '19"))[2],'flat')
        self.assertEqual(endpoints(pts(3,5,"Jan '20","Dec '19"))[2],'up')
        self.assertEqual(endpoints(pts(None,5))[2],'unreadable')
        self.assertEqual(endpoints(None)[2],'invalid_json')

    def test_incomplete_pairs_and_corrections(self):
        from compare import paired, fallback, classify
        x=[
          dict(id='a',view='C',gold=2,direct=2,solve=1),
          dict(id='a',view='M',gold=2,direct=7,solve=2),
          dict(id='b',view='C',gold=1,direct=2,solve=1),
          dict(id='b',view='M',gold=1,direct=6,solve=None)]
        out=paired(x,'solve')
        self.assertEqual(out['n'],1)
        self.assertEqual(out['ds_delta'],-6)
        self.assertEqual(out['C']['broken'],1)
        self.assertEqual(out['C']['fixed'],0)
        self.assertEqual(out['M']['fixed'],1)
        self.assertEqual(fallback('{"selected_option":6,"reasoning":',None),6)
        self.assertEqual(fallback('{"selected_option":60,"reasoning":',None),None)
        self.assertIsNone(fallback('Option 2 is misleading.',None))
        self.assertEqual(classify(3,5,'down'),'opposite_despite_points')
        self.assertEqual(classify(3,5,'up'),'opposite_with_points')
        self.assertEqual(classify(3,2,'up'),'magnitude')
if __name__=='__main__':unittest.main()
