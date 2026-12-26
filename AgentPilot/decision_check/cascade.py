"""Offline latency and answer accounting. No live calls. Do not infer bills from this."""
from pathlib import Path
from statistics import median
from decimal import Decimal as D
import csv
import json

ROOT = Path(__file__).resolve().parent

def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def choose(pixels, read_and_bin):
    # No initial answer, label or image ID enters this policy.
    if pixels['status'] == 'ok':
        return int(pixels['option'])
    return read_and_bin()

def grade_read(x):
    a, b, top, bottom = (D(str(x[j])) for j in ('first','last','top','bottom'))
    z = (b-a) / abs(top-bottom)
    return 4 + (1 if z > 0 else -1) * (0 if not z else 1 if abs(z) < D('.25') else 2 if abs(z) < D('.75') else 3)

def save(name, rows):
    with (ROOT/name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f,rows[0].keys())
        w.writeheader()
        w.writerows(rows)

def all_views(px, costs):
    truth = {r['sample_id']: int(r['gold_answer']) for r in
             read(ROOT.parent / 'visdeception_meta' / 'InvertedAxis.csv')}
    rows = []
    for key, result in sorted(px.items()):
        taken = result['status'] == 'ok'
        rec = dict(chart=key, status=result['status'], tool=result['option'] if taken else '')
        for model in ('omni', 'vl', 'max'):
            def fallback():
                if (model,key,'extract') not in costs:
                    return ''
                cached = ROOT.parent / 'inv100' / model / (key + '_extract.json')
                data = json.loads(cached.read_text(encoding='utf-8-sig'))
                assert data['image']
                return grade_read(data['data'])
            rec[model] = choose(result, fallback)
        rec['gold'] = truth[key[1:]]
        rows.append(rec)
    assert set(px) == {view+i for i in truth for view in 'CM'}
    for model in ('tool','omni','vl','max'):
        right = sum(r[model] == r['gold'] for r in rows)
        missing = sum(r[model] == '' for r in rows)
        print(model,'verified correct', right,'missing/abstain', missing,'wrong',len(rows)-right-missing)
    save('cascade_full.csv', rows)
    return {r['chart']:r for r in rows}

def run():
    px = json.loads((ROOT / 'pixels.json').read_text(encoding='utf8'))
    time = {r['chart']: r for r in read(ROOT / 'latency.csv')}
    assert len(px) == len(time) == 200
    assert all(time[k]['sha'] == v['sha256'] and time[k]['status'] == v['status'] for k,v in px.items())
    costs = {(r['model'], r['cond'] + r['id'], r['method']): r
             for r in read(ROOT.parent / 'inv100' / 'requests.csv')}
    cases = [r for r in read(ROOT / 'cases.csv') if r['common'] == '1']
    scored = all_views(px, costs)
    output = []
    for model in ('omni','vl','max'):
        group = [r for r in cases if r['model'] == model]
        assert len(group) == len({r['chart'] for r in group}) == 107
        for view in ('all','M','C','paired26'):
            rows = [r for r in group if view == 'all' or r['chart'][0] == view
                    or (view == 'paired26' and r['paired26'] == '1')]
            requests, correct, wrong, fixed, harmed = [], 0, [], 0, 0
            for r in rows:
                k = r['chart']
                def fallback():
                    requests.append(k)
                    return int(r['rule'])
                pred = choose(px[k],fallback)
                assert pred == int(r['tool_if_always']) == scored[k][model]
                is_correct = pred == int(r['gold'])
                correct += is_correct
                fixed += is_correct and r['rule'] != r['gold']
                harmed += not is_correct and r['rule'] == r['gold']
                if not is_correct:
                    wrong.append(k)
            assert set(requests) == {r['chart'] for r in rows if px[r['chart']]['status'] != 'ok'}
            all_req = [costs[model,r['chart'],'extract'] for r in rows]
            used = [costs[model,k,'extract'] for k in requests]
            n = len(rows)
            res = dict(model=model,view=view,n=n,source_ids=len({r['chart'][1:] for r in rows}),
                tool_accepted=n-len(requests),tool_correct=sum(px[r['chart']]['status']=='ok' and
                px[r['chart']]['option']==int(r['gold']) for r in rows),
                read_correct=sum(r['rule']==r['gold'] for r in rows),read_calls=n,
                conditional_correct=sum(r['chosen']==r['gold'] for r in rows),conditional_calls=2*n,
                conditional_measurements=sum(int(r['trigger']) for r in rows),
                first_geometry_correct=correct,first_geometry_calls=len(used),first_geometry_measurements=n,
                fixed_vs_read=fixed,harmed_vs_read=harmed,
                extraction_success_median_s=round(median(float(r['seconds']) for r in all_req),3),
                geometry_replay_s=round(sum(float(time[r['chart']]['ms']) for r in rows)/1000,3),
                extraction_success_tokens=sum(int(r['tokens']) for r in all_req),
                fallback_success_tokens=sum(int(r['tokens']) for r in used),
                fallback_charts=' '.join(requests),wrong_charts=' '.join(wrong))
            output.append(res)
            if view == 'all':
                print(res)
    save('cascade.csv', output)

if __name__ == '__main__':
    run()
