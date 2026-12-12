import json, subprocess, sys, os
MODEL = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
LINES = [
 (0.7,  4.3, "حُجُوزَاتِي… مُسَاعِدُكَ الذَّكِيُّ لِحَجْزِ مَوَاعِيدِ عِيَادَتِك."),
 (4.8,  8.3, "رَسَائِلُ كَثِيرَة… وَمَرْضَى يَنْتَظِرُونَ الرَّدّ؟"),
 (8.8, 13.8, "اِخْتَرِ اخْتِصَاصَك، ثُمَّ اربِطِ التَّطْبِيقَ بِالْوَاتْسَاب، أَوْ وَاتْسَاب الْأَعْمَال."),
 (14.3, 21.8, "وَحُجُوزَاتِي يَرُدُّ عَلَى مَرْضَاك، تِلْقَائِيًّا. رِسَالَةُ تَرْحِيب، ثُمَّ يُسَجِّلُ الْحَجْز، وَيُرْسِلُ رَقْمَ الدَّوْرِ فَوْرًا."),
 (22.3, 29.8, "كُلُّ مَرْضَاكَ فِي قَائِمَةٍ مُنَظَّمَة. ضَغْطَةٌ وَاحِدَةٌ عِنْدَ الِانْتِهَاء، وَتَرْتِيبُ الدَّوْرِ بِكُلِّ سُهُولَة."),
 (30.3, 34.3, "وَأَضِفْ أَيَّ مَرِيضٍ يَدَوِيًّا، فِي ثَوَانٍ."),
 (34.8, 38.8, "وَغَيِّرْ رَسَائِلَكَ وَأَسْئِلَتَكَ كَمَا تُرِيد."),
 (39.3, 43.3, "وَانْقُلْ قَائِمَتَكَ إِلَى جِهَازٍ آخَر، بِضَغْطَةٍ وَاحِدَة."),
 (43.8, 47.8, "تَصْمِيمٌ أَنِيق، وَمُرِيحٌ لِلْعَيْن."),
 (48.6, 53.0, "حُجُوزَاتِي… نَظِّمْ عِيَادَتَك، وَارْتَحْ مِنَ الرَّسَائِل. حَمِّلْهُ الْآن!"),
]
def dur(f):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f]).decode())
res = []
for i, (a, b, text) in enumerate(LINES):
    ls = 0.97
    raw = f"{OUT}/raw{i}.wav"; f = f"{OUT}/line{i}.wav"
    subprocess.run([sys.executable, "-m", "piper", "-m", MODEL, "-f", raw, "--length-scale", str(ls),
                    "--sentence-silence", "0.25"], input=text.encode(), check=True, capture_output=True)
    # trim leading/trailing silence
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    f], check=True)
    d = dur(f)
    res.append({"i": i, "start": a, "slot": round(b - a, 2), "dur": round(d, 2), "length_scale": ls})
    print(res[-1], flush=True)
json.dump(res, open(f"{OUT}/timing.json", "w"))
