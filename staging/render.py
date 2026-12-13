#!/usr/bin/env python3
"""Renderer Day 07 Kunci Kamar — v2 aturan visual 2026-12-13.
Kamera dinamis halus default semua shot non-hold (push/pull/pan/
parallax bergantian deterministik, amplitudo kecil, easing smoothstep;
hold kunci tercatat dikecualikan), lampu L2/L6/L7/L3 glow pulse+spill
seirama (flicker C31, blackout C52 tetap), sprite sprites-v2/ utama
fallback sprites/ per file (figuran baru fallback pose lama bila v2
belum ada), nama -dekat dilarang/dipotong ke kanonik.
Sumber waktu: audio/timing-final.json + audio/alignment.json + audio/subtitle-units.json
Shot plan: plan_day05.py (PLAN dict chunk->[(frac,shot)]).
Usage: --seg N | --t0 --t1 --out | --stills | --plan-json
"""
import json, math, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W,H,FPS=1920,1080,24
HERE=Path(__file__).resolve().parent
SPR_V2=HERE/"sprites"; SPR_OLD=HERE/"sprites"
REF=HERE/"referensi"/"lokasi"; SEG_DIR=HERE/"segments"; FRAMES=HERE/"frames-check"
# figuran baru v2 -> pose lama terdekat, HANYA bila file v2/old belum ada
SPR_FALLBACK={}
SPRITE_SOURCES={}
def sprite_path(name,flip=False):
    """sprites-v2 dulu, lalu sprites/; varian -flip file bila ada."""
    if name.endswith("-dekat"): name=name[:-6]
    cands=[name+"-flip",name] if flip else [name]
    for d in (SPR_V2,SPR_OLD):  # v2 base+flip-code > file flip lama (style konsisten)
        for cand in cands:
            q=d/f"{cand}.png"
            if q.exists():
                SPRITE_SOURCES[name]=str(q.relative_to(HERE))
                return q,(flip and cand==name)
    fb=SPR_FALLBACK.get(name)
    if fb:
        q,need=sprite_path(fb,flip)
        SPRITE_SOURCES[name]=f"FALLBACK->{fb}:{SPRITE_SOURCES.get(fb)}"
        return q,need
    raise FileNotFoundError(f"sprite {name} tidak ada di sprites-v2/ maupun sprites/")
sys.path.insert(0,str(HERE))
from plan_day07 import PLAN, BG_FILES, SPEAKER

T=json.load(open(HERE/"audio"/"timing-final.json"))
TOTAL=float(T.get("total_durasi_s") or T.get("total_s") or T["total_durasi"])
AL=json.load(open(HERE/"audio"/"alignment.json"))
_chunks=AL["chunk"] if "chunk" in AL else AL["chunks"]
CH={}
for c in _chunks:
    lab=c.get("label") or c.get("id")
    CH[lab]={"t_start":float(c.get("episode_start",c.get("t_start"))),
             "t_end":float(c.get("episode_end",c.get("t_end")))}
CH["C0"]={"t_start":0.0,"t_end":float(T["cold_open"]["end"] if isinstance(T.get("cold_open"),dict) else T.get("cold_open_s",5.0))}
# chunk berikutnya mulai setelah jeda; shot tahan sampai chunk berikut
labs=sorted(CH,key=lambda x:int(x[1:]))
for i,lab in enumerate(labs):
    nxt=CH[labs[i+1]]["t_start"] if i+1<len(labs) else TOTAL
    CH[lab]["hold_end"]=max(CH[lab]["t_end"],nxt)
SUBS=json.load(open(HERE/"audio"/"subtitle-units.json"))
SUBS=SUBS.get("units") or SUBS.get("unit") if isinstance(SUBS,dict) else SUBS
for _u in SUBS:
    _u.setdefault("t_start",_u.get("start")); _u.setdefault("t_end",_u.get("end"))
JUMPS=[float(T["jumpscare1"]["t"]),float(T["jumpscare2"]["t"])]
DENTUM_T=float(T["dentum"]["t"])
GRADES={"malam":(1.0,(1,1,1)),"gelap":(0.66,(0.95,0.98,1.05)),
"gelap_total":(0.42,(0.92,0.97,1.06)),"remang":(0.78,(0.98,0.99,1.03)),
"pagi":(1.17,(1.04,1.02,0.96)),"siang":(1.24,(1.02,1.02,1.0)),
"sore":(1.06,(1.09,0.99,0.88)),"senja":(0.94,(1.10,0.96,0.84)),
"dingin":(0.88,(0.92,0.98,1.08)),"lampu_padam":(0.5,(0.94,0.98,1.06))}

