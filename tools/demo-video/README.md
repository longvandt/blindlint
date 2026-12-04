# Demo video and screenshots

Rebuilds `docs/img/demo.gif`, `docs/img/demo.mp4` and the README screenshots from the real web UI.
Needs Node with Playwright, ffmpeg, and the Inter / Inter Display fonts.

```bash
pip install -e . && python examples/make_demo.py
preflight ui --no-browser --port 8765 &
cd tools/demo-video
cp ../../docs/img/brand/logo.svg ../../docs/img/brand/logo-dark.svg .
node cap.js                 # screenshots of each step (s1-...png)
node render.js 30           # frames/ from video.html + scenes.js
ffmpeg -framerate 30 -i frames/f%05d.png -c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart demo.mp4
ffmpeg -i demo.mp4 -vf "fps=15,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" demo.gif
```

Scenes, captions and crops are in `scenes.js`. The demo paper and every name in it are made up.
