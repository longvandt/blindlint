# Demo video and screenshots

Rebuilds `docs/img/demo.gif`, `docs/img/demo.mp4` and the README screenshots (`s1-empty.png` → `ui.png`,
`s3b-help.png` → `ui-guide.png`, `report.png`, `thesis.png`, each halved to 1x) from the in-browser demo. Reference lookups in
the capture are real; `cap.js` sends them through Playwright and slows each by `PF_SLOW` ms (default 1500) so the
"Checking references" state can be filmed.
Needs Node with Playwright, ffmpeg, and the Inter / Inter Display fonts.

```bash
pip install -e . && python examples/make_demo.py && python examples/make_demo_thesis.py
python -m blindlint.web /tmp/site && (cd /tmp/site && python -m http.server 8000) &
cd tools/demo-video
cp ../../docs/img/brand/logo.svg ../../docs/img/brand/logo-dark.svg .
node cap.js                 # screenshots of each step (s1-...png) and boxes.json for scenes.js
node render.js 30           # frames/ from video.html + scenes.js
python soundtrack.py soundtrack.wav   # music and sound effects, synthesized
ffmpeg -framerate 30 -i frames/f%05d.png -i soundtrack.wav -c:v libx264 -pix_fmt yuv420p -crf 22 -c:a aac -b:a 160k -shortest -movflags +faststart demo.mp4
ffmpeg -i demo.mp4 -vf "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" demo.gif
```

Scenes, captions and crops are in `scenes.js`. The demo paper and every name in it are made up.

The soundtrack (a short beat, whooshes on scene changes, ticks on highlights, a closing chime) is generated from
sine waves and noise by `soundtrack.py`, which also reads the scene timings from `scenes.js`. It contains no
third-party audio, so it is covered by the repository's MIT license like everything else. The GIF in the README
has no sound; the MP4 does.