def clamp01(x): return max(0.0,min(1.0,x))
def smooth(u): u=clamp01(u); return u*u*(3-2*u)

def chunk_at(t):
    prev=labs[0]
    for lab in labs:
        s,e=CH[lab]["t_start"],CH[lab]["hold_end"]
        if s<=t<e:
            dur=max(0.01,CH[lab]["t_end"]-s)
            return lab,clamp01((t-s)/dur)
        if t<s: return prev,1.0
        prev=lab
    return labs[-1],1.0

def shot_at(t):
    lab,u=chunk_at(t); s,e=CH[lab]["t_start"],CH[lab]["t_end"]
    plan=PLAN[lab]; prev=0.0
    for idx,(frac,shot) in enumerate(plan):
        if u<=frac or frac==plan[-1][0]:
            t0,t1=s+prev*(e-s),s+frac*(e-s)
            eff_t1=CH[lab]["hold_end"] if idx==len(plan)-1 else t1
            sub=0; st0,st1=t0,eff_t1
            if not shot.get("hold") and (eff_t1-t0)>8.5:
                n=math.ceil((eff_t1-t0)/7.0)
                sub=min(n-1,max(0,int((t-t0)/((eff_t1-t0)/n))))
                st0,st1=t0+sub*(eff_t1-t0)/n,t0+(sub+1)*(eff_t1-t0)/n
            return lab,shot,t0,t1,sub,idx,st0,st1
        prev=frac
    raise AssertionError(lab)

# --- kamera dinamis halus (aturan 5) ---
CAM_PATTERN=["push","pan_r","parallax","pull","pan_l","push","parallax",
             "pan_r","pull","pan_l","parallax","push","pan_l","pull","pan_r"]
def cam_move(lab,idx,sub,shot):
    if shot.get("cam"): return shot["cam"]
    if shot.get("push"): return "push"
    if shot.get("hold"): return "static"
    return CAM_PATTERN[(int(lab[1:])*3+idx*5+sub)%len(CAM_PATTERN)]
def camera_at(lab,idx,sub,shot,u_sub):
    """-> (z,cc,par_dx,move). Amplitudo kecil: dz<=0.085, pan<=130px
    per sub-shot ~7dtk, parallax sprite<=14px lawan BG. Smoothstep,
    tanpa nudge berdenyut."""
    move=cam_move(lab,idx,sub,shot); e=smooth(u_sub)
    cc=list(shot.get("cc") or ((shot["hl"][0],shot["hl"][1]) if shot.get("hl") else (960,570)))
    par=0.0
    if move=="static":
        return 1.0,tuple(cc),0.0,move
    if move=="push":
        z0,z1=shot.get("push",(1.03,1.115)); z=z0+(z1-z0)*e
    elif move=="pull":
        z=1.115-0.085*e
    elif move in ("pan_l","pan_r"):
        d=1 if move=="pan_r" else -1; z=1.09
        cc[0]=960+d*(-65+130*e)+((sub%3)-1)*40; cc[1]=570
    elif move=="parallax":
        d=1 if (int(lab[1:])+sub)%2==0 else -1; z=1.07
        cc[0]=960+d*(-50+100*e); cc[1]=570; par=-d*14*(2*e-1)
    else:
        raise ValueError(move)
    return z,tuple(cc),par,move

def plan_shots():
    out=[]
    for lab in labs:
        s,e=CH[lab]["t_start"],CH[lab]["t_end"]; prev=0.0
        for idx,(frac,shot) in enumerate(PLAN[lab]):
            t0,t1=s+prev*(e-s),s+frac*(e-s)
            eff_t1=CH[lab]["hold_end"] if idx==len(PLAN[lab])-1 else t1
            n=math.ceil((eff_t1-t0)/7.0) if (not shot.get("hold") and (eff_t1-t0)>8.5) else 1
            for k in range(n):
                out.append({"chunk":lab,"idx":idx,"sub":k,
                            "t0":t0+k*(eff_t1-t0)/n,"t1":t0+(k+1)*(eff_t1-t0)/n,
                            "bg":shot["bg"],"grade":shot.get("grade","malam"),
                            "hold":bool(shot.get("hold")),
                            "cam":cam_move(lab,idx,k,shot),
                            "figuran":sum(1 for el in shot["els"] if el.get("who")=="figuran"),
                            "note":shot.get("note",""),
                            "els":[el["name"] for el in shot["els"]]})
            prev=frac
    return out

