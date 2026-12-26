from pathlib import Path
import os,time,sys,subprocess
while True:
 import ctypes
 handles=[ctypes.windll.kernel32.OpenProcess(0x100000,False,i) for i in [25372,41096]]
 if not any(handles):break
 for h in handles:
  if h:ctypes.windll.kernel32.CloseHandle(h)
 if all(len(list(Path(m).glob('*.json')))==1200 for m in ['omni','vl','max']):break
 time.sleep(6)
os.environ['WORKERS']='7'
subprocess.run([sys.executable,'-X','utf8','recover.py'],check=True)
subprocess.run([sys.executable,'-X','utf8','score.py'],check=True)

