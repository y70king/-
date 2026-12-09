import asyncio, edge_tts, json, subprocess, sys
LF,PFX,TLF=(sys.argv[1:4] if len(sys.argv)>3 else ("vo_lines.json","audio/vo","timeline.json"))
VOICE="ar-SA-HamedNeural"
LINES=json.load(open(LF))
LEAD=[0.8,0.4,0.4,0.4,0.4,0.4,0.5]
TAIL=[0.3,0.4,0.4,0.4,0.5,0.3,2.4]
RATE="-10%"
if "story" in LF:
    LEAD=[0.4,0.15,0.15,0.15]; TAIL=[-0.1,-0.1,-0.1,1.6]; RATE="+0%"
async def main():
    scenes=[]; t=0.0
    for i,txt in enumerate(LINES):
        f=f"{PFX}{i}.mp3"; words=[]
        c=edge_tts.Communicate(txt,VOICE,rate=RATE,pitch="-2Hz",boundary="WordBoundary")
        with open(f,"wb") as fh:
            async for ch in c.stream():
                if ch["type"]=="audio": fh.write(ch["data"])
                elif ch["type"]=="WordBoundary": words.append([ch["text"],round(ch["offset"]/1e7,3),round(ch["duration"]/1e7,3)])
        d=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f]))
        speech_end=words[-1][1]+words[-1][2] if words else d
        dur=LEAD[i]+speech_end+TAIL[i]+0.3
        scenes.append(dict(start=round(t,3),dur=round(dur,3),vo=round(t+LEAD[i],3),words=words,file=f))
        t+=dur
    json.dump(dict(total=round(t,3),scenes=scenes),open(TLF,"w"),ensure_ascii=False,indent=1)
    for s in scenes: print(s["start"],s["dur"],[w[0]+"@"+str(w[1]) for w in s["words"]])
    print("total",t)
asyncio.run(main())
