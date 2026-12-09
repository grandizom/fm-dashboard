import subprocess, json, math, sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
import fx
from fx import *

MASKS = np.load("src/masks_s2.npy"); FACES = json.load(open("src/faces_s2.json"))
fb = []; last = [100, 700, 700, 700]
for f_ in FACES:
    f_ = f_ or last; last = [.7 * l + .3 * v for l, v in zip(last, f_)]; fb.append(last[:])

def clip(path, start, n=60):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"select=gte(n\\,{start})", "-vsync", "0", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    k = len(p) // (W * H * 3)
    fr = [Image.frombytes("RGB", (W, H), p[i * W * H * 3:(i + 1) * W * H * 3]) for i in range(k)]
    while len(fr) < n: fr.append(fr[-1])
    return fr

BEER = ("src/s3.mp4", 30); BEER2 = ("src/s4.mp4", 20); POUR = ("src/s1.mp4", 20); FER = ("src/s2.mp4", 0)
def mask(i):
    m = cv2.GaussianBlur(cv2.resize(MASKS[min(i, 300)], (W, H)), (0, 0), 2)
    return np.clip((m.astype(np.float32) - 60) * 1.6, 0, 255).astype(np.uint8)
def person(im, i):
    p = rgba(im.copy()); p.putalpha(Image.fromarray(mask(i))); return p

EMO = ["beer_mug", "guitar", "fire", "sign_of_the_horns", "musical_notes", "glowing_star", "collision", "party_popper", "cut_of_meat", "high_voltage"]

def d_L1(im, t, i): return L_selective(im)
def d_L2(im, t, i): return L_teal_orange(im, .9)
def d_L3(im, t, i): return L_vhs(im, t)
def d_L4(im, t, i): return L_film8mm(im, t)
def d_L5(im, t, i): return L_halftone(L_selective(im), 60)
def d_L6(im, t, i): return L_bloom(im, 1.0, 160)
def d_L7(im, t, i): return L_duotone(im)
def d_L8(im, t, i): return L_pixel(im, 16)
def d_L9(im, t, i): return L_thermal(im)
def d_L10(im, t, i): return L_comic(im)

def d_T1(im, t, i):
    b = rgba(im); T_pop(b, "TEM", 540, 520, t, .1, 1.8, 220, WH); T_pop(b, "ROCK 80", 540, 760, t, .45, 1.8, 250, OR, rot=-4); return b
def d_T2(im, t, i):
    bg = L_selective(im, dark=.6, keep=False); return T_behind(bg, person(im, i), "ROCK", 540, 560, t, .1, 1.8, 400)
def d_T3(im, t, i): b = rgba(im); T_ransom(b, "DIAS 12 E 13", 540, 500, t, .1, 1.9, 150, seed=7); return b
def d_T4(im, t, i): b = rgba(L_selective(im, dark=.7)); T_typewriter(b, "> ROCK 80 FESTIVAL_", 70, 500, t, .1, 14, 62); T_typewriter(b, "> ATERRO // POSTO 3", 70, 600, t, 1.0, 16, 50, OR); return b
def d_T5(im, t, i):
    b = rgba(im); T_karaoke(b, [("TEM", .2, .5), ("ROCK", .5, .9), ("80", .9, 1.2), ("NO", 1.2, 1.35), ("ATERRO!", 1.35, 1.9)], t); return b
def d_T6(im, t, i): b = rgba(L_selective(im, dark=.45)); T_neon(b, "ROCK 80", 540, 500, t); T_neon(b, "OPEN", 540, 760, t, 120, NEON, "Monoton", seed=4); return b
def d_T7(im, t, i): b = rgba(im); T_outline_fill(b, "CHOPP", 540, 520, t, .1, 1.3); return b
def d_T8(im, t, i): b = rgba(im); T_extrude(b, "ROCK", 540, 480, t); T_extrude(b, "80", 540, 720, t, 260, OR, RED); return b
def d_T9(im, t, i): b = rgba(im); T_glitch(b, "AO VIVO", 540, 520, t); return b
def d_T10(im, t, i): b = rgba(im); T_counter(b, 540, 520, t, .1, 1.4, 0, 400, "+", "", 300); T_pop(b, "EDIÇÕES", 540, 760, t, .6, 1.9, 140, WH); return b
def d_T11(im, t, i): b = rgba(im); T_ticker(b, "FESTIVAL DE COSTELA NA RODA GIGANTE", 1600, t); return b
def d_T12(im, t, i): b = rgba(im); T_handwrite(b, "Imperdível!", 540, 520, t, .1); return b