_sprite_cache={}; _sprite_src={}
def load_sprite(name,h=None,w=None,dark=False,blur=False,flip=False,tilt=0.0):
    tilt_r=round(tilt*2)/2
    key=(name,h,w,dark,blur,flip,tilt_r)
    if key in _sprite_cache: return _sprite_cache[key]
    path,need_flip=sprite_path(name,flip)
    if path not in _sprite_src:
        try:
            _sprite_src[path]=Image.open(path).convert("RGBA")
        except Exception:
            # file v2 mungkin sedang ditulis worker aset: pakai fallback lama
            alt=SPR_OLD/path.name
            if not alt.exists(): raise
            _sprite_src[path]=Image.open(alt).convert("RGBA")
            SPRITE_SOURCES[name]=f"FALLBACK-rusak->{alt.relative_to(HERE)}"
    im=_sprite_src[path]
    if need_flip: im=im.transpose(Image.FLIP_LEFT_RIGHT)
    if w: h2=max(1,round(im.height*w/im.width)); w2=w
    else: w2=max(1,round(im.width*h/im.height)); h2=h
    im=im.resize((w2,h2),Image.LANCZOS)
    if dark:
        a=np.array(im).astype(np.float32); a[...,:3]*=0.45
        im=Image.fromarray(a.astype(np.uint8),"RGBA")
    if blur: im=im.filter(ImageFilter.GaussianBlur(3))
    if tilt_r:
        im=im.rotate(tilt_r,expand=True,resample=Image.BICUBIC)
    _sprite_cache[key]=im; return im

_base_cache={}
def load_base(bg,grade):
    key=(bg,grade)
    if key in _base_cache: return _base_cache[key]
    stem=BG_FILES[bg]; p=None
    for ext in ("png","jpg","jpeg","webp"):
        q=REF/f"{stem}.{ext}"
        if q.exists(): p=q; break
    if p is None:  # cari file mengandung stem
        cand=sorted(REF.glob(f"*{stem}*"))
        p=cand[0]
    im=Image.open(p).convert("RGB")
    if im.size!=(W,H):
        # crop 16:9 (sedikit ke bawah agar meja kasir/lantai tetap), bukan squash
        tw=im.width; th=int(tw*9/16)
        if th<=im.height:
            y0=min(im.height-th,int((im.height-th)*0.62))
            im=im.crop((0,y0,tw,y0+th))
        im=im.resize((W,H),Image.LANCZOS)
    bright,tint=GRADES[grade]
    a=np.array(im).astype(np.float32)*bright
    a[...,0]*=tint[0]; a[...,1]*=tint[1]; a[...,2]*=tint[2]
    global _vig
    try: vig=_vig
    except NameError:
        yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
        d=np.sqrt(((xx-W/2)/(W*0.72))**2+((yy-H/2)/(H*0.72))**2)
        _vig=np.clip(1-0.34*np.clip(d-0.55,0,1)**1.5,0.62,1.0).astype(np.float32)
        vig=_vig
    im=Image.fromarray(np.clip(a*vig[...,None],0,255).astype(np.uint8),"RGB")
    _base_cache[key]=im; return im

_glow_cache={}
def glow_sprite(r,color,alpha):
    """Radial glow RGBA ter-cache per (r,color,alpha bucket 0.005)."""
    ab=round(alpha/0.005)*0.005; r=int(r); key=(r,color,ab)
    if key not in _glow_cache:
        yy,xx=np.mgrid[-r:r,-r:r].astype(np.float32)
        d=np.sqrt(xx**2+yy**2)/r
        a=(np.clip(1-d,0,1)**2)*ab*255
        arr=np.zeros((2*r,2*r,4),dtype=np.uint8)
        arr[...,0],arr[...,1],arr[...,2]=color
        arr[...,3]=np.clip(a,0,255).astype(np.uint8)
        _glow_cache[key]=Image.fromarray(arr,"RGBA")
    return _glow_cache[key]
def add_glow(frame,cx,cy,r,color,alpha):
    if alpha<=0.003: return frame
    frame.alpha_composite(glow_sprite(r,color,alpha),
                          (int(round(cx-r)),int(round(cy-r))))
    return frame

