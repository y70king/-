import json, subprocess, sys, wave, numpy as np
PROMO = sys.argv[1]
SR = 44100
timing = json.load(open(f"{PROMO}/vo/timing.json"))
ORIG = [[0, 4.5], [4.5, 8.5], [8.5, 14], [14, 22], [22, 30], [30, 34.5], [34.5, 39], [39, 43.5], [43.5, 48], [48, 53]]
LEAD = [0.6, 0.4, 0.5, 0.5, 0.5, 0.4, 0.4, 0.4, 0.5, 0.6]
TAIL = [0.5] * 9 + [1.4]
new, starts, t = [], [], 0.0
for i, (a, b) in enumerate(ORIG):
    L = max(b - a, LEAD[i] + timing[i]["dur"] + TAIL[i])
    new.append([round(t, 3), round(t + L, 3)])
    starts.append(t + LEAD[i])
    t += L
total = round(t, 3)
json.dump({"orig": ORIG, "new": new, "total": total}, open(f"{PROMO}/timeline.json", "w"))
print("total", total)

def load(f):
    pcm = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    return np.frombuffer(pcm, np.int16).astype(np.float64) / 32768

voice = np.zeros(int(total * SR) + SR)
FX = ("highpass=f=75,lowpass=f=11500,equalizer=f=160:t=q:w=1:g=3,equalizer=f=3200:t=q:w=1.4:g=2.5,"
      "equalizer=f=7000:t=q:w=2:g=-2,acompressor=threshold=-22dB:ratio=3:attack=4:release=140:makeup=2,"
      "aecho=0.85:0.6:35|70:0.10|0.05,aresample=44100")
for i, s in enumerate(starts):
    p = f"{PROMO}/vo/proc{i}.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{PROMO}/vo/line{i}.wav", "-af", FX, p], check=True)
    x = load(p)
    k = int(s * SR)
    voice[k:k + len(x)] += x
voice = voice[:int(total * SR)]
voice = voice / np.max(np.abs(voice)) * 0.92

subprocess.run([sys.executable, sys.argv[2], f"{PROMO}/music.wav", f"{PROMO}/timeline.json"], check=True)
music = load(f"{PROMO}/music.wav")[:len(voice)]
music = np.pad(music, (0, len(voice) - len(music)))

# ducking: music drops to 28% while the narrator speaks, with smooth ramps
active = (np.abs(voice) > 0.02).astype(float)
win = int(0.35 * SR)
env = np.convolve(active, np.ones(win) / win, mode="same")
env = np.clip(env * 4, 0, 1)
env = np.convolve(env, np.ones(win) / win, mode="same")
gain = 1 - 0.72 * env
mix = voice * 1.0 + music * 0.55 * gain
mix = mix / np.max(np.abs(mix)) * 0.95
data = (mix * 32767).astype(np.int16)
with wave.open(f"{PROMO}/final_audio.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(np.repeat(data[:, None], 2, axis=1).tobytes())
print("audio ok")
