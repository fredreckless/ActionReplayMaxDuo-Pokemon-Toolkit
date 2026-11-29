"""The IV Checker explainer: 1280x720, 30 fps, about 30 s. Title, three demos, setup guide."""
import os, sys, glob, subprocess
from PIL import Image, ImageDraw, ImageFont
W, H, FPS = 1280, 720, 30
HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.expanduser("~/vbuild/fonts")
CLIPS = os.path.expanduser("~/vbuild/runs/video")
OUT = os.path.expanduser("~/mnt/ActionReplay/videos")
# palette: a deep Hoenn-sea blue, a PokéNav-ish warm yellow, a soft mint for "checked", paper white
BG, PANEL, INK, MUTED, ACCENT, OK = (14, 33, 52), (22, 48, 74), (240, 244, 246), (150, 174, 194), (247, 196, 72), (110, 214, 168)
SITE = "fredreckless.github.io/ActionReplayMaxDuo-Pokemon-Toolkit/ruby-codes.html"

def font(name, size, wght=None):
    f = ImageFont.truetype(f"{F}/{name}.ttf", size)
    if wght is not None:
        try: f.set_variation_by_axes([wght] if name != "Inter" else [14 if size < 20 else 32, wght])
        except Exception: pass
    return f

HEAD = lambda s, w=700: font("SpaceGrotesk", s, w)
BODY = lambda s, w=450: font("Inter", s, w)
MONO = lambda s, w=500: font("JetBrainsMono", s, w)

def ease(t): return t * t * (3 - 2 * t)
def fade(t, dur, inn=0.35, out=0.35):
    a = min(1, t / inn) if inn else 1
    b = min(1, (dur - t) / out) if out else 1
    return max(0, min(a, b))
def blend(c, a): return tuple(int(BG[i] + (c[i] - BG[i]) * a) for i in range(3))

def base():
    im = Image.new("RGB", (W, H), BG)
    return im, ImageDraw.Draw(im)

def tag(d, xy, text, a=1):
    x, y = xy
    f = MONO(18, 600)
    w = d.textlength(text, font=f)
    d.rounded_rectangle((x, y, x + w + 24, y + 34), 8, fill=blend(PANEL, a))
    d.text((x + 12, y + 6), text, font=f, fill=blend(ACCENT, a))

# ---------------------------------------------------------------- scenes
def title(t, dur):
    im, d = base(); a = fade(t, dur, 0.5, 0.4)
    rise = int(18 * (1 - ease(min(1, t / 0.8))))
    tag(d, (96, 150 + rise), "ACTION REPLAY · POKéMON RUBY & SAPPHIRE", a)
    d.text((92, 205 + rise), "IV Checker", font=HEAD(128, 700), fill=blend(INK, a))
    d.text((96, 365 + rise), "Talk to Professor Birch's aide.", font=BODY(40, 500), fill=blend(INK, a))
    d.text((96, 418 + rise), "He reads your first Pokémon's hidden IVs.", font=BODY(40, 500), fill=blend(ACCENT, a))
    d.text((96, 560), "Works on every English Ruby and Sapphire  ·  AR MAX / AR V3", font=BODY(24, 450), fill=blend(MUTED, a))
    return im

