#!/usr/bin/env python3
"""Narration lines with Kokoro TTS (pip install kokoro-onnx soundfile; model files from the
kokoro-onnx GitHub release model-files-v1.0: kokoro-v1.0.onnx and voices-v1.0.bin).
Usage: python3 make_narration.py <lines.json> <voice> <speed> <outdir> <model_dir>
lines.json is a list, one entry per caption: "text", ["text", speed_multiplier] or
{"say": spoken text, "show": subtitle text, "speed": multiplier}.
A line may hold stops such as "A question? [0.7] Nobody knows. [0.5] And on." (see the comment below).
The narrator's voice is never post-processed: no pitch shifting, no resampling, no vocoder, no closing cadence.
Reza hears any of these as a different voice (2026-12-01 and again 2026-12-11), so they were removed from this tool
for good. Old keys ("close") and the "~" marker are still accepted but do nothing to the voice.
Writes line_NN.wav and durs.json."""
import sys, json, re, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
lines = json.load(open(sys.argv[1])); voice = sys.argv[2]; speed = float(sys.argv[3]); out = sys.argv[4]; md = sys.argv[5]
k = Kokoro(f"{md}/kokoro-v1.0.onnx", f"{md}/voices-v1.0.bin")


durs = []
for i, t in enumerate(lines):
    if isinstance(t, dict):
        t, mult = t["say"], float(t.get("speed", 1.0))
    else:
        t, mult = (t, 1.0) if isinstance(t, str) else (t[0], float(t[1]))
    # "[0.6]" inside a line = a deliberate stop of that many seconds; the phrase after it is spoken on its own.
    # A stop at the very end of a line ("...the sky. [0.8]") leaves that much silence before the next line.
    # The audio from the voice model is only trimmed at its silent edges; nothing else touches it.
    parts = re.split(r"\s*\[(\d*\.?\d+)\]\s*", t); segs = []
    sr = 24000
    for j in range(0, len(parts), 2):
        ph = parts[j].strip().lstrip("~ ")
        if ph:
            x, sr = k.create(ph, voice=voice, speed=speed * mult, lang="en-gb" if voice.startswith("b") else "en-us")
            idx = np.where(np.abs(x) > 0.01)[0]; x = x[max(0, idx[0] - 800): idx[-1] + 2400]
            segs.append(x)
        if j + 1 < len(parts):   # silence up to the requested stop (the trimmed edges already hold ~0.13 s)
            segs.append(np.zeros(max(0, int((float(parts[j + 1]) - 0.13) * sr))))
    s = np.concatenate(segs)
    sf.write(f"{out}/line_{i:02d}.wav", s, sr); durs.append(round(len(s) / sr, 2))
json.dump(durs, open(f"{out}/durs.json", "w")); print(durs, round(sum(durs), 1))