# objek lampu hidup (aturan 6): posisi lampu per BG + pulse/spill seirama
LAMP={"L1":(300,360,520),"L2":(1340,390,520),"L3":(960,300,560),"L4":(1480,360,480),"L5":(1420,360,520),"L6":(520,210,460),"L7":(1120,620,520),"L8":(960,420,620),"L9":(1220,460,520),"L10":(1480,420,480),"L11":(1300,320,520),"L12":(460,460,520),"L13":(960,320,520)}
def lamp_alpha(bg,grade,t):
    """Alpha glow inti lampu pada t; 0 bila BG tanpa lampu warung."""
    if bg not in LAMP: return 0.0
    base={"pagi":0.05,"siang":0.04,"sore":0.09,"senja":0.10}.get(grade,0.14)
    if grade=="lampu_padam": base=0.07
    period=2.5 if bg not in ("L11",) else 3.1
    return base*(1.0+0.22*math.sin(2*math.pi*t/period))
def add_lamp(frame,bg,grade,t,flick=1.0):
    if bg not in LAMP: return frame
    cx,cy,r=LAMP[bg]; a=lamp_alpha(bg,grade,t)*flick
    add_glow(frame,cx,cy,int(r*1.35),(255,176,96),a*0.35)  # spill
    add_glow(frame,cx,cy,r,(255,196,116),a)                 # inti
    return frame

_fog=None
def apply_fog(frame,t,strength=1.0):
    global _fog
    if _fog is None:
        plates=[]
        for seed,alpha in ((7,0.30),(13,0.22)):
            rng=np.random.RandomState(seed)
            small=rng.rand(36,64).astype(np.float32)
            im=Image.fromarray((small*255).astype(np.uint8)).resize((W,420),Image.BICUBIC)
            im=im.filter(ImageFilter.GaussianBlur(40))
            a=(np.array(im).astype(np.float32)/255.0)**2*alpha
            arr=np.zeros((420,W,4),dtype=np.uint8)
            arr[...,0],arr[...,1],arr[...,2]=168,186,196
            arr[...,3]=(a*255).astype(np.uint8)
            p=Image.fromarray(arr,"RGBA")
            wide=Image.new("RGBA",(2*W,420),(0,0,0,0))
            wide.alpha_composite(p,(0,0)); wide.alpha_composite(p,(W,0))
            plates.append(wide)
        _fog=tuple(plates)
    global _fog_scaled
    try: scaled=_fog_scaled
    except NameError: scaled=_fog_scaled={}
    sk=round(strength,2)
    if sk not in scaled:
        plates=[]
        for wide in _fog:
            p=wide.copy()
            if sk!=1.0: p.putalpha(p.getchannel("A").point(lambda v:int(v*sk)))
            plates.append(p)
        scaled[sk]=plates
    for k,wide in enumerate(scaled[sk]):
        dx=int((t*(9 if k==0 else -6)+k*700)%W); y=H-420+k*40
        frame.alpha_composite(wide.crop((dx,0,dx+W,420)),(0,y))
    return frame

_font=None
def sub_font():
    global _font
    if _font is None:
        _font=ImageFont.truetype(str(HERE/"DejaVuSans-Bold.ttf") if (HERE/"DejaVuSans-Bold.ttf").exists() else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",33)
    return _font

_SUB_STARTS=[u["t_start"] for u in SUBS]
def draw_subtitle(frame,t):
    import bisect
    i=bisect.bisect_right(_SUB_STARTS,t)-1
    for u in SUBS[max(0,i):i+1]:
        if u["t_start"]<=t<u["t_end"]:
            d=ImageDraw.Draw(frame); lines=u["lines"]; lh=42
            y=H-36-lh*len(lines)
            for ln in lines:
                tw=d.textlength(ln,font=sub_font())
                d.text(((W-tw)/2,y),ln,font=sub_font(),fill=(255,255,255),
                       stroke_width=2,stroke_fill=(0,0,0))
                y+=lh
            return u
    return None

def _overlay(frame,draw_fn):
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); draw_fn(ImageDraw.Draw(ov,"RGBA"))
    frame.alpha_composite(ov); return frame
def draw_footprints(frame,cx,base,n=7,spread=520,wet=False):
    """Jejak kaki mungil di BIDANG LANTAI: elips pipih perspektif, makin
    kecil/jauh ke atas, menuju titik bawah timbangan. Bukan tegak."""
    return _overlay(frame,lambda d:_footprints(d,cx,base,n,spread,wet))
