#!/usr/bin/env python3
"""English captions timed to the real narration audio.
Usage: python3 template/make_srt.py scripts/<slug>.json build/<slug> captions/<slug>.srt ["words=digits" ...]
Sentence breaks are placed at the pauses found in each line's audio; long sentences are split evenly in between."""
import sys, json, re, numpy as np, soundfile as sf
lines, work, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]; subs = [a.split("=", 1) for a in sys.argv[4:]]
kn = json.load(open(f"{work}/knots.json")); cues = []


def pauses(x, sr):
    n = int(.02 * sr); e = np.array([np.abs(x[i:i + n]).max() for i in range(0, len(x) - n, n)]); q = e < .02; r, i = [], 0
    while i < len(q):
        j = i
        while j < len(q) and q[j]: j += 1
        if j - i >= 5 and i > 5 and j < len(q) - 3: r.append((i * .02, j * .02))
        i = j + 1
    return r


for i, (l, s0, d) in enumerate(zip(lines, kn["starts"], kn["durs"])):
    say = re.sub(r"\s*\[[\d.]+\]\s*", " ", l["say"] if isinstance(l, dict) else l).strip(); x, sr = sf.read(f"{work}/line_{i:02d}.wav"); P = pauses(x, sr)
    parts = re.split(r"(?<=[.?!,])\s+", say); sent = []
    for p in parts:                                          # short clauses stay together
        if sent and sent[-1][-1] == "," and len(sent[-1]) + len(p) < 44: sent[-1] += " " + p
        else: sent.append(p)
    tot = sum(len(s) + 2 for s in sent); t, a = 0.0, 0.0
    for k, s in enumerate(sent):
        a += (len(s) + 2) / tot * d; end, nxt = a, a
        if k == len(sent) - 1: end = nxt = d
        elif P:
            c = min(P, key=lambda p: abs((p[0] + p[1]) / 2 - a))
            if abs((c[0] + c[1]) / 2 - a) < .9 and c[0] > t + .2: end, nxt = c; P = [p for p in P if p[0] > c[0]]
        for u, v in subs: s = s.replace(u, v)
        w = s.split(); m = max(1, -(-len(s) // 38)); per = -(-len(w) // m)
        ch = [" ".join(w[q:q + per]) for q in range(0, len(w), per)]; L = sum(len(c) + 1 for c in ch); tt = t
        for c in ch:
            dt = (end - t) * (len(c) + 1) / L; cues.append((s0 + tt, s0 + tt + dt, c)); tt += dt
        t = nxt; a = max(a, nxt) if nxt != a else a
def f(t):
    m = int(round(t * 1000)); return f"{m // 3600000:02d}:{m // 60000 % 60:02d}:{m // 1000 % 60:02d},{m % 1000:03d}"



open(out, "w").write("\n".join(f"{n}\n{f(a)} --> {f(b)}\n{c}\n" for n, (a, b, c) in enumerate(cues, 1)))
