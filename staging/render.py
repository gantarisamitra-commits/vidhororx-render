#!/usr/bin/env python3
"""Pilot v3.1 Day04 10 menit: siluet backlit BIRU DINGIN creepy + animasi variatif interaktif.
Aset v3 (oranye) di-grade dingin via remap kanal; sheet v3.1 baru sudah biru.
Satu desain terkunci per tokoh, wajah minim, komposisi asimetris, QC stills."""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = BASE; os.makedirs(os.path.join(OUT,'stills'), exist_ok=True)
W,H,FPS,DUR = 1920,1080,24,1087.54
random.seed(31)

OLD = os.path.join(BASE,'assets')
SHEETS = {  # name: (path, grid_cols, grid_rows, cold_grade?)
 'nadia': (os.path.join(BASE,'assets','media-generation-sheet-nadia-v3-0-aefddab8-ead5-4d05-95b0-a6d3ba551c4b.webp'),3,2,True),
 'rudi':  (os.path.join(BASE,'assets','media-generation-sheet-rudi-v3-0-5a61e646-ac64-4e6d-b044-1bc9edbf74ba.webp'),3,2,True),
 'unit':  (os.path.join(BASE,'assets','media-generation-sheet-unit-v3-0-c57e9d29-3d6a-4661-8e94-d283aeab3f42.webp'),1,3,True),
 'latar': (os.path.join(BASE,'assets','media-generation-sheet-latar-v3-0-d57868bf-ca71-4ca2-8375-2407ca49b919.webp'),2,2,True),
 'nadia2':(os.path.join(BASE,'assets','media-generation-sheet-nadia-v31-0-39b0b9a9-4f2e-4e9a-a4a2-1bf4dbaad70f.webp'),2,2,False),
 'unit2': (os.path.join(BASE,'assets','media-generation-sheet-unit-v31-0-3395b777-6287-4303-bb2d-99996bc0fbc9.webp'),2,2,False),
 'sosok': (os.path.join(BASE,'assets','media-generation-sheet-sosok-v31-0-255a4b55-3b49-4a9d-80ee-efe248b7a0b1.webp'),2,2,False),
 'latar2':(os.path.join(BASE,'assets','media-generation-sheet-latar-v31-0-39bd2fff-cd8f-4352-a73d-73bc8eccf8e7.webp'),2,2,False),
 'unit3':(os.path.join(BASE,'assets','media-generation-sheet-unit-motor-v32-0-6ce852c4-3e93-4aaa-8ad3-1ac835dc9249.webp'),2,2,False),
 'unit4':(os.path.join(BASE,'assets','media-generation-sheet-unit-kanonik-v33b-0-34d44d29-e369-4f69-abfe-ba2bfc083253.webp'),2,2,False),
 'unit5':(os.path.join(BASE,'assets','media-generation-sheet-unit-kanonik-v33-0-9c8240f5-ad3f-4c95-ba1f-a5a7db284bbe.webp'),3,2,False),
 'nadia3':(os.path.join(BASE,'assets','media-generation-sheet-nadia-motor-v32-0-d7635088-fe12-4bd5-933c-0717d243f24a.webp'),2,2,False),
 'serah4':(os.path.join(BASE,'assets','media-generation-sheet-serah-v34-0-db555c68-05b2-4c9f-8b74-2b12164fd117.webp'),2,2,False),
 'latar3':(os.path.join(BASE,'assets','media-generation-sheet-latar-v34-0-665380b5-3368-4671-aae5-57f2a839b6c2.webp'),2,2,False),
 'tokoh':(os.path.join(BASE,'assets','media-generation-sheet-tokoh-v34-0-e70184ac-b428-4351-ba10-d81eb27861dc.webp'),2,2,False),
 'nadia4':(os.path.join(BASE,'assets','media-generation-sheet-nadia-studio-v34-0-c289f41c-fcdd-43a4-b004-2f0d5a7d338b.webp'),2,2,False),
 'serahB':(os.path.join(BASE,'assets','media-generation-poseb-serah-v35-0-1dca3476-7871-4470-bfd7-f2d811ff160c.webp'),1,1,False),
 'fix2':(os.path.join(BASE,'assets','media-generation-sheet-fix2-v35-0-aaaa1111-bbbb-4ccc-8ddd-eeeeffff0000.webp'),2,2,False),
 'teriak':(os.path.join(BASE,'assets','media-generation-nadia-teriak-v35-0-7fb29f83-a949-49a7-a4a3-89bc7b49aaa1.webp'),1,1,False),
}
POSES = {
 'nadia-phone':('nadia',0),'nadia-back':('nadia',1),'nadia-box':('nadia',2),
 'nadia-radio':('nadia',3),'nadia-helm':('nadia',4),'nadia-close':('nadia',5),
 'rudi-serah':('rudi',0),'rudi-back':('rudi',1),'rudi-walk':('rudi',2),
 'rudi-driver':('rudi',3),'rudi-bow':('rudi',4),'rudi-close':('rudi',5),
 'unit-ride':('unit',0),'unit-serah':('unit',1),'unit-motor':('unit',2),
 'nadia-embun':('nadia2',0),'nadia-call':('nadia2',1),'nadia-note':('nadia2',2),'nadia-cover':('nadia2',3),
 'unit-bertiga':('unit2',0),'unit-noleh':('unit2',1),'unit-stop':('unit2',2),'unit-tutup':('unit2',3),
 'sosok-duduk':('sosok',0),'sosok-close':('sosok',1),'sosok-berdiri':('sosok',2),'sosok-profil':('sosok',3),
 'nadia-wa-motor':('nadia3',0),'nadia-call-motor':('nadia3',1),'nadia-cover-motor':('nadia3',2),'nadia-note-motor':('nadia3',3),
 'unit-serah2':('unit3',0),'unit-tutup2':('unit3',1),'unit-noleh2':('unit3',2),'unit-stop2':('unit3',3),
 'unit-serah3':('unit4',0),'unit-noleh3':('unit4',1),'unit-stop3':('unit4',2),'unit-ride3':('unit4',3),
 'unit-tutup3':('unit5',1),'unit-wa3':('unit5',5),
 'unit-serah4':('serah4',3),'sosok-tangan':('tokoh',0),'sosok-berdiri2':('tokoh',1),
 'satpam-senter':('tokoh',2),'satpam-buku':('tokoh',3),
 'nadia-mic':('nadia4',0),'nadia-telstudio':('nadia4',1),'nadia-kemas':('nadia4',2),'nadia-gemetar':('nadia4',3),
 'unit-serahB':('serahB',0),'nadia-teriak':('teriak',0),'rudi-pergi':('fix2',1),'nadia-helm-berdiri':('fix2',2),'nadia-look-helm':('fix2',3),
}
BG_CELL = {'street':('latar',0),'alley':('latar',1),'studio':('latar',2),'front':('latar',3),
 'ruko':('latar2',0),'gang':('latar2',1),'mini':('latar2',2),'gang2':('latar2',3),
 'tanah':('latar3',0),'pos':('latar3',1),'studiohelm':('latar3',2),'posjalan':('latar3',3)}

