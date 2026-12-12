import numpy as np, wave, sys
SR = 44100
import json
TL = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
DUR = TL["total"] if TL else 53.0
def M(t):
    if not TL: return t
    for (a, b), (A, B) in zip(TL["orig"], TL["new"]):
        if a <= t <= b: return A + (t - a) * (B - A) / (b - a)
    return t
N = int(SR * DUR); out = np.zeros(N)
t_all = np.arange(N) / SR

def note(f, start, dur, amp, harmonics=(1, .35, .12), attack=.01, decay=None):
    s = int(start * SR); n = int(dur * SR)
    if s >= N: return
    n = min(n, N - s)
    t = np.arange(n) / SR
    w = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harmonics))
    env = np.minimum(1, t / attack) * (np.exp(-t / decay) if decay else 1)
    env *= np.minimum(1, (n - np.arange(n)) / (0.05 * SR))
    out[s:s + n] += amp * w * env

def hz(m): return 440 * 2 ** ((m - 69) / 12)

# calm progression in C major: C - Am - F - G (each 2 bars @ 96 bpm)
bpm = 96; beat = 60 / bpm; bar = 4 * beat
prog = [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]]
t = 0.0; i = 0
while t < DUR:
    ch = prog[i % 4]
    # soft pad
    for m in ch[1:]:
        note(hz(m), t, bar * 2 + .3, .045, harmonics=(1, .15), attack=.6)
    note(hz(ch[0] - 12), t, bar * 2, .06, harmonics=(1, .2), attack=.3)
    # gentle pluck arpeggio (eighth notes)
    arp = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12]
    for k in range(16):
        tt = t + k * beat / 2
        if tt < DUR - 1.5:
            note(hz(arp[k % 4]), tt, 1.2, .05, harmonics=(1, .5, .2, .08), attack=.004, decay=.28)
    t += bar * 2; i += 1

# simple reverb (feedback delays)
for d, g in [(0.113, .3), (0.171, .25), (0.239, .2)]:
    k = int(d * SR)
    for _ in range(3):
        out[k:] += g * out[:-k]
        g *= .5

# sound effects
def pop(at, amp=.25, f0=900, f1=1500):
    s = int(at * SR); n = int(.12 * SR); tt = np.arange(n) / SR
    f = np.linspace(f0, f1, n)
    out[s:s + n] += amp * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .03)

def chime(at, amp=.18):
    for j, m in enumerate([84, 88, 91, 96]):
        note(hz(m), at + j * .07, 1.5, amp, harmonics=(1, .3), attack=.003, decay=.4)

def whoosh(at, dur=.6, amp=.08):
    s = int(at * SR); n = int(dur * SR)
    noise = np.random.default_rng(1).normal(0, 1, n)
    # crude band shaping by moving average
    k = 12
    noise = np.convolve(noise, np.ones(k) / k, mode='same')
    env = np.sin(np.pi * np.arange(n) / n) ** 2
    out[s:s + n] += amp * noise * env

for i in range(12): pop(M(4.9 + i * .22), .12, 1200, 1700)
for a in [8.5, 14.0, 22.0, 30.0, 34.5, 39.0, 43.5, 48.0]: whoosh(M(a) - .2)
for a in [10.0, 12.1, 25.2, 31.3]: pop(M(a), .2, 600, 400)      # taps
for a in [16.6, 19.0]: pop(M(a), .22, 1000, 1600)               # replies
whoosh(M(40.1), 1.4, .07)
chime(M(1.2)); chime(M(25.6), .14); chime(M(41.5)); chime(M(50.4), .2)
out *= np.minimum(1, t_all / 1.0) * np.minimum(1, (DUR - t_all) / 2.5)
out = out / np.max(np.abs(out)) * 0.85
data = (out * 32767).astype(np.int16)
stereo = np.repeat(data[:, None], 2, axis=1)
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(stereo.tobytes())
print("ok")
