import asyncio, edge_tts, json, subprocess
VOICE="ar-SA-HamedNeural"
LINES=json.load(open("vo_lines.json"))
LEAD=[0.8,0.4,0.4,0.4,0.4,0.4,0.5]
TAIL=[0.3,0.4,0.4,0.4,0.5,0.3,2.4]
async def main():
    scenes=[]; t=0.0
    for i,txt in enumerate(LINES):
        f=f"audio/vo{i}.mp3"; words=[]
        c=edge_tts.Communicate(txt,VOICE,rate="-10%",pitch="-2Hz",boundary="WordBoundary")
        with open(f,"wb") as fh:
            async for ch in c.stream():
                if ch["type"]=="audio": fh.write(ch["data"])
                elif ch["type"]=="WordBoundary": words.append([ch["text"],round(ch["offset"]/1e7,3),round(ch["duration"]/1e7,3)])
        d=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f]))
        speech_end=words[-1][1]+words[-1][2] if words else d
        dur=LEAD[i]+speech_end+TAIL[i]+0.3
        scenes.append(dict(start=round(t,3),dur=round(dur,3),vo=round(t+LEAD[i],3),words=words,file=f))
        t+=dur
    json.dump(dict(total=round(t,3),scenes=scenes),open("timeline.json","w"),ensure_ascii=False,indent=1)
    for s in scenes: print(s["start"],s["dur"],[w[0]+"@"+str(w[1]) for w in s["words"]])
    print("total",t)
asyncio.run(main())
