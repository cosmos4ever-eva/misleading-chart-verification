"""Local, stateless Qwen3-VL inference on the original VisDeception Inverted Axis images."""
import argparse,hashlib,json,sys,time,os,platform
from pathlib import Path
from datetime import datetime
from PIL import Image
from fetch_weights import OUT,REV,MODEL,WEIGHTS
from prepare import ROOT,PICTURES,sha,read_prompts,PROMPTS,blob

def write(path,data):
    tmp=path.with_suffix('.new')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
    tmp.replace(path)

def build_turn(stage,question,extraction=None):
    """The placeholder is associated with one PIL image. No metadata or filename goes into the text."""
    messages=[]
    if stage=='direct':
        text=question
    else:
        prompt=read_prompts()
        if stage=='extract':
            messages.append({'role':'system','content':prompt['DATA_EXTRACTION_SYSTEM_PROMPT']})
            text=None
        elif stage=='solve':
            messages.append({'role':'system','content':prompt['SOLVER_SYSTEM_PROMPT']})
            text='Data extraction JSON:\n'+extraction+'\n\n'+question
        else:raise ValueError(stage)
    blocks=[{'type':'image'}]
    if text:blocks.append({'type':'text','text':text})
    messages.append({'role':'user','content':blocks})
    return messages

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage',choices=['direct','extract','solve'],default='direct')
    ap.add_argument('--pairs',type=int,default=100)
    ap.add_argument('--batch',type=int,default=6)
    ap.add_argument('--wait',action='store_true')
    ap.add_argument('--axis-check',action='store_true',help='Separate diagnostic replay with corrected orientation only')
    args=ap.parse_args()
    assert 1<=args.pairs<=100 and 1<=args.batch<=16
    stage=args.stage
    assert not args.axis_check or stage=='solve'
    tag='axis' if args.axis_check else stage
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    t0=time.monotonic()
    import torch,transformers
    from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
    assert torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    torch.set_num_threads(4)
    torch.manual_seed(20261225)
    print('cuda',torch.cuda.get_device_name(0),torch.__version__,transformers.__version__,flush=True)
    proc=AutoProcessor.from_pretrained(str(OUT),local_files_only=True)
    proc.tokenizer.padding_side='left'
    meta=json.loads((ROOT/'inputs_verified.json').read_text('utf8'))
    assert sha((ROOT/'inputs.jsonl').read_bytes())==meta['sha256_inputs']
    assert meta['prompts']==blob(PROMPTS)
    inputs=[json.loads(x) for x in (ROOT/'inputs.jsonl').read_text('utf8').splitlines()]
    assert all(set(r)=={'image','prompt','sha256'} for r in inputs)
    chosen=list(dict.fromkeys(r['image'][1:] for r in inputs))[:args.pairs]
    jobs=[r for r in inputs if r['image'][1:] in chosen]
    max_tokens={'direct':512,'extract':2304,'solve':512}[stage]
    base=ROOT/'run'
    folder=base/tag
    folder.mkdir(parents=True,exist_ok=True)
    protocol=dict(stage=stage,model=MODEL,revision=REV,weights_sha256=WEIGHTS,
        sha_inputs=meta['sha256_inputs'],prompts=meta['prompts'] if stage!='direct' else None,
        torch=torch.__version__,cuda=torch.version.cuda,transformers=transformers.__version__,
        python=platform.python_version(),gpu=torch.cuda.get_device_name(0),dtype='bfloat16',attn='sdpa',conv3d_memory_format='channels_last_3d',
        sampling=False,seed=20261225,batch=args.batch,max_new_tokens=max_tokens)
    if args.axis_check:protocol['intervention']='correct_explicit_M_y_axis_direction_only'
    config=base/(tag+'_config.json')
    if config.exists():assert json.loads(config.read_text('utf8'))==protocol
    else:write(config,protocol)
    def path(r):return folder/(Path(r['image']).stem+'.json')
    todo=[]
    for r in jobs:
        p=path(r)
        if not p.exists():todo.append(r);continue
        old=json.loads(p.read_text('utf8'))
        assert old['image_sha256']==r['sha256'] and old['stage']==stage
    if not todo: print('all cached');return
    print('queued',len(todo),'first',todo[0]['image'],'wait weights',flush=True)
    if args.wait:
        while not (ROOT/'weights.json').exists():
            if time.monotonic()-t0>1800:raise TimeoutError('weights')
            time.sleep(3)
    verify=json.loads((ROOT/'weights.json').read_text('utf8'))
    assert verify['revision']==REV and verify['files']['model.safetensors']['lfs']['sha256']==WEIGHTS
    with (OUT/'model.safetensors').open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
        assert h.hexdigest()==WEIGHTS
    model=Qwen3VLForConditionalGeneration.from_pretrained(str(OUT),dtype=torch.bfloat16,local_files_only=True,
        attn_implementation='sdpa',use_safetensors=True).eval().to('cuda')
    # Keep the stock Conv3d and weights. Use the supported cuDNN channels-last storage layout.
    torch.nn.utils.convert_conv3d_weight_memory_format(model,torch.channels_last_3d)
    model.generation_config.do_sample=False
    for key in ('temperature','top_p','top_k'):setattr(model.generation_config,key,None)
    print('loaded',round(time.monotonic()-t0,1),'s',flush=True)
    start=time.monotonic()
    for i in range(0,len(todo),args.batch):
        batch=todo[i:i+args.batch]
        texts,images,extra=[],[],[]
        for r in batch:
            im=PICTURES/r['image']
            assert sha(im.read_bytes())==r['sha256']
            image=Image.open(im).convert('RGB')
            images.append(image)
            evidence=None
            if stage=='solve':
                e=json.loads((base/'extract'/path(r).name).read_text('utf8'))
                assert e['image_sha256']==r['sha256'] and e['stage']=='extract'
                evidence=e['text']
                if args.axis_check:
                    from axis_check import correct_axis
                    evidence=correct_axis(evidence,r['image'])
            turn=build_turn(stage,r['prompt'],evidence)
            texts.append(proc.apply_chat_template(turn,add_generation_prompt=True,tokenize=False))
            extra.append(sha(evidence.encode()) if evidence is not None else None)
        enc=proc(text=texts,images=images,padding=True,return_tensors='pt').to('cuda')
        n_in=enc.input_ids.shape[-1]
        t1=time.monotonic()
        with torch.inference_mode():
            y=model.generate(**enc,do_sample=False,use_cache=True,max_new_tokens=max_tokens,logits_to_keep=1)
        ids=y[:,n_in:].cpu().tolist()
        elapsed=time.monotonic()-t1
        eos=model.generation_config.eos_token_id
        eos={eos} if isinstance(eos,int) else set(eos)
        lens=[]
        for j,(r,row) in enumerate(zip(batch,ids)):
            stop=next((k for k,v in enumerate(row) if v in eos),len(row))
            tokens=row[:stop]
            lens.append(stop)
            text=proc.tokenizer.decode(tokens,skip_special_tokens=True,clean_up_tokenization_spaces=False)
            out=dict(image=r['image'],image_sha256=r['sha256'],stage=stage,revision=REV,
                rendered_prompt=texts[j],evidence_sha256=extra[j],image_grid=enc.image_grid_thw[j].tolist(),
                input_tokens=int(enc.attention_mask[j].sum().item()),generated_tokens=stop,
                stop='eos' if stop<len(row) else 'limit',text=text,token_ids=tokens,
                batch_images=[a['image'] for a in batch],batch_s=round(elapsed,3),
                timestamp=datetime.now().astimezone().isoformat())
            if args.axis_check:out['intervention']=protocol['intervention']
            write(path(r),out)
        print(tag,i+len(batch),'/',len(todo),'seconds',round(elapsed,2),'tokens',lens,
              'gpu_peak_GiB',round(torch.cuda.max_memory_allocated()/2**30,2),
              'cumulative_s',round(time.monotonic()-start,2),flush=True)
        del enc,y
if __name__=='__main__':main()
