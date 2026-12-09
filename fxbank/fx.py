"""
FX BANK — FM Produções / Rock 80
Biblioteca de efeitos procedurais para edição de vídeo vertical (1080x1920).
Todo efeito aceita `seed`: mudando a semente, o efeito muda de forma, cor, posição
ou ritmo — por isso o banco é "infinito".

Categorias:  LOOK (L) · TEXTO (T) · GRÁFICOS/HUD (G) · TRANSIÇÕES (X) · SOM (S)
"""
import math, random, glob, os, subprocess, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops
import shutil as _sh
def _ffmpeg():
    p = _sh.which("ffmpeg")
    if p: return p
    try:
        import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception: return "ffmpeg"
FFMPEG = _ffmpeg()

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.abspath(__file__))
FONTS = ROOT + "/assets/fonts/"
EMOJI = ROOT + "/assets/emoji3d/"

# ---------- paleta da marca
OR = (255, 90, 31); RED = (226, 37, 46); YEL = (247, 190, 30); CREAM = (240, 232, 215)
WH = (255, 255, 255); BK = (12, 12, 12); BLUE = (40, 90, 210); NEON = (0, 255, 200); PINK = (255, 60, 170)
PALETTES = {"rock80": [OR, WH, BK, YEL], "blues": [(30, 90, 200), (230, 180, 60), WH, BK],
            "dino": [(60, 200, 80), YEL, RED, WH], "neon": [NEON, PINK, (120, 80, 255), WH]}

_FC = {}
def font(name, size):
    k = (name, size)
    if k not in _FC:
        p = FONTS + name if name.endswith(".ttf") else glob.glob(FONTS + name + "*.ttf")[0]
        _FC[k] = ImageFont.truetype(p, size)
    return _FC[k]

def ease_out(x): x = max(0., min(1., x)); return 1 - (1 - x) ** 3
def ease_in_out(x): x = max(0., min(1., x)); return x * x * (3 - 2 * x)
def ease_back(x):
    x = max(0., min(1., x)); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def ease_elastic(x):
    x = max(0., min(1., x))
    if x in (0, 1): return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1

def rgba(im): return im if im.mode == "RGBA" else im.convert("RGBA")

def paste_c(base, im, cx, cy, scale=1.0, alpha=1.0, rot=0):
    if scale <= 0.01 or alpha <= 0.01: return
    if scale != 1: im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        im = im.copy(); im.putalpha(im.split()[3].point(lambda v: int(v * alpha)))
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def text_img(txt, fnt, fill, stroke=0, sfill=BK, shadow=True, pad=40):
    bb = fnt.getbbox(txt, stroke_width=stroke)
    w, h = bb[2] - bb[0] + pad, bb[3] - bb[1] + pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad / 2 - bb[0] + 6, pad / 2 - bb[1] + 8), txt, font=fnt, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(im).text((pad / 2 - bb[0], pad / 2 - bb[1]), txt, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    return im

# =====================================================================
# LOOK / FILTROS
# =====================================================================
def L_selective(im, hue=20, width=14, dark=1.0, seed=0, keep=True):
    """L1 · P&B com uma cor só (padrão: laranja/dourado do chopp). keep=False: tudo P&B."""
    a = np.asarray(im.convert("RGB")); hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)
    g = np.clip((g - 128) * 1.35 + 128, 0, 255) * dark; g3 = np.repeat(g[:, :, None], 3, 2)
    if not keep: return Image.fromarray(g3.astype(np.uint8))
    h = hsv[:, :, 0].astype(np.float32); s = hsv[:, :, 1].astype(np.float32)
    w = np.clip(1 - np.abs(h - hue) / width, 0, 1) * np.clip((s - 70) / 60, 0, 1)
    w = cv2.GaussianBlur(w, (0, 0), 3)[:, :, None]
    return Image.fromarray(np.clip(a * 1.08 * w + g3 * (1 - w), 0, 255).astype(np.uint8))

def L_teal_orange(im, amt=0.6, seed=0):
    """L2 · Cinema quente: sombras azul-petróleo, pele e luz alaranjadas."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    lum = a.mean(2, keepdims=True)
    shadow = np.array([0.0, 0.35, 0.45]); high = np.array([1.0, 0.62, 0.3])
    tint = shadow * (1 - lum) + high * lum
    out = a * (1 - amt * .35) + tint * amt * .35
    out = np.clip((out - .5) * 1.15 + .5, 0, 1)
    return Image.fromarray((out * 255).astype(np.uint8))

def L_vhs(im, t=0, seed=0):
    """L3 · Fita VHS: linhas, cor borrada, ruído e data no canto."""
    r = random.Random(seed + int(t * 30))
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    a[:, :, 0] = np.roll(a[:, :, 0], 6, 1); a[:, :, 2] = np.roll(a[:, :, 2], -5, 1)
    a[::4] = (a[::4] * 0.72).astype(np.int16)
    a += np.random.default_rng(r.randint(0, 9999)).integers(-18, 18, a.shape[:2])[:, :, None].astype(np.int16)
    y = int((t * 400) % H); a[y:y + 30] = np.roll(a[y:y + 30], r.randint(-25, 25), 1)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    out = rgba(out); d = ImageDraw.Draw(out)
    d.text((60, H - 260), "PLAY ►", font=font("VT323", 80), fill=WH)
    d.text((60, H - 180), "DEZ. 12 2026  %02d:%02d:%02d" % (14, int(t) // 60 + 3, int(t) % 60), font=font("VT323", 60), fill=WH)
    return out

def L_film8mm(im, t=0, seed=0):
    """L4 · Filme 8mm: grão, tremor de quadro, poeira, riscos e cantos escuros."""
    r = random.Random(seed * 1000 + int(t * 30))
    im = ImageEnhance.Color(im.convert("RGB")).enhance(0.8)
    a = np.asarray(im).astype(np.float32)
    a = a * np.array([1.06, 1.0, 0.86])
    a += np.random.default_rng(r.randint(0, 99999)).normal(0, 14, a.shape[:2])[:, :, None]
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out = out.transform(out.size, Image.AFFINE, (1, 0, r.uniform(-4, 4), 0, 1, r.uniform(-6, 6)))
    d = ImageDraw.Draw(out)
    for _ in range(r.randint(2, 6)):
        x, y = r.randint(0, W), r.randint(0, H); s = r.randint(2, 9); d.ellipse((x, y, x + s, y + s), fill=(20, 20, 20))
    if r.random() < .5:
        x = r.randint(50, W - 50); d.line([(x, 0), (x + r.randint(-20, 20), H)], fill=(230, 230, 220), width=2)
    return vignette(out, .55)

_VIG = {}
def vignette(im, strength=.5):
    k = (im.size, strength)
    if k not in _VIG:
        yy, xx = np.mgrid[0:im.height, 0:im.width]
        d = np.sqrt(((xx - im.width / 2) / (im.width / 2)) ** 2 + ((yy - im.height / 2) / (im.height / 2)) ** 2)
        _VIG[k] = np.clip(1 - strength * (d ** 2.2) / 2, 0, 1)[:, :, None]
    return Image.fromarray((np.asarray(im.convert("RGB")) * _VIG[k]).astype(np.uint8))

_HT = None
def L_halftone(im, alpha=40, seed=0):
    """L5 · Textura de revista (pontinhos)."""
    global _HT
    if _HT is None:
        _HT = Image.new("L", (W, H), 0); hd = ImageDraw.Draw(_HT)
        for y in range(0, H, 10):
            for x in range((y // 10 % 2) * 5, W, 10): hd.ellipse((x, y, x + 3, y + 3), fill=255)
    b = rgba(im.copy()); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.putalpha(_HT.point(lambda v: v * alpha // 255)); b.alpha_composite(lay); return b

def L_bloom(im, amt=0.8, thresh=180, seed=0):
    """L6 · Brilho neon (as luzes "vazam")."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    br = np.clip(a - thresh, 0, 255) * 2
    gl = cv2.GaussianBlur(br, (0, 0), 25) + cv2.GaussianBlur(br, (0, 0), 8)
    return Image.fromarray(np.clip(a + gl * amt, 0, 255).astype(np.uint8))

def L_duotone(im, c1=BK, c2=OR, seed=0):
    """L7 · Duas cores (sombra/luz) — pôster."""
    g = np.asarray(im.convert("L")).astype(np.float32)[:, :, None] / 255
    g = np.clip((g - .5) * 1.4 + .5, 0, 1)
    return Image.fromarray((np.array(c1) * (1 - g) + np.array(c2) * g).astype(np.uint8))

def L_pixel(im, size=18, seed=0):
    """L8 · Pixel 8-bit."""
    s = im.resize((W // size, H // size), Image.BILINEAR)
    s = s.convert("P", palette=Image.ADAPTIVE, colors=24).convert("RGB")
    return s.resize((W, H), Image.NEAREST)

def L_thermal(im, seed=0):
    """L9 · Câmera térmica (calor)."""
    g = np.asarray(im.convert("L"))
    return Image.fromarray(cv2.cvtColor(cv2.applyColorMap(g, cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB))

def L_comic(im, seed=0):
    """L10 · Quadrinho: contorno preto + cores chapadas."""
    a = np.asarray(im.convert("RGB"))
    sm = cv2.bilateralFilter(a, 9, 80, 80)
    q = (sm // 48) * 48 + 24
    e = cv2.adaptiveThreshold(cv2.medianBlur(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), 7), 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 9, 4)
    return Image.fromarray((q * (e[:, :, None] / 255)).astype(np.uint8))

# =====================================================================
# TEXTO
# =====================================================================
def T_pop(base, txt, cx, cy, t, t0, t1, size=200, color=OR, fnt="Anton", rot=0, stroke=6, seed=0):
    """T1 · Palavra que entra com mola e sai crescendo."""
    if t < t0 or t > t1 + .2: return
    k = ease_back((t - t0) / .25); a = 1 if t <= t1 else 1 - (t - t1) / .2
    s = k if t <= t1 else 1 + .25 * (t - t1) / .2
    paste_c(base, text_img(txt, font(fnt, size), color, stroke), cx, cy, s, a, rot)

def T_behind(bg, person_rgba, txt, cx, cy, t, t0, t1, size=330, color=OR, fnt="Anton", rot=-4, outline=False):
    """T2 · Texto gigante ATRÁS da pessoa (precisa da máscara da pessoa)."""
    b = rgba(bg.copy())
    if t0 <= t <= t1 + .2:
        k = ease_back((t - t0) / .3); a = 1 if t <= t1 else max(0, 1 - (t - t1) / .2)
        f = font(fnt, size)
        if outline:
            bb = f.getbbox(txt); im = Image.new("RGBA", (bb[2] + 60, bb[3] + 60), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((30, 30), txt, font=f, fill=(0, 0, 0, 0), stroke_width=6, stroke_fill=color + (255,))
        else: im = text_img(txt, f, color, shadow=False)
        paste_c(b, im, cx, cy, .7 + .3 * k, a, rot)
    b.alpha_composite(person_rgba); return b

_RC = {}
def ransom(txt, h=150, seed=1):
    """T3 · Letras recortadas de revista (cada semente = colagem diferente)."""
    k = (txt, h, seed)
    if k in _RC: return _RC[k]
    r = random.Random(seed); fonts = ["Anton", "BebasNeue", "PermanentMarker", "SpaceMono", "Bungee-", "ArchivoBlack", "Shrikhand", "Staatliches"]
    cols = [(YEL, BK), (BK, YEL), (CREAM, BK), (RED, CREAM), (BLUE, WH), (WH, RED), (OR, BK), (BK, WH)]
    tiles = []
    for ch in txt:
        if ch == " ": tiles.append(None); continue
        f = font(r.choice(fonts), int(h * r.uniform(.72, 1.0))); bg, fg = r.choice(cols)
        bb = f.getbbox(ch); tw = bb[2] - bb[0]
        t = Image.new("RGBA", (tw + 28, h + 10), bg + (255,)); ImageDraw.Draw(t).text(((tw + 28) / 2, (h + 10) / 2), ch, font=f, fill=fg, anchor="mm")
        tiles.append(t.rotate(r.uniform(-9, 9), expand=True, resample=Image.BICUBIC))
    tw = sum(t.width - 6 if t else h // 3 for t in tiles); out = Image.new("RGBA", (tw + 40, h + 70), (0, 0, 0, 0)); x = 20
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    for t in tiles:
        if t is None: x += h // 3; continue
        y = 30 + r.randint(-10, 10) - (t.height - h - 10) // 2
        sh.paste(Image.new("RGBA", t.size, (0, 0, 0, 140)), (x + 8, y + 10), t); out.alpha_composite(t, (x, y)); x += t.width - 6
    sh = sh.filter(ImageFilter.GaussianBlur(5)); sh.alpha_composite(out); _RC[k] = sh; return sh

def T_ransom(base, txt, cx, cy, t, t0, t1, h=150, seed=1, maxw=1000):
    if t < t0 or t > t1 + .2: return
    im = ransom(txt, h, seed); s = min(1, maxw / im.width)
    n = len(txt); shown = int(n * min(1, (t - t0) / .45)) + 1
    if shown < n:  # letras entram uma a uma
        im = ransom(txt[:shown], h, seed) if False else im.crop((0, 0, int(im.width * shown / n), im.height))
    a = 1 if t <= t1 else 1 - (t - t1) / .2
    paste_c(base, im, cx - (ransom(txt, h, seed).width - im.width) * s / 2, cy, s, a)

def T_typewriter(base, txt, x, y, t, t0, cps=18, size=64, color=WH, fnt="SpaceMono", cursor=True):
    """T4 · Máquina de escrever, letra a letra, com cursor piscando."""
    if t < t0: return
    n = int((t - t0) * cps); s = txt[:n]
    d = ImageDraw.Draw(base); f = font(fnt, size)
    d.text((x + 4, y + 4), s, font=f, fill=(0, 0, 0, 180)); d.text((x, y), s, font=f, fill=color)
    if cursor and int(t * 3) % 2 == 0:
        w_ = f.getbbox(s)[2] if s else 0; d.rectangle((x + w_ + 6, y + 8, x + w_ + 6 + size * .5, y + size * 1.1), fill=OR)

def T_karaoke(base, words_times, t, y=1560, size=78, on=YEL, off=WH, fnt="Anton", maxw=960):
    """T5 · Legenda palavra por palavra (karaokê). words_times = [(palavra, inicio, fim)].
    Quebra sozinha em blocos que cabem na tela e mostra só o bloco atual."""
    f = font(fnt, size); lines = [[]]; lw = 0
    for it in words_times:
        ww = f.getbbox(it[0] + " ")[2]
        if lw + ww > maxw and lines[-1]: lines.append([]); lw = 0
        lines[-1].append(it); lw += ww
    cur = None
    for ln in lines:
        if ln[0][1] - .05 <= t <= ln[-1][2] + .25: cur = ln
    if cur is None: return
    vis = [it for it in cur if it[1] - .05 <= t]
    tw = sum(f.getbbox(w + " ")[2] for w, _, _ in cur); x = (W - tw) / 2
    for w, a, b in vis:
        act = a <= t < b; bw = f.getbbox(w)[2]
        paste_c(base, text_img(w, f, on if act else off, stroke=5), x + bw / 2, y, 1.12 if act else 1)
        x += f.getbbox(w + " ")[2]

def T_neon(base, txt, cx, cy, t, size=170, color=PINK, fnt="Monoton", flicker=True, seed=0):
    """T6 · Letreiro neon piscando."""
    r = random.Random(seed + int(t * 12))
    on = (not flicker) or r.random() > .12
    f = font(fnt, size); bb = f.getbbox(txt)
    im = Image.new("RGBA", (bb[2] + 120, bb[3] + 120), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((60, 60), txt, font=f, fill=color + (255 if on else 60,))
    glow = im.filter(ImageFilter.GaussianBlur(18)); glow2 = im.filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    if on:
        out.alpha_composite(glow); out.alpha_composite(glow)
    out.alpha_composite(glow2); out.alpha_composite(im)
    if on: ImageDraw.Draw(out).text((60, 60), txt, font=f, fill=(255, 255, 255, 140))
    paste_c(base, out, cx, cy)

def T_outline_fill(base, txt, cx, cy, t, t0, dur=1.0, size=260, color=OR, fnt="Anton"):
    """T7 · Texto vazado que vai se enchendo de cor de baixo para cima."""
    if t < t0: return
    f = font(fnt, size); bb = f.getbbox(txt); w, h = bb[2] + 60, bb[3] + 60
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(out).text((30, 30), txt, font=f, fill=(0, 0, 0, 0), stroke_width=5, stroke_fill=color + (255,))
    fill = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(fill).text((30, 30), txt, font=f, fill=color + (255,))
    p = ease_in_out((t - t0) / dur); cut = int(h * (1 - p))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rectangle((0, min(h, max(0, cut + int(8 * math.sin(t * 8)))), w, h), fill=255)
    out.paste(fill, (0, 0), Image.composite(fill.split()[3], Image.new("L", (w, h), 0), m))
    paste_c(base, out, cx, cy)

def T_extrude(base, txt, cx, cy, t, size=220, front=YEL, side=RED, depth=18, fnt="Bungee-", ang=None):
    """T8 · Texto 3D com profundidade (balança devagar)."""
    f = font(fnt, size); bb = f.getbbox(txt); w, h = bb[2] + 2 * depth + 60, bb[3] + 2 * depth + 60
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ang = (math.sin(t * 1.5) * .6) if ang is None else ang
    dx, dy = math.cos(ang + .8), math.sin(ang + .8)
    for k in range(depth, 0, -1):
        c = tuple(int(v * (0.55 + .45 * (1 - k / depth))) for v in side)
        d.text((30 + dx * k, 30 + dy * k), txt, font=f, fill=c + (255,))
    d.text((30, 30), txt, font=f, fill=front + (255,), stroke_width=3, stroke_fill=BK + (255,))
    paste_c(base, im, cx, cy)

def T_glitch(base, txt, cx, cy, t, size=220, color=WH, fnt="Anton", seed=0):
    """T9 · Texto fatiado com cores separadas (glitch)."""
    r = random.Random(seed + int(t * 20)); f = font(fnt, size); bb = f.getbbox(txt)
    w, h = bb[2] + 80, bb[3] + 60
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for col, off in (((255, 0, 60), -8), ((0, 230, 255), 8), (color, 0)):
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(lay).text((40 + off * (1 + r.random()), 30), txt, font=f, fill=col + (230,))
        out = ImageChops.lighter(out, lay) if col != color else Image.alpha_composite(out, lay)
    a = np.asarray(out).copy()
    for _ in range(r.randint(2, 6)):
        y = r.randint(0, h - 20); hh = r.randint(6, 30); a[y:y + hh] = np.roll(a[y:y + hh], r.randint(-50, 50), 1)
    paste_c(base, Image.fromarray(a), cx, cy)

def T_counter(base, cx, cy, t, t0, dur, start, end, prefix="", suffix="", size=260, color=OR, fnt="Anton"):
    """T10 · Número rolando até o valor final (ex.: +400 edições)."""
    if t < t0: return
    v = int(start + (end - start) * ease_out((t - t0) / dur))
    paste_c(base, text_img(f"{prefix}{v}{suffix}", font(fnt, size), color, stroke=6), cx, cy)

def T_ticker(base, txt, y, t, speed=180, size=64, color=CREAM, band=(15, 15, 15, 200), line=OR, fnt="BebasNeue"):
    """T11 · Letreiro fino correndo (rodapé de TV)."""
    f = font(fnt, size); s = (txt + "  •  ") * 6; sw = f.getbbox(txt + "  •  ")[2]
    d = ImageDraw.Draw(base); d.rectangle((0, y, W, y + size + 32), fill=band)
    d.line([(0, y), (W, y)], fill=line + (255,), width=3); d.line([(0, y + size + 32), (W, y + size + 32)], fill=line + (255,), width=3)
    d.text((-(t * speed % sw), y + (size + 32) / 2), s, font=f, fill=color, anchor="lm")

def T_handwrite(base, txt, cx, cy, t, t0, size=120, color=RED, fnt="PermanentMarker", underline=True, rot=-6):
    """T12 · Escrita à mão que aparece da esquerda p/ direita + sublinhado rabiscado."""
    if t < t0: return
    im = text_img(txt, font(fnt, size), color, shadow=False); p = ease_out((t - t0) / .6)
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rectangle((0, 0, int(im.width * p), im.height), fill=255)
    im.putalpha(ImageChops.multiply(im.split()[3], m))
    if underline and p >= 1:
        q = ease_out((t - t0 - .6) / .3); d = ImageDraw.Draw(im); y = im.height - 18
        pts = [(20 + i * (im.width - 40) / 20, y + 6 * math.sin(i * 1.3)) for i in range(int(21 * q))]
        if len(pts) > 1: d.line(pts, fill=color + (255,), width=8, joint="curve")
    paste_c(base, im, cx, cy, 1, 1, rot)

# =====================================================================
# GRÁFICOS / HUD
# =====================================================================
def brackets(d, box, col=WH, L=46, w=4, a=200):
    x0, y0, x1, y1 = box; c = col + (a,)
    for (x, y, dx, dy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
        d.line([(x, y), (x + dx * L, y)], fill=c, width=w); d.line([(x, y), (x, y + dy * L)], fill=c, width=w)

_MESH = {}
def G_face_mesh(base, box, t, a=1.0, seed=5, label=True):
    """G1 · Malha de rastreamento facial sobre o rosto (box = x,y,w,h do rosto)."""
    if seed not in _MESH:
        r = np.random.default_rng(seed); pts = []
        for _ in range(90):
            an = r.uniform(0, 2 * np.pi); rd = np.sqrt(r.uniform(0, 1)); pts.append((.5 + .42 * rd * np.cos(an), .55 + .5 * rd * np.sin(an)))
        for ex in (.33, .67):
            for k in range(8): pts.append((ex + .09 * np.cos(k * np.pi / 4), .45 + .05 * np.sin(k * np.pi / 4)))
        P = np.array(pts); E = set()
        for i, p in enumerate(P):
            for j in np.argsort(np.linalg.norm(P - p, axis=1))[1:4]: E.add(tuple(sorted((i, j))))
        _MESH[seed] = (P, list(E))
    P, E = _MESH[seed]; x, y, w, h = box
    pts = [(x + px * w, y + py * h + 3 * math.sin(t * 5 + i)) for i, (px, py) in enumerate(P)]
    d = ImageDraw.Draw(base); A = int(255 * a)
    for i, j in E: d.line([pts[i], pts[j]], fill=(255, 255, 255, int(70 * a)), width=1)
    for px, py in pts: d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(255, 255, 255, A))
    brackets(d, (x - 10, y - 10, x + w + 10, y + h + 30), RED, 50, 4, A)
    if label:
        d.text((x, y - 80), "RASTREAMENTO FACIAL", font=font("SpaceMono", 34), fill=WH + (A,))
        d.text((x + 20, y - 40), "● ROSTO TRAVADO • %d PTS" % len(P), font=font("SpaceMono", 24), fill=RED + (A,))

def G_eye_rings(base, box, t, a=1.0):
    """G2 · Mira girando nos olhos + números (estilo HUD)."""
    x, y, w, h = box; d = ImageDraw.Draw(base); A = int(255 * a)
    for ex in (.33, .67):
        cx, cy = x + w * ex, y + h * .46; R = w * .14
        for k, rr in enumerate((R, R * .78, R * 1.2)):
            ang = t * (120 if k % 2 else -90); d.arc((cx - rr, cy - rr, cx + rr, cy + rr), ang, ang + 260, fill=(255, 120, 90, A), width=5 if k == 0 else 3)
        for k in range(24):
            an = k / 24 * 2 * math.pi; d.line([(cx + R * 1.25 * math.cos(an), cy + R * 1.25 * math.sin(an)), (cx + R * 1.35 * math.cos(an), cy + R * 1.35 * math.sin(an))], fill=(255, 160, 140, A), width=2)
    f = font("SpaceMono", 26)
    d.text((x + w * .78, y + h * .12), "YAW  +%02d" % (10 + int(6 * math.sin(t * 3))), font=f, fill=WH + (A,))
    d.text((x + w * .78, y + h * .12 + 32), "PITCH +%02d" % (20 + int(5 * math.cos(t * 2))), font=f, fill=WH + (A,))

def G_orbit(base, cx, cy, rx, ry, t, labels=(), a=1.0, color=OR, bars=True):
    """G3 · Anéis em volta (pessoa/copo) com ondas de som e etiquetas girando."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); A = int(255 * a)
    for k, (sx, sy) in enumerate(((1, 1), (.7, .75), (1.25, 1.3))):
        d.ellipse((cx - rx * sx, cy - ry * sy, cx + rx * sx, cy + ry * sy), outline=color + (int(A * (.9 if k == 0 else .45)),), width=4)
    if bars:
        for k in range(70):
            an = k / 70 * 2 * math.pi + t * .8
            if math.sin(an) < -.1: continue
            amp = 20 + 60 * abs(math.sin(k * 1.7 + t * 9)) * abs(math.sin(k * .3 + t * 4))
            px, py = cx + rx * math.cos(an), cy + ry * math.sin(an); d.line([(px, py - amp / 2), (px, py + amp / 2)], fill=(255, 150, 40, A), width=5)
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10))); base.alpha_composite(lay)
    d = ImageDraw.Draw(base); f = font("SpaceMono", 34)
    for i, lb in enumerate(labels):
        an = t * .9 + i * 2.4; px, py = cx + rx * 1.05 * math.cos(an), cy + ry * 1.05 * math.sin(an); bw = f.getbbox(lb)[2] + 60
        d.rounded_rectangle((px - bw / 2, py - 32, px + bw / 2, py + 32), 32, fill=(15, 15, 15, int(220 * a)), outline=color + (A,), width=3)
        d.ellipse((px - bw / 2 + 18, py - 7, px - bw / 2 + 32, py + 7), fill=color + (A,)); d.text((px - bw / 2 + 44, py), lb, font=f, fill=WH + (A,), anchor="lm")

def G_outline(base, mask, prog, seed=0, color=RED, width=9, offset=26, jitter=3):
    """G4 · Contorno desenhado à mão em volta da pessoa (precisa da máscara)."""
    m = np.asarray(mask) if not isinstance(mask, np.ndarray) else mask
    _, th = cv2.threshold(cv2.resize(m, (540, 960)), 128, 255, cv2.THRESH_BINARY)
    cs, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs: return
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(np.float32) * 2
    v = c - c.mean(0); c = c + v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6) * offset
    c = c[::6]; c += np.random.default_rng(seed).normal(0, jitter, c.shape)
    k = np.ones(5) / 5; c[:, 0] = np.convolve(c[:, 0], k, "same"); c[:, 1] = np.convolve(c[:, 1], k, "same")
    pts = [tuple(p) for p in c[3:-3]]; n = max(2, int(len(pts) * min(1, prog)))
    ImageDraw.Draw(base).line(pts[:n], fill=color + (255,), width=width, joint="curve")

def G_crown(base, box, prog, color=RED):
    """G4b · Coroinha rabiscada na cabeça."""
    fx, fy, fw, _ = box; d = ImageDraw.Draw(base)
    x0 = fx + fw * .12; x1 = fx + fw * .88; y = fy - fw * .05; hg = fw * .32
    pts = [(x0, y), (x0 - 10, y - hg * .6), (x0 + fw * .2, y - hg * .35), (x0 + fw * .38, y - hg), (x0 + fw * .56, y - hg * .35), (x1 - fw * .1, y - hg * .75), (x1, y - hg * .3), (x1, y), (x0, y)]
    n = max(2, int(len(pts) * min(1, prog))); d.line(pts[:n], fill=color + (255,), width=8, joint="curve")

def G_rec(base, t, label="REC", color=RED):
    """G5 · Moldura de câmera gravando (REC piscando + timecode + cantos)."""
    d = ImageDraw.Draw(base); brackets(d, (40, 120, W - 40, H - 260), WH, 60, 5, 220)
    if int(t * 2) % 2 == 0: d.ellipse((80, 160, 112, 192), fill=color + (255,))
    f = font("SpaceMono", 34); d.text((128, 154), label, font=f, fill=WH)
    d.text((W - 330, 154), "00:%02d:%02d:%02d" % (int(t) // 60, int(t) % 60, int(t * 30) % 30), font=f, fill=WH)
    d.text((80, H - 330), "4K  ·  60FPS  ·  ISO 400", font=font("SpaceMono", 26), fill=WH + (200,))

_EMO = {}
def emoji(name, size=180):
    k = (name, size)
    if k not in _EMO:
        im = Image.open(EMOJI + name + ".png").convert("RGBA"); im.thumbnail((size, size), Image.LANCZOS)
        sh = Image.new("RGBA", (im.width + 40, im.height + 40), (0, 0, 0, 0)); sh.paste((0, 0, 0, 110), (22, 28), im.split()[3])
        sh = sh.filter(ImageFilter.GaussianBlur(8)); sh.alpha_composite(im, (10, 10)); _EMO[k] = sh
    return _EMO[k]
def emoji_list(): return sorted(os.path.basename(p)[:-4] for p in glob.glob(EMOJI + "*.png"))

def G_float_icons(base, t, t0, names, seed=0, size=170, zone=(80, 250, W - 80, H - 450)):
    """G6 · Ícones 3D que surgem e flutuam (91 ícones grátis Microsoft Fluent)."""
    r = random.Random(seed)
    for i, n in enumerate(names):
        x, y = r.uniform(zone[0], zone[2]), r.uniform(zone[1], zone[3]); dl = i * .08
        tt = t - t0 - dl
        if tt < 0: continue
        paste_c(base, emoji(n, size), x + 22 * math.sin(t * 2 + i), y + 28 * math.cos(t * 2.3 + i), ease_back(tt / .35), 1, 15 * math.sin(t * 1.5 + i))

def G_rain(base, t, names, seed=0, n=22, size=190, speed=650):
    """G7 · Chuva de ícones (confete de emoji caindo girando)."""
    r = random.Random(seed)
    for i in range(n):
        x = r.uniform(0, W); y0 = r.uniform(-H, 0); sp = speed * r.uniform(.7, 1.3); rot = r.uniform(-200, 200)
        y = (y0 + t * sp) % (H + 300) - 150
        paste_c(base, emoji(r.choice(names), int(size * r.uniform(.6, 1.2))), x, y, 1, 1, rot * t)

def G_arrow(base, p0, p1, prog, color=WH, width=9, seed=0):
    """G8 · Seta desenhada à mão apontando algo."""
    r = random.Random(seed); d = ImageDraw.Draw(base)
    mx, my = (p0[0] + p1[0]) / 2 + r.uniform(-120, 120), (p0[1] + p1[1]) / 2 + r.uniform(-120, 120)
    pts = [((1 - s) ** 2 * p0[0] + 2 * (1 - s) * s * mx + s * s * p1[0], (1 - s) ** 2 * p0[1] + 2 * (1 - s) * s * my + s * s * p1[1]) for s in np.linspace(0, 1, 30)]
    n = max(2, int(30 * min(1, prog))); d.line(pts[:n], fill=color + (255,), width=width, joint="curve")
    if prog >= 1:
        ex, ey = pts[-1]; px, py = pts[-4]; an = math.atan2(ey - py, ex - px)
        for s in (2.6, -2.6): d.line([(ex, ey), (ex + 50 * math.cos(an + s), ey + 50 * math.sin(an + s))], fill=color + (255,), width=width)

def G_circle(base, cx, cy, rx, ry, prog, color=RED, width=8, seed=0):
    """G9 · Círculo rabiscado de destaque."""
    r = random.Random(seed); pts = []
    for k in range(int(80 * min(1.15, prog))):
        an = -1.2 + k / 70 * 2 * math.pi; j = 1 + .04 * math.sin(k * .7 + seed)
        pts.append((cx + rx * j * math.cos(an), cy + ry * j * math.sin(an)))
    if len(pts) > 1: ImageDraw.Draw(base).line(pts, fill=color + (255,), width=width, joint="curve")

def G_progress(base, t, total, color=OR, y=None):
    """G10 · Barra de progresso no topo (segura a pessoa até o fim)."""
    d = ImageDraw.Draw(base); y = 100 if y is None else y
    d.rounded_rectangle((60, y, W - 60, y + 14), 7, fill=(255, 255, 255, 80))
    d.rounded_rectangle((60, y, 60 + (W - 120) * min(1, t / total), y + 14), 7, fill=color + (255,))

def G_eq(base, t, y=H - 300, n=40, color=OR, seed=0):
    """G11 · Equalizador pulando no ritmo."""
    d = ImageDraw.Draw(base); bw = (W - 120) / n
    for i in range(n):
        h = 20 + 140 * abs(math.sin(i * .9 + t * 7 + seed)) * abs(math.sin(i * .21 + t * 3))
        d.rounded_rectangle((60 + i * bw + 3, y - h, 60 + (i + 1) * bw - 3, y), 4, fill=color + (230,))

def G_sparks(base, t, seed=0, n=160, origin=(W / 2, H + 50), color=(255, 140, 40)):
    """G12 · Faíscas / brasa subindo (churrasco, fogo)."""
    r = random.Random(seed); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(n):
        life = r.uniform(1.2, 2.6); ph = r.uniform(0, life); tt = (t + ph) % life
        x = origin[0] + r.uniform(-W / 2, W / 2) + 60 * math.sin(tt * 3 + i); y = origin[1] - tt * r.uniform(500, 1100)
        s = r.uniform(4, 12) * (1 - tt / life * .7); a = int(255 * (1 - tt / life))
        d.ellipse((x - s, y - s, x + s, y + s), fill=color + (a,))
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4))); base.alpha_composite(lay)

def G_bubbles(base, t, box=(250, 700, 830, 1500), seed=0, n=45):
    """G13 · Bolhinhas subindo (chopp, refrigerante)."""
    r = random.Random(seed); d = ImageDraw.Draw(base)
    for i in range(n):
        sp = r.uniform(120, 380); x = r.uniform(box[0], box[2]) + 8 * math.sin(t * 4 + i); s = 0
        y = box[3] - ((t * sp + r.uniform(0, 800)) % (box[3] - box[1])); s = r.uniform(6, 16)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 245, 210, 70), outline=(255, 255, 255, 235), width=3); d.ellipse((x - s / 2, y - s * .7, x, y - s / 6), fill=(255, 255, 255, 240))

def G_flare(base, t, pos=None, color=(255, 180, 90), seed=0):
    """G14 · Reflexo de lente / brilho de holofote passando."""
    r = random.Random(seed); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cx, cy = pos if pos else (W * (.15 + .7 * ((t * .35 + r.random()) % 1)), H * .22)
    for rr, a in ((480, 70), (240, 120), (100, 230)): d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=color + (a,))
    vx, vy = W / 2 - cx, H / 2 - cy
    for k, s in enumerate((.4, .8, 1.3, 1.7)):
        px, py = cx + vx * s * 1.4, cy + vy * s * 1.4; rr = 40 + 30 * k; d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(255, 220, 160, 80))
    d.line([(cx - 700, cy), (cx + 700, cy)], fill=color + (120,), width=6)
    g = lay.filter(ImageFilter.GaussianBlur(14)); base.alpha_composite(g); base.alpha_composite(g)

def G_light_leak(base, t, seed=0, colors=((255, 120, 40), (255, 40, 90), (255, 200, 80))):
    """G15 · Vazamento de luz (manchas quentes que passam)."""
    r = random.Random(seed); lay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(4):
        x = (r.uniform(-.3, 1.3) + t * r.uniform(.05, .2)) % 1.6 - .3; y = r.uniform(0, 1); rr = r.uniform(.25, .5)
        d.ellipse(((x - rr) * W / 4, (y - rr) * H / 4, (x + rr) * W / 4, (y + rr) * H / 4), fill=r.choice(colors) + (150,))
    lay = lay.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BILINEAR)
    base.paste(ImageChops.screen(base.convert("RGB"), lay.convert("RGB")).convert("RGBA"), (0, 0))

def G_sticker(base, txt, cx, cy, t, t0, bg=OR, fg=BK, rot=6, size=100, sub=None):
    """G16 · Selo/adesivo que estoura na tela (datas, preço, local)."""
    if t < t0: return
    f = font("Anton", size); bb = f.getbbox(txt); w = bb[2] + 80; h = bb[3] + (110 if sub else 70)
    st = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle((10, 10, w + 10, h + 10), 28, fill=bg + (255,), outline=WH + (255,), width=6)
    if sub: sd.text(((w + 20) / 2, 55), sub, font=font("BebasNeue", 56), fill=fg, anchor="mm")
    sd.text(((w + 20) / 2, h - (h - 20) / 2 + (25 if sub else 0) + 10), txt, font=f, fill=fg, anchor="mm")
    paste_c(base, st, cx, cy, ease_elastic((t - t0) / .6), 1, rot)

def G_split(base, frames, t):
    """G17 · Tela dividida (2 ou 3 vídeos ao mesmo tempo)."""
    n = len(frames); h = H // n
    for i, fr in enumerate(frames):
        f = fr.resize((W, int(W * fr.height / fr.width))); y0 = (f.height - h) // 2
        base.paste(rgba(f.crop((0, y0, W, y0 + h))), (0, i * h))
    d = ImageDraw.Draw(base)
    for i in range(1, n): d.line([(0, i * h), (W, i * h)], fill=WH + (255,), width=8)

# =====================================================================
# TRANSIÇÕES (aplicar nos quadros perto do corte; p = -1..1, 0 = corte)
# =====================================================================
def X_whip(im, p, vertical=False):
    """X1 · Chicote: borrão de movimento forte no corte."""
    amt = max(0., 1 - abs(p)) * 280
    if amt < 2: return im
    a = np.asarray(im.convert("RGB")).astype(np.float32); acc = np.zeros_like(a); n = 9
    for i in range(n): acc += np.roll(a, int((i - n // 2) * amt / n), axis=0 if vertical else 1)
    return Image.fromarray((acc / n).astype(np.uint8))

def X_glitch(im, p, seed=0):
    """X2 · Glitch RGB com fatias deslocadas."""
    amt = max(0., 1 - abs(p)) * 45; r = random.Random(seed); a = np.asarray(im.convert("RGB")).copy()
    a[:, :, 0] = np.roll(a[:, :, 0], int(amt), 1); a[:, :, 2] = np.roll(a[:, :, 2], -int(amt), 1)
    for _ in range(int(amt / 4) + 2):
        y = r.randint(0, H - 60); hh = r.randint(10, 70); a[y:y + hh] = np.roll(a[y:y + hh], r.randint(-int(amt * 3) - 1, int(amt * 3) + 1), 1)
    return Image.fromarray(a)

def X_flash(im, p, color=WH):
    """X3 · Flash (branco ou cor da marca)."""
    return Image.blend(im.convert("RGB"), Image.new("RGB", im.size, color), max(0, .85 - abs(p) * 1.6))

def X_zoom_punch(im, p):
    """X4 · Zoom-soco: entra/saí com zoom rápido."""
    s = 1 + .35 * max(0, 1 - abs(p)); w, h = W / s, H / s
    return im.crop((int((W - w) / 2), int((H - h) / 2), int((W + w) / 2), int((H + h) / 2))).resize((W, H), Image.BILINEAR)

def X_film_burn(im, p, seed=0):
    """X5 · Queima de filme (laranja/branco estourado)."""
    k = max(0, 1 - abs(p)); r = random.Random(seed); lay = Image.new("RGB", (W // 6, H // 6), (0, 0, 0)); d = ImageDraw.Draw(lay)
    for _ in range(6):
        x, y = r.uniform(0, W / 6), r.uniform(0, H / 6); rr = r.uniform(30, 120) * k
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=r.choice([(255, 120, 20), (255, 220, 150), (255, 60, 20)]))
    lay = lay.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR)
    return ImageChops.screen(im.convert("RGB"), Image.blend(Image.new("RGB", (W, H)), lay, min(1, k * 1.4)))

def X_wipe(im_a, im_b, prog, angle=25, color=OR, band=60):
    """X6 · Cortina diagonal com faixa colorida fina entre as cenas."""
    m = Image.new("L", (W * 2, H * 2), 0); d = ImageDraw.Draw(m); x = -W + prog * 3 * W
    x = prog * 2 * W
    if x > 0: d.rectangle((0, 0, x, H * 2), fill=255)
    m = m.rotate(angle, center=(W, H)).crop((W // 2, H // 2, W // 2 + W, H // 2 + H))
    out = Image.composite(im_b.convert("RGB"), im_a.convert("RGB"), m)
    e = m.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(band // 4 * 2 + 1))
    return Image.composite(Image.new("RGB", (W, H), color), out, e)

def X_shake(im, p, t, amp=30, seed=0):
    """X7 · Tremor de câmera (impacto)."""
    k = max(0, 1 - abs(p)); r = random.Random(seed + int(t * 60))
    dx, dy = r.uniform(-amp, amp) * k, r.uniform(-amp, amp) * k
    s = 1.06; w, h = W / s, H / s
    return im.crop((int((W - w) / 2 + dx), int((H - h) / 2 + dy), int((W + w) / 2 + dx), int((H + h) / 2 + dy))).resize((W, H))

def X_paper_tear(im_a, im_b, prog, seed=0):
    """X8 · Papel rasgado revelando a próxima cena."""
    r = random.Random(seed); y = H * (1 - ease_in_out(prog)); pts = [(0, H)]
    for x in range(0, W + 40, 40): pts.append((x, y + r.uniform(-40, 40)))
    pts += [(W, H)]
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon(pts, fill=255)
    out = Image.composite(im_b.convert("RGB"), im_a.convert("RGB"), m)
    d = ImageDraw.Draw(out); d.line(pts[1:-1], fill=CREAM, width=18); d.line([(x, yy + 10) for x, yy in pts[1:-1]], fill=(180, 170, 150), width=4)
    return out

def X_spin(im, p):
    """X9 · Giro rápido com borrão."""
    k = max(0, 1 - abs(p)); out = im.rotate(k * 35 * (1 if p < 0 else -1), resample=Image.BILINEAR)
    return X_zoom_punch(out.filter(ImageFilter.GaussianBlur(k * 10)), p * .7)

def speed_ramp_times(n_out, n_in, slow_center=.5, slow=.35):
    """X10 · Rampa de velocidade: devolve, p/ cada quadro de saída, qual quadro de entrada usar
    (acelera, fica lento no meio, acelera de novo)."""
    w = np.array([1 - (1 - slow) * math.exp(-((i / n_out - slow_center) ** 2) / .01) for i in range(n_out)])
    c = np.cumsum(w); c = c / c[-1] * (n_in - 1); return c.astype(int)

# =====================================================================
# SOM (procedural — cada semente gera uma variação nova)
# =====================================================================
SR = 48000
def _st(x): return np.stack([x, x], 1)
def _lp(x, k):
    try:
        from scipy.signal import lfilter
        return lfilter([k], [1, -(1 - k)], x)
    except ImportError:
        y = np.empty_like(x); a = 0.0
        for i in range(len(x)): a += k * (x[i] - a); y[i] = a
        return y
def S_whoosh(d=.5, seed=0, up=True):
    r = np.random.default_rng(seed); n = int(d * SR); nz = r.standard_normal(n)
    fc = np.linspace(.02, .35, n) if up else np.linspace(.35, .02, n)
    y = np.empty(n); a1 = a2 = 0.
    for i in range(n): a1 += fc[i] * (nz[i] - a1); a2 += fc[i] * (a1 - a2); y[i] = a1 - a2 * .6
    y *= np.sin(np.linspace(0, np.pi, n)) ** 1.5; y /= np.abs(y).max() + 1e-9; pan = np.linspace(-.6, .6, n)
    return np.stack([y * (1 - pan) * .5, y * (1 + pan) * .5], 1)
def S_impact(d=1.2, seed=0):
    r = np.random.default_rng(seed); n = int(d * SR); t = np.arange(n) / SR; f0 = r.uniform(45, 70)
    boom = np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-t * 3) + 30) / SR) * np.exp(-t * 3.2)
    return _st(np.tanh((boom + r.standard_normal(n) * np.exp(-t * 25) * .5) * 1.8) * .9)
def S_riser(d=1.5, seed=0):
    r = np.random.default_rng(seed); n = int(d * SR); t = np.arange(n) / SR; f = r.uniform(150, 260) * (8 ** (t / d))
    return _st((np.sin(2 * np.pi * np.cumsum(f) / SR) * .3 + r.standard_normal(n) * .25 * (t / d)) * (t / d) ** 2)
def S_glitch(d=.3, seed=0):
    r = np.random.default_rng(seed); n = int(d * SR); y = np.zeros(n); k = 0
    while k < n:
        L = int(r.uniform(.008, .03) * SR); seg = np.sign(np.sin(2 * np.pi * r.uniform(200, 1800) * np.arange(L) / SR)) * r.uniform(.2, .6)
        if r.random() < .4: seg = r.standard_normal(L) * .4
        y[k:k + L] = seg[:max(0, min(L, n - k))]; k += L + int(r.uniform(0, .015) * SR)
    return _st(np.round(y * 6) / 6 * .6)
def S_pop(seed=0):
    r = np.random.default_rng(seed); n = int(.12 * SR); t = np.arange(n) / SR; f = r.uniform(700, 1200)
    return _st(np.sin(2 * np.pi * (f - 5000 * t) * t) * np.exp(-t * 40) * .6)
def S_beep(f=1800, d=.06, seed=0): n = int(d * SR); t = np.arange(n) / SR; return _st(np.sin(2 * np.pi * f * t) * np.exp(-t * 30) * .35)
def S_scribble(d=.5, seed=0):
    r = np.random.default_rng(seed); n = int(d * SR); nz = r.standard_normal(n); m = (np.sin(2 * np.pi * r.uniform(6, 12) * np.arange(n) / SR) > 0) * 1.
    return _st((_lp(nz, .25) - _lp(nz, .03)) * m * .9)
def S_shutter(seed=0):
    r = np.random.default_rng(seed); n = int(.09 * SR); y = r.standard_normal(n) * np.exp(-np.arange(n) / (.012 * SR)); y2 = np.zeros(n); o = int(.04 * SR); y2[o:] = y[:n - o] * .7
    return _st((y + y2) * .5)
def S_scratch(seed=0):
    """Arranhão de disco de vinil."""
    r = np.random.default_rng(seed); n = int(.5 * SR); t = np.arange(n) / SR
    sp = np.sin(2 * np.pi * 3 * t) * 900 + 1100; y = np.sin(2 * np.pi * np.cumsum(sp) / SR) * .4 + _lp(r.standard_normal(n), .3) * .5
    return _st(y * np.minimum(1, (.5 - t) * 8))
def S_subdrop(seed=0):
    n = int(1.5 * SR); t = np.arange(n) / SR; return _st(np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 1.6) + 25) / SR) * np.exp(-t * 1.5) * .9)
def S_ding(seed=0):
    r = np.random.default_rng(seed); n = int(1.2 * SR); t = np.arange(n) / SR; f = r.choice([880, 1046, 1318, 1568])
    return _st((np.sin(2 * np.pi * f * t) + .4 * np.sin(2 * np.pi * f * 2.76 * t)) * np.exp(-t * 3.5) * .4)
def S_laser(seed=0):
    n = int(.35 * SR); t = np.arange(n) / SR; return _st(np.sign(np.sin(2 * np.pi * np.cumsum(2400 * np.exp(-t * 9) + 120) / SR)) * np.exp(-t * 7) * .3)
def S_crowd(d=3.0, seed=0):
    """Público gritando/aplaudindo (sintético)."""
    r = np.random.default_rng(seed); n = int(d * SR); y = _lp(r.standard_normal(n), .08) * 3
    for _ in range(int(d * 40)):
        i = r.integers(0, n - 2000); y[i:i + 2000] += r.standard_normal(2000) * np.exp(-np.arange(2000) / 300) * .6
    env = np.minimum(1, np.arange(n) / (.4 * SR)) * np.minimum(1, (n - np.arange(n)) / (.6 * SR))
    return _st(y * env * .35)
def S_pour(d=2.0, seed=0):
    """Chopp caindo no copo (chiado com bolhas)."""
    r = np.random.default_rng(seed); n = int(d * SR); y = (_lp(r.standard_normal(n), .4) - _lp(r.standard_normal(n), .02)) * .5
    for _ in range(int(d * 60)):
        i = r.integers(0, n - 800); f = r.uniform(600, 2000); tt = np.arange(800) / SR; y[i:i + 800] += np.sin(2 * np.pi * f * (1 + tt * 30) * tt) * np.exp(-tt * 150) * .25
    return _st(y * np.minimum(1, np.arange(n) / 4000))

SFX_ALL = {"whoosh": S_whoosh, "impacto": S_impact, "subida": S_riser, "glitch": S_glitch, "pop": S_pop, "bipe": S_beep,
           "caneta": S_scribble, "obturador": S_shutter, "scratch_vinil": S_scratch, "grave_caindo": S_subdrop, "sino": S_ding,
           "laser": S_laser, "publico": S_crowd, "chopp_caindo": S_pour}

def write_wav(path, x):
    import wave
    x = x / max(1e-9, np.abs(x).max()) * .95; out = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())

# =====================================================================
# SEGMENTAÇÃO (recorte da pessoa) — usado por T2 e G4
# =====================================================================
_SESS = None
def person_mask(im):
    """Máscara da pessoa (0-255, 1080x1920) com o modelo U2Net (grátis, roda aqui)."""
    global _SESS
    import onnxruntime as ort
    if _SESS is None:
        cands = [ROOT + "/src/u2net_human_seg.onnx", ROOT + "/u2net_human_seg.onnx", "/mnt/data/u2net_human_seg.onnx"]
        path = next((c for c in cands if os.path.exists(c)), None)
        if path is None:
            raise RuntimeError("Modelo de recorte nao encontrado (u2net_human_seg.onnx). Sem ele, use os efeitos que nao precisam de recorte (todos menos T2 e G4).")
        _SESS = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    a = np.asarray(im.convert("RGB")); x = cv2.resize(a, (320, 320)).astype(np.float32) / 255
    x = ((x - [.485, .456, .406]) / [.229, .224, .225]).transpose(2, 0, 1)[None].astype(np.float32)
    o = _SESS.run(None, {_SESS.get_inputs()[0].name: x})[0][0, 0]; o = (o - o.min()) / (o.max() - o.min() + 1e-6)
    m = cv2.GaussianBlur(cv2.resize(o, (im.width, im.height)), (0, 0), 2)
    return np.clip((m * 255 - 60) * 1.6, 0, 255).astype(np.uint8)
