# Super-resolve clip frames 544x960 -> 1088x1920 (realesr-general-x4v3, blended with Lanczos). up.py name...
import torch,torch.nn as nn,torch.nn.functional as F,sys,os,glob,time
import numpy as np
from PIL import Image
from huggingface_hub import hf_hub_download as d
torch.set_grad_enabled(False);torch.set_num_threads(4);D=os.path.dirname(os.path.abspath(__file__))
L=[nn.Conv2d(3,64,3,1,1),nn.PReLU(64)]
for _ in range(32):L+=[nn.Conv2d(64,64,3,1,1),nn.PReLU(64)]
L+=[nn.Conv2d(64,48,3,1,1)];n=nn.Module();n.body=nn.ModuleList(L)
w=torch.load(d("clavidk/realesr-general-x4v3","realesr-general-x4v3.pth"),weights_only=True,map_location="cpu");n.load_state_dict(w.get('params',w));n=n.to(torch.bfloat16).to(memory_format=torch.channels_last)
for a in sys.argv[1:]:
    o=f'{D}/hd/{a}';os.makedirs(o,exist_ok=True);t=time.time();fs=sorted(glob.glob(f'{D}/clips/{a}/*.png'))[3:]
    for i,f in enumerate(fs):
        if os.path.exists(f'{o}/{i:04d}.jpg'):continue
        im=Image.open(f);x=torch.from_numpy(np.array(im)).permute(2,0,1)[None].float()/255;y=x.bfloat16().to(memory_format=torch.channels_last)
        for l in n.body:y=l(y)
        y=F.pixel_shuffle(y.float(),4)+F.interpolate(x,scale_factor=4,mode='nearest');y=F.avg_pool2d(y,2).clamp(0,1)
        z=torch.from_numpy(np.array(im.resize((im.width*2,im.height*2),Image.LANCZOS))).permute(2,0,1)[None].float()/255
        y=.72*y+.28*z;Image.fromarray((y[0].permute(1,2,0)*255).round().byte().numpy()).save(f'{o}/{i:04d}.jpg.tmp','JPEG',quality=95,subsampling=0);os.rename(f'{o}/{i:04d}.jpg.tmp',f'{o}/{i:04d}.jpg')
    print('up',a,len(fs),round(time.time()-t),flush=True)
