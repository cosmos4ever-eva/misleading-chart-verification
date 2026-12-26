import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'verify_v2'))
from common import inputs,save,read,ROOT
from agent import ask,stop,SIZE,TICK
from PIL import Image
for d in ['ocr','screen','measure','judge']:(HERE/d).mkdir(exist_ok=True)
def ocr_file(i):
    f=ROOT/'ocr'/(i+'.json')
    return f if f.exists() else HERE/'ocr'/(i+'.json')