def _footprints(d,cx,base,n,spread,wet):
    for i in range(n):
        u=i/max(1,n-1)  # 0 dekat kamera -> 1 jauh (ke meja)
        x=cx-spread/2+spread*u + (26 if i%2 else -26)*(1-u*0.5)
        y=base+70-150*u
        wdt=44-24*u; hgt=wdt*0.34
        col=(96,74,52,185) if not wet else (52,58,60,200)
        d.ellipse([x-wdt/2-4,y-hgt/2-3,x+wdt/2+4,y+hgt/2+3],fill=(150,160,170,90))
        d.ellipse([x-wdt/2,y-hgt/2,x+wdt/2,y+hgt/2],fill=col)
        # jari mungil di sisi jauh
        for j in range(3):
            tx=x-wdt*0.28+j*wdt*0.28; ty=y-hgt*0.62
            r=wdt*0.09
            d.ellipse([tx-r,ty-r*0.6,tx+r,ty+r*0.6],fill=col)

def draw_bigfootprints(frame,cx,base,wet=True):
    """Jejak kaki SANGAT BESAR basah di bidang lantai perspektif."""
    def fn(d):
        for i in range(6):
            u=i/5.0
            x=cx-420+840*u+(70 if i%2 else -70)*(1-u*0.4)
            y=base+80-170*u
            wdt=150-80*u; hgt=wdt*0.36
            col=(38,34,30,215) if wet else (70,56,40,200)
            d.ellipse([x-wdt/2-4,y-hgt/2-3,x+wdt/2+4,y+hgt/2+3],fill=(150,160,170,90))
            d.ellipse([x-wdt/2,y-hgt/2,x+wdt/2,y+hgt/2],fill=col)
            for j in range(4):
                tx=x-wdt*0.36+j*wdt*0.24; ty=y-hgt*0.66; r=wdt*0.11
                d.ellipse([tx-r,ty-r*0.6,tx+r,ty+r*0.6],fill=col)
    return _overlay(frame,fn)
def draw_doorshadow(frame,cx,base):
    """Celah cahaya bawah pintu tertutup bayangan dua kaki sangat besar."""
    def fn(d):
        d.rectangle([cx-190,base-16,cx+190,base+4],fill=(255,196,110,235))
        for dx in (-85,85):
            d.ellipse([cx+dx-62,base-34,cx+dx+62,base+6],fill=(8,8,10,245))
            d.rectangle([cx+dx-46,base-120,cx+dx+46,base-20],fill=(8,8,10,200))
    return _overlay(frame,fn)
def draw_dooropen(frame,box,u):
    """Pintu terbuka: bukaan gelap melebar mengikuti u_shot."""
    x0,y0,x1,y1=box; w=(x1-x0)*min(1.0,0.25+0.75*u)
    def fn(d):
        d.rectangle([x0,y0,x0+w,y1],fill=(4,5,8,248))
        d.rectangle([x0+w-10,y0,x0+w,y1],fill=(52,38,24,255))
        d.rectangle([x0,y1-14,x0+w,y1],fill=(255,196,110,160))
    return _overlay(frame,fn)
def draw_tallshadow(frame,cx,base,alpha=1.0):
    """Bayangan tinggi samar di dinding (twist/mimpi), wajah tidak ada."""
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(ov,"RGBA")
    a=int(150*alpha)
    d.ellipse([cx-95,base-880,cx+95,base-660],fill=(6,8,12,a))
    d.polygon([(cx-150,base),(cx-110,base-700),(cx+110,base-700),(cx+150,base)],fill=(6,8,12,a))
    frame.alpha_composite(ov.filter(ImageFilter.GaussianBlur(18)))
    return frame

def draw_steam(frame,cx,cy,t,n=3):
    # uap lembut: overlay + blur, alpha rendah (bukan blob padat)
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(ov,"RGBA")
    for k in range(n):
        ph=(t*0.35+k/n)%1.0
        x=cx+math.sin(t*1.7+k*2.1)*12*(0.4+ph)
        y=cy-ph*130; r=10+ph*30
        a=int(46*(1-ph))
        d.ellipse([x-r,y-r*0.7,x+r,y+r*0.7],fill=(225,230,233,a))
    frame.alpha_composite(ov.filter(ImageFilter.GaussianBlur(10)))
    return frame

def draw_rain(frame,t,x0=0,x1=W,y0=0,y1=H):
    return _overlay(frame,lambda d:_rain(d,t,x0,x1,y0,y1))
def _rain(d,t,x0,x1,y0,y1):
    rng=np.random.RandomState(42)
    xs=rng.rand(90); ys=rng.rand(90)
    for i in range(90):
        x=x0+xs[i]*(x1-x0); y=y0+((ys[i]+t*0.9)%1.0)*(y1-y0)
        d.line([(x,y),(x-7,y+34)],fill=(180,200,215,90),width=2)

