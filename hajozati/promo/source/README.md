# Promo video source

- `promo.html` — the animated scenes (1080×1920), driven by `render(t)`.
- `render.js` — renders every frame with Playwright: `node render.js promo.html frames all`
- `music.py` — synthesizes the background music + sound effects: `python3 music.py music.wav`
- Assemble: `ffmpeg -framerate 30 -i frames/f_%05d.jpg -i music.wav -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -shortest Hajozati-promo.mp4`

Font: Cairo (SIL Open Font License).
