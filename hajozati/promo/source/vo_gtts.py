import json, subprocess, sys, os, importlib.util
from gtts import gTTS
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
spec = importlib.util.spec_from_file_location("v", "vo_piper.py")
src = open("vo_piper.py").read()
LINES = eval(src[src.index("LINES = [") + 8: src.index("]\n", src.index("LINES = [")) + 1])
TEMPO = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
def dur(f):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f]).decode())
OVERRIDE = {0: "حُجُوزَاتِي. مُسَاعِدُكَ الذَّكِيّ، لِحَجْزِ مَوَاعِيدِ عِيَادَتِك.", 9: "حُجُوزَاتِي، لِعِيَادَةٍ أَكْثَرَ تَنْظِيمًا. حَمِّلْهُ الْآن!"}
res = []
for i, (a, b, text) in enumerate(LINES):
    raw = f"{OUT}/raw{i}.mp3"; f = f"{OUT}/line{i}.wav"
    import re
    if str(i) in os.environ.get("PLAIN", "").split(","):
        text = re.sub("[\u064B-\u0652]", "", text).replace("…", "،")
    text = OVERRIDE.get(i, text)
    gTTS(text, lang="ar").save(raw)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    f"atempo={TEMPO},silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    "-ar", "24000", f], check=True)
    res.append({"i": i, "start": a, "slot": round(b - a, 2), "dur": round(dur(f), 2)})
    print(res[-1], flush=True)
json.dump(res, open(f"{OUT}/timing.json", "w"))