def cold(im):
    """Grade biru dingin: oranye/kuning -> biru tua cyan, kontras ekstrem dipertahankan."""
    a=np.asarray(im.convert('RGB')).astype(np.float32)
    r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    out=np.empty_like(a)
    out[:,:,0]=b*0.38+g*0.10
    out[:,:,1]=g*0.62+b*0.30+r*0.04
    out[:,:,2]=r*0.82+g*0.22+b*0.25
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8))

def darken_blue(im,f=0.92):
    a=np.asarray(im.convert('RGB')).astype(np.float32)
    a[:,:,0]*=f*0.88; a[:,:,1]*=f*0.96; a[:,:,2]*=f*1.05
    return Image.fromarray(np.clip(a,0,255).astype(np.uint8))

def chroma(im):
    a=np.asarray(im.convert('RGB')).astype(np.int16); r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    magenta=np.minimum(r,b)-g
    alpha=np.clip(255-(magenta-22)*5.5,0,255).astype(np.uint8); alpha[magenta>62]=0
    out=np.asarray(im.convert('RGB')).copy(); spill=(magenta>12)&(alpha>0)
    out[:,:,0]=np.where(spill,np.minimum(out[:,:,0],out[:,:,1]+45),out[:,:,0])
    out[:,:,2]=np.where(spill,np.minimum(out[:,:,2],out[:,:,1]+45),out[:,:,2])
    res=Image.fromarray(out).convert('RGBA'); res.putalpha(Image.fromarray(alpha))
    res.putalpha(res.split()[3].filter(ImageFilter.MinFilter(3)))
    # v3.3: hanya komponen terbesar — sisa potongan/fragment sel tetangga dibuang total
    from scipy import ndimage
    a=np.asarray(res.split()[3]); lab,n=ndimage.label(a>24)
    if n>1:
        sizes=ndimage.sum(a>24,lab,range(1,n+1)); keep=int(np.argmax(sizes))+1
        a=np.where(lab==keep,a,0).astype(np.uint8); res.putalpha(Image.fromarray(a))
    return res.crop(res.getbbox())

