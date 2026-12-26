import csv
from pathlib import Path
root=Path(__file__).resolve().parent
src=root.parent/'visdeception_meta'
with (root/'question_flags.csv').open('w',encoding='utf-8-sig',newline='') as out:
    w=csv.writer(out)
    w.writerow(['category','id','gold','issue'])
    for f in sorted(src.glob('*.csv')):
        if f.stem in ('index','pairs'):continue
        with f.open(encoding='utf-8-sig') as stream:
            rows=list(csv.reader(stream))[1:]
        assert len(rows)==100
        for i,p,g in rows:
            if '1-7' in p and float(g)>7:w.writerow([f.stem,i,g,'format excludes gold answer'])
            if '100% or more' in p and 'larger value' in p and 'double the other' in p:
                w.writerow([f.stem,i,g,'check option 7 denominator against verbal definition'])
