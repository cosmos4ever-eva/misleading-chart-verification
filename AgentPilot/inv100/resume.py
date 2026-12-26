from recover import *
import recover
stop=threading.Event()
original=recover.ask
def safe(m,p,k,prompt,img=True):
 if stop.is_set():raise RuntimeError('Run halted')
 try:return original(m,p,k,prompt,img)
 except RuntimeError:
  stop.set();raise
recover.ask=safe
if __name__=='__main__':
 os.environ.setdefault('WORKERS','5')
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(run,models))
