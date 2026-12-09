# إعلان موشن جرافيك 3D — «مِداد» للاستشارات البحثية ومشاريع التخرج

الفيديو النهائي: `midad_promo_1080p.mp4` (1920×1080، 30 إطار/ث، ~55 ثانية، تعليق صوتي عربي هادئ + موسيقى خلفية).

## المشاهد
1. **الفكرة** – جزيئات ذهبية تتجمع لتشكّل مصباحًا يضيء مع كلمة «بفكرة».
2. **قبعة التخرج** – قبعة ثلاثية الأبعاد تصعد وتدور داخل حلقات ضوئية.
3. **الحيرة** – أوراق بحث متطايرة، ساعة تدور بسرعة، وأسئلة الطالب تظهر تباعًا.
4. **النظام** – الأوراق تنتظم في رزمة وتتحول إلى كتاب «بحث التخرج».
5. **الرحلة البحثية** – الكاميرا تسير على طريق ضوئي، وتظهر 6 محطات متزامنة مع الصوت:
   اختيار الفكرة ← خطة البحث ← جمع المراجع ← التحليل الإحصائي ← التنسيق والتدقيق ← عرض المناقشة.
6. **المميزات** – ثلاث عملات ذهبية دوّارة: أسعار تناسب الطلاب، التزام بالمواعيد، خصوصية تامة.
7. **الختام** – قطرة حبر (مِداد) تسقط فتنتشر تموجاتها ويظهر الشعار ورقم التواصل.

كل الكلمات تظهر متزامنة مع لحظة نطقها في التعليق الصوتي.

## التعديل وإعادة التصدير
- اسم العلامة والوصف ورقم الواتساب: أعلى ملف `scene.js` (كائن `CONFIG`).
- نص التعليق الصوتي: `vo_lines.json`.

```bash
npm i three@0.160.0 @fontsource/cairo && pip install edge-tts numpy
python3 vo.py          # صوت عربي (ar-SA-HamedNeural) + توقيت كل كلمة -> timeline.json
python3 music.py       # موسيقى هادئة ومؤثرات انتقال
python3 mix.py         # دمج الصوت مع خفض الموسيقى تحت التعليق
python3 -m http.server 8765 --bind 127.0.0.1 &
# معاينة حية بالصوت: http://127.0.0.1:8765/index.html?play  (اضغط على الصفحة)
node render.cjs frames 30 0 1660   # تصدير الإطارات
ffmpeg -framerate 30 -i frames/f_%05d.png -i audio/mix.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -af loudnorm=I=-16 -c:a aac -b:a 192k -shortest midad_promo_1080p.mp4
```

## نسخة الستوري (إنستغرام 1080×1920، 17 ثانية)
`yousef_story_1080x1920.mp4` — المصدر: `story.html` + `story.js`، النص: `story_lines.json`.

```bash
python3 vo.py story_lines.json audio/story_vo story_timeline.json
python3 music.py story_timeline.json audio/story_music.wav
python3 mix.py story_timeline.json audio/story_music.wav audio/story_mix.wav
PAGE=story.html VW=1080 VH=1920 node render.cjs sframes 30 0 518
```
