#!/usr/bin/env python3
"""Soundtrack for a short: original synth background music + narration lines.

Usage: python3 make_audio.py <knots.json> <narration_dir> <out.wav> [boom_time_s] [mood]
mood: (none) = pulse-driven, "calm" = slow and spacious, "organ" = slow organ chords that swell (house style),
      "piano" = warm piano arpeggios over soft chords, "ambient" = slow space pad, low drone, soft wind and bell chimes,
      "felt" = felt-piano arpeggios at 66 bpm over a soft pad (F major), slow breathing level; Reza's pick for the
      long videos (2026-12-13)
A line ending in a long stop (over 2 s, e.g. "[6]") is a music-only pause: the music comes back up during it.
knots.json holds "new" (video timeline), "starts" (when each narration line begins).
narration_dir holds line_00.wav, line_01.wav, ... (any sample rate, mono).
The music is generated here from sine waves, so there is nothing to license.
"""
import sys, json, glob, numpy as np, soundfile as sf
from scipy.signal import resample_poly, butter, lfilter

SR = 44100
kn = json.load(open(sys.argv[1])); ndir = sys.argv[2]; outp = sys.argv[3]
boom_t = float(sys.argv[4]) if len(sys.argv) > 4 and float(sys.argv[4]) >= 0 else None
MOOD = sys.argv[5] if len(sys.argv) > 5 else ""
ORGAN = MOOD == "organ"
EXTRA = ("piano", "ambient", "felt")   # moods built below instead of the pad and pulse
CALM = MOOD in ("calm", "organ") + EXTRA   # slower chords, quieter pulse, more echo
DUR = kn["new"][-1]; N = int(DUR * SR); t = np.arange(N) / SR
rng = np.random.default_rng(1)


def note(f):  # midi -> Hz
    return 440.0 * 2 ** ((f - 69) / 12)


def env(t0, t1, a=1.2, r=1.6):
    return np.clip((t - t0) / a, 0, 1) * np.clip((t1 - t) / r, 0, 1)


# --- pad: slow chords (D minor, B flat, F, C), ~7 s each ---
CHORDS = [(50, 53, 57, 62), (46, 50, 53, 58), (53, 57, 60, 65), (48, 52, 55, 60)]
if ORGAN:   # D minor, B flat, G minor, A
    CHORDS = [(50, 57, 62, 65), (46, 53, 58, 62), (43, 50, 55, 58), (45, 52, 57, 61)]
HARM = ((1, 1.0), (2, 0.6), (3, 0.35), (4, 0.25), (6, 0.12), (8, 0.07)) if ORGAN else ((1, 1.0), (2, 0.25))
CL = 10.0 if CALM else 7.0
L = np.zeros(N); R = np.zeros(N)
i = 0 if MOOD not in EXTRA else 10 ** 9
while i * CL < DUR:
    # each chord only sounds inside its own window, so compute it there (keeps long videos fast; same sound)
    s0 = max(0, int((i * CL - 0.8) * SR)); s1 = min(N, int(((i + 1) * CL + 0.8) * SR) + 1)
    tt = t[s0:s1]
    ch = CHORDS[i % 4]; e = (np.clip((tt - (i * CL - 0.8)) / 1.2, 0, 1) * np.clip((((i + 1) * CL + 0.8) - tt) / 1.6, 0, 1))
    for m in ch:
        f = note(m)
        for det, pan in ((-0.25, 0.3), (0.25, 0.7)):
            w = sum(a_ * np.sin(2 * np.pi * h_ * (f + det) * tt + rng.uniform(0, 6.28)) for h_, a_ in HARM)
            L[s0:s1] += w * e * (1 - pan) * 0.12; R[s0:s1] += w * e * pan * 0.12
    sub = np.sin(2 * np.pi * note(ch[0] - 12) * tt) * e * 0.22
    L[s0:s1] += sub; R[s0:s1] += sub
    i += 1

