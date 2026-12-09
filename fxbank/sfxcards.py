import fx, numpy as np, subprocess
from fx import *
from PIL import Image, ImageDraw
items=list(fx.SFX_ALL.items())
NAMES={"whoosh":"WHOOSH (VENTO)","impacto":"IMPACTO","subida":"SUBIDA (RISER)","glitch":"GLITCH DIGITAL","pop":"POP / ESTOURO","bipe":"BIPE","caneta":"CANETA RISCANDO","obturador":"CLIQUE DE CÂMERA","scratch_vinil":"SCRATCH DE VINIL","grave_caindo":"GRAVE CAINDO","sino":"SINO / DING","laser":"LASER","publico":"PÚBLICO","chopp_caindo":"CHOPP CAINDO"}
DUR=1.6; F=int(DUR*30)
ff=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-c:v","libx264","-crf","22","-pix_fmt","yuv420p","sfx_cards.mp4"],stdin=subprocess.PIPE)
audio=np.zeros((int(len(items)*DUR*SR)+SR,2))
for k,(name,fn) in enumerate(items):
    x=fn(seed=17); x=x/ (np.abs(x).max()+1e-9)*.9
    i0=int(k*DUR*SR+0.15*SR); audio[i0:i0+min(len(x),int((DUR-.2)*SR))]+=x[:int((DUR-.2)*SR)]
    env=np.abs(x[:,0]); n=60; seg=max(1,len(env)//n); bars=[env[j*seg:(j+1)*seg].max() if j*seg<len(env) else 0 for j in range(n)]
    for f in range(F):
        t=f/30; b=Image.new("RGBA",(W,H),BK+(255,)); d=ImageDraw.Draw(b)
        d.rounded_rectangle((80,560,80+260,680),20,fill=OR+(255,)); d.text((210,620),f"S{k+1}",font=font("Anton",90),fill=BK,anchor="mm")
        d.text((W/2,820),NAMES[name],font=font("Anton",110),fill=WH,anchor="mm")
        d.text((W/2,950),"5 variações no pacote · infinitas no código",font=font("BebasNeue",56),fill=CREAM,anchor="mm")
        p=min(1,max(0,(t-.15)/(len(x)/SR)))
        for j,v in enumerate(bars):
            h=20+380*v; x0=90+j*15
            col=OR if j/n<=p else (90,90,90)
            d.rounded_rectangle((x0,1300-h/2,x0+10,1300+h/2),4,fill=col+(255,))
        d.text((W/2,300),"SONS",font=font("Anton",140),fill=OR,anchor="mm")
        ff.stdin.write(b.convert("RGB").tobytes())
ff.stdin.close(); ff.wait()
fx.write_wav("sfx_cards.wav",audio[:int(len(items)*DUR*SR)])
print("ok")