_shadow_cache={}
def shadow_sprite(sw):
    if sw not in _shadow_cache:
        sh=Image.new("RGBA",(sw+32,58),(0,0,0,0))
        d=ImageDraw.Draw(sh); d.ellipse([16,16,sw+16,42],fill=(0,0,0,90))
        _shadow_cache[sw]=sh.filter(ImageFilter.GaussianBlur(8))
    return _shadow_cache[sw]

def frame_slow(t,draw_sub=True):
    lab,shot,t0,t1,sub,idx,st0,st1=shot_at(t)
    u_shot=clamp01((t-t0)/max(0.01,t1-t0))
    u_sub=clamp01((t-st0)/max(0.01,st1-st0))
    z_cam,cc_cam,par_dx,cam_name=camera_at(lab,idx,sub,shot,u_sub)
    grade=shot.get("grade","malam")
    # flicker lampu C31 / padam C52 dikendalikan plan via shot['flicker']/'blackout'
    flick=1.0
    if shot.get("flicker"):
        f0,f1=shot["flicker"]
        ft=t0+f0*(t1-t0)
        if ft<=t<ft+0.55:
            flick=0.45 if int((t-ft)*18)%2==0 else 1.0
    frame=load_base(shot["bg"],grade).convert("RGBA")
    # lampu warung: glow pulse + spill seirama (flicker mengecilkan glow)
    add_lamp(frame,shot["bg"],grade,t,flick=flick)
    if flick<1.0:
        black=Image.new("RGBA",(W,H),(0,0,0,int((1-flick)*190)))
        frame.alpha_composite(black)
    if shot.get("hl") and (t-t0)<1.6:
        hx,hy,hr=shot["hl"]
        env=math.sin(math.pi*clamp01((t-t0)/1.6))
        add_glow(frame,hx,hy,hr,(255,205,130),0.30*env)
    speaker=SPEAKER.get(lab)
    for el in shot["els"]:
        name=el["name"]
        if name=="__footprints__":
            draw_footprints(frame,el["cx"],el["base"],wet=el.get("wet",False)); continue
        if name=="__bigfootprints__":
            draw_bigfootprints(frame,el["cx"],el["base"],wet=el.get("wet",True)); continue
        if name=="__doorshadow__":
            draw_doorshadow(frame,el["cx"],el["base"]); continue
        if name=="__dooropen__":
            draw_dooropen(frame,el["box"],u_shot); continue
        if name=="__tallshadow__":
            draw_tallshadow(frame,el["cx"],el["base"],alpha=el.get("alpha",1.0)); continue
        if name=="__steam__":
            draw_steam(frame,el["cx"],el["base"],t); continue
        if name=="__rain__":
            draw_rain(frame,t,*el.get("box",(0,W,0,H))); continue
        h,w=el.get("h"),el.get("w")
        if el.get("jump"):
            hit=min(JUMPS,key=lambda j:abs(j-t))
            if 0<=t-hit<0.6:
                f=1+0.38*math.exp(-(t-hit)/0.09)
                if h: h=round(h*f)
                if w: w=round(w*f)
        tilt=el.get("tilt",0.0)
        if el.get("tilt_anim"):
            a0,a1=el["tilt_anim"]; tilt=a0+(a1-a0)*smooth(u_shot)
        if el.get("sway_tilt"):
            tilt+=math.sin(2*math.pi*t/3.4+el["cx"])*el["sway_tilt"]
        spr=load_sprite(name,h=h,w=w,dark=el.get("dark",False),
                        blur=el.get("blur",False),flip=el.get("flip",False),tilt=tilt)
        cx,base=el["cx"],el["base"]
        if par_dx:
            depth=0.45 if el.get("who")=="figuran" else (1.0 if el.get("who") else 0.75)
            cx+=par_dx*depth
        if el.get("move"):
            dx,dy=el["move"]; cx+=dx*smooth(u_shot); base+=dy*smooth(u_shot)
        if el.get("who") and el["who"]==speaker:
            base-=abs(math.sin(2*math.pi*t*2.8))*3
            cx+=math.sin(2*math.pi*t*11)*1.2
        elif el.get("who"):
            base-=math.sin(2*math.pi*t/3.6+cx)*1.6
            cx+=math.sin(2*math.pi*t/5.2+cx)*1.5
        if el.get("tremble"):
            cx+=math.sin(2*math.pi*t*11)*2.2; base+=math.cos(2*math.pi*t*13)*1.6
        if el.get("sway"):
            cx+=math.sin(2*math.pi*t/(4.5+el["sway"])+cx)*4
        if el.get("who"):
            sw=int(spr.width*0.62)
            frame.alpha_composite(shadow_sprite(sw),
                                  (round(cx-sw/2-16),round(base-32)))
        alpha=el.get("alpha",1.0)
        if el.get("fade_in"):
            f0,f1=el["fade_in"]; alpha*=clamp01((u_shot-f0)/max(1e-6,f1-f0))
        if el.get("fade_out"):
            f0,f1=el["fade_out"]
            if u_shot>f0: alpha*=max(0.0,1.0-(u_shot-f0)/max(1e-6,f1-f0))
        if alpha<1.0:
            spr=spr.copy(); spr.putalpha(spr.getchannel("A").point(lambda v:int(v*alpha)))
        frame.alpha_composite(spr,(round(cx-spr.width/2),round(base-spr.height)))
    # fog diterapkan sekali per frame di frame_at (bukan di plate)
    if z_cam>1.001:
        cw,chh=int(W/z_cam),int(H/z_cam)
        x0=int(min(max(cc_cam[0]-cw/2,0),W-cw)); y0=int(min(max(cc_cam[1]-chh/2,0),H-chh))
        frame=frame.crop((x0,y0,x0+cw,y0+chh)).resize((W,H),Image.BILINEAR)
    for hit in JUMPS:
        dt=t-hit
        if 0<=dt<0.16:
            alpha=0.62*(1-dt/0.16)
            frame.alpha_composite(Image.new("RGBA",(W,H),(255,252,244,int(alpha*255))))
    black=0.0
    if lab=="C0" and t>CH["C0"]["t_end"]-0.9:
        black=clamp01((t-(CH["C0"]["t_end"]-0.9))/0.9)
    if shot.get("blackout"):
        b0,b1=shot["blackout"]  # fraksi shot
        if b0<=u_shot<b1:
            black=max(black,smooth(min((u_shot-b0)/0.08,(b1-u_shot)/0.08,1.0)))
    if t>TOTAL-3.5:
        black=max(black,clamp01((t-(TOTAL-3.5))/3.5))
    if black>0:
        frame.alpha_composite(Image.new("RGBA",(W,H),(0,0,0,int(black*255))))
    rgb=frame.convert("RGB")
    if draw_sub: draw_subtitle(rgb,t)
    return rgb

