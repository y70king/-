# usage: still.py name[:seed] ...   photoreal stills, 768x1344
import torch,time,sys,json,os
from diffusers import StableDiffusionXLPipeline,AutoencoderKL,DPMSolverSinglestepScheduler
torch.set_num_threads(4)
D=os.path.dirname(os.path.abspath(__file__));P=json.load(open(D+'/prompts.json'))
STY=", cinematic film still, ARRI Alexa, shallow depth of field, chiaroscuro, deep blacks, photorealistic"
NEG="cartoon, illustration, painting, drawing, 3d render, cgi, text, watermark, logo, deformed, extra limbs, bad anatomy, low quality, blurry subject, oversaturated, frame, border"
m="SG161222/RealVisXL_V5.0_Lightning";dt=torch.bfloat16
vae=AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix",torch_dtype=dt)
pi=StableDiffusionXLPipeline.from_pretrained(m,vae=vae,variant="fp16",torch_dtype=dt)
pi.scheduler=DPMSolverSinglestepScheduler.from_config(pi.scheduler.config,use_karras_sigmas=True)
pi.unet.to(memory_format=torch.channels_last);pi.set_progress_bar_config(disable=True)
for a in sys.argv[1:]:
    n,_,s=a.partition(':');s=int(s or 1);f=f'{D}/st/{n}_{s}.png'
    if os.path.exists(f):continue
    t=time.time();q=P[n];neg=NEG+(', '+q[1] if len(q)>1 else '')
    pi(q[0]+STY,negative_prompt=neg,width=768,height=1344,num_inference_steps=6,guidance_scale=1.6,generator=torch.Generator().manual_seed(s*101)).images[0].save(f);print(n,s,round(time.time()-t),flush=True)
