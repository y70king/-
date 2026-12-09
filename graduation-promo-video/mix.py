# Mix narration (placed at timeline offsets) over music with sidechain ducking -> audio/mix.wav
import json, subprocess, sys
TLF,MUS,OUT=(sys.argv[1:4] if len(sys.argv)>3 else ("timeline.json","audio/music.wav","audio/mix.wav"))
tl = json.load(open(TLF))
inp = ["-i", MUS]; f = []; labels = []
for i, s in enumerate(tl["scenes"]):
    inp += ["-i", s["file"]]; ms = int(s["vo"] * 1000)
    f.append(f"[{i+1}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms},volume=1.0[v{i}]"); labels.append(f"[v{i}]")
n = len(labels)
f.append("".join(labels) + f"amix=inputs={n}:normalize=0,apad=whole_dur=%.3f,asplit=2[vo][sc]" % (tl["total"] + 0.3) + "")
f.append("[0:a]volume=0.55[mus]")
f.append("[mus][sc]sidechaincompress=threshold=0.03:ratio=6:attack=80:release=600[duck]")
f.append("[duck][vo]amix=inputs=2:normalize=0,alimiter=limit=0.95,atrim=0:%.3f[out]" % (tl["total"] + 0.3))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inp, "-filter_complex", ";".join(f), "-map", "[out]", "-ar", "44100", OUT], check=True)
print("mixed")