_base_frame_cache={}
def _is_dynamic(shot):
    if shot.get("flicker") or shot.get("blackout") or shot.get("push"): return True
    for el in shot["els"]:
        if el["name"] in ("__steam__","__rain__"): return True
        if el.get("move") or el.get("fade_in") or el.get("fade_out") or el.get("tilt_anim") or el.get("jump"): return True
    return False

def frame_at(t):
    lab,shot,t0,t1,sub,idx,st0,st1=shot_at(t)
    # plate ter-cache per fase 0,16 dtk: langkah kamera maks ~3px dan
    # delta alpha lampu maks ~0,01 per fase (halus, tanpa judder 0,4dtk
    # lama); fog+subtitle+flash tetap per frame di atasnya.
    phase=int(max(0.0,t-st0)/0.16)
    for hit in JUMPS:
        if abs(t-hit)<0.8: phase=10000+int((t-hit+0.8)/0.04)
    if shot.get("flicker") or shot.get("blackout"):
        phase=int(max(0.0,t-t0)/0.08)
    key=(lab,id(shot),sub,phase)
    if key not in _base_frame_cache:
        if len(_base_frame_cache)>40: _base_frame_cache.clear()
        _base_frame_cache[key]=frame_slow(t,draw_sub=False)
    frame=_base_frame_cache[key].copy().convert("RGBA")
    fog_s=0.55 if shot["bg"] in ("L6","L11","L5") else 0.28
    if shot.get("grade") in ("pagi","siang"): fog_s*=0.4
    if shot.get("fog") is not None: fog_s=shot["fog"]
    rgba=apply_fog(frame,t,fog_s)
    for hit in JUMPS:
        dt=t-hit
        if 0<=dt<0.16:
            rgba.alpha_composite(Image.new("RGBA",(W,H),(255,252,244,int(0.62*(1-dt/0.16)*255))))
    black=0.0
    if t>TOTAL-3.5: black=clamp01((t-(TOTAL-3.5))/3.5)
    if black>0:
        rgba.alpha_composite(Image.new("RGBA",(W,H),(0,0,0,int(black*255))))
    rgb=rgba.convert("RGB"); draw_subtitle(rgb,t); return rgb

