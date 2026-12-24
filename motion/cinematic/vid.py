# Animate stills with FastWan 2.2 TI2V-5B (3-step DMD), one stage per process to fit in 15 GB.
# vid.py emb | enc W H name:still... | gen FRAMES name:still[:seed]... | dec name...
import torch,sys,os,json,time,gc
import numpy as np
from PIL import Image
torch.set_num_threads(4);torch.set_grad_enabled(False)
D=os.path.dirname(os.path.abspath(__file__));M="FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers";st=sys.argv[1];A=sys.argv[2:]
def norm(v):
    return torch.tensor(v.config.latents_mean).view(1,-1,1,1,1),torch.tensor(v.config.latents_std).view(1,-1,1,1,1)
if st=='emb':
    from transformers import AutoTokenizer,UMT5EncoderModel
    P=json.load(open(D+'/motion.json'));todo=[k for k in P if not os.path.exists(f'{D}/emb/{k}.pt')or json.load(open(D+'/emb/used.json')).get(k)!=P[k]] if os.path.exists(D+'/emb/used.json') else list(P)
    tk=AutoTokenizer.from_pretrained(M,subfolder='tokenizer');te=UMT5EncoderModel.from_pretrained(M,subfolder='text_encoder',dtype=torch.bfloat16)
    for k in todo:
        x=tk(P[k],padding='max_length',max_length=512,truncation=True,return_tensors='pt');n=int(x.attention_mask.sum());e=te(x.input_ids,x.attention_mask).last_hidden_state;e[:,n:]=0;torch.save(e.clone(),f'{D}/emb/{k}.pt');print(k,n,flush=True)
    json.dump(P,open(D+'/emb/used.json','w'))
elif st in('enc','dec'):
    from diffusers import AutoencoderKLWan
    v=AutoencoderKLWan.from_pretrained(M,subfolder='vae',torch_dtype=torch.bfloat16);m,s=norm(v)
    if st=='enc':
        W,H=int(A[0]),int(A[1])
        for a in A[2:]:
            n,f=a.split(':')[:2];im=Image.open(f'{D}/st/{f}.png').convert('RGB');k=max(W/im.width,H/im.height);im=im.resize((round(im.width*k),round(im.height*k)),Image.LANCZOS);x0=(im.width-W)//2;y0=(im.height-H)//2;im=im.crop((x0,y0,x0+W,y0+H))
            x=torch.from_numpy(np.array(im)).permute(2,0,1)[None,:,None].float()/127.5-1;z=v.encode(x.bfloat16()).latent_dist.mode().float();torch.save((z-m)/s,f'{D}/lat/{n}_c.pt')
    else:
        for n in A:
            t=time.time();z=torch.load(f'{D}/lat/{n}.pt')*s+m;x=v.decode(z.bfloat16()).sample[0].float().clamp(-1,1);o=f'{D}/clips/{n}';os.makedirs(o,exist_ok=True)
            for i in range(x.shape[1]):Image.fromarray(((x[:,i].permute(1,2,0)+1)*127.5).round().byte().numpy()).save(f'{o}/{i:04d}.png')
            print('dec',n,tuple(x.shape),round(time.time()-t),flush=True)
else:
    from diffusers import WanTransformer3DModel
    T=WanTransformer3DModel.from_pretrained(M,subfolder='transformer',torch_dtype=torch.bfloat16);F0=int(A[0])
    for a in A[1:]:
        n,f,*r=a.split(':');sd=int(r[0]) if r else 1;F=((int(r[1]) if len(r)>1 else F0)-1)//4+1
        if os.path.exists(f'{D}/lat/{n}.pt'):continue
        t0=time.time();c=torch.load(f'{D}/lat/{n}_c.pt');e=torch.load(f'{D}/emb/{f.rsplit("_",1)[0]}.pt');_,C,_,h,w=c.shape;g=torch.Generator().manual_seed(sd)
        x=torch.randn(1,C,F,h,w,generator=g);mk=torch.ones(1,1,F,h,w);mk[:,:,0]=0;x=x*mk+c*(1-mk)
        ts=[1000,757,522]
        for i,tt in enumerate(ts):
            tm=(mk[0,0,:,::2,::2]*tt).flatten()[None];v=T(hidden_states=x.bfloat16(),timestep=tm,encoder_hidden_states=e,return_dict=False)[0].float();x0=x-tt/1000*v
            if i<2:q=ts[i+1]/1000;x=(1-q)*x0+q*torch.randn(x.shape,generator=g)
            else:x=x0
            x=x*mk+c*(1-mk);print(n,'step',i,round(time.time()-t0),flush=True)
        torch.save(x,f'{D}/lat/{n}.pt')
