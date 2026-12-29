"""Real demo reels (v6: series chip + hook_size, 12 Dec takeover plan; v9: "open": "split").

Why: fast_reel text cards held ~93% skip. This format shows the real AI answer on screen from frame 0,
then the weak prompt vs the strong prompt inside a phone-style chat, with Hinglish voice and live captions.

Sections (lengths follow the voice lines):
  0 hook : hook text on top, phone already shows the strong answer (the payoff) with a RESULT chip
  1 bad  : "Most people type" + weak prompt + bland answer + stamp
  2 good : "Type this" + strong prompt typed + answer revealed line by line
  3 cta  : CTA on top, phone keeps the answer
  v10 "follow": end-card follow line; "cta" can carry the next episode ("Kal 9:30 PM: ...").
  v9 "open": "split": frame 0 shows the weak answer (red WEAK tag) above the strong answer (green STRONG tag),
  a before vs after inside 1 phone, instead of prompt + answer.
Captions: spec["caps"][i] (Roman Hinglish) for voice line i, words light up as the line plays.
Usage: python3 demo_reel.py spec.json out.mp4
"""
import sys, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fast_reel import (W, H, FPS, INK, HALDI, CHALK, MUTE, RED, GREEN, BUB, BOLD, REG,
                       wrap, fit, ease, pop, stamp, pill, typed, mix_voice)

CARD = (34, 34, 98)
CARD2 = (48, 48, 120)
PX0, PX1, PY0, PY1 = 60, W - 60, 640, 1520


