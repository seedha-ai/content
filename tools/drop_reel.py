"""FREE FOR STUDENTS drop reels (v13, 2 Jan 2027 plan).

Why: after 3 weeks of demo reels (median reach 12, 0 follows), the reels that reached the most people were
free resources with a deadline (31 Dec 'Free IIT courses' 124, 29 Dec 'Scholarship' 88). This format puts the
official page's key facts (what, free, last date) on screen at frame 0, then who can apply, how to apply, and a
share + follow ask. Hinglish voice, Roman Hinglish karaoke captions, series chip.

Spec: hook, series, site, title, rows [[label, value, hot?]x3-4], s1_head, s1 [3 lines], s2_head, s2 [3 lines],
cta, follow, caps[4], voice {dir,id,durations}.
Usage: python3 drop_reel.py spec.json out.mp4   |   python3 drop_reel.py spec.json qa_prefix 0,1,3,6,9.5
"""
import sys, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fast_reel import W, H, FPS, INK, HALDI, CHALK, MUTE, GREEN, BOLD, REG, wrap, fit, ease, pop, mix_voice
from demo_reel import caption

CARD, CARD2 = (34, 34, 98), (48, 48, 120)
X0, X1, Y0, Y1 = 60, W - 60, 660, 1500


def chrome(d, spec):
    d.rectangle([0, 0, W, 14], fill=HALDI)
    d.text((W // 2, 62), "@seedha.ai", font=BOLD(32), fill=MUTE, anchor="mm")
    f = BOLD(40); tw = d.textlength(spec["series"], font=f)
    d.rounded_rectangle([W // 2 - tw / 2 - 36, 100, W // 2 + tw / 2 + 36, 164], 32, outline=HALDI, width=4)
    d.text((W // 2, 132), spec["series"], font=f, fill=HALDI, anchor="mm")


def top(d, text, start=104, y0=200, y1=620, color=CHALK):
    paras = text.split("\n")
    f, _, s = fit(d, max(paras, key=len), W - 140, (y1 - y0) / len(paras), start=start, minsize=60)
    ls = [l for p in paras for l in wrap(d, p, f, W - 140)]
    y = y0 + (y1 - y0 - len(ls) * s * 1.06) / 2
    for l in ls:
        d.text((W // 2, y), l, font=f, fill=color, anchor="ma"); y += s * 1.06


def page_card(d, spec, t, t0):
    """browser-style card of the official page with the key facts."""
    d.rounded_rectangle([X0, Y0, X1, Y1], 44, fill=CARD)
    d.rounded_rectangle([X0, Y0, X1, Y0 + 100], 44, fill=CARD2); d.rectangle([X0, Y0 + 60, X1, Y0 + 100], fill=CARD2)
    d.rounded_rectangle([X0 + 30, Y0 + 24, X1 - 30, Y0 + 78], 27, fill=INK)
    d.ellipse([X0 + 52, Y0 + 40, X0 + 74, Y0 + 62], fill=GREEN)
    d.text((X0 + 92, Y0 + 51), spec["site"], font=REG(34), fill=CHALK, anchor="lm")
    f, ls, s = fit(d, spec["title"], X1 - X0 - 240, 150, start=58, minsize=40, lh=1.1)
    y = Y0 + 140
    for l in ls:
        d.text((X0 + 44, y), l, font=f, fill=CHALK); y += s * 1.1
    # FREE badge
    sc = pop(t0, t, 0.22) if t0 is not None else 1
    if sc > 0:
        bf = BOLD(int(50 * sc)); bw = d.textlength("FREE", font=bf)
        d.rounded_rectangle([X1 - 44 - bw - 48, Y0 + 132, X1 - 44, Y0 + 132 + 84 * sc], 20, fill=GREEN)
        d.text((X1 - 44 - (bw + 48) / 2, Y0 + 132 + 42 * sc), "FREE", font=bf, fill=CHALK, anchor="mm")
    y = max(y, Y0 + 250) + 20
    rh = (Y1 - 40 - y) / len(spec["rows"])
    for i, r in enumerate(spec["rows"]):
        lab, val = r[0], r[1]; hot = len(r) > 2 and r[2]
        a = y + i * rh
        if hot:
            d.rounded_rectangle([X0 + 24, a + 8, X1 - 24, a + rh - 8], 22, fill=HALDI)
        d.line([X0 + 44, a, X1 - 44, a], fill=(70, 70, 140), width=2) if i and not hot else None
        lf = REG(36); vf, vls, vs = fit(d, val, X1 - X0 - 120, rh - 70, start=54, minsize=36, lh=1.1)
        d.text((X0 + 48, a + 22), lab, font=lf, fill=INK if hot else MUTE)
        yy = a + 70
        for l in vls:
            d.text((X0 + 48, yy), l, font=vf, fill=INK if hot else CHALK); yy += vs * 1.1


def list_card(d, head, lines, t, t0, seg, numbered):
    d.rounded_rectangle([X0, Y0, X1, Y1], 44, fill=CARD)
    n = len(lines); gap = (Y1 - Y0 - 100) / n
    for i, l in enumerate(lines):
        st = t0 + 0.1 + i * max(0.35, seg * 0.5 / n)
        sc = pop(st, t, 0.2)
        if sc <= 0: continue
        a = Y0 + 60 + i * gap + gap / 2 - 50
        cx, cy = X0 + 86, a + 50
        d.ellipse([cx - 38 * sc, cy - 38 * sc, cx + 38 * sc, cy + 38 * sc], fill=HALDI)
        if numbered:
            d.text((cx, cy), str(i + 1), font=BOLD(int(44 * sc)), fill=INK, anchor="mm")
        else:
            d.line([cx - 16, cy + 2, cx - 4, cy + 14, cx + 18, cy - 12], fill=INK, width=8, joint="curve")
        f, ls, s = fit(d, l, X1 - X0 - 220, gap - 30, start=54, minsize=38, lh=1.15)
        yy = a + 50 - len(ls) * s * 1.15 / 2
        for ll in ls:
            d.text((X0 + 152, yy), ll, font=f, fill=CHALK); yy += s * 1.15


def build(spec):
    v = spec.get("voice"); dur = v["durations"] if v else [2.2, 3.5, 3.0, 2.6]
    seg = [max(1.6, dur[0] + 0.35), dur[1] + 0.45, dur[2] + 0.45, dur[3] + 0.9]
    cuts = list(np.cumsum(seg)[:-1]); D = float(sum(seg))
    starts = [0.0] + cuts

    def frame(t):
        im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im)
        chrome(d, spec)
        k = sum(1 for c in cuts if t >= c); t0 = starts[k]
        if k == 0:
            top(d, spec["hook"], start=spec.get("hook_size", 108), color=CHALK)
            page_card(d, spec, t, None)  # full facts at frame 0
        elif k == 1:
            top(d, spec["s1_head"], start=96, color=HALDI)
            list_card(d, spec["s1_head"], spec["s1"], t, t0, seg[1], False)
        elif k == 2:
            top(d, spec["s2_head"], start=96, color=HALDI)
            list_card(d, spec["s2_head"], spec["s2"], t, t0, seg[2], True)
        else:
            top(d, spec["cta"], start=96, color=CHALK)
            page_card(d, spec, t, t0)
            f = BOLD(44); tw = d.textlength(spec["follow"], font=f)
            sc = ease((t - t0 - 0.3) / 0.3)
            if sc > 0:
                d.rounded_rectangle([W / 2 - tw / 2 - 40, 1520, W / 2 + tw / 2 + 40, 1600], 40, fill=HALDI)
                d.text((W // 2, 1560), spec["follow"], font=f, fill=INK, anchor="mm")
        if k < 3:
            cap = spec["caps"][k]; frac = (t - t0) / max(0.5, dur[k])
            caption(d, cap, min(1, frac))
        else:
            caption_y_shift = 0
            d2 = d; cap = spec["caps"][3]
            f, ls, s = fit(d2, cap, W - 120, 160, start=50, minsize=38, lh=1.2)
            y = 1660
            for l in ls:
                d2.text((W // 2, y), l, font=f, fill=CHALK, anchor="ma"); y += s * 1.2
        return im

    return frame, D, cuts


def render(spec, out):
    frame, D, cuts = build(spec)
    wav = out[:-4] + ".wav"
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run(["python3", os.path.join(here, "music.py"), wav, f"{D:.2f}", str(spec.get("bpm", 112)),
                    str(spec.get("tr", 0)), ",".join(f"{c:.3f}" for c in cuts)], check=True)
    if spec.get("voice"):
        mix_voice(wav, spec["voice"], [0.0] + cuts)
    tmp = out[:-4] + ".part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    for i in range(int(D * FPS)):
        p.stdin.write(np.asarray(frame(i / FPS)).tobytes())
    p.stdin.close(); p.wait(); os.remove(wav)
    if p.returncode == 0: os.replace(tmp, out)
    return D


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    if len(sys.argv) > 3:
        frame, D, _ = build(spec)
        for t in sys.argv[3].split(","):
            frame(min(float(t), D - 0.05)).save(f"{sys.argv[2]}_{t}.png")
        print("D", round(D, 2))
    else:
        print("D", round(render(spec, sys.argv[2]), 2))
