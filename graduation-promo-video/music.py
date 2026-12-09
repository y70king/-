# Calm ambient pad + soft arpeggio + transition whooshes/chimes, synced to timeline.json
import numpy as np, json, wave, sys
TLF,OUT=(sys.argv[1:3] if len(sys.argv)>2 else ("timeline.json","audio/music.wav"))
SR=44100; tl=json.load(open(TLF)); T=tl["total"]+0.5
N=int(T*SR); t=np.arange(N)/SR; rng=np.random.default_rng(7)
def hz(m): return 440*2**((m-69)/12)
out=np.zeros((N,2))
# chords (midi), 4 s each: Am F C G | Am F G Am ...
prog=[[57,60,64],[53,57,60],[48,55,64],[55,59,62]]
CL=4.0
for k in range(int(T/CL)+1):
    ch=prog[k%4] if k < int(T/CL)-1 else [57,60,64,69]
    s=int(k*CL*SR); e=min(N,int((k*CL+CL+2.0)*SR))
    if s>=N: break
    tt=np.arange(e-s)/SR; L=e-s
    env=np.minimum(1,tt/1.4)*np.clip((CL+2.0-tt)/2.0,0,1)
    for m in ch+[ch[0]-12]:
        f=hz(m); amp=0.05 if m>=ch[0] else 0.07
        sig=sum(np.sin(2*np.pi*f*(1+d)*tt+p) for d,p in [(0,0),(0.003,1),(-0.003,2)])/3
        sig+=0.15*np.sin(2*np.pi*2*f*tt)
        lfo=1+0.15*np.sin(2*np.pi*0.2*tt+m)
        pan=0.5+0.2*np.sin(m)
        out[s:e,0]+=sig*env*amp*lfo*(1-pan)*2; out[s:e,1]+=sig*env*amp*lfo*pan*2
    # soft arpeggio plucks
    arp=[ch[0]+12,ch[1]+12,ch[2]+12,ch[1]+12]
    for j,m in enumerate(arp*2):
        st=int((k*CL+j*0.5)*SR); L2=int(1.8*SR)
        if st+L2>N: continue
        tt2=np.arange(L2)/SR; f=hz(m)
        pl=(np.sin(2*np.pi*f*tt2)+0.3*np.sin(2*np.pi*2*f*tt2))*np.exp(-tt2*2.8)*np.minimum(1,tt2/0.01)*0.035
        pan=0.3 if j%2 else 0.7
        out[st:st+L2,0]+=pl*(1-pan); out[st:st+L2,1]+=pl*pan
# whooshes at scene transitions, chimes at key moments
def whoosh(at,dur=1.1,amp=0.18):
    s=int((at-dur*0.6)*SR); L=int(dur*SR)
    if s<0: return
    n=rng.standard_normal(L); n=np.convolve(n,np.ones(30)/30,'same')
    tt=np.arange(L)/L; env=np.sin(np.pi*tt)**2
    sweep=np.sin(2*np.pi*np.cumsum(200+1800*tt)/SR)
    sig=n*env*amp*(0.6+0.4*sweep)
    out[s:s+L,0]+=sig*(1-tt); out[s:s+L,1]+=sig*tt
def chime(at,m=81,amp=0.12):
    s=int(at*SR); L=int(3*SR); tt=np.arange(L)/SR
    sig=sum(a*np.sin(2*np.pi*hz(m)*r*tt)*np.exp(-tt*dd) for r,a,dd in [(1,1,1.5),(2.76,0.4,3),(5.4,0.2,5)])*amp
    out[s:s+L,0]+=sig; out[s:s+L,1]+=sig
for sc in tl["scenes"][1:]: whoosh(sc["start"])
S=tl["scenes"]
if len(S)==7:
    chime(S[0]["vo"]+S[0]["words"][4][1],81)          # idea lights up
    chime(S[6]["start"]+1.2,76,0.15); chime(S[6]["start"]+1.25,84,0.08)  # logo
    for w in [1,3,6,8,11,16]: chime(S[4]["vo"]+S[4]["words"][w][1],88,0.04)  # stations
else:  # story cut
    chime(S[0]["vo"]+S[0]["words"][3][1],81)
    for w in [0,1,2,4]: chime(S[1]["vo"]+S[1]["words"][w][1],88,0.05)
    chime(S[2]["vo"],84,0.08)
    chime(S[3]["start"]+0.55,76,0.15); chime(S[3]["start"]+0.6,84,0.08)
# simple reverb
ir_len=int(2.2*SR); ir=rng.standard_normal(ir_len)*np.exp(-np.arange(ir_len)/SR*3)
ir/=np.sqrt((ir**2).sum())
from numpy.fft import rfft, irfft
M=1<<int(np.ceil(np.log2(N+ir_len)))
for c in range(2):
    wet=irfft(rfft(out[:,c],M)*rfft(ir,M),M)[:N]
    out[:,c]=out[:,c]*0.7+wet*0.35
# fades
out*=np.minimum(1,t/1.5)[:,None]; fo=np.clip((T-t)/3,0,1); out*=fo[:,None]
out/=np.abs(out).max()/0.6
with wave.open(OUT,"wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out*32767).astype(np.int16).tobytes())
print("ok",T)
