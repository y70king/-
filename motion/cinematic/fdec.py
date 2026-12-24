# Fast decoder (TAEHV layout, lighttaew2_2 weights). fdec.py name...
import torch,torch.nn as nn,torch.nn.functional as F,sys,os,time
from huggingface_hub import hf_hub_download as d
from safetensors.torch import load_file
from PIL import Image
torch.set_grad_enabled(False);torch.set_num_threads(4);D=os.path.dirname(os.path.abspath(__file__))
C=lambda a,b,**k:nn.Conv2d(a,b,3,padding=1,**k)
class Mem(nn.Module):
    def __init__(s,n):super().__init__();s.conv=nn.Sequential(C(2*n,n),nn.ReLU(),C(n,n),nn.ReLU(),C(n,n))
    def forward(s,x):p=torch.cat([torch.zeros_like(x[:1]),x[:-1]]);return F.relu(s.conv(torch.cat([x,p],1))+x)
class Grow(nn.Module):
    def __init__(s,n,k):super().__init__();s.k=k;s.conv=nn.Conv2d(n,n*k,1,bias=False)
    def forward(s,x):x=s.conv(x);return x.reshape(-1,x.shape[1]//s.k,*x.shape[2:])
class Cl(nn.Module):
    def forward(s,x):return torch.tanh(x/3)*3
U=lambda:nn.Upsample(scale_factor=2)
def make():
    n=nn.Sequential(Cl(),C(48,256),nn.ReLU(),Mem(256),Mem(256),Mem(256),U(),Grow(256,1),C(256,128,bias=False),Mem(128),Mem(128),Mem(128),U(),Grow(128,2),C(128,64,bias=False),Mem(64),Mem(64),Mem(64),U(),Grow(64,2),C(64,64,bias=False),nn.ReLU(),C(64,12))
    w=load_file(d("lightx2v/Autoencoders",os.environ.get('W','lighttaew2_2.safetensors')));n.load_state_dict({k[8:]:v.float() for k,v in w.items() if k.startswith('decoder.')});return n.to(torch.bfloat16)
if __name__=='__main__':
    n=make();import json
    for a in sys.argv[1:]:
        t=time.time();z=torch.load(f'{D}/lat/{a}.pt')[0].permute(1,0,2,3)
        if os.environ.get('S','1'):
            from diffusers import AutoencoderKLWan as V;c=V.load_config("FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers",subfolder='vae');z=z*torch.tensor(c['latents_std']).view(1,-1,1,1)+torch.tensor(c['latents_mean']).view(1,-1,1,1)
        x=F.pixel_shuffle(n(z.bfloat16()).float(),2)[3:].clamp(0,1);o=f'{D}/clips/{a}'+os.environ.get('O','');os.makedirs(o,exist_ok=True)
        for i,f in enumerate(x):Image.fromarray((f.permute(1,2,0)*255).round().byte().numpy()).save(f'{o}/{i:04d}.png')
        print('fdec',a,len(x),round(time.time()-t),flush=True)