# --- pulse: soft plucked eighth notes from the chord, adds forward motion ---
step = 0.3
k = 0 if MOOD not in EXTRA else 10 ** 9
while k * step < DUR - 1:
    t0 = k * step; ch = CHORDS[int(t0 // CL) % 4]
    m = ch[(k * 3) % 4] + 12 + (12 if k % 8 == 5 else 0)
    n0 = int(t0 * SR); n1 = min(N, n0 + int(0.9 * SR)); tt = np.arange(n1 - n0) / SR
    pl = np.sin(2 * np.pi * note(m) * tt) * np.exp(-tt / 0.16) * (0.055 if k % 2 == 0 else 0.035)
    build = (0.5 + 0.5 * min(1.0, t0 / 12.0)) * (0.3 if CALM else 1.0)          # the pulse grows in over the first seconds
    pan = 0.35 + 0.3 * ((k * 5) % 7) / 6
    L[n0:n1] += pl * (1 - pan) * build * 2; R[n0:n1] += pl * pan * build * 2
    k += 1

# --- the extra moods ---
def add_note(t0, f, dur, amp, pan, kind):
    n0 = int(t0 * SR); n1 = min(N, n0 + int(dur * SR))
    if n1 <= n0:
        return
    tt = np.arange(n1 - n0) / SR
    if kind == "piano":     # struck string: bright attack, upper partials die away first, slightly stretched partials
        w = sum(a_ * np.exp(-tt * (0.7 + 0.8 * h_)) * np.sin(2 * np.pi * h_ * f * (1 + 0.0004 * h_ * h_) * tt)
                for h_, a_ in ((1, 1.0), (2, 0.45), (3, 0.22), (4, 0.11), (5, 0.05)))
    else:                   # bell: inharmonic partials with long ring
        w = (np.sin(2 * np.pi * f * tt) * np.exp(-tt / 2.8) + 0.45 * np.sin(2 * np.pi * 2.76 * f * tt) * np.exp(-tt / 1.3)
             + 0.2 * np.sin(2 * np.pi * 5.4 * f * tt) * np.exp(-tt / 0.6))
    w = w * (1 - np.exp(-tt / 0.004)) * np.clip((n1 - n0 - np.arange(n1 - n0)) / (0.05 * SR), 0, 1)
    L[n0:n1] += w * amp * (1 - pan); R[n0:n1] += w * amp * pan


def add_pad(t0, t1, notes, amp, harm, att=1.5, rel=2.0, trem=0.0):
    s0 = max(0, int((t0 - att) * SR)); s1 = min(N, int((t1 + rel) * SR))
    tt = t[s0:s1]
    e = np.clip((tt - (t0 - att)) / att, 0, 1) * np.clip(((t1 + rel) - tt) / rel, 0, 1)
    if trem:
        e = e * (1 + trem * np.sin(2 * np.pi * 0.13 * tt))
    for m in notes:
        f = note(m)
        for det, pan in ((-0.3, 0.3), (0.3, 0.7)):
            w = sum(a_ * np.sin(2 * np.pi * h_ * (f + det) * tt + rng.uniform(0, 6.28)) for h_, a_ in harm)
            L[s0:s1] += w * e * (1 - pan) * amp; R[s0:s1] += w * e * pan * amp


if MOOD == "piano":         # C major 7, A minor 7, F major 7, G: hopeful, gentle
    PCH = [(48, 55, 59, 64), (45, 52, 55, 60), (41, 48, 52, 57), (43, 50, 55, 59)]
    PL = 8.0
    i = 0
    while i * PL < DUR:
        ch = PCH[i % 4]
        add_pad(i * PL, (i + 1) * PL, (ch[0] - 12, ch[0], ch[2]), 0.05, ((1, 1.0), (2, 0.25)))
        add_note(i * PL, note(ch[0] - 12), 6.0, 0.10, 0.5, "piano")
        i += 1
    pat = (0, 1, 2, 3, 2, 1, 3, 2)
    k = 0
    while k * 0.5 < DUR - 1:
        t0 = k * 0.5; ch = PCH[int(t0 // PL) % 4]
        m = ch[pat[k % 8]] + 12
        add_note(t0, note(m), 3.0, (0.075 if k % 2 == 0 else 0.055) * (0.6 + 0.4 * min(1.0, t0 / 8.0)), 0.3 + 0.4 * ((k * 3) % 5) / 4, "piano")
        if k % 8 == 0:   # a high top note at the start of each bar
            add_note(t0 + 0.02, note(ch[3] + 24 if (k // 8) % 2 else ch[2] + 24), 4.0, 0.05, 0.6, "piano")
        k += 1
elif MOOD == "ambient":     # D sus2, B flat major 7, F add 9, C sus2: slow and spacious
    ACH = [(50, 57, 64, 69), (46, 53, 57, 62), (41, 48, 55, 57), (48, 55, 62, 64)]
    AL = 12.0
    i = 0
    while i * AL < DUR:
        add_pad(i * AL, (i + 1) * AL, ACH[i % 4], 0.11, ((1, 1.0), (2, 0.35), (3, 0.12)), att=3.0, rel=3.5, trem=0.15)
        i += 1
    dr = np.sin(2 * np.pi * note(38) * t) * (0.55 + 0.25 * np.sin(2 * np.pi * 0.05 * t)) * 0.16
    L += dr; R += dr
    bw, aw = butter(2, 700 / (SR / 2), "low")
    wind = lfilter(bw, aw, rng.normal(0, 1, N)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.031 * t) ** 2) * 0.10
    L += wind; R += np.roll(wind, int(0.02 * SR))
    PENTA = (62, 64, 69, 71, 74, 76, 81, 83)
    tb = 1.5
    while tb < DUR - 2:
        add_note(tb, note(PENTA[int(rng.integers(0, len(PENTA)))]), 5.0, float(rng.uniform(0.035, 0.065)), float(rng.uniform(0.2, 0.8)), "bell")
        tb += float(rng.uniform(2.2, 4.8))

if MOOD == "felt":
    # felt piano: slightly stretched partials, soft hammer, gentle decay; arpeggios at 66 bpm over a quiet pad
    def add(n0, sig, pan):
        n0 = max(0, n0); n1 = min(N, n0 + len(sig))
        if n1 > n0:
            L[n0:n1] += sig[: n1 - n0] * (1 - pan); R[n0:n1] += sig[: n1 - n0] * pan

    def soft_pad(chords, cl, harm, gain, xf=2.5, wobble=0.0):
        i = 0
        while i * cl < DUR:
            a0 = i * cl - xf / 2; a1 = (i + 1) * cl + xf / 2
            s0 = max(0, int(a0 * SR)); s1 = min(N, int(a1 * SR) + 1); tt = t[s0:s1]
            e = np.sin(np.clip((tt - a0) / xf, 0, 1) * np.clip((a1 - tt) / xf, 0, 1) * np.pi / 2) ** 2
            ch = chords[i % len(chords)]
            for v, m in enumerate(ch):
                f = note(m)
                for det, pan in ((-0.18, 0.25), (0.18, 0.75)):
                    ph = rng.uniform(0, 6.28); lfo = 1 + wobble * np.sin(2 * np.pi * (0.05 + 0.013 * v) * tt + ph)
                    w = sum(a_ * np.sin(2 * np.pi * h_ * (f + det) * tt + rng.uniform(0, 6.28)) for h_, a_ in harm)
                    L[s0:s1] += w * e * lfo * (1 - pan) * gain; R[s0:s1] += w * e * lfo * pan * gain
            sub = np.sin(2 * np.pi * note(ch[0] - 12) * tt) * e * gain * 1.4
            L[s0:s1] += sub; R[s0:s1] += sub
            i += 1

    def felt(m, dur, vel):
        f = note(m); n = int((dur + 0.6) * SR); tt = np.arange(n) / SR
        sig = np.zeros(n)
        for k in range(1, 9):
            fk = f * k * np.sqrt(1 + 0.0004 * k * k)
            if fk > 9000: break
            sig += (1 / k ** 1.6) * np.exp(-tt * (0.55 + 0.45 * k) * (1 + f / 900)) * np.sin(2 * np.pi * fk * tt)
        return sig * np.clip(tt / 0.006, 0, 1) * np.clip((dur + 0.6 - tt) / 0.6, 0, 1) * vel

    BEAT = 60 / 66; BAR = 4 * BEAT; FCL = 2 * BAR
    PROG = [[(41, 53, 57, 60), (40, 52, 55, 60), (38, 50, 53, 57), (34, 46, 50, 53)],    # F  C/E  Dm  Bb
            [(38, 50, 53, 57), (34, 46, 50, 53), (41, 53, 57, 60), (36, 48, 52, 55)]]    # Dm Bb   F   C
    PAT = [(0, 0, 0, 0.9), (1, 2, 12, 0.5), (1.5, 3, 12, 0.45), (2, 1, 12, 0.55), (3, 3, 12, 0.45), (3.5, 2, 24, 0.3)]
    soft_pad([c[1:] for c in PROG[0] + PROG[1]], FCL, ((1, 1.0), (2, 0.2)), 0.035, xf=3.0, wobble=0.15)
    c = 0
    while c * FCL < DUR - 1:
        ch = PROG[(c // 4) % 2][c % 4]
        for bar in range(2):
            for beat, idx, octv, vel in PAT:
                t0 = c * FCL + bar * BAR + beat * BEAT + rng.normal(0, 0.008)
                if t0 > DUR - 2: continue
                m = ch[idx] + octv if idx else ch[0]
                v = vel * (0.85 + 0.3 * rng.random()) * (0.8 if bar else 1.0)
                add(int(t0 * SR), felt(m, 2.4 if idx == 0 else 1.6, v) * 0.11, 0.5 + (m - 60) / 60)
        c += 1

# --- simple echo/reverb ---
ECHO = ((0.41, 0.42), (0.67, 0.32), (1.03, 0.24), (1.51, 0.15)) if CALM else ((0.31, 0.32), (0.47, 0.22), (0.73, 0.14))
if MOOD == "felt":
    ECHO = ((0.23, 0.30), (0.53, 0.22), (0.89, 0.15), (1.37, 0.09))
for d_s, g in ECHO:
    d = int(d_s * SR)
    L[d:] += g * R[:-d]; R[d:] += g * L[:-d]

# --- impact at the key moment: noise riser, then a low boom ---
if boom_t is not None:
    b, a = butter(2, 1800 / (SR / 2), "low")
    r0 = max(0, int((boom_t - 1.6) * SR)); r1 = int(boom_t * SR)
    ris = lfilter(b, a, rng.normal(0, 1, r1 - r0)) * np.linspace(0, 1, r1 - r0) ** 2 * 0.5
    L[r0:r1] += ris; R[r0:r1] += ris
    n1 = min(N, r1 + int(4 * SR)); tt = np.arange(n1 - r1) / SR
    boom = np.sin(2 * np.pi * (38 * tt + 22 * 0.35 * (1 - np.exp(-tt / 0.35)))) * np.exp(-tt / 1.1) * 0.9
    crack = lfilter(b, a, rng.normal(0, 1, n1 - r1)) * np.exp(-tt / 0.25) * 0.5
    L[r1:n1] += boom + crack; R[r1:n1] += boom + crack

music = np.stack([L, R], 1)
if MOOD == "felt":   # slow breathing over minutes so long videos do not sit at one level, and a lift at the close
    arc = (0.85 + 0.15 * np.sin(2 * np.pi * t / 75.0)) * np.interp(t, [0, 20, max(21, DUR - 25), DUR], [0.8, 1.0, 1.0, 1.15])
    music *= arc[:, None]
elif ORGAN or MOOD in EXTRA:   # swell toward the key moment, settle, then build to the close
    bt = boom_t if boom_t is not None else DUR * 0.2
    arc = np.interp(t, [0, bt, bt + 6, DUR - 3, DUR], [0.55, 1.0, 0.6, 1.0, 1.0])
    music *= arc[:, None]
music *= (0.20 if (ORGAN or MOOD in EXTRA) else 0.30) / np.max(np.abs(music))
music *= {"piano": 3.6, "ambient": 1.65}.get(MOOD, 1.0)   # peaky moods: match the organ's loudness, not its peak
music *= (np.clip(t / 1.0, 0, 1) * np.clip((DUR - t) / 2.0, 0, 1))[:, None]

# --- narration, with the music ducked underneath it ---
voice = np.zeros(N); duck = np.ones(N)
for j, f in enumerate(sorted(glob.glob(f"{ndir}/line_*.wav"))):
    s, sr = sf.read(f)
    s = resample_poly(s, SR, sr) if sr != SR else s
    n0 = int(kn["starts"][j] * SR); n1 = min(N, n0 + len(s))
    voice[n0:n1] += s[: n1 - n0]
    loud = np.where(np.abs(s) > 0.01)[0]
    if len(loud) == 0:
        continue                                        # a line that is only a stop: no ducking at all
    if len(s) - loud[-1] > 2 * SR:                      # a long stop at the end = a music-only pause:
        v1 = min(N, n0 + loud[-1] + 6000)               # duck only the spoken part, then let the music rise
        duck[max(0, n0 - 4000): v1] = 0.55              # back over about 1.5 s
        r1 = min(N, v1 + int(1.5 * SR))
        duck[v1:r1] = np.minimum(duck[v1:r1], 0.55 + 0.45 * np.sin(np.linspace(0, np.pi / 2, r1 - v1)) ** 2)
        continue
    duck[max(0, n0 - 4000): n1 + 6000] = 0.55
sm = int(0.15 * SR); duck = np.convolve(duck, np.ones(sm) / sm, "same")
voice *= 0.89 / np.max(np.abs(voice))
mix = music * duck[:, None] + voice[:, None]
mix = np.tanh(mix * 1.1) / np.tanh(1.1)
sf.write(outp, mix * 0.97, SR)
print("wrote", outp, round(DUR, 2), "s; peak", round(float(np.max(np.abs(mix))), 3))