_raw={}
def pose_raw(name):
    if name in _raw: return _raw[name]
    sheet,cell=POSES[name]; path,cols,rows,grade=SHEETS[sheet]
    im=Image.open(path); cw,ch=im.width//cols,im.height//rows
    box=((cell%cols)*cw,(cell//cols)*ch,(cell%cols+1)*cw,(cell//cols+1)*ch)
    crop=im.crop(box)
    # panel unit2/sosok punya bingkai tipis: inset 6px
    if sheet in ('unit2','sosok','unit4','unit5','nadia3','serah4','tokoh','nadia4','fix2'): crop=crop.crop((10,10,crop.width-10,crop.height-10))
    res=chroma(crop)
    rgb=cold(res) if grade else darken_blue(res,0.94)
    if sheet in ('nadia2','sosok','nadia3','unit3','unit4','unit5','serah4','tokoh','nadia4','serahB','fix2'):
        a=np.asarray(rgb).astype(np.float32)
        pink=(a[:,:,0]>115)&(a[:,:,2]>a[:,:,1]+24)&(a[:,:,0]>a[:,:,1]+7)
        lum=(a[:,:,0]+a[:,:,2])/2
        a[:,:,0]=np.where(pink,lum*0.55,a[:,:,0]); a[:,:,1]=np.where(pink,np.maximum(a[:,:,1],lum*0.75),a[:,:,1]); a[:,:,2]=np.where(pink,lum*1.05,a[:,:,2])
        a[:,:,0]=np.minimum(a[:,:,0],a[:,:,2]*0.92+18)
        rgb=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
    rgb=rgb.convert('RGBA'); rgb.putalpha(res.split()[3])
    if name=='nadia-look-helm':
        from PIL import ImageDraw as _ID
        _m=Image.new('L',rgb.size,0); _ID.Draw(_m).rounded_rectangle([6,6,rgb.width-6,rgb.height-6],60,fill=255)
        rgb.putalpha(_m.filter(ImageFilter.GaussianBlur(18)))
    _raw[name]=rgb; return rgb

_spr={}
def sprite(name,h,flip):
    key=(name,h,flip)
    if key not in _spr:
        im=pose_raw(name); w=max(1,int(im.width*h/im.height))
        im=im.resize((w,h),Image.LANCZOS)
        if flip: im=im.transpose(Image.FLIP_LEFT_RIGHT)
        _spr[key]=im
    return _spr[key]

def load_bgs():
    out={}
    for k,(sheet,cell) in BG_CELL.items():
        path,cols,rows,grade=SHEETS[sheet]; im=Image.open(path).convert('RGB')
        cw,ch=im.width//cols,im.height//rows
        q=im.crop(((cell%cols)*cw,(cell//cols)*ch,(cell%cols+1)*cw,(cell//cols+1)*ch))
        q=cold(q) if grade else darken_blue(q,0.72 if sheet=='latar3' else 0.98)
        q=q.resize((int(W*1.24),int(H*1.24)),Image.LANCZOS)
        q=ImageEnhance.Contrast(q).enhance(1.10)
        blur=ImageEnhance.Brightness(q.filter(ImageFilter.GaussianBlur(16))).enhance(0.80)
        out[k]=(q,blur)
    return out
BGS=load_bgs()

def make_fg():
    im=Image.new('RGBA',(W+160,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    for i in range(300):
        x=random.randint(-20,W+180); hh=random.randint(50,230); lean=random.randint(-50,50)
        d.line([x,H,x+lean,H-hh],fill=(1,3,6,255),width=random.randint(3,7))
    for i in range(18):
        x=random.choice([random.randint(-120,300),random.randint(1620,2160)])
        y=random.randint(-90,160); r=random.randint(40,110)
        d.ellipse([x-r,y-r//2,x+r,y+r//2],fill=(1,4,7,205))
    d.rectangle([0,H-38,W+160,H],fill=(0,2,4,235))
    return im.filter(ImageFilter.GaussianBlur(11))
FG=make_fg()

def make_vig():
    y,x=np.mgrid[0:H,0:W]
    d=np.sqrt(((x-W/2)/(W*0.60))**2+((y-H/2)/(H*0.60))**2)
    a=np.clip((d-0.50)*215,0,225).astype(np.uint8)
    im=Image.new('RGBA',(W,H),(0,0,0,0)); im.putalpha(Image.fromarray(a)); return im
VIG=make_vig()
MIDMASK=Image.new('L',(W,H),0); _md=ImageDraw.Draw(MIDMASK)
for _yy in range(0,H,4): _md.rectangle([0,_yy,W,_yy+4],fill=int(90+165*min(1,_yy/(H*.72))))
_SH={}
def shadow(w):
    if w not in _SH:
        sh=Image.new('RGBA',(w,54),(0,0,0,0)); ImageDraw.Draw(sh).ellipse([8,8,w-8,48],fill=(0,0,10,150))
        _SH[w]=sh.filter(ImageFilter.GaussianBlur(10))
    return _SH[w]
FONT=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',33)
FONT_P=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',34)
FONT_PS=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',30)
FONT_BIG=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',44)

subs=json.load(open(os.path.join(BASE,'subtitle-units.json')))['unit']
rms=np.load(os.path.join(BASE,'rms.npy'))
particles=[(random.random()*W,random.random()*H,random.uniform(4,14),random.uniform(.4,1.3),random.random()*6.28) for _ in range(70)]
leaves=[(random.random()*W,random.random()*H,random.uniform(18,42),random.uniform(6,13),random.random()*6.28) for _ in range(22)]
fog=[(random.random()*W,random.uniform(H*.45,H*.92),random.uniform(420,820),random.uniform(6,15),random.random()*6.28) for _ in range(7)]
puddles=[(random.randint(80,1800),random.randint(930,1030),random.randint(90,260)) for _ in range(9)]

_GLOW={}
def comp(dst,src,pos): dst.paste(src,pos,src)
def glow(frame,cx,cy,r,color,strength):
    r=int(r/12)*12; strength=max(0,int(strength/10)*10); key=(r,color,strength)
    if strength==0: return
    if key not in _GLOW:
        yy,xx=np.mgrid[0:r*2,0:r*2]; d=np.sqrt((xx-r)**2+(yy-r)**2)/r
        a=(np.clip(1-d,0,1)**2.2*strength).astype(np.uint8)
        s=Image.new('RGBA',(r*2,r*2),color+(255,)); s.putalpha(Image.fromarray(a)); _GLOW[key]=s
    comp(frame,_GLOW[key],(int(cx-r),int(cy-r)))

def panel(frame,title,lines,t,t0,big=False):
    x,y,w=100,96,600; h=180+max(0,len(lines))*78
    p=Image.new('RGBA',(w,h),(0,0,0,0)); d=ImageDraw.Draw(p)
    d.rounded_rectangle([0,0,w-1,h-1],44,fill=(4,8,14,238),outline=(70,190,235,255),width=4)
    d.rounded_rectangle([24,24,w-24,104],22,fill=(8,42,66,255))
    d.text((44,44),title,font=FONT_P,fill=(205,240,255,255)); yy=140
    for i,ln in enumerate(lines):
        ap=t0+0.7+i*1.0
        if t<ap: continue
        sl=min(1,(t-ap)*3)
        d.rounded_rectangle([34,yy,34+int((w-104)*sl),yy+62],18,fill=(10,26,40,255))
        d.text((52,yy+13),ln,font=FONT_BIG if big else FONT_PS,fill=(225,242,252,255)); yy+=78
    # typing dots / kursor berkedip interaktif
    if int(t*2)%2==0:
        d.ellipse([w-70,h-52,w-52,h-34],fill=(120,220,255,255))
    comp(frame,p,(x,y))

def map_panel(frame,t,t0,stuck=False):
    x,y,w,h=100,96,600,560
    p=Image.new('RGBA',(w,h),(0,0,0,0)); d=ImageDraw.Draw(p)
    d.rounded_rectangle([0,0,w-1,h-1],44,fill=(4,10,16,238),outline=(70,190,235,255),width=4)
    d.text((44,36),'PETA PERJALANAN',font=FONT_P,fill=(205,240,255,255))
    # jalan peta
    for i in range(6): d.line([40,150+i*66,w-40,130+i*70],fill=(24,60,84,255),width=10)
    for i in range(5): d.line([90+i*110,120,70+i*115,h-50],fill=(20,52,74,255),width=8)
    # rute: bergerak lurus (atau titik diam bila stuck)
    prog=0.15 if stuck else min(0.92,0.12+(t-t0)*0.045)
    pts=[(80+ (w-180)*prog*i/20, 470-300*prog*i/20+26*math.sin(i*.9)) for i in range(21)]
    d.line(pts,fill=(90,215,255,255),width=7)
    mx,my=pts[-1]; pulse=10+5*math.sin(t*5)
    d.ellipse([mx-pulse,my-pulse,mx+pulse,my+pulse],fill=(180,240,255,255))
    d.ellipse([mx-6,my-6,mx+6,my+6],fill=(10,80,120,255))
    d.text((44,h-64),'Tujuan: kos Nadia' if not stuck else 'Lokasi tidak bergerak',font=FONT_PS,fill=(200,232,248,255))
    comp(frame,p,(x,y))

def clock_panel(frame,t):
    # jam minimarket: jarum bergetar tapi waktu sama (interaktif narasi)
    cx,cy,r=360,330,190
    glow(frame,cx,cy,300,(80,190,240),46)
    d=ImageDraw.Draw(frame)
    d.ellipse([cx-r,cy-r,cx+r,cy+r],fill=(6,16,26,240),outline=(120,215,250,255),width=6)
    for i in range(12):
        a=i*math.pi/6; d.line([cx+math.sin(a)*(r-26),cy-math.cos(a)*(r-26),cx+math.sin(a)*(r-10),cy-math.cos(a)*(r-10)],fill=(170,225,250,255),width=5)
    jit=0.012*math.sin(t*31)  # jarum detik bergetar di tempat
    for ang,ln,wd in ((2.62,105,11),(5.55,150,8),(jit+3.4,165,3)):
        d.line([cx,cy,cx+math.sin(ang)*ln,cy-math.cos(ang)*ln],fill=(220,245,255,255),width=wd)
    d.ellipse([cx-11,cy-11,cx+11,cy+11],fill=(160,230,255,255))

def mirror(frame,t,scale_jump=False):
    # inset kaca spion: sosok berhelm di dalam cermin, membesar saat jumpscare
    p=min(1,max(0,(t-521.5)/2.5)) if scale_jump else 0.55
    r=int(215+150*p); cx,cy=430,420
    glow(frame,cx,cy,r+120,(70,180,235),52)
    sos=sprite('sosok-duduk',int(r*1.55),0)
    m=Image.new('RGBA',(r*2,r*2),(8,22,36,255))
    comp(m,sos,(r-sos.width//2,int(r*0.32)))
    mask=Image.new('L',(r*2,r*2),0); ImageDraw.Draw(mask).ellipse([0,0,r*2,r*2],fill=255)
    m.putalpha(mask)
    comp(frame,m,(cx-r,cy-r))
    d=ImageDraw.Draw(frame); d.ellipse([cx-r,cy-r,cx+r,cy+r],outline=(150,225,255,255),width=7)
    d.line([cx+r-30,cy+r-40,cx+r+170,cy+r+150],fill=(10,16,24,255),width=26)  # tangkai spion

def mouth(frame,cx,cy,amp,scale=1.0):
    o=min(1.0,amp*1.5); hh=(3+15*o)*scale; ww=21*scale
    ImageDraw.Draw(frame).ellipse([cx-ww/2,cy-hh/2,cx+ww/2,cy+hh/2],fill=(4,6,10,210))

# shot: start,end,bg,sprites,opts
S=[
 (0,6.5,'alley',[('unit-ride3',1230,1060,640,1)],{'lamp':(760,330),'warmhelm':1}),
 (6.5,15,'street',[('unit-ride3',1180,1050,620,1)],{'lamp':(430,300),'ride':1}),
 (15,23.7,'ruko',[('unit-ride3',1250,1050,660,1)],{'lamp':(700,300),'ride':1}),
 (23.7,38.4,'studio',[('nadia-box',1260,1120,980,0)],{'lamp':(560,330)}),
 (38.4,55.8,'studio',[('nadia-radio',1240,1120,980,0)],{'lamp':(560,330),'flicker':1}),
 (55.8,68.1,'front',[('nadia-phone',1280,1120,1000,0)],{'lamp':(620,420)}),
 (68.1,83.9,'front',[('nadia-back',1300,1120,1020,0)],{'lamp':(620,420),'panel':('RUDI',['Driver menuju lokasi','Bintang 4,9  -  B 3xxx'])}),
 (83.9,98.7,'street',[('nadia-phone',1320,1120,1000,0)],{'lamp':(500,340),'panel':('RUDI',['Mbak, nanti jangan bicara','apa pun sampai tiba.','Kalau helmnya terasa','hangat, jangan dilepas.'])}),
 (98.7,113.6,'alley',[('nadia-phone',1320,1120,1000,1)],{'lamp':(620,340),'panel':('RUDI',['Kalau alamat berubah,','jangan turun sebelum ada','orang lain yang melihat.','Kita tiba sebelum pukul tiga.'])}),
 (113.6,125.2,'front',[('nadia-phone',1280,1120,1020,0)],{'lamp':(620,420)}),
 (125.2,138.4,'front',[('nadia-phone',1320,1120,1000,0)],{'lamp':(620,420),'panel':('RIWAYAT RUDI',['1  selesai','2  selesai','3  selesai','4  selesai','5  selesai','6  selesai','7  NADIA'])}),
 (138.4,148.8,'alley',[('unit-serahB',1080,1080,760,0)],{'lamp':(650,330),'dialog':('rudi',145.6,148.0)}),
 (148.8,155.5,'alley',[('unit-serahB',1080,1080,800,0)],{'lamp':(650,330),'dialog':('nadia',151.6,153.2),'push':1}),
 (155.5,168.2,'gang',[('nadia-helm',1280,1120,1040,0)],{'lamp':(650,330)}),
 (168.2,183.1,'gang',[('nadia-close',1240,1120,1080,0)],{'lamp':(650,330),'warmhelm':1,'push':1}),
 (183.1,198,'gang2',[('nadia-embun',1260,1140,1100,0)],{'lamp':(600,340),'warmhelm':1}),
 (198,211.5,'ruko',[('unit-ride3',1200,1050,640,1)],{'lamp':(480,300),'ride':1}),
 (211.5,223.7,'street',[('unit-ride3',1240,1050,670,1)],{'lamp':(560,300),'ride':1,'flicker':1}),
 (223.7,233.9,'alley',[('unit-ride3',1180,1050,630,0)],{'lamp':(700,310),'ride':1}),
 (233.9,247.5,'ruko',[('unit-ride3',1280,1050,640,1)],{'lamp':(520,300),'ride':1,'map':1}),
 (247.5,259.7,'mini',[('unit-ride3',1220,1050,650,1)],{'lamp':(560,320),'ride':1,'map':1}),
 (259.7,275.4,'street',[('nadia-wa-motor',1280,1130,1040,0)],{'lamp':(600,340),'panel':('PESAN KE RUDI',['Kenapa jalan kita','berputar, Pak?','...menunggu jawaban'])}),
 (275.4,287.7,'gang',[('unit-ride3',1240,1050,660,1)],{'lamp':(620,310),'ride':1,'flicker':1}),
 (287.7,304.8,'gang2',[('nadia-embun',1270,1140,1080,0)],{'lamp':(600,330),'breath':1,'warmhelm':1}),
 (304.8,324,'alley',[('nadia-embun',1240,1160,1180,0)],{'lamp':(620,330),'breath':1,'push':1}),
 (324,340.3,'gang',[('sosok-profil',1250,1130,1040,0)],{'lamp':(600,330),'breath':1,'darken':1}),
 (340.3,355.8,'gang2',[('nadia-cover-motor',1280,1130,1040,0)],{'lamp':(600,340),'darken':1}),
 (355.8,369.9,'street',[('nadia-note-motor',1280,1130,1040,0)],{'lamp':(580,340),'mapstuck':1}),
 (369.9,383.3,'mini',[('unit-ride3',1260,1050,640,1)],{'lamp':(560,320),'ride':1,'clock':1}),
 (383.3,397.8,'ruko',[('nadia-call-motor',1280,1140,1060,0)],{'lamp':(600,340)}),
 (397.8,412.2,'alley',[('nadia-call-motor',1240,1140,1080,1)],{'lamp':(620,330),'flicker':1}),
 (412.2,424.9,'gang',[('nadia-cover-motor',1280,1140,1060,0)],{'lamp':(600,340),'tremble':1}),
 (424.9,440.3,'gang2',[('nadia-embun',1260,1140,1100,0)],{'lamp':(600,330),'warmhelm':1,'breath':1}),
 (440.3,447.9,'alley',[('nadia-cover-motor',1270,1140,1040,0)],{'lamp':(620,330)}),
 (447.9,460.4,'gang',[('unit-ride3',1230,1050,660,1)],{'lamp':(600,310),'ride':1,'flicker':1}),
 (460.4,475.3,'gang2',[('unit-tutup3',1220,1070,700,1)],{'lamp':(600,320),'ride':1}),
 (475.3,498,'gang',[('nadia-wa-motor',1280,1130,1040,0)],{'lamp':(600,340),'panel':('CATATAN NADIA',['JANGAN JAWAB.','JANGAN LEPAS HELM.','JANGAN TURUN DI','ALAMAT KOSONG.']),'big':1}),
 (498,508.7,'gang2',[('unit-ride3',1210,1050,640,1)],{'lamp':(620,320),'ride':1,'darken':1}),
 (508.7,521.4,'gang',[('unit-ride3',1240,1050,660,1)],{'lamp':(620,310),'ride':1,'lightsout':1}),
 (521.4,542,'gang2',[('unit-ride3',1330,1050,620,1)],{'lamp':(900,300),'ride':1,'mirror':1,'darken':1}),
 (542,556,'gang',[('unit-noleh3',1220,1070,700,1)],{'lamp':(600,320),'ride':1}),
 (556,571,'gang2',[('unit-ride3',1330,1050,620,1)],{'lamp':(900,300),'ride':1,'mirror':1,'darken':1}),
 (571,582.7,'alley',[('sosok-close',1260,1140,1120,0)],{'lamp':(620,330),'breath':1,'darken':1,'push':1}),
 (582.7,600,'gang',[('unit-stop3',1200,1080,740,1)],{'lamp':(620,330),'shake':1,'push':1}),
 (600,615.4,'gang',[('unit-stop3',1200,1080,740,1)],{'lamp':(620,330),'push':1}),
 (615.4,627.4,'gang2',[('unit-noleh3',1220,1070,700,1)],{'lamp':(600,320)}),
 (627.4,641.2,'gang',[('unit-ride3',1220,1050,650,1)],{'lamp':(600,310),'ride':1,'warmhelm':1}),
 (641.2,653.7,'gang2',[('sosok-profil',1250,1130,1040,0)],{'lamp':(600,330),'breath':1,'darken':1}),
 (653.7,666.8,'gang',[('unit-stop3',1200,1080,740,1)],{'lamp':(620,330),'darken':1}),
 (666.8,679.2,'gang2',[('nadia-cover-motor',1280,1130,1040,0)],{'lamp':(600,340)}),
 (679.2,690.9,'gang',[('nadia-wa-motor',1280,1130,1040,0)],{'lamp':(600,340),'panel':('TUJUAN BERUBAH',['Alamat kos hilang','Titik tujuan: alamat lama','Hampir tiba'])}),
 (690.9,706.1,'tanah',[('unit-ride3',1180,1050,620,1)],{'lamp':(560,320),'ride':1,'darken':1}),
 (706.1,716.6,'posjalan',[('satpam-buku',620,1100,800,0),('unit-ride3',1420,1050,560,1)],{'lamp':(760,360)}),
 (716.6,730.7,'tanah',[('unit-stop3',1200,1080,740,1)],{'lamp':(620,330),'flicker':1,'darken':1}),
 (730.7,745.1,'tanah',[('unit-stop3',1220,1080,740,1)],{'lamp':(600,340),'warmhelm':1,'tremble':1}),
 (745.1,759.5,'gang2',[('nadia-note-motor',1280,1130,1040,0)],{'lamp':(600,340),'panel':('SURAT NADIA',['Satu jawaban saja...','mungkin cukup untuk','menukar suaraku kembali'])}),
 (759.5,770,'gang',[('nadia-wa-motor',1280,1130,1040,0)],{'lamp':(600,340),'clock':1,'mapstuck':1}),
 (770,786.5,'tanah',[('sosok-berdiri2',1240,1120,1060,0)],{'lamp':(620,330),'darken':1,'push':1,'flash':771.9}),
 (786.5,804,'tanah',[('sosok-tangan',1240,1120,1080,0)],{'lamp':(620,330),'darken':1,'push':1}),
 (804,819.9,'tanah',[('unit-stop3',1220,1080,740,1)],{'lamp':(600,340),'tremble':1}),
 (819.9,834.4,'gang2',[('nadia-embun',1260,1140,1100,0)],{'lamp':(600,330),'breath':1,'warmhelm':1}),
 (834.4,847.7,'tanah',[('nadia-teriak',1150,1080,780,0)],{'lamp':(600,340),'push':1}),
 (847.7,859.8,'posjalan',[('unit-stop3',1280,1080,700,1),('satpam-senter',520,1060,680,0)],{'lamp':(700,360),'tremble':1}),
 (859.8,873.6,'posjalan',[('satpam-senter',760,1080,820,0),('unit-ride3',1330,1050,600,0)],{'lamp':(760,360),'ride':1}),
 (873.6,888.8,'pos',[('nadia-gemetar',1280,1120,980,1),('satpam-buku',650,1100,820,0)],{'lamp':(700,340),'clock':1}),
 (888.8,904.2,'pos',[('satpam-buku',700,1100,880,0),('nadia-gemetar',1330,1120,980,1)],{'lamp':(700,340)}),
 (904.2,915.6,'alley',[('rudi-pergi',880,1060,660,0),('nadia-helm-berdiri',1520,1120,980,0)],{'lamp':(600,330),'darken':1}),
 (915.6,927.4,'studio',[('nadia-radio',1240,1120,980,0)],{'lamp':(560,330)}),
 (927.4,940.7,'studiohelm',[('nadia-mic',1260,1120,980,0)],{'lamp':(560,330)}),
 (940.7,954,'studiohelm',[('nadia-mic',1260,1120,1000,0)],{'lamp':(560,330),'flicker':1,'push':1}),
 (954,969.9,'studiohelm',[('nadia-mic',1260,1120,980,0)],{'lamp':(560,330),'warmhelm':1}),
 (969.9,980.6,'studiohelm',[('nadia-call',1260,1120,1000,0)],{'lamp':(560,330)}),
 (980.6,993.4,'studio',[('nadia-call',1260,1120,1000,0)],{'lamp':(560,330)}),
 (993.4,1013.4,'studiohelm',[('nadia-phone',1280,1130,980,0)],{'lamp':(560,330),'panel':('PESAN PENDENGAR',['Kenapa pembukanya','selalu rekaman sama?','...dibalas dengan tulisan'])}),
 (1013.4,1029.3,'studiohelm',[('nadia-telstudio',1260,1120,1000,0)],{'lamp':(560,330),'flicker':1}),
 (1029.3,1034.9,'studiohelm',[('nadia-telstudio',1260,1120,1060,0)],{'lamp':(560,330),'darken':1,'push':1,'flash':1030.2}),
 (1034.9,1047.4,'studiohelm',[('nadia-look-helm',1180,1120,860,0)],{'lamp':(560,330),'warmhelm':1,'darken':1}),
 (1047.4,1063.4,'studiohelm',[('nadia-kemas',1260,1120,1020,0)],{'lamp':(560,330)}),
 (1063.4,1070.9,'posjalan',[('nadia-back',1280,1120,1000,0)],{'lamp':(620,360)}),
 (1070.9,1087.54,'alley',[('nadia-back',1280,1120,1020,0)],{'lamp':(620,340),'warmhelm':1}),
]
SHOTS=S

_BASECACHE={}
_FGCACHE={}
def make_base(t,idx,bgk,opt,ease):
    _bk=(idx,int(p*36),int(t*2))
    if _bk not in _BASECACHE:
        if len(_BASECACHE)>220: _BASECACHE.clear()
        _BASECACHE[_bk]=make_base(t,idx,bgk,opt,ease)
    frame=_BASECACHE[_bk].copy()
    return frame

def render(t):
    idx=next(i for i,s in enumerate(SHOTS) if s[0]<=t<s[1] or (t>=1087.4 and i==len(SHOTS)-1))
    t0,t1,bgk,sprites,opt=SHOTS[idx]; p=(t-t0)/max(.01,t1-t0); ease=p*p*(3-2*p)
    sharp,blur=BGS[bgk]
    frame=Image.new('RGBA',(W,H),(2,6,12,255))
    bx=int(-130-80*ease+9*math.sin(t*.10+idx)); by=int(-95-28*ease)
    comp(frame,blur.convert('RGBA'),(bx-60,by-40))
    # bulan + awan bergerak (langit dingin)
    d=ImageDraw.Draw(frame)
    mx=300+40*math.sin(t*.02+idx); my=150
    glow(frame,mx,my,190,(150,215,255),58)
    d.ellipse([mx-46,my-46,mx+46,my+46],fill=(205,235,252,235))
    d.ellipse([mx-18,my-52,mx+62,my+34],fill=(6,18,34,190))  # sabit
    for i in range(4):
        cx=((i*560+t*(9+i*3)+idx*170)%(W+520))-260; cy=90+i*52+14*math.sin(t*.13+i)
        for k in range(4):
            d.ellipse([cx+k*86,cy+10*math.sin(k*1.7),cx+k*86+190,cy+52],fill=(8,24,44,120))
    mid=sharp.convert('RGBA').crop((int(150+95*ease),int(120+32*ease),int(150+95*ease)+W,int(120+32*ease)+H))
    mid.putalpha(MIDMASK); frame.alpha_composite(mid,(0,0))
    # sumber cahaya biru dingin tunggal dari belakang + lampu berdenyut/flicker
    lamp=opt.get('lamp',(620,330)); pulse=.86+.14*math.sin(t*2.1)+.05*math.sin(t*7.3)
    if opt.get('flicker') and math.sin(t*23.7)+math.sin(t*5.1)>1.55: pulse*=0.25
    glow(frame,lamp[0],lamp[1],560,(40,150,235),int(100*pulse))
    glow(frame,1280,430,730,(30,130,225),int(54*pulse))
    d=ImageDraw.Draw(frame)
    # lampu jalan mati satu per satu (interaktif narasi)
    if opt.get('lightsout'):
        for i in range(5):
            lx=240+i*360; on = t < t0+1.2+i*1.9
            d.line([lx,640,lx,330],fill=(6,14,24,255),width=12)
            if on: glow(frame,lx,320,150,(90,200,250),85)
            d.ellipse([lx-17,303,lx+17,337],fill=(190,235,255,255) if on else (16,30,46,255))
    # genangan berkilau bergerak
    for gx,gy,gw in puddles:
        sh=.5+.5*math.sin(t*2.6+gx)
        d.ellipse([gx,gy,gx+gw,gy+16],fill=(70,170,235,int(26+40*sh)))
    if opt.get('ride'):
        speed=170 if not opt.get('lightsout') else 120
        for i in range(7):
            x=W-((t*speed+i*410+idx*130)%(W+560)); y=1000+20*math.sin(i*2.7+idx)
            d.rectangle([x,y,x+150,y+13],fill=(150,220,255,60))
        for i in range(10):  # streak tanah
            x=W-((t*330+i*260)%(W+400)); y=940+ (i*37)%120
            d.line([x,y,x+90,y],fill=(90,180,240,44),width=4)
    fi=min(int(t*FPS),len(rms)-1); amp=float(rms[fi])
    shake=0
    if opt.get('shake') and t<585.5: shake=7*math.sin(t*41)*max(0,1-(t-582.7)/2.8)
    for name,cx,bottom,h,flip in sprites:
        breathe=1+.006*math.sin(t*1.7+cx)
        push=1+ (0.10*ease if opt.get('push') else 0)
        hh=int(round(h*breathe*push/6)*6); im=sprite(name,hh,flip)
        bob=3.2*math.sin(t*1.7+cx)
        if opt.get('ride'): bob+=1.8*math.sin(t*23)+1.1*math.sin(t*37)
        if opt.get('tremble'): bob+=1.4*math.sin(t*31)
        sway=2.6*math.sin(t*.9+cx)+shake
        x=int(cx-im.width/2+sway); y=int(bottom-hh+bob)
        comp(frame,shadow(im.width),(x,int(bottom-26)))
        comp(frame,im,(x,y))
        dlg=opt.get('dialog')
        if dlg and dlg[1]<=t<=dlg[2]:
            if dlg[0]=='rudi' and name=='unit-serahB': mouth(frame,x+im.width*.595,y+hh*.205,amp,0.7)
            if dlg[0]=='nadia' and name=='unit-serahB': mouth(frame,x+im.width*.205,y+hh*.20,amp,0.65)
            if dlg[0]=='nadia' and name=='nadia-phone': mouth(frame,x+im.width*.393,y+hh*.254,amp,0.85)
        if opt.get('warmhelm'):
            # aksen hangat HANYA titik kecil helm hangat (narasi), dominan dingin
            glow(frame,x+im.width*.62,y+hh*.30,240,(255,140,50),int(46+24*math.sin(t*2.6)))
        if opt.get('breath'):
            # embusan napas/embun membesar-mengecil dekat helm
            bp=.5+.5*math.sin(t*1.9); bx2=x+im.width*.78; by2=y+hh*.30
            for k in range(3):
                rr=int((46+k*38)*(0.55+0.65*bp))
                glow(frame,bx2+k*36,by2-k*10,rr,(190,230,252),int(34*(1-k*.25)*bp+8))
    if opt.get('mirror'): mirror(frame,t,scale_jump=(t<542))
    if opt.get('clock'): clock_panel(frame,t)
    # kabut tipis opacity maks ~0,18
    fogim=Image.new('RGBA',(W//2,H//2),(0,0,0,0)); fd=ImageDraw.Draw(fogim)
    for fx,fy,fr,sp,ph in fog:
        xx=((fx+t*sp)%(W+900)-450)/2; yy=(fy+16*math.sin(t*.23+ph))/2; fr/=2
        for k,al in ((1.0,9),(.72,7),(.46,5)):
            fd.ellipse([xx-fr*k,yy-fr*.16*k,xx+fr*k,yy+fr*.16*k],fill=(170,220,250,al))
    comp(frame,fogim.filter(ImageFilter.GaussianBlur(13)).resize((W,H),Image.BILINEAR),(0,0))
    d=ImageDraw.Draw(frame)
    for px,py,sp,sz,ph in particles:  # serangga/partikel malam
        xx=(px+t*sp*7)%W; yy=py+22*math.sin(t*.7+ph)
        d.ellipse([xx,yy,xx+sz*2,yy+sz*2],fill=(170,225,255,88))
    for px,py,sp,sz,ph in leaves:  # daun jatuh bergoyang
        xx=(px+t*sp)%(W+80)-40; yy=(py+t*sp*1.6)%(H+60)-30
        d.ellipse([xx,yy,xx+sz,yy+sz*.45],fill=(8,30,48,190))
    _fk=int(ease*24)
    if _fk not in _FGCACHE:
        ov=Image.new('RGBA',(W,H),(0,0,0,0))
        comp(ov,FG,(int(-70+26*(_fk/24)),0)); comp(ov,VIG,(0,0))
        _FGCACHE[_fk]=ov
    comp(frame,_FGCACHE[_fk],(0,0))
    if opt.get('flash') and abs(t-opt['flash'])<0.09:
        frame.alpha_composite(Image.new('RGBA',(W,H),(215,240,255,150)),(0,0))
    if opt.get('darken'):
        a=int(52+30*math.sin(t*.8)); frame.alpha_composite(Image.new('RGBA',(W,H),(0,4,14,a)),(0,0))
    if 'panel' in opt: panel(frame,opt['panel'][0],opt['panel'][1],t,t0,big=bool(opt.get('big')))
    if opt.get('map'): map_panel(frame,t,t0,False)
    if opt.get('mapstuck'): map_panel(frame,t,t0,True)
    cur=[s for s in subs if s['start']<=t<s['end']]
    if cur:
        d=ImageDraw.Draw(frame)
        for i,ln in enumerate(cur[0]['lines']):
            bb=d.textbbox((0,0),ln,font=FONT,stroke_width=2); tw=bb[2]-bb[0]
            d.text(((W-tw)/2,H-118+i*44),ln,font=FONT,fill=(255,255,255,255),stroke_width=2,stroke_fill=(0,0,0,255))
    fade=1.0
    if t<1.2: fade=t/1.2
    if t>1083.5: fade=max(0,(1087.54-t)/4.04)
    if fade<1: frame.alpha_composite(Image.new('RGBA',(W,H),(0,2,8,int(255*(1-fade)))),(0,0))
    return lembab(frame.convert('RGB'))

def lembab(im):
    # Biru dingin lembab: desaturasi ke abu kehijauan basah, biru diredam, bukan cyan neon.
    a=np.asarray(im).astype(np.float32); r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    lum=0.299*r+0.587*g+0.114*b
    warm=np.clip((r-b-30)/90,0,1)  # glow helm hangat dipertahankan
    mix=0.42*(1-warm*0.75)
    out=np.empty_like(a)
    out[:,:,0]=(r*(1-mix)+lum*0.80*mix)*0.96
    out[:,:,1]=(g*(1-mix)+lum*0.97*mix)*1.01
    out[:,:,2]=(b*(1-mix)+lum*0.92*mix)*0.84
    return Image.fromarray(np.clip(out,0,255).astype(np.uint8))

def stills():
    times=[]
    for s in SHOTS: times.append((s[0]+s[1])/2)
    thumbs=[]
    for i,tt in enumerate(times):
        im=render(tt); im.save(os.path.join(OUT,'stills',f'still-{i:02d}-{tt:.0f}s.jpg'),quality=87)
        thumbs.append((tt,im.resize((480,270))))
    cols=5; rows=(len(thumbs)+cols-1)//cols
    sheet=Image.new('RGB',(480*cols,300*rows),(6,10,16)); d=ImageDraw.Draw(sheet)
    f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20)
    for i,(tt,im) in enumerate(thumbs):
        x,y=(i%cols)*480,(i//cols)*300; sheet.paste(im,(x,y))
        d.text((x+10,y+274),f'Shot {i+1}  {tt:.0f}s',font=f,fill=(150,220,255))
    sheet.save(os.path.join(OUT,'contact-sheet-qc-stills-v34.jpg'),quality=90)
    for who,names in (('nadia',['nadia-phone','nadia-back','nadia-helm','nadia-close','nadia-embun','nadia-call','nadia-wa-motor','nadia-call-motor','nadia-cover-motor','nadia-note-motor']),
                      ('unit',['unit-ride3','unit-tutup3','unit-noleh3','unit-stop3','unit-serah4','unit-wa3','sosok-tangan','sosok-berdiri2','satpam-senter','satpam-buku','nadia-mic','nadia-telstudio','nadia-kemas','nadia-gemetar']),
                      ('sosok',['sosok-duduk','sosok-close','sosok-berdiri','sosok-profil'])):
        sheet=Image.new('RGBA',(250*len(names),560),(5,12,22,255))
        for i,n in enumerate(names):
            im=pose_raw(n); sc=min(520/im.height,238/im.width)
            im=im.resize((int(im.width*sc),int(im.height*sc)),Image.LANCZOS)
            sheet.alpha_composite(im,(i*250+125-im.width//2,20))
        sheet.convert('RGB').save(os.path.join(OUT,f'contact-sheet-identitas-{who}-v34.jpg'),quality=90)
    print('stills ok',len(times))

def segment(a,b,path):
    proc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24',
      '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','veryfast',
      '-crf','20','-pix_fmt','yuv420p',path],stdin=subprocess.PIPE)
    for fi in range(int(a*FPS),int(b*FPS)):
        proc.stdin.write(render(fi/FPS).tobytes())
    proc.stdin.close(); proc.wait(); print(path,proc.returncode,flush=True)

if __name__=='__main__':
    if sys.argv[1]=='stills': stills()
    elif sys.argv[1]=='seg': segment(float(sys.argv[2]),float(sys.argv[3]),sys.argv[4])