def d_G1(im, t, i): b = rgba(im); G_face_mesh(b, fb[i], t); return b
def d_G2(im, t, i): b = rgba(im); G_eye_rings(b, fb[i], t); return b
def d_G3(im, t, i): b = rgba(L_selective(im)); G_orbit(b, 560, 1200, 320, 95, t, ["CHOPP", "ARTESANAL"]); return b
def d_G4(im, t, i):
    b = rgba(L_selective(im, dark=.8, keep=False)); bx = fb[i]; G_outline(b, MASKS[i], t / .7, i // 3); G_crown(b, bx, (t - .5) / .4); return b
def d_G5(im, t, i): b = rgba(im); G_rec(b, t); return b
def d_G6(im, t, i): b = rgba(im); G_float_icons(b, t, .1, EMO[:7], seed=3); return b
def d_G7(im, t, i): b = rgba(im); G_rain(b, t, ["beer_mug", "clinking_beer_mugs", "musical_note", "fire", "red_heart"], 2); return b
def d_G8(im, t, i): b = rgba(im); G_arrow(b, (200, 400), (480, 900), t / .6, WH); T_handwrite(b, "olha o chopp!", 300, 330, t, .7, 90, YEL); return b
def d_G9(im, t, i): b = rgba(im); G_circle(b, 560, 1100, 330, 300, t / .6); return b
def d_G10(im, t, i): b = rgba(im); G_progress(b, t, 2.0); return b
def d_G11(im, t, i): b = rgba(L_selective(im)); G_eq(b, t); return b
def d_G12(im, t, i): b = rgba(L_teal_orange(im, .6)); G_sparks(b, t); return b
def d_G13(im, t, i): b = rgba(im); G_bubbles(b, t, (300, 900, 820, 1500)); return b
def d_G14(im, t, i): b = rgba(im); G_flare(b, t, seed=2); return b
def d_G15(im, t, i): b = rgba(im); G_light_leak(b, t, seed=1); return b
def d_G16(im, t, i): b = rgba(im); G_sticker(b, "12 E 13/12", 720, 520, t, .1, sub="SÁB E DOM"); G_sticker(b, "GRÁTIS", 330, 820, t, .5, YEL, BK, -8, 120); return b

XB = None
def d_X(kind):
    def f(im, t, i):
        global XB
        p = (i - 30) / 12
        other = XB[i]
        cur = im if i < 30 else other
        if kind == "whip": return X_whip(cur, p)
        if kind == "glitch": return X_glitch(cur, p, i)
        if kind == "flash": return X_flash(cur, p, OR if i % 2 else WH)
        if kind == "zoom": return X_zoom_punch(cur, p)
        if kind == "burn": return X_film_burn(cur, p, 3)
        if kind == "wipe": return X_wipe(im, other, min(1, max(0, (i - 18) / 24)))
        if kind == "shake": return X_shake(cur, p * .6, t, 40)
        if kind == "tear": return X_paper_tear(im, other, min(1, max(0, (i - 18) / 24)), 2)
        if kind == "spin": return X_spin(cur, p)
    return f

DEMOS = [
 ("L1", "P&B COM COR SELETIVA", "Só o laranja/dourado continua colorido", BEER, d_L1),
 ("L2", "CINEMA QUENTE", "Sombras azuladas, luz alaranjada (teal & orange)", FER, d_L2),
 ("L3", "FITA VHS", "Linhas, cor borrada, ruído e data de câmera antiga", FER, d_L3),
 ("L4", "FILME 8MM", "Grão, tremor, poeira e riscos", BEER2, d_L4),
 ("L5", "TEXTURA DE REVISTA", "Pontinhos de impressão (halftone)", BEER, d_L5),
 ("L6", "BRILHO NEON", "As luzes vazam e brilham", POUR, d_L6),
 ("L7", "DUAS CORES", "Pôster em preto + laranja (duotone)", FER, d_L7),
 ("L8", "PIXEL 8-BIT", "Visual de videogame antigo", BEER, d_L8),
 ("L9", "CÂMERA TÉRMICA", "Visão de calor", FER, d_L9),
 ("L10", "QUADRINHO", "Contorno preto e cores chapadas", FER, d_L10),
 ("T1", "PALAVRA COM MOLA", "Entra quicando, sai crescendo", BEER, d_T1),
 ("T2", "TEXTO ATRÁS DA PESSOA", "Recorte automático da pessoa", FER, d_T2),
 ("T3", "RECORTE DE REVISTA", "Cada letra um papel diferente — infinitas combinações", FER, d_T3),
 ("T4", "MÁQUINA DE ESCREVER", "Letra por letra com cursor", BEER, d_T4),
 ("T5", "LEGENDA KARAOKÊ", "Palavra falada acende em amarelo", FER, d_T5),
 ("T6", "LETREIRO NEON", "Neon piscando como placa de bar", BEER2, d_T6),
 ("T7", "TEXTO QUE ENCHE", "Contorno vazado que enche de cor", POUR, d_T7),
 ("T8", "TEXTO 3D", "Letras com profundidade balançando", BEER, d_T8),
 ("T9", "TEXTO GLITCH", "Fatiado com cores separadas", FER, d_T9),
 ("T10", "NÚMERO ROLANDO", "Contador até o valor final", BEER2, d_T10),
 ("T11", "LETREIRO CORRENDO", "Tarja fina de TV no rodapé", BEER, d_T11),
 ("T12", "ESCRITA À MÃO", "Caneta + sublinhado rabiscado", BEER, d_T12),
 ("G1", "RASTREAMENTO FACIAL", "Malha de pontos no rosto", FER, d_G1),
 ("G2", "MIRA NOS OLHOS", "Anéis girando + números (HUD)", ("src/s2.mp4", 220), d_G2),
 ("G3", "ANÉIS DE SOM", "Órbita com ondas e etiquetas", BEER, d_G3),
 ("G4", "CONTORNO À MÃO + COROA", "Rabisco em volta da pessoa", ("src/s2.mp4", 100), d_G4),
 ("G5", "CÂMERA GRAVANDO", "REC, cantos e timecode", FER, d_G5),
 ("G6", "ÍCONES 3D FLUTUANDO", "91 ícones 3D grátis (Microsoft Fluent)", ("src/s2.mp4", 130), d_G6),
 ("G7", "CHUVA DE ÍCONES", "Confete de emoji caindo", BEER2, d_G7),
 ("G8", "SETA DESENHADA", "Aponta o que importa", BEER, d_G8),
 ("G9", "CÍRCULO DE DESTAQUE", "Rabisco de marca-texto", BEER2, d_G9),
 ("G10", "BARRA DE PROGRESSO", "Segura quem assiste até o fim", FER, d_G10),
 ("G11", "EQUALIZADOR", "Barras pulando no ritmo", BEER, d_G11),
 ("G12", "FAÍSCAS / BRASA", "Ótimo para costela e fogo", BEER2, d_G12),
 ("G13", "BOLHAS SUBINDO", "Para chopp e bebidas", BEER2, d_G13),
 ("G14", "REFLEXO DE LENTE", "Holofote passando", POUR, d_G14),
 ("G15", "VAZAMENTO DE LUZ", "Manchas quentes de luz", FER, d_G15),
 ("G16", "SELO / ADESIVO", "Datas, preço, local estourando", BEER, d_G16),
 ("X1", "TRANSIÇÃO CHICOTE", "Borrão rápido no corte", BEER, d_X("whip")),
 ("X2", "TRANSIÇÃO GLITCH", "Falha digital RGB", FER, d_X("glitch")),
 ("X3", "FLASH", "Clarão branco/laranja", BEER2, d_X("flash")),
 ("X4", "ZOOM-SOCO", "Zoom rápido no corte", FER, d_X("zoom")),
 ("X5", "QUEIMA DE FILME", "Mancha de luz estourada", BEER, d_X("burn")),
 ("X6", "CORTINA DIAGONAL", "Corte em diagonal com fio de cor", FER, d_X("wipe")),
 ("X7", "TREMOR", "Câmera tremendo no impacto", BEER2, d_X("shake")),
 ("X8", "PAPEL RASGADO", "Rasgo revelando a próxima cena", BEER, d_X("tear")),
 ("X9", "GIRO", "Rotação rápida com borrão", FER, d_X("spin")),
]
OTHER = {"X1": FER, "X2": BEER, "X3": FER, "X4": BEER2, "X5": FER, "X6": BEER, "X7": FER, "X8": FER, "X9": BEER2}

def label(base, code, title, desc, k):
    d = ImageDraw.Draw(base); a = int(235 * min(1, k * 4))
    d.rectangle((0, 0, W, 118), fill=(12, 12, 12, a))
    d.rounded_rectangle((36, 26, 36 + 150, 92), 14, fill=OR + (255,)); d.text((111, 59), code, font=font("Anton", 52), fill=BK, anchor="mm")
    d.text((206, 59), title, font=font("Anton", 58), fill=WH, anchor="lm")
    d.rectangle((0, H - 112, W, H), fill=(12, 12, 12, 220)); d.text((W / 2, H - 56), desc, font=font("BebasNeue", 50), fill=CREAM, anchor="mm")

def card(lines, n=45):
    out = []
    for i in range(n):
        b = Image.new("RGBA", (W, H), BK + (255,)); L_ = b
        T_ransom(L_, "BANCO DE EFEITOS", 540, 620, i / 30, 0, 9, 120, seed=9)
        for k, (txt, sz, col) in enumerate(lines): T_pop(L_, txt, 540, 900 + k * 150, i / 30, .2 + k * .15, 9, sz, col, "Anton", 0, 0)
        out.append(L_.convert("RGB"))
    return out

def main():
    global XB
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    ff = None
    if only is None:
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "showcase_noaudio.mp4"], stdin=subprocess.PIPE)
        for fr in card([("FM PRODUÇÕES", 110, WH), ("47 EFEITOS + SONS", 90, OR), ("VARIAÇÕES INFINITAS", 80, YEL)]): ff.stdin.write(fr.tobytes())
    sheet = []
    for code, title, desc, src, fn in DEMOS:
        if only and code not in only: continue
        frames = clip(src[0], src[1], 60)
        if code.startswith("X"): XB = clip(OTHER[code][0], OTHER[code][1], 60)
        start_i = src[1] if src[0].endswith("s2.mp4") else 0
        for j, im in enumerate(frames):
            t = j / 30
            ii = start_i + j if src[0].endswith("s2.mp4") else j
            out = fn(im, t, ii if not code.startswith("X") else j)
            out = rgba(out); label(out, code, title, desc, t)
            if only:
                if j == 40: sheet.append(out.convert("RGB").resize((270, 480)))
                continue
            ff.stdin.write(out.convert("RGB").tobytes())
        print(code, flush=True)
    if only:
        S = Image.new("RGB", (270 * 6, 480 * ((len(sheet) + 5) // 6)))
        for k, s in enumerate(sheet): S.paste(s, ((k % 6) * 270, (k // 6) * 480))
        S.save("sheet.jpg", quality=85)
    else:
        for fr in card([("ESCOLHA PELO CÓDIGO", 100, WH), ("EX.: T2 + G6 + X2", 100, OR)], 60): ff.stdin.write(fr.tobytes())
        ff.stdin.close(); ff.wait()

if __name__ == "__main__":
    main()
