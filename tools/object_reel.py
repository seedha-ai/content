"""Object-open reels (v7, 20 Dec plan).

Why: demo_reel v6 cut skip from ~95% to ~84% (13 to 19 Dec) but watch stayed ~1.6 s and reach low.
Every top AI page opens on a face or a real object. No face allowed here, so frame 0 is a real-looking
phone (bezel, glass, shadow, tilt) showing the finished AI answer, with a finger tap on the key line.
The phone then fills the screen and the rest plays as a screen recording of a chat app.

Sections (lengths follow the 4 voice lines, same as demo_reel):
  0 hook : hook on top, tilted phone object showing the strong answer + tap on line spec["tap"]
  1 bad  : full-screen chat, weak prompt typed in the composer, sent, bland reply, stamp
  2 good : strong prompt typed and sent, answer streams in line by line
  3 cta  : CTA overlay, answer stays, follow line
Spec: same keys as demo_reel (series, hook, bad_prompt, bad_reply, bad_stamp, good_prompt, good_reply,
cta, caps[4], voice, hook_size) plus optional "tap" (index of the reply line to tap, default 0).
Usage: python3 object_reel.py spec.json out.mp4      |  stills: object_reel.py spec.json prefix 0,1,3
"""
import sys, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fast_reel import (W, H, FPS, INK, HALDI, CHALK, MUTE, RED, GREEN, BUB, BOLD, REG,
                       wrap, fit, ease, pop, stamp, typed, mix_voice)

APPBAR = (30, 30, 88)
AIB = (44, 44, 116)
COMP = (36, 36, 102)
DEEP = (12, 12, 44)
BEZEL = (10, 10, 16)
SX0, SX1 = 48, W - 48           # chat column inside the screen
CHAT_Y0 = 236                   # first bubble under the app bar
COMP_Y0, COMP_Y1 = 1700, 1812   # composer bar
CAP_Y0, CAP_Y1 = 1440, 1660     # caption band (full-screen sections)


# ---------- the phone screen (1080 x 1920) ----------
def status_bar(d):
    d.text((70, 52), "9:41", font=BOLD(40), fill=CHALK, anchor="lm")
    x = W - 70  # battery
    d.rounded_rectangle([x - 64, 36, x, 68], 8, outline=CHALK, width=3)
    d.rectangle([x - 60, 40, x - 18, 64], fill=CHALK); d.rectangle([x + 3, 46, x + 7, 58], fill=CHALK)
    for i in range(4):  # signal
        h = 10 + i * 7; bx = x - 150 + i * 14
        d.rectangle([bx, 66 - h, bx + 9, 66], fill=CHALK)


def app_bar(d, title):
    d.rectangle([0, 96, W, 200], fill=APPBAR)
    d.line([70, 148, 92, 126], fill=CHALK, width=7); d.line([70, 148, 92, 170], fill=CHALK, width=7)
    d.ellipse([124, 122, 176, 174], fill=HALDI)
    d.text((152, 148), "AI", font=BOLD(26), fill=INK, anchor="mm")
    f = BOLD(40) if d.textlength(title, font=BOLD(40)) < W - 340 else BOLD(32)
    d.text((200, 148), title, font=f, fill=CHALK, anchor="lm")
    d.line([0, 200, W, 200], fill=(52, 52, 128), width=2)


def bubble_lines(d, text, font, w):
    return [l for para in text.split("\n") for l in (wrap(d, para, font, w) or [" "])] or [" "]


def bubble(d, y, text, font, mine, upto=None, maxh=None, accent=False):
    pad = 32; lh = 1.3; fs = font.size; w = SX1 - SX0 - (120 if mine else 30)
    ls = bubble_lines(d, text, font, w - 2 * pad)
    if upto is not None: ls = ls[:max(1, upto)]
    h = int(len(ls) * fs * lh + 2 * pad)
    if maxh and h > maxh:
        n = max(1, int((maxh - 2 * pad) / (fs * lh))); ls = ls[:n]; h = int(n * fs * lh + 2 * pad)
    bw = min(w, int(max(d.textlength(l, font=font) for l in ls) + 2 * pad + (14 if accent else 0)))
    x = SX1 - bw if mine else SX0
    fill, fg = (BUB, INK) if mine else (AIB, CHALK)
    d.rounded_rectangle([x, y, x + bw, y + h], 34, fill=fill)
    if accent: d.rounded_rectangle([x, y, x + 14, y + h], 7, fill=HALDI)
    yy = y + pad
    rows = []
    for l in ls:
        d.text((x + pad + (14 if accent else 0), yy), l, font=font, fill=fg); rows.append((yy, l)); yy += fs * lh
    return h, x, rows