def demo(n, t, dur):
    frames = sorted(glob.glob(f"{CLIPS}/clip{n}/*.png"))
    name, *ivs = open(f"{CLIPS}/clip{n}/info.txt").read().split()
    ivs = list(map(int, ivs))
    hp, atk, df, spe, spa, spd = ivs
    im, d = base(); a = fade(t, dur, 0.3, 0.3)
    k = min(len(frames) - 1, int(t / dur * len(frames)))
    g = Image.open(frames[k]).convert("RGB").resize((720, 480), Image.NEAREST)
    if a < 1: g = Image.blend(Image.new("RGB", g.size, BG), g, a)
    im.paste(g, (64, 152))
    tag(d, (64, 92), f"DEMO {n + 1} OF 3", a)
    x = 830
    d.text((x, 150), "First Pokémon", font=BODY(22, 500), fill=blend(MUTED, a))
    d.text((x, 178), name.capitalize(), font=HEAD(54, 700), fill=blend(INK, a))
    d.text((x, 262), "Its real IVs, from the game's data", font=BODY(22, 500), fill=blend(MUTED, a))
    cells = [("HP", hp), ("ATK", atk), ("DEF", df), ("SP.ATK", spa), ("SP.DEF", spd), ("SPEED", spe)]
    for i, (lab, val) in enumerate(cells):
        cx, cy = x + (i % 3) * 132, 302 + (i // 3) * 92
        d.rounded_rectangle((cx, cy, cx + 118, cy + 78), 10, fill=blend(PANEL, a))
        d.text((cx + 14, cy + 10), lab, font=MONO(15, 600), fill=blend(MUTED, a))
        d.text((cx + 14, cy + 30), f"{val}", font=HEAD(36, 700), fill=blend(ACCENT if val == 31 else INK, a))
    d.text((x, 498), f"Total {sum(ivs)} / 186", font=HEAD(34, 700), fill=blend(INK, a))
    if t > dur * 0.62:
        b = a * ease(min(1, (t - dur * 0.62) / 0.4))
        d.text((x, 556), "✓ The aide said the same", font=BODY(26, 600), fill=blend(OK, b))
    return im

def guide(t, dur):
    im, d = base(); a = fade(t, dur, 0.4, 0.6)
    d.text((96, 70), "Set it up in 3 steps", font=HEAD(56, 700), fill=blend(INK, a))
    steps = [("1", "Get the codes", [("mono", SITE)]),
             ("2", "Add them to your Action Replay", [("body", "Master code first:  "), ("monoacc", "DE00AAFD 2EBD05D0"),
                                                       ("br", ""), ("body", "then all the IV Checker lines (108 in total).")]),
             ("3", "Play", [("body", "Start the game, go into Professor Birch's lab"), ("br", ""), ("body", "in Littleroot Town and talk to his aide.")])]
    y = 178
    for i, (num, head, parts) in enumerate(steps):
        b = a * ease(max(0, min(1, (t - 0.25 - i * 0.45) / 0.4)))
        d.ellipse((96, y, 148, y + 52), fill=blend(ACCENT, b))
        w = d.textlength(num, font=HEAD(30, 700)); d.text((122 - w / 2, y + 7), num, font=HEAD(30, 700), fill=blend(BG, b) if b > 0.5 else blend(ACCENT, b))
        d.text((176, y + 2), head, font=HEAD(34, 700), fill=blend(INK, b))
        lx, ly = 176, y + 54
        for kind, txt in parts:
            if kind == "br": lx, ly = 176, ly + 38; continue
            f = {"mono": MONO(23, 500), "monoacc": MONO(24, 700), "body": BODY(26, 450)}[kind]
            col = {"mono": ACCENT, "monoacc": ACCENT, "body": INK}[kind]
            d.text((lx, ly), txt, font=f, fill=blend(col, b)); lx += d.textlength(txt, font=f)
        y = ly + 38 + 44
    d.text((96, 650), "Free and open source  ·  github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit", font=BODY(21, 450), fill=blend(MUTED, a))
    return im

SCENES = [("title", 3.5, title), ("demo0", 6.4, lambda t, d: demo(0, t, d)), ("demo1", 6.4, lambda t, d: demo(1, t, d)),
          ("demo2", 6.4, lambda t, d: demo(2, t, d)), ("guide", 7.8, guide)]

def render(name, dur, fn):
    n = int(round(dur * FPS))
    tmp = f"{OUT}/.{name}.part.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(fn(i / FPS, dur).tobytes())
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, f"{OUT}/.{name}.mp4")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if "--stills" in sys.argv:
        for name, dur, fn in SCENES:
            fn(dur * 0.8 if name.startswith("demo") else dur * 0.6, dur).save(f"{OUT}/still_{name}.jpg", quality=92)
        sys.exit()
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for name, dur, fn in SCENES:
        if not only or name in only: render(name, dur, fn)
    lst = f"{OUT}/.list.txt"
    open(lst, "w").write("".join(f"file '.{n}.mp4'\n" for n, _, _ in SCENES))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", f"{OUT}/.iv_checker.part.mp4"], check=True)
    os.replace(f"{OUT}/.iv_checker.part.mp4", f"{OUT}/iv_checker.mp4")
    print("done", f"{OUT}/iv_checker.mp4")