def top_text(d, text, y0=210, y1=600, color=CHALK, start=110):
    f, ls, s = fit(d, text, W - 140, y1 - y0, start=start, minsize=56)
    y = y0 + (y1 - y0 - len(ls) * s * 1.05) / 2
    for l in ls:
        d.text((W // 2, y), l, font=f, fill=color, anchor="ma"); y += s * 1.05
    return y


def phone(d, title="AI chat"):
    d.rounded_rectangle([PX0, PY0, PX1, PY1], 48, fill=CARD)
    d.rounded_rectangle([PX0, PY0, PX1, PY0 + 96], 48, fill=CARD2)
    d.rectangle([PX0, PY0 + 60, PX1, PY0 + 96], fill=CARD2)
    d.ellipse([PX0 + 36, PY0 + 30, PX0 + 72, PY0 + 66], fill=HALDI)
    d.text((PX0 + 96, PY0 + 48), title, font=BOLD(38), fill=CHALK, anchor="lm")


def msg(d, y, text, font, mine, upto=None, maxh=None, accent=False):
    """chat bubble inside the phone; mine = right/white, else left/indigo. upto = lines to show."""
    w = PX1 - PX0 - 140
    pad = 30; fs = font.size; lh = 1.28
    ls = [l for para in text.split("\n") for l in (wrap(d, para, font, w - 2 * pad) or [" "])] or [" "]
    if upto is not None: ls = ls[:max(1, upto)]
    h = int(len(ls) * fs * lh + 2 * pad)
    if maxh and h > maxh:
        n = max(1, int((maxh - 2 * pad) / (fs * lh))); ls = ls[:n]; h = int(n * fs * lh + 2 * pad)
    bw = min(w, int(max(d.textlength(l, font=font) for l in ls) + 2 * pad + 8))
    x = PX1 - 40 - bw if mine else PX0 + 40
    fill, fg = (BUB, INK) if mine else ((58, 58, 136), CHALK)
    d.rounded_rectangle([x, y, x + bw, y + h], 30, fill=fill)
    if accent:
        d.rounded_rectangle([x, y, x + 14, y + h], 7, fill=HALDI)
    yy = y + pad
    for l in ls:
        d.text((x + pad + (8 if accent else 0), yy), l, font=font, fill=fg); yy += fs * lh
    return h


def lines_of(d, text, font):
    return sum(len(wrap(d, p, font, PX1 - PX0 - 140 - 60)) or 1 for p in text.split("\n"))


def circle_line(d, y, text, font, i):
    """ring around paragraph i of the reply bubble drawn at y."""
    paras = text.split("\n"); wmax = PX1 - PX0 - 200
    rows = [wrap(d, p, font, wmax) or [" "] for p in paras]
    top = y + 30 + sum(len(r) for r in rows[:i]) * font.size * 1.28
    bot = top + len(rows[i]) * font.size * 1.28
    right = PX0 + 78 + max(d.textlength(l, font=font) for l in rows[i])
    d.rounded_rectangle([PX0 + 52, top - 8, min(PX1 - 14, right + 28), bot + 2], 36, outline=RED, width=10)


def caption(d, text, frac):
    """karaoke caption in the band under the phone."""
    if not text: return
    f, ls, s = fit(d, text, W - 120, 250, start=58, minsize=40, lh=1.2)
    words = text.split(); lit = int(round(frac * len(words) + 0.5))
    y = 1560 + (300 - len(ls) * s * 1.2) / 2; k = 0
    for l in ls:
        lw = l.split(); x = (W - d.textlength(l, font=f)) / 2
        for w in lw:
            d.text((x, y), w, font=f, fill=HALDI if k < lit else CHALK)
            x += d.textlength(w + " ", font=f); k += 1
        y += s * 1.2


def build(spec):
    v = spec.get("voice"); dur = v["durations"] if v else [1.8, 2.6, 3.2, 1.6]
    caps = spec.get("caps", ["", "", "", ""])
    T0 = 0.0
    T1 = T0 + max(1.8, dur[0] + 0.25)
    T2 = T1 + max(2.4, dur[1] + 0.3)
    T3 = T2 + max(3.4, dur[2] + 0.4)
    D = T3 + max(1.6, dur[3] + 0.35)
    starts = [T0, T1, T2, T3]
    fP = BOLD(40)
    # auto-fit: biggest reply font (56 down to 34) whose full answer fits under the prompt bubble
    _d = ImageDraw.Draw(Image.new("RGB", (W, H)))
    _ph = msg(_d, PY0 + 130, spec["good_prompt"], fP, True, maxh=300)
    _room = PY1 - (PY0 + 130 + _ph + 26) - 30
    for _s in range(56, 33, -2):
        fA = BOLD(_s)
        if lines_of(_d, spec["good_reply"], fA) * _s * 1.28 + 60 <= _room:
            break
    # split opening: weak reply on top, strong reply below; biggest font that fits
    fB = REG(40)
    _sy = PY0 + 120 + 64 + msg(_d, PY0 + 184, spec["bad_reply"], fB, False, maxh=230) + 34 + 64
    for _s2 in range(56, 33, -2):
        fS = BOLD(_s2)
        if lines_of(_d, spec["good_reply"], fS) * _s2 * 1.28 + 60 <= PY1 - _sy - 30:
            break

    def tag(d, x, y, text, col):
        w = d.textlength(text, font=BOLD(32)) + 44
        d.rounded_rectangle([x, y, x + w, y + 50], 25, fill=col)
        d.text((x + w / 2, y + 25), text, font=BOLD(32), fill=CHALK, anchor="mm")

    def split_open(d):
        phone(d, "Same question")
        y = PY0 + 120
        tag(d, PX0 + 40, y, "WEAK", RED); y += 64
        h = msg(d, y, spec["bad_reply"], fB, False, maxh=230)
        d.line([PX0 + 50, y + h / 2, PX1 - 60, y + h / 2], fill=RED, width=6)  # struck out
        y += h + 34
        tag(d, PX0 + 40, y, "STRONG", GREEN); y += 64
        msg(d, y, spec["good_reply"], fS, False, maxh=PY1 - y - 30, accent=True)

    def frame(t):
        im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 12], fill=HALDI)
        if spec.get("series"):
            d.text((W // 2, 62), "@seedha.ai", font=BOLD(32), fill=MUTE, anchor="mm")
            fs = BOLD(40); tw = d.textlength(spec["series"], font=fs); pw = tw + 72
            d.rounded_rectangle([W // 2 - pw / 2, 100, W // 2 + pw / 2, 164], 32, outline=HALDI, width=4)
            d.text((W // 2, 132), spec["series"], font=fs, fill=HALDI, anchor="mm")
        else:
            d.text((W // 2, 120), "@seedha.ai", font=BOLD(36), fill=MUTE, anchor="mm")
        sec = 0 if t < T1 else 1 if t < T2 else 2 if t < T3 else 3
        st = starts[sec]; nxt = [T1, T2, T3, D][sec]
        if sec == 0:
            top_text(d, spec["hook"], start=spec.get("hook_size", 104))
            bw = int((W - 280) * ease(t / 1.0)); d.rectangle([140, 612, 140 + bw, 622], fill=HALDI)
            if spec.get("open") == "split":
                split_open(d)
            else:
                phone(d)
                y = PY0 + 130
                y += msg(d, y, spec["good_prompt"], fP, True, maxh=300) + 26
                msg(d, y, spec["good_reply"], fA, False, maxh=PY1 - y - 30, accent=True)
            if spec.get("circle") is not None and spec.get("open") != "split":  # red ring on the payoff line
                circle_line(d, y, spec["good_reply"], fA, spec["circle"])
            if spec.get("open") != "split":
                d.rounded_rectangle([PX1 - 230, PY0 + 22, PX1 - 30, PY0 + 74], 26, fill=GREEN)
                d.text((PX1 - 130, PY0 + 48), "RESULT", font=BOLD(32), fill=CHALK, anchor="mm")
        elif sec == 1:
            pill(d, "What most people type", RED, 300, mark="x")
            top_text(d, "", 0, 0)
            phone(d)
            txt, cur = typed(spec["bad_prompt"], st + 0.05, t, 30)
            y = PY0 + 130
            y += msg(d, y, (txt + ("|" if cur else "")) or " ", BOLD(56), True) + 30
            tr = st + 0.2 + len(spec["bad_prompt"]) / 30
            if t > tr:
                msg(d, y, spec["bad_reply"], REG(44), False, maxh=PY1 - y - 30)
            stamp(d, spec.get("bad_stamp", "Boring."), RED, W // 2, PY1 - 150, pop(tr + 0.5, t))
        elif sec == 2:
            pill(d, "Type this instead", GREEN, 300, mark="tick")
            phone(d)
            cps = max(60, len(spec["good_prompt"]) / 1.1)
            txt, cur = typed(spec["good_prompt"], st + 0.05, t, cps)
            y = PY0 + 130
            y += msg(d, y, (txt + ("|" if cur else "")) or " ", fP, True, maxh=300) + 26
            tr = st + 0.1 + len(spec["good_prompt"]) / cps
            if t > tr:
                n = lines_of(d, spec["good_reply"], fA)
                shown = 1 + int((t - tr) / max(0.12, (nxt - tr - 0.6) / max(1, n)))
                msg(d, y, spec["good_reply"], fA, False, upto=shown, maxh=PY1 - y - 30, accent=True)
        else:
            top_text(d, spec.get("cta", "Save karo. Dost ko bhejo."), 180, 520, start=96)
            sc = pop(st + 0.25, t)
            if sc:
                d.text((W // 2, 585), spec.get("follow", "Follow for 1 AI trick daily"), font=BOLD(int(54 * min(1, sc))), fill=HALDI, anchor="mm")
            phone(d)
            y = PY0 + 130
            y += msg(d, y, spec["good_prompt"], fP, True, maxh=300) + 26
            msg(d, y, spec["good_reply"], fA, False, maxh=PY1 - y - 30, accent=True)
        vd = dur[sec] if sec < len(dur) else 1
        caption(d, caps[sec] if sec < len(caps) else "", min(1, max(0, (t - st - 0.05) / max(0.3, vd))))
        if sec == 0 and t < 1.0:  # push-in so frame 0 moves
            z = 1.06 - 0.06 * ease(t / 1.0); zw, zh = int(W * z), int(H * z)
            im = im.resize((zw, zh)).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
        return im

    return frame, D, [T1, T2, T3]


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
    if len(sys.argv) > 3:  # still frames for QA: demo_reel.py spec.json out_prefix t1,t2,...
        frame, D, _ = build(spec)
        for t in sys.argv[3].split(","):
            frame(min(float(t), D - 0.05)).save(f"{sys.argv[2]}_{t}.png")
        print("D", round(D, 2))
    else:
        print(sys.argv[2], f"{render(spec, sys.argv[2]):.1f}s")
