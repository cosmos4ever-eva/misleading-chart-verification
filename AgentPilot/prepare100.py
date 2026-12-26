import csv, pathlib,collections,json
p=pathlib.Path('visdeception_meta')
idx={r['题号']:r for r in csv.DictReader((p/'index.csv').open(encoding='utf-8-sig')) if r['类别']=='InvertedAxis'}
out=[]
for r in csv.DictReader((p/'InvertedAxis.csv').open(encoding='utf-8-sig')):
 i=r['sample_id'];g=int(r['gold_answer']);assert 1<=g<=7 and '7. Strong Increase' in r['prompt'] and '1. Strong Decrease' in r['prompt']
 out.append([i,idx[i]['正常图'],idx[i]['误导图'],g,('下降' if g<4 else '增长' if g>4 else '无明显趋势')])
assert len(set(r[0] for r in out))==len(out)==100
with open('qwen10/next100.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['原题号','正常图链接','误导图链接','原始答案_仅评分','趋势_仅评分']);w.writerows(out)
print(collections.Counter(r[-1] for r in out))
