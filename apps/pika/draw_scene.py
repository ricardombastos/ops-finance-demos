"""Draws scene.webp: an evening meadow with a blank screen, made from noise and strokes. No photo, no outside artwork.

    python apps/pika/draw_scene.py

engine/scene.py is the simpler way to start a scene for another demo.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
W, H = 2000, 560
rng = np.random.default_rng(11)

def noise(w, h, sx, sy, octaves=5, gain=.55):
    out, amp, tot = np.zeros((h, w)), 1.0, 0
    for o in range(octaves):
        gw, gh = max(2, int(sx * 2**o)), max(2, int(sy * 2**o))
        a = Image.fromarray((rng.random((gh, gw)) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)
        out += np.asarray(a) / 255 * amp; tot += amp; amp *= gain
    return out / tot

y = np.linspace(0, 1, H)[:, None]
def ramp(stops):
    ys = [s[0] for s in stops]
    return np.stack([np.interp(y[:, 0], ys, [s[1][c] for s in stops]) for c in range(3)], -1)[:, None, :]
sky = np.repeat(ramp([(0, (44, 78, 108)), (.34, (84, 118, 142)), (.62, (190, 158, 142)), (.8, (226, 172, 138))]), W, 1)
n = noise(W, H, 5, 5, 6, .56)
cloud = np.clip((n - .50 + .10 * np.linspace(-.6, 1, W)[None, :] - .16 * np.abs(y - .42)) / .13, 0, 1) ** 1.2 * np.clip((np.linspace(0, 1, W)[None, :] - .50) / .16, 0, 1)
shade = np.clip((noise(W, H, 7, 6, 5) - .4) / .3, 0, 1)[..., None]
lit = np.array([250, 226, 206]) * shade + np.array([196, 172, 172]) * (1 - shade)
img = sky * (1 - .86 * cloud[..., None]) + lit * .86 * cloud[..., None]
im = Image.fromarray(img.clip(0, 255).astype('uint8')).filter(ImageFilter.GaussianBlur(2.2))

x = np.arange(W)
def ridge(base, bumps): return base + sum(a * np.exp(-((x - c) / s) ** 2) for a, c, s in bumps)
far = ridge(446, [(-30, 420, 420), (-16, 1900, 300)]) + 5 * np.sin(x / 190)
hill = ridge(506, [(-112, 1490, 470), (-18, 200, 500)])
def fill(line, color, blur):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.polygon([(0, H), *zip(x[::4].tolist(), line[::4].tolist()), (W, H)], fill=color)
    return layer.filter(ImageFilter.GaussianBlur(blur))
im = im.convert('RGBA')
im.alpha_composite(fill(far, (112, 124, 112, 235), 5))

# The blank screen, standing behind the crest.
sc = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sc)
cx, top, w, h = 1490, 128, 392, 204
for lx in (cx - 128, cx + 128):
    d.line([(lx, top + h), (lx, 425)], fill=(46, 39, 35, 255), width=11)
    d.line([(lx + 3, top + h), (lx + 3, 425)], fill=(96, 82, 70, 255), width=3)
d.line([(cx - 128, top + h + 26), (cx + 128, top + h + 26)], fill=(46, 39, 35, 255), width=6)
d.rectangle([cx - w/2 - 9, top - 9, cx + w/2 + 9, top + h + 9], fill=(38, 33, 30, 255))
g = np.linspace(255, 238, h)[:, None, None] * np.ones((h, w, 3)) * np.array([1, .975, .93])
sc.paste(Image.fromarray(g.clip(0, 255).astype('uint8')), (int(cx - w/2), top))
glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ImageDraw.Draw(glow).rectangle([cx - w/2 - 14, top - 14, cx + w/2 + 14, top + h + 14], fill=(255, 240, 214, 105))
im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(26))); im.alpha_composite(sc.filter(ImageFilter.GaussianBlur(.7)))

im.alpha_composite(fill(hill, (62, 74, 48, 255), 1.4))
grass = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(grass)
tone = noise(W, H, 14, 8, 4)
for _ in range(52000):
    px = rng.integers(0, W); py = hill[px] + (H - hill[px]) * rng.random() ** 1.15
    if py >= H: continue
    depth = (py - 380) / (H - 380); L = 5 + 20 * depth * rng.random(); t = tone[int(py), px] + rng.normal(0, .07)
    warm = max(0, 1 - (py - hill[px]) / 90)
    c = np.array([44, 60, 36]) + (t - .38) * np.array([170, 175, 95]) + warm * np.array([62, 48, 22])
    d.line([(int(px), int(py)), (int(px + rng.normal(0, 3 + 4 * depth)), int(py - L))], fill=(*[int(v) for v in c.clip(16, 220)], 215), width=1 if depth < .5 else 2)
im.alpha_composite(grass.filter(ImageFilter.GaussianBlur(.6)))
fl = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(fl)
pal = [(236, 190, 178), (246, 226, 206), (214, 130, 132), (250, 240, 170)]
for _ in range(900):
    px = rng.integers(0, W); py = hill[px] + 6 + (H - hill[px]) * rng.random(); r = .8 + 2.6 * max(0, (py - 380) / 180) * rng.random()
    d.ellipse([px - r, py - r, px + r, py + r], fill=(*pal[rng.integers(0, 4)], 225))
im.alpha_composite(fl.filter(ImageFilter.GaussianBlur(.8)))
for n_, lo, hi, bl, al in ((16, 12, 24, 8, 110),):
    b = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    for _ in range(n_):
        px, py, r = rng.integers(0, W), rng.integers(480, H + 20), rng.integers(lo, hi)
        d.ellipse([px - r, py - r * .9, px + r, py + r * .9], fill=(*pal[rng.integers(0, 3)], al))
    im.alpha_composite(b.filter(ImageFilter.GaussianBlur(bl)))
a = np.asarray(im.convert('RGB')).astype(float)
left = np.clip(1.6 - np.linspace(0, 1, W) / .52, 0, 1)[None, :, None]   # quieter behind the title
a *= 1 - .42 * left
a = a * 1.02 - 4 + rng.normal(0, 3.2, (H, W, 1))
out = Image.fromarray(a.clip(0, 255).astype('uint8'))
out.save(Path(__file__).with_name('scene.webp'), quality=62, method=6)