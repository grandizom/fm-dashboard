"""
MOTOR DE EDIÇÃO — FX BANK FM Produções
Uso:  python editar.py plano.json
O plano (JSON) descreve as cenas, os efeitos por código (L, T, G, X, S) e a trilha.
Ver INSTRUCOES_CHATGPT.md para o formato completo e exemplos.
"""
import json, sys, os, subprocess, math, random
import numpy as np
from PIL import Image, ImageDraw
import fx
from fx import W, H, FFMPEG

CORES = {"laranja": fx.OR, "branco": fx.WH, "preto": fx.BK, "amarelo": fx.YEL, "vermelho": fx.RED,
         "creme": fx.CREAM, "azul": fx.BLUE, "neon": fx.NEON, "rosa": fx.PINK, "verde": (60, 200, 80)}
def cor(v, d=fx.OR):
    if v is None: return d
    if isinstance(v, (list, tuple)): return tuple(v)
    return CORES.get(str(v).lower(), d)

def ler_cena(c, fps):
    ini = float(c.get("inicio", 0)); fim = c.get("fim"); vel = float(c.get("velocidade", 1.0))
    vf = f"setpts=PTS/{vel},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1"
    cmd = [FFMPEG, "-v", "error", "-ss", str(ini)]
    if fim is not None: cmd += ["-t", str(float(fim) - ini)]
    cmd += ["-i", c["video"], "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return [Image.frombytes("RGB", (W, H), raw[i * W * H * 3:(i + 1) * W * H * 3]) for i in range(n)]

def audio_cena(c, sr=48000):
    ini = float(c.get("inicio", 0)); fim = c.get("fim"); vel = float(c.get("velocidade", 1.0))
    cmd = [FFMPEG, "-v", "error", "-ss", str(ini)]
    if fim is not None: cmd += ["-t", str(float(fim) - ini)]
    af = []
    v = vel
    while v > 2.0: af.append("atempo=2.0"); v /= 2
    while v < 0.5: af.append("atempo=0.5"); v /= 0.5
    af.append(f"atempo={v}")
    cmd += ["-i", c["video"], "-vn", "-af", ",".join(af), "-ac", "2", "-ar", str(sr), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    if not raw: return None
    return np.frombuffer(raw, np.int16).reshape(-1, 2).astype(np.float32) / 32768

def aplicar_look(im, codigo, t, seed):
    f = {"L1": lambda: fx.L_selective(im, seed=seed), "L1PB": lambda: fx.L_selective(im, keep=False),
         "L2": lambda: fx.L_teal_orange(im, .8), "L3": lambda: fx.L_vhs(im, t, seed), "L4": lambda: fx.L_film8mm(im, t, seed),
         "L5": lambda: fx.L_halftone(fx.L_selective(im), 50), "L6": lambda: fx.L_bloom(im), "L7": lambda: fx.L_duotone(im),
         "L8": lambda: fx.L_pixel(im), "L9": lambda: fx.L_thermal(im), "L10": lambda: fx.L_comic(im)}.get(codigo)
    return f() if f else im

def efeito(base, e, t, seed):
    c = e["codigo"]; de = float(e.get("de", 0)); ate = float(e.get("ate", 999))
    if t < de - 0.01 or t > ate + 0.3: return
    x = e.get("x", W / 2); y = e.get("y", 600); txt = e.get("texto", ""); tam = e.get("tamanho"); co = cor(e.get("cor"))
    s = e.get("seed", seed)
    if c == "T1": fx.T_pop(base, txt, x, y, t, de, ate, tam or 200, co, e.get("fonte", "Anton"), e.get("giro", 0))
    elif c == "T3": fx.T_ransom(base, txt, x, y, t, de, ate, tam or 140, s)
    elif c == "T4": fx.T_typewriter(base, txt, e.get("x", 70), y, t, de, e.get("velocidade", 16), tam or 60, cor(e.get("cor"), fx.WH))
    elif c == "T5": fx.T_karaoke(base, [(p, a, b) for p, a, b in e["palavras"]], t, e.get("y", 1560), tam or 78)
    elif c == "T6": fx.T_neon(base, txt, x, y, t, tam or 170, cor(e.get("cor"), fx.PINK), e.get("fonte", "Monoton"), True, s)
    elif c == "T7": fx.T_outline_fill(base, txt, x, y, t, de, e.get("duracao", 1.0), tam or 260, co)
    elif c == "T8": fx.T_extrude(base, txt, x, y, t, tam or 220, cor(e.get("cor"), fx.YEL), cor(e.get("cor2"), fx.RED))
    elif c == "T9": fx.T_glitch(base, txt, x, y, t, tam or 220, cor(e.get("cor"), fx.WH), seed=s)
    elif c == "T10": fx.T_counter(base, x, y, t, de, e.get("duracao", 1.5), e.get("de_valor", 0), e.get("ate_valor", 100), e.get("prefixo", ""), e.get("sufixo", ""), tam or 260, co)
    elif c == "T11": fx.T_ticker(base, txt, e.get("y", 1600), t, size=tam or 64)
    elif c == "T12": fx.T_handwrite(base, txt, x, y, t, de, tam or 120, cor(e.get("cor"), fx.RED))
    elif c == "G3": fx.G_orbit(base, x, e.get("y", 1200), e.get("rx", 320), e.get("ry", 95), t, e.get("etiquetas", []))
    elif c == "G5": fx.G_rec(base, t)
    elif c == "G6": fx.G_float_icons(base, t, de, e.get("icones", ["beer_mug", "guitar", "fire"]), s, tam or 170)
    elif c == "G7": fx.G_rain(base, t, e.get("icones", ["beer_mug", "musical_note", "fire"]), s)
    elif c == "G8": fx.G_arrow(base, tuple(e.get("de_ponto", (200, 400))), tuple(e.get("ate_ponto", (480, 900))), (t - de) / .6, cor(e.get("cor"), fx.WH))
    elif c == "G9": fx.G_circle(base, x, e.get("y", 1000), e.get("rx", 300), e.get("ry", 260), (t - de) / .6, cor(e.get("cor"), fx.RED))
    elif c == "G10": fx.G_progress(base, t, e.get("total", 30))
    elif c == "G11": fx.G_eq(base, t)
    elif c == "G12": fx.G_sparks(base, t, s)
    elif c == "G13": fx.G_bubbles(base, t, tuple(e.get("area", (300, 900, 820, 1500))), s)
    elif c == "G14": fx.G_flare(base, t, seed=s)
    elif c == "G15": fx.G_light_leak(base, t, s)
    elif c == "G16": fx.G_sticker(base, txt, x, y, t, de, cor(e.get("cor"), fx.OR), cor(e.get("cor_texto"), fx.BK), e.get("giro", 6), tam or 100, e.get("subtitulo"))

def transicao(cod, im, p, t, prev=None, nxt=None, prog=0, seed=0):
    if cod == "X1": return fx.X_whip(im, p)
    if cod == "X2": return fx.X_glitch(im, p, seed)
    if cod == "X3": return fx.X_flash(im, p)
    if cod == "X4": return fx.X_zoom_punch(im, p)
    if cod == "X5": return fx.X_film_burn(im, p, seed)
    if cod == "X7": return fx.X_shake(im, p, t)
    if cod == "X9": return fx.X_spin(im, p)
    return im

def rock_track(dur, sr=48000, bpm=126, seed=0):
    rng = np.random.default_rng(seed); N = int(dur * sr); out = np.zeros((N, 2)); beat = 60 / bpm
    def place(x, t, g=1):
        i = int(t * sr); j = min(N, i + len(x))
        if j > i: out[i:j] += np.stack([x[:j - i], x[:j - i]], 1) * g
    t_ = np.arange(int(.35 * sr)) / sr; kick = np.sin(2 * np.pi * np.cumsum(50 + 110 * np.exp(-t_ * 30)) / sr) * np.exp(-t_ * 9)
    t_ = np.arange(int(.25 * sr)) / sr; snare = (rng.standard_normal(len(t_)) * .7 + np.sin(2 * np.pi * 190 * t_) * .5) * np.exp(-t_ * 18)
    hat = rng.standard_normal(int(.06 * sr)); hat = (hat - np.r_[0, hat[:-1]]) * np.exp(-np.arange(len(hat)) / (.012 * sr)) * .25
    riffs = [[82.4, 82.4, 98.0, 110.0], [110.0, 98.0, 82.4, 73.4], [82.4, 110.0, 123.5, 98.0], [73.4, 73.4, 87.3, 98.0], [98.0, 87.3, 82.4, 110.0], [82.4, 92.5, 110.0, 82.4]]
    riff = riffs[seed % len(riffs)]
    for b in range(int(dur / (4 * beat)) + 1):
        t0 = b * 4 * beat
        for q in range(4):
            tq = t0 + q * beat
            if q in (0, 2): place(kick, tq, .9)
            if q in (1, 3): place(snare, tq, .55)
            place(hat, tq); place(hat, tq + beat / 2)
        for e in range(8):
            n = int(beat / 2 * .95 * sr); tt = np.arange(n) / sr; y = np.zeros(n); r0 = riff[b % 4]
            for m, a in ((1, 1), (1.5, .8), (2, .6)):
                for det in (-.6, .6): y += a * (2 * ((tt * (r0 * m + det)) % 1) - 1)
            place(np.tanh(y * 2.5) * .45 * np.minimum(1, tt * 200), t0 + e * beat / 2, .5)
    return np.tanh(out * .9) * .8

def main(plano_path):
    P = json.load(open(plano_path)); fps = P.get("fps", 30); saida = P.get("saida", "video_editado.mp4")
    cenas = P["cenas"]; frames_por_cena = []; aud = []
    for c in cenas:
        fr = ler_cena(c, fps); frames_por_cena.append(fr); aud.append(audio_cena(c))
    total = sum(len(f) for f in frames_por_cena); dur = total / fps
    tmp = saida + ".noaudio.mp4"
    ff = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    g = 0; inicios = []
    for k, (c, fr) in enumerate(zip(cenas, frames_por_cena)):
        inicios.append(g / fps); n = len(fr); seed = c.get("seed", k)
        zoom_ate = c.get("zoom", 0.0)
        for i, im in enumerate(fr):
            t = i / fps; tg = g / fps
            if zoom_ate:
                z = 1 + zoom_ate * i / max(1, n); w_, h_ = W / z, H / z
                im = im.crop((int((W - w_) / 2), int((H - h_) / 2), int((W + w_) / 2), int((H + h_) / 2))).resize((W, H))
            for L in (c.get("look") or "").split("+"):
                if L: im = aplicar_look(im, L.strip(), t, seed)
            # transição de entrada (desta cena) e de saída (para a próxima)
            tin = cenas[k - 1].get("transicao") if k > 0 else None
            tout = c.get("transicao")
            if tin and i < 4: im = transicao(tin, im, i / 4, t, seed=seed)
            if tout and n - i <= 4 and k < len(cenas) - 1: im = transicao(tout, im, -(n - i - 1) / 4, t, seed=seed)
            base = fx.rgba(im)
            for e in c.get("efeitos", []): efeito(base, e, t, seed)
            for e in P.get("efeitos_globais", []): efeito(base, e, tg, 0)
            if P.get("vinheta", True): base = fx.vignette(base, .45)
            ff.stdin.write(base.convert("RGB").tobytes()); g += 1
    ff.stdin.close(); ff.wait()
    # ---------- áudio
    sr = 48000; N = int(dur * sr) + sr; mix = np.zeros((N, 2))
    def place(x, t, gain=1.0):
        i = int(t * sr)
        if i < 0: x = x[-i:]; i = 0
        j = min(N, i + len(x))
        if j > i: mix[i:j] += x[:j - i] * gain
    vol_orig = P.get("volume_audio_original", 0.8)
    for k, (c, a) in enumerate(zip(cenas, aud)):
        if a is not None and c.get("audio_original", True): place(a, inicios[k], c.get("volume", vol_orig))
    mus = P.get("musica", "rock")
    if mus:
        if mus == "rock": m = rock_track(dur + 1, bpm=P.get("bpm", 126), seed=P.get("musica_seed", random.randint(0, 999)))
        else:
            raw = subprocess.run([FFMPEG, "-v", "error", "-i", mus, "-ac", "2", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True).stdout
            m = np.frombuffer(raw, np.int16).reshape(-1, 2).astype(np.float32) / 32768
        vol = np.full(len(m), P.get("volume_musica", 0.5))
        for a, b in P.get("abaixar_musica", []):  # trechos com fala: música baixa
            vol[int(a * sr):int(b * sr)] = P.get("volume_musica_fala", 0.12)
        fade = int(1.0 * sr); vol[-fade:] *= np.linspace(1, 0, fade)
        place(m * vol[:, None], 0)
    for k in range(1, len(cenas)):
        if cenas[k - 1].get("transicao"): place(fx.S_whoosh(.5, seed=k), inicios[k] - .3, .6); place(fx.S_impact(.8, seed=k), inicios[k], .35)
    for s in P.get("sons", []):
        fn = {"S1": lambda: fx.S_whoosh(seed=s.get("seed", 0)), "S2": lambda: fx.S_impact(seed=s.get("seed", 0)), "S3": lambda: fx.S_riser(s.get("duracao", 1.5)),
              "S4": lambda: fx.S_glitch(), "S5": lambda: fx.S_pop(s.get("seed", 0)), "S6": lambda: fx.S_beep(), "S7": lambda: fx.S_scribble(),
              "S8": lambda: fx.S_shutter(), "S9": lambda: fx.S_scratch(), "S10": lambda: fx.S_subdrop(), "S11": lambda: fx.S_ding(),
              "S12": lambda: fx.S_laser(), "S13": lambda: fx.S_crowd(s.get("duracao", 3)), "S14": lambda: fx.S_pour(s.get("duracao", 2))}.get(s["codigo"])
        if fn: place(fn(), float(s["em"]) - (s.get("antes", 0)), s.get("volume", .7))
    mix = np.tanh(mix[:int(dur * sr)] * 1.05) * .92
    fx.write_wav(saida + ".wav", mix)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", tmp, "-i", saida + ".wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", saida])
    os.remove(tmp); os.remove(saida + ".wav")
    print("PRONTO:", saida, f"{dur:.1f}s")

if __name__ == "__main__":
    main(sys.argv[1])