def composer(d, text, cursor, active):
    d.rounded_rectangle([SX0, COMP_Y0, SX1 - 130, COMP_Y1], 56, fill=COMP, outline=(70, 70, 150) if active else None, width=3)
    f = BOLD(40)
    if text:
        ls = wrap(d, text, f, SX1 - SX0 - 230) or [" "]
        show = ls[-1] + ("|" if cursor else "")
        d.text((SX0 + 44, (COMP_Y0 + COMP_Y1) // 2), show, font=f, fill=CHALK, anchor="lm")
    else:
        d.text((SX0 + 44, (COMP_Y0 + COMP_Y1) // 2), "Message", font=REG(40), fill=MUTE, anchor="lm")
    cx = SX1 - 56; cy = (COMP_Y0 + COMP_Y1) // 2
    d.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=HALDI if text else (60, 60, 130))
    d.line([cx, cy + 22, cx, cy - 22], fill=INK, width=8); d.line([cx - 18, cy - 4, cx, cy - 22, cx + 18, cy - 4], fill=INK, width=8)


AIW = SX1 - SX0 - 30 - 64 - 14   # text width inside an AI bubble


def reply_font(d, spec, top, big=60):
    room = COMP_Y0 - 40 - top; paras = spec["good_reply"].split("\n")
    for s in range(big, 51, -2):   # biggest size where no line wraps
        f = BOLD(s)
        if len(bubble_lines(d, spec["good_reply"], f, AIW)) == len(paras) and len(paras) * s * 1.3 + 64 <= room:
            return f
    for s in range(min(big, 60), 35, -2):
        f = BOLD(s)
        if len(bubble_lines(d, spec["good_reply"], f, AIW)) * s * 1.3 + 64 <= room:
            return f
    return BOLD(36)


def tap(d, x, y, k):
    """finger tap ripple: k in 0..1 loops."""
    r = 46 + 70 * k
    a = int(220 * (1 - k))
    d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, a), width=8)
    d.ellipse([x - 40, y - 40, x + 40, y + 40], fill=(255, 255, 255, 140))


def answer_screen(spec, fP, tap_k=None, upto=None, big=60):
    """chat screen with strong prompt + full answer (RGBA so taps blend)."""
    im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im, "RGBA")
    status_bar(d); app_bar(d, spec.get("series") or "AI chat")
    y = CHAT_Y0
    h, _, _ = bubble(d, y, spec["good_prompt"], fP, True, maxh=330); y += h + 28
    fA = reply_font(d, spec, y, big)
    _, bx, rows = bubble(d, y, spec["good_reply"], fA, False, upto=upto, maxh=COMP_Y0 - 40 - y, accent=True)
    composer(d, "", False, False)
    if tap_k is not None and rows:
        paras = spec["good_reply"].split("\n"); p = min(spec.get("tap", 0), len(paras) - 1)
        wmax = AIW
        last = sum(len(wrap(d, q, fA, wmax) or [" "]) for q in paras[:p + 1]) - 1
        first = sum(len(wrap(d, q, fA, wmax) or [" "]) for q in paras[:p])
        if tap_k is not None:  # selection highlight on the tapped line, like a real long-press
            for ry_, l_ in rows[first:last + 1]:
                d.rounded_rectangle([bx + 36, ry_ - 6, bx + 60 + d.textlength(l_, font=fA), ry_ + fA.size * 1.22], 10, fill=(245, 184, 0, 70))
        ry, l = rows[min(last, len(rows) - 1)]
        tx = min(SX1 - 70, int(bx + 46 + d.textlength(l, font=fA) + 40))
        tap(d, tx, int(ry + fA.size * 0.62), tap_k)
    return im, d