def render_range(t0,t1,out):
    n=int(round((t1-t0)*FPS)); print(f"range {t0}-{t1} frames={n} -> {out}",flush=True)
    ff=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{W}x{H}","-r",str(FPS),"-i","-","-vf","format=yuv420p",
        "-frames:v",str(n),"-c:v","libx264","-crf","23","-preset","veryfast","-threads","2",
        "-pix_fmt","yuv420p","-r",str(FPS),"-an",str(out)],stdin=subprocess.PIPE)
    ts=time.time()
    try:
        for i in range(n):
            ff.stdin.write(frame_at(t0+i/FPS).tobytes())
            if i%480==0: print(f" frame {i}/{n} t={t0+i/FPS:.1f} {time.time()-ts:.0f}s",flush=True)
    finally:
        ff.stdin.close(); ff.wait()
    print(f"done exit={ff.returncode} {time.time()-ts:.0f}s",flush=True)
    return ff.returncode

SEGMENTS=[(round(100.0*i,2),round(min(100.0*(i+1),TOTAL),2)) for i in range(math.ceil(TOTAL/100.0))]

def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--seg",type=int); ap.add_argument("--t0",type=float)
    ap.add_argument("--t1",type=float); ap.add_argument("--out")
    ap.add_argument("--stills",action="store_true"); ap.add_argument("--plan-json",action="store_true")
    a=ap.parse_args()
    if a.plan_json:
        shots=plan_shots()
        for lab in labs:
            for _,shot in PLAN[lab]:
                for el in shot["els"]:
                    if not el["name"].startswith("__"):
                        sprite_path(el["name"],el.get("flip",False))
        print(json.dumps({"segments":SEGMENTS,"total":TOTAL,"shots":shots,
                          "jumps":JUMPS,"dentum":DENTUM_T,
                          "sprite_sources":SPRITE_SOURCES},indent=1)); return
    if a.stills:
        FRAMES.mkdir(exist_ok=True)
        # shot kunci: populasi, pose baru, penampakan, twist
        for lab in ("C2","C3","C6","C12","C15","C23","C29","C37","C41","C45","C47","C48","C55","C57","C58","C62","C68","C73"):
            s,e=CH[lab]["t_start"],CH[lab]["t_end"]
            for frac,tag in ((0.3,"a"),(0.75,"b")):
                t=s+frac*(e-s); frame_at(t).save(FRAMES/f"{lab}-{tag}-{t:.1f}.png")
        # bukti lampu pulse: dua waktu beda setengah periode (1,25 dtk) di L2
        s=CH["C16"]["t_start"]+2.0
        for dt,tag in ((0.0,"lampu-t0"),(1.25,"lampu-t1")):
            frame_slow(s+dt,draw_sub=False).save(FRAMES/f"{tag}-{s+dt:.2f}.png")
        # bukti kamera bergerak: awal vs akhir satu sub-shot
        sh=[x for x in plan_shots() if x["chunk"]=="C16"][0]
        for t,tag in ((sh["t0"]+0.2,"kamera-awal"),(sh["t1"]-0.2,"kamera-akhir")):
            frame_slow(t,draw_sub=False).save(FRAMES/f"{tag}-{t:.2f}.png")
        for t,tag in [(JUMPS[0],"jump1-hit"),(JUMPS[0]+0.3,"jump1-after"),
                      (JUMPS[1],"jump2-hit"),(JUMPS[1]+0.3,"jump2-after"),
                      (TOTAL-0.6,"tail"),(2.5,"coldopen")]:
            frame_at(t).save(FRAMES/f"{tag}-{t:.1f}.png")
        # sumber sprite terpakai (v2 vs fallback) utk laporan
        for lab in labs:
            for _,shot in PLAN[lab]:
                for el in shot["els"]:
                    if not el["name"].startswith("__"):
                        sprite_path(el["name"],el.get("flip",False))
        (FRAMES/"sprite-sources.json").write_text(json.dumps(SPRITE_SOURCES,indent=1))
        print(f"stills -> {FRAMES}"); return
    if a.t0 is not None and a.t1 is not None and a.out:
        rc=render_range(a.t0,a.t1,a.out)
        if rc: raise SystemExit(rc)
        return
    SEG_DIR.mkdir(exist_ok=True); idx=a.seg or 0
    t0,t1=SEGMENTS[idx]; render_range(t0,t1,SEG_DIR/f"seg-{idx}.mp4")

if __name__=="__main__": main()
