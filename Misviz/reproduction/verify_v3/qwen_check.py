"""Set credentials only for this process. Send one synthetic test image."""
from base import *
from agent import resolve,payload
from getpass import getpass
import os,requests
from PIL import ImageDraw
def main():
    ws=os.getenv('DASHSCOPE_WORKSPACE_ID') or input('Beijing Workspace ID: ').strip()
    if not ws:raise SystemExit('Missing workspace ID')
    os.environ['DASHSCOPE_WORKSPACE_ID']=ws
    if not os.getenv('DASHSCOPE_API_KEY'):
        os.environ['DASHSCOPE_API_KEY']=getpass('DashScope API Key (hidden): ').strip()
    model,env,endpoint=resolve('qwen')
    im=Image.new('RGB',(240,180),'white')
    draw=ImageDraw.Draw(im)
    draw.rectangle((30,100,80,160),fill='blue')
    draw.rectangle((130,40,180,160),fill='red')
    body=payload('qwen','Which bar is taller? Answer red or blue only.',[im])
    body['max_tokens']=32
    r=requests.post(endpoint,headers={'Authorization':'Bearer '+os.environ[env]},json=body,timeout=45,allow_redirects=False)
    if r.status_code!=200:raise SystemExit('HTTP '+str(r.status_code)+' - verify region, key, workspace and model access.')
    print('Connected:',r.json().get('model'), 'Answer:',r.json()['choices'][0]['message']['content'],'Expected: red')
if __name__=='__main__':main()