# ---------- the phone object (section 0) ----------
def solve_persp(src, dst):
    """coeffs for PIL PERSPECTIVE mapping dst (output) points to src (input) points."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return np.linalg.solve(np.array(A, float), np.array(b, float)).tolist()


def phone_object(screen, t):
    """bezel + glass around the screen, tilted in 3D, sways slowly; returns (rgba layer, quad)."""
    B = 34; pw, ph = W + 2 * B, H + 2 * B
    ph_im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); pd = ImageDraw.Draw(ph_im)
    pd.rounded_rectangle([0, 0, pw - 1, ph - 1], 120, fill=BEZEL + (255,))
    pd.rounded_rectangle([5, 5, pw - 6, ph - 6], 116, outline=(70, 70, 90, 255), width=4)  # metal edge
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], 92, fill=255)
    ph_im.paste(screen.convert("RGBA"), (B, B), mask)  # screen is RGB, so taps/highlights are already blended
    pd.rounded_rectangle([pw // 2 - 130, B + 22, pw // 2 + 130, B + 92], 35, fill=(0, 0, 0, 255))  # camera pill
    glare = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); gd = ImageDraw.Draw(glare)
    gd.polygon([(0, 0), (pw * 0.55, 0), (0, ph * 0.38)], fill=(255, 255, 255, 22))
    ph_im = Image.alpha_composite(ph_im, glare)
    # target quad: phone ~60% width, tilt eases from 1 to 0.35 over the hook, plus a slow sway
    s = 0.80; cw, chh = pw * s, ph * s; cx, cy = W / 2, 470 + chh / 2
    k = 0.8 - 0.5 * ease(t / 1.6)
    sway = 0.5 * np.sin(t * 2.2)
    tl = (cx - cw / 2 + 40 * k, cy - chh / 2 + 30 * k + sway * 6)
    tr = (cx + cw / 2 - 10 * k, cy - chh / 2 - 10 * k)
    br = (cx + cw / 2 + 20 * k, cy + chh / 2 + 10 * k)
    bl = (cx - cw / 2 - 30 * k, cy + chh / 2 - 30 * k - sway * 6)
    quad = [tl, tr, br, bl]
    co = solve_persp([(0, 0), (pw, 0), (pw, ph), (0, ph)], quad)
    layer = ph_im.transform((W, H), Image.PERSPECTIVE, co, Image.BICUBIC)
    return layer, quad


def backdrop():
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - 1100) / H) ** 2)
    g = np.clip(1 - r * 1.25, 0, 1)[..., None]
    base = np.array(DEEP, float) * (1 - g) + np.array((40, 40, 120), float) * g
    rng = np.random.default_rng(7); base += rng.normal(0, 2.2, base.shape)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


BACK = None


def hook_frame(spec, t, fP):
    global BACK
    if BACK is None: BACK = backdrop()
    im = BACK.copy().convert("RGBA")
    scr, _ = answer_screen(spec, fP, tap_k=((t * 1.1) % 1.0) if t > 0.35 else None, big=80)
    layer, quad = phone_object(scr, t)
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).polygon([(x + 40, y + 60) for x, y in quad], fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(46))
    im = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), im, sh)
    im = Image.alpha_composite(im, layer)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 12], fill=HALDI)
    d.text((W // 2, 64), "@seedha.ai", font=BOLD(32), fill=MUTE, anchor="mm")
    f, ls, s = fit(d, spec["hook"], W - 140, 290, start=spec.get("hook_size", 112), minsize=60)
    y = 100 + (290 - len(ls) * s * 1.05) / 2
    for l in ls:
        d.text((W // 2 + 3, y + 4), l, font=f, fill=(0, 0, 0), anchor="ma")
        d.text((W // 2, y), l, font=f, fill=CHALK, anchor="ma"); y += s * 1.05
    bw = int((W - 300) * ease(t / 0.8)); d.rectangle([150, y + 16, 150 + bw, y + 26], fill=HALDI)
    return im.convert("RGB")


# ---------- captions ----------
def caption(d, text, frac, y0=CAP_Y0, y1=CAP_Y1):
    if not text: return
    f, ls, s = fit(d, text, W - 160, y1 - y0 - 40, start=56, minsize=40, lh=1.2)
    words = text.split(); lit = int(round(frac * len(words) + 0.5))
    hh = len(ls) * s * 1.2 + 36; top = y0 + (y1 - y0 - hh) / 2
    d.rounded_rectangle([60, top, W - 60, top + hh], 30, fill=(8, 8, 30, 200))
    y = top + 18; k = 0
    for l in ls:
        lw = l.split(); x = W / 2 - d.textlength(l, font=f) / 2
        for w_ in lw:
            col = HALDI if k < lit else CHALK
            d.text((x, y), w_, font=f, fill=col); x += d.textlength(w_ + " ", font=f); k += 1
        y += s * 1.2


def label(d, text, color, mark):
    f = BOLD(44); tw = d.textlength(text, font=f)
    x0, y0 = (W - tw - 140) / 2, 222
    d.rounded_rectangle([x0, y0, x0 + tw + 140, y0 + 80], 40, fill=color)
    x = x0 + 34
    if mark == "x":
        d.line([x, y0 + 24, x + 30, y0 + 56], fill=CHALK, width=8); d.line([x, y0 + 56, x + 30, y0 + 24], fill=CHALK, width=8)
    else:
        d.line([x, y0 + 42, x + 11, y0 + 56, x + 32, y0 + 24], fill=CHALK, width=8, joint="curve")
    d.text((x + 56, y0 + 40), text, font=f, fill=CHALK, anchor="lm")


# ---------- build ----------
def build(spec):
    v = spec.get("voice"); dur = v["durations"] if v else [2.0, 3.0, 4.0, 2.4]
    caps = spec.get("caps", ["", "", "", ""])
    T1 = max(2.0, dur[0] + 0.3)
    T2 = T1 + max(2.6, dur[1] + 0.3)
    T3 = T2 + max(3.6, dur[2] + 0.4)
    D = T3 + max(1.8, dur[3] + 0.35)
    starts = [0.0, T1, T2, T3]
    fP = BOLD(40)

    def frame(t):
        sec = 0 if t < T1 else 1 if t < T2 else 2 if t < T3 else 3
        st = starts[sec]; nxt = [T1, T2, T3, D][sec]
        if sec == 0:
            im = hook_frame(spec, t, fP)
            d = ImageDraw.Draw(im, "RGBA")
            caption(d, caps[0], min(1, max(0, (t - 0.05) / max(0.3, dur[0]))), 1610, 1830)
            return im
        if sec == 3:
            im, d = answer_screen(spec, fP)
            d.rectangle([0, 200, W, COMP_Y0 - 20], fill=(14, 14, 50, 246))
            f, ls, s = fit(d, spec.get("cta", "Save karo. Dost ko bhejo."), W - 160, 360, start=96, minsize=60)
            y = 560
            for l in ls:
                d.text((W // 2, y), l, font=f, fill=CHALK, anchor="ma"); y += s * 1.05
            sc = pop(st + 0.25, t)
            if sc:
                d.text((W // 2, y + 70), "Follow for 1 AI trick daily", font=BOLD(int(56 * min(1, sc))), fill=HALDI, anchor="mm")
            caption(d, caps[3], min(1, max(0, (t - st - 0.05) / max(0.3, dur[3]))))
            return im.convert("RGB")
        im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im, "RGBA")
        status_bar(d); app_bar(d, spec.get("series") or "AI chat")
        if sec == 1:
            label(d, "What most people type", RED, "x")
            cps = max(32, len(spec["bad_prompt"]) / 0.9); txt, cur = typed(spec["bad_prompt"], st + 0.05, t, cps)
            sent = st + 0.25 + len(spec["bad_prompt"]) / cps
            y = 340
            if t < sent:
                composer(d, txt, cur, True)
            else:
                composer(d, "", False, False)
                h, _, _ = bubble(d, y, spec["bad_prompt"], BOLD(54), True); y += h + 30
                if t > sent + 0.35:
                    bubble(d, y, spec["bad_reply"], REG(46), False, maxh=CAP_Y0 - 60 - y)
                stamp(d, spec.get("bad_stamp", "Boring."), RED, W // 2, CAP_Y0 - 110, pop(sent + 0.8, t))
        else:
            label(d, "Type this instead", GREEN, "tick")
            cps = max(70, len(spec["good_prompt"]) / 1.0); txt, cur = typed(spec["good_prompt"], st + 0.05, t, cps)
            sent = st + 0.15 + len(spec["good_prompt"]) / cps
            y = 340
            if t < sent:
                composer(d, txt, cur, True)
            else:
                composer(d, "", False, False)
                h, _, _ = bubble(d, y, spec["good_prompt"], fP, True, maxh=330); y += h + 26
                fA = reply_font(d, spec, y)
                n = len(bubble_lines(d, spec["good_reply"], fA, AIW))
                shown = 1 + int((t - sent) / max(0.12, (nxt - sent - 0.6) / max(1, n)))
                bubble(d, y, spec["good_reply"], fA, False, upto=shown, maxh=COMP_Y0 - 40 - y, accent=True)
        vd = dur[sec] if sec < len(dur) else 1
        # caption floats over the chat in full-screen sections
        caption(d, caps[sec], min(1, max(0, (t - st - 0.05) / max(0.3, vd))))
        return im.convert("RGB")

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
    if len(sys.argv) > 3:
        frame, D, _ = build(spec)
        for t in sys.argv[3].split(","):
            frame(min(float(t), D - 0.05)).save(f"{sys.argv[2]}_{t}.png")
        print("D", round(D, 2))
    else:
        print(sys.argv[2], f"{render(spec, sys.argv[2]):.1f}s")
