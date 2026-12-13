#!/usr/bin/env python3
"""DAY 04 Helm Penumpang renderer. BG AI + sticker sprites + procedural anim.
Adaptasi pola Day03/LILIN v3. Usage: --t0 --t1 --out | --stills DIR | --plan-json"""
import json, math, subprocess, argparse, glob
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
W,H,FPS=1920,1080,24
HERE=Path(__file__).resolve().parent
import os
ALF="audio/alignment-v2.json" if os.path.exists(HERE/"audio/alignment-v2.json") else "audio/alignment.json"
AL=json.load(open(HERE/ALF)); TOTAL=AL["episode"]["total_s"]; COLD=AL["episode"].get("cold_open_s",5.0)
CH={c["chunk"]:c for c in AL["chunk"]}
SUBF="audio/subtitle-units-v2.json" if os.path.exists(HERE/"audio/subtitle-units-v2.json") else "audio/subtitle-units.json"
SUBS=json.load(open(HERE/SUBF))["unit"]
# Hapus kalimat C52 yang hilang di audio TTS dari subtitle
_fixed=[]
for u in SUBS:
    if u["chunk"]=="C52" and "jalan keluar" in u["text"]: continue
    if u["chunk"]=="C52" and "Nadia melihat lampu pos" in u["text"]:
        u=dict(u); u["text"]="satpam duduk berjaga."; u["lines"]=["satpam duduk berjaga."]
    _fixed.append(u)
SUBS=_fixed
JUMPS=[525.91,775.38]; DENTUM=879.46
BGF={}
for f in glob.glob(str(HERE/"referensi/lokasi/*.*")):
    n=Path(f).name
    for k in ["l1","l2","l3","l4","l5","l6","l7","l8","l9"]:
        if f"-{k}-" in n: BGF[k.upper()]=f
GRADES={"malam":(0.92,(0.97,0.99,1.04)),"gelap":(0.72,(0.94,0.98,1.06)),
"padam":(0.5,(0.92,0.97,1.07)),"terang":(1.05,(1.02,1.0,0.96))}
_cache={}
def _vignette():
    if "vig" in _cache: return _cache["vig"]
    y,x=np.mgrid[0:H,0:W]; d=np.sqrt(((x-W/2)/(W*0.72))**2+((y-H/2)/(H*0.72))**2)
    a=np.clip((d-0.55)*0.55,0,0.42)
    vig=Image.fromarray((a*255).astype(np.uint8),"L"); _cache["vig"]=vig; return vig
def bg_img(name,grade):
    key=(name,grade)
    if key in _cache: return _cache[key]
    im=Image.open(BGF[name]).convert("RGB").resize((W,H),Image.LANCZOS)
    b,tint=GRADES[grade]; a=np.asarray(im).astype(np.float32)*b*np.array(tint)
    im=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
    im.paste(Image.new("RGB",(W,H),(0,0,0)),(0,0),_vignette())
    _cache[key]=im; return im
CROP_TOP={}  # fragmen kaki sudah dibuang di sprite v2
def spr(name,h):
    h=int(round(h/4)*4); key=(name,h)
    if key in _cache: return _cache[key]
    im=Image.open(HERE/"sprites"/(name+".png")).convert("RGBA")
    if name in CROP_TOP: im=im.crop((0,int(im.height*CROP_TOP[name]),im.width,im.height))
    w=max(1,int(im.width*h/im.height)); im=im.resize((w,h),Image.LANCZOS)
    _cache[key]=im; return im
def E(s,cx,h=620,fy=1000,**o): return (s,cx,h,fy,o)
def WAIST(s,cx=960,**o): return E(s,cx,700,1150,**o)          # bust, crop bawah frame
def FULL(s,cx=960,h=680,**o): return E(s,cx,h,1000,**o)
def OBJ(s,cx=960,h=560,fy=980,**o): return E(s,cx,h,fy,glow=1,**o)
def MOTOR(cx=960,h=600,fy=1000,**o): return E("obj-motor",cx,h,fy,**o)
def RIDE(nadia,rudi="rudi-mengemudi-flip",cx=960,grade_n=None):
    return [MOTOR(cx),E(nadia,cx-170,470,855,speak=1),E(rudi,cx+230,490,845,speak=1)]
def HELMSEAT(cx=960,embun=0,warm=0):
    return [MOTOR(cx),E("obj-helm-embun" if embun else "obj-helm",cx-200,300,685,embun=embun,warm=warm,glow=1)]
# shot: (frac, bg, grade, [elements], opts)
PLAN={
"C0":[(0,"L3","gelap",HELMSEAT(960,embun=1),{"pushin":0.05})],
"C2":[(0,"L3","malam",HELMSEAT(880),{}),(0.55,"L3","gelap",[OBJ("obj-telepon-pesan",960,640,1010,seven=1)],{})],
"C3":[(0,"L1","malam",[OBJ("obj-helm-kardus",960,600,990)],{}),(0.55,"L1","gelap",[OBJ("obj-surat",700,540,990),OBJ("obj-helm-kardus",1250,480,990)],{})],
"C4":[(0,"L2","malam",[WAIST("nadia-siaran",880,speak=1)],{}),(0.55,"L2","malam",[WAIST("nadia-siaran",700,speak=1),OBJ("obj-telepon-pesan",1350,460,1000)],{})],
"C5":[(0,"L3","malam",[WAIST("nadia-telepon-berdiri",900)],{}),(0.55,"L3","gelap",[WAIST("nadia-menunggu",760),OBJ("obj-telepon-peta",1330,480,1000)],{})],
"C6":[(0,"L3","malam",[OBJ("obj-telepon-pesan",720,620,1010),E("rudi-muda-foto",1300,580,1130)],{}),(0.55,"L3","gelap",[E("rudi-muda-foto",960,680,1150)],{})],
"C7":[(0,"L3","malam",[OBJ("obj-telepon-pesan",960,640,1010)],{}),(0.55,"L3","malam",[WAIST("nadia-telepon-berdiri",760),OBJ("obj-telepon-pesan",1330,520,1000)],{})],
"C8":[(0,"L3","gelap",[OBJ("obj-telepon-pesan",960,640,1010)],{}),(0.55,"L3","malam",[WAIST("nadia-telepon-berdiri",960)],{})],
"C9":[(0,"L3","malam",[WAIST("nadia-menunggu",900)],{}),(0.55,"L3","malam",[WAIST("nadia-balas-pesan",960,speak=1)],{})],
"C10":[(0,"L3","gelap",[OBJ("obj-telepon-peta",960,620,1010,seven=1)],{}),(0.55,"L3","malam",[WAIST("nadia-menunggu",720),OBJ("obj-telepon-peta",1320,500,1000)],{})],
"C11":[(0,"L3","malam",[MOTOR(620,520,990),WAIST("rudi-serah-helm",1180,speak=1),WAIST("nadia-menunggu-flip",1620)],{}),(0.55,"L3","gelap",[WAIST("rudi-serah-helm",760,speak=1),WAIST("nadia-menunggu-flip",1330)],{})],
"C12":[(0,"L3","malam",[WAIST("nadia-jawab",960,speak=1)],{}),(0.55,"L3","gelap",[WAIST("rudi-serah-helm-flip",700),WAIST("nadia-jawab",1280,speak=1)],{})],
"C13":[(0,"L3","malam",[WAIST("nadia-helm-tenggorokan",960,speak=1)],{}),(0.55,"L3","gelap",[WAIST("nadia-helm-tenggorokan",960,tremble=1)],{})],
"C14":[(0,"L3","malam",[OBJ("obj-helm-dalam",960,640,1010,warm=1)],{}),(0.55,"L3","gelap",[WAIST("nadia-helm-tenggorokan",960,warm=1)],{})],
"C15":[(0,"L1","malam",[OBJ("obj-surat",960,600,1000)],{}),(0.55,"L1","gelap",[OBJ("obj-surat",720,540,990),OBJ("obj-helm-kardus",1280,460,990)],{})],
"C16":[(0,"L4","malam",RIDE("nadia-helm-cengkeram"),{}),(0.55,"L4","gelap",RIDE("nadia-helm-cengkeram",cx=1040),{})],
"C17":[(0,"L4","malam",RIDE("nadia-helm-beku"),{}),(0.55,"L4","gelap",[WAIST("rudi-mengemudi-flip",760,speak=1),WAIST("nadia-helm-beku-flip",1330)],{})],
"C18":[(0,"L4","malam",RIDE("nadia-helm-menoleh"),{}),(0.55,"L4","gelap",[WAIST("nadia-helm-menoleh",760),OBJ("obj-spion",1360,480,980)],{})],
"C19":[(0,"L4","malam",[OBJ("obj-telepon-peta",960,620,1010)],{}),(0.55,"L4","gelap",RIDE("nadia-helm-beku"),{})],
"C20":[(0,"L4","malam",RIDE("nadia-helm-menoleh"),{}),(0.55,"L4","gelap",[WAIST("nadia-helm-menoleh",960)],{})],
"C21":[(0,"L4","malam",[WAIST("nadia-helm-baca-telepon",800),OBJ("obj-telepon-pesan",1360,500,1000)],{}),(0.55,"L4","gelap",RIDE("nadia-helm-baca-telepon"),{})],
"C22":[(0,"L4","malam",RIDE("nadia-helm-beku","rudi-motor-menoleh"),{}),(0.55,"L4","gelap",[WAIST("rudi-motor-menoleh-flip",760,speak=1),WAIST("nadia-helm-beku-flip",1340)],{})],
"C23":[(0,"L4","gelap",RIDE("nadia-helm-cengkeram"),{}),(0.55,"L4","padam",[OBJ("obj-helm-embun",960,620,1010,embun=1)],{})],
"C24":[(0,"L4","gelap",[OBJ("obj-helm-embun",960,640,1010,embun=1)],{"pushin":0.04}),(0.55,"L4","padam",[WAIST("nadia-helm-beku",960,tremble=1)],{})],
"C25":[(0,"L4","padam",[OBJ("obj-helm-embun",960,620,1010,embun=1)],{}),(0.55,"L4","gelap",[WAIST("nadia-helm-tutup-mulut",960,tremble=1)],{})],
"C26":[(0,"L4","gelap",RIDE("nadia-helm-beku"),{}),(0.55,"L4","padam",[WAIST("nadia-helm-beku",960,tremble=1)],{})],
"C27":[(0,"L4","malam",[OBJ("obj-telepon-peta",960,620,1010)],{}),(0.55,"L4","gelap",[WAIST("nadia-helm-telepon",800),OBJ("obj-telepon-peta",1360,480,1000)],{})],
"C28":[(0,"L4","malam",RIDE("nadia-helm-menoleh"),{}),(0.55,"L4","gelap",[OBJ("obj-jam-pos",960,560,1000)],{})],
"C29":[(0,"L4","malam",[WAIST("nadia-helm-telepon",960,speak=1)],{}),(0.55,"L5","gelap",RIDE("nadia-helm-telepon"),{})],
"C30":[(0,"L8","malam",[WAIST("ibu-telepon",900,speak=1)],{}),(0.55,"L8","gelap",[WAIST("ibu-telepon",960,tremble=1)],{})],
"C31":[(0,"L5","malam",[WAIST("nadia-helm-telepon",960,tremble=1)],{}),(0.55,"L5","gelap",RIDE("nadia-helm-beku"),{})],
"C32":[(0,"L5","gelap",[OBJ("obj-helm-dalam",960,620,1010)],{}),(0.55,"L5","malam",[WAIST("nadia-helm-tenggorokan",960,tremble=1)],{})],
"C33":[(0,"L5","gelap",[WAIST("nadia-helm-tutup-mulut",960,tremble=1)],{})],
"C34":[(0,"L5","malam",RIDE("nadia-helm-beku","rudi-motor-menoleh"),{}),(0.55,"L5","gelap",[WAIST("rudi-motor-menoleh-flip",760,speak=1),WAIST("nadia-helm-beku-flip",1340)],{})],
"C35":[(0,"L5","malam",RIDE("nadia-helm-tutup-mulut"),{}),(0.55,"L5","gelap",[WAIST("nadia-helm-tutup-mulut",960,tremble=1)],{})],
"C36":[(0,"L5","gelap",[OBJ("obj-telepon-catatan",960,640,1010)],{}),(0.55,"L5","malam",[WAIST("nadia-helm-baca-telepon",760),OBJ("obj-telepon-catatan",1340,520,1000)],{})],
"C37":[(0,"L5","gelap",[],{}),(0.55,"L5","padam",RIDE("nadia-helm-beku",cx=1040),{})],
"C38":[(0,"L5","malam",RIDE("nadia-helm-menoleh"),{"lights_out":1}),(0.55,"L5","gelap",[WAIST("nadia-helm-menoleh",760),OBJ("obj-spion",1360,500,980)],{"lights_out":1})],
"C39":[(0,"L5","padam",[OBJ("obj-spion",960,780,1020),E("rudi-mengemudi-flip",800,330,800),E("nadia-helm-beku",1050,330,800),E("perempuan-duduk",1280,380,830,jump=1,appear=JUMPS[0])],{})],
"C40":[(0,"L5","gelap",[MOTOR(900),E("nadia-helm-menoleh",730,470,855,tremble=1),E("rudi-mengemudi-flip",1190,490,845)],{}),(0.55,"L5","padam",[WAIST("nadia-helm-menoleh",960,tremble=1)],{})],
"C41":[(0,"L5","gelap",[OBJ("obj-spion",960,760,1020),E("perempuan-duduk",1010,400,840)],{}),(0.55,"L5","padam",[WAIST("nadia-helm-beku",760,tremble=1),OBJ("obj-spion",1360,520,990)],{})],
"C42":[(0,"L5","gelap",RIDE("nadia-helm-beku"),{}),(0.55,"L5","padam",[OBJ("obj-helm-embun",960,600,1010,embun=1)],{})],
"C43":[(0,"L5","malam",RIDE("nadia-helm-cengkeram","rudi-motor-menoleh"),{}),(0.55,"L5","gelap",[WAIST("rudi-motor-menoleh-flip",760,speak=1),WAIST("nadia-helm-beku-flip",1340)],{})],
"C44":[(0,"L5","malam",[FULL("rudi-mengaku",650,690,speak=1),WAIST("nadia-helm-beku-flip",1300)],{}),(0.55,"L5","gelap",[FULL("rudi-mengaku",700,690,speak=1),WAIST("nadia-helm-tutup-mulut-flip",1320)],{})],
"C45":[(0,"L5","malam",[FULL("rudi-mengaku",680,690,speak=1),WAIST("nadia-helm-beku-flip",1310)],{}),(0.55,"L5","gelap",[WAIST("rudi-mengaku",800,speak=1)],{})],
"C46":[(0,"L5","gelap",[FULL("rudi-menunduk",650,680,speak=1),OBJ("obj-helm",1010,360,990,warm=1),WAIST("nadia-helm-beku-flip",1420)],{}),(0.55,"L5","malam",[OBJ("obj-helm",960,560,1000,warm=1)],{})],
"C47":[(0,"L8","gelap",[FULL("perempuan-belakang",960,670)],{}),(0.55,"L3","padam",[E("perempuan-kilas",960,680,1140,alpha=0.92)],{})],
"C48":[(0,"L5","malam",[FULL("rudi-menunduk",650,680,speak=1),WAIST("nadia-helm-tutup-mulut-flip",1310)],{}),(0.55,"L5","gelap",[FULL("rudi-menunduk",760,680,speak=1),WAIST("nadia-helm-beku-flip",1340)],{})],
"C49":[(0,"L5","malam",[WAIST("nadia-helm-baca-telepon",960)],{}),(0.55,"L5","gelap",[OBJ("obj-helm-embun",960,580,1010,embun=1)],{})],
"C50":[(0,"L5","gelap",[OBJ("obj-telepon-peta",960,620,1010)],{}),(0.55,"L5","malam",[WAIST("nadia-helm-baca-telepon",760),OBJ("obj-telepon-peta",1340,500,1000)],{})],
"C51":[(0,"L5","malam",RIDE("nadia-helm-cengkeram"),{}),(0.55,"L6","gelap",RIDE("nadia-helm-cengkeram",cx=900),{})],
"C52":[(0,"L7","malam",[E("satpam-duduk",1150,520,990)],{}),(0.55,"L7","gelap",[E("satpam-duduk",960,560,1000)],{})],
"C53":[(0,"L6","malam",RIDE("nadia-helm-beku","rudi-motor-menoleh"),{}),(0.55,"L6","gelap",[WAIST("rudi-motor-menoleh-flip",760,speak=1),WAIST("nadia-helm-beku-flip",1340)],{})],
"C54":[(0,"L6","gelap",[WAIST("nadia-helm-cengkeram",960,tremble=1,warm=1)],{}),(0.55,"L6","padam",RIDE("nadia-helm-cengkeram"),{})],
"C55":[(0,"L1","malam",[OBJ("obj-surat",960,580,1000)],{}),(0.55,"L6","gelap",[WAIST("nadia-menatap-bawah",960)],{})],
"C56":[(0,"L6","gelap",[OBJ("obj-telepon-peta",960,620,1010,clock=1)],{}),(0.55,"L6","padam",RIDE("nadia-helm-beku"),{})],
"C57":[(0,"L6","padam",[FULL("perempuan-angkat-tangan",960,780,jump=1,appear=JUMPS[1])],{})],
"C58":[(0,"L6","gelap",[FULL("perempuan-angkat-tangan",880,740,speak=1)],{}),(0.55,"L6","padam",[FULL("perempuan-angkat-tangan",700,700,speak=1),WAIST("nadia-helm-beku-flip",1400,tremble=1)],{})],
"C59":[(0,"L6","gelap",[WAIST("nadia-helm-turun",900,tremble=1)],{}),(0.55,"L6","padam",RIDE("nadia-helm-beku"),{})],
"C60":[(0,"L6","gelap",[OBJ("obj-helm-embun",960,620,1010,embun=1)],{}),(0.55,"L6","malam",[WAIST("nadia-helm-tutup-mulut",960,tremble=1)],{})],
"C61":[(0,"L6","gelap",[WAIST("nadia-helm-beku",800,tremble=1),FULL("perempuan-angkat-tangan",1420,640)],{}),(0.55,"L6","malam",[WAIST("nadia-helm-teriak-flip",960,speak=1)],{})],
"C62":[(0,"L6","malam",[WAIST("nadia-helm-teriak-flip",960,speak=1)],{}),(0.55,"L7","gelap",[WAIST("nadia-helm-teriak-flip",700,speak=1),E("satpam-duduk",1400,480,990)],{})],
"C63":[(0,"L7","malam",[E("satpam-jalan-senter",800,600,1000,walk=1),MOTOR(1400,480,990)],{}),(0.55,"L7","gelap",[E("satpam-jalan-senter",960,620,1000,walk=1)],{})],
"C64":[(0,"L7","malam",[WAIST("nadia-helm-turun",650,tremble=1),E("satpam-senter-flip",1250,640,1140)],{}),(0.55,"L7","gelap",[OBJ("obj-jam-pos",960,620,1010,clock3=1)],{})],
"C65":[(0,"L7","malam",[E("satpam-catat",680,660,1140,speak=1),WAIST("nadia-helm-beku-flip",1330,speak=1)],{}),(0.55,"L7","gelap",[E("satpam-catat",760,660,1140),WAIST("nadia-jawab-flip",1340,speak=1)],{})],
"C66":[(0,"L7","gelap",[MOTOR(700,520,990),FULL("rudi-pergi",1050,620,walk=1),WAIST("nadia-helm-beku-flip",1520)],{}),(0.55,"L5","padam",[MOTOR(800,480,990),FULL("rudi-pergi",1180,560,walk=1)],{})],
"C67":[(0,"L2","malam",[WAIST("nadia-siaran",880,speak=1)],{}),(0.55,"L8","malam",[WAIST("ibu-telepon",900,speak=1)],{})],
"C68":[(0,"L2","malam",[WAIST("nadia-siaran-menghindar",960)],{}),(0.55,"L2","gelap",[WAIST("nadia-siaran-menghindar",800),OBJ("obj-telepon-pesan",1360,440,1000)],{})],
"C69":[(0,"L2","gelap",[WAIST("nadia-siaran-menghindar",960,tremble=1)],{}),(0.55,"L2","malam",[WAIST("nadia-siaran",960,speak=1)],{})],
"C70":[(0,"L9","gelap",[OBJ("obj-helm",700,400,880,warm=1)],{}),(0.55,"L9","padam",[OBJ("obj-helm",960,520,960,warm=1)],{})],
"C71":[(0,"L9","gelap",[WAIST("nadia-menatap-bawah",720),OBJ("obj-helm",1320,420,960,warm=1)],{}),(0.55,"L9","malam",[WAIST("nadia-menatap-bawah",960)],{})],
"C72":[(0,"L8","malam",[WAIST("ibu-bertanya",680,speak=1),WAIST("nadia-menatap-bawah-flip",1330,speak=1)],{}),(0.55,"L8","gelap",[WAIST("ibu-bertanya",720,speak=1),WAIST("nadia-menatap-bawah-flip",1340)],{})],
"C73":[(0,"L2","malam",[WAIST("nadia-balas-pesan",800,speak=1),OBJ("obj-telepon-pesan",1360,500,1000)],{}),(0.55,"L2","gelap",[OBJ("obj-telepon-pesan",960,620,1010)],{})],
"C74":[(0,"L2","malam",[WAIST("nadia-angkat-telepon-studio",960,speak=1)],{}),(0.55,"L2","gelap",[WAIST("nadia-angkat-telepon-studio",960,tremble=1)],{})],
"C75":[(0,"L2","padam",[WAIST("nadia-angkat-telepon-studio",960,tremble=1)],{})],
"C76":[(0,"L9","gelap",[WAIST("nadia-menatap-bawah",700),OBJ("obj-helm-embun",1330,480,970,embun=1)],{"pushin":0.04}),(0.55,"L9","padam",[OBJ("obj-helm-embun",960,600,1010,embun=1)],{})],
"C77":[(0,"L9","malam",[FULL("nadia-kemas-kardus",960,770)],{}),(0.55,"L1","malam",[OBJ("obj-helm-kardus",960,580,990)],{})],
"C78":[(0,"L1","gelap",[OBJ("obj-helm-kardus",960,560,990)],{}),(0.55,"L3","malam",[],{})],
"C79":[(0,"L3","malam",HELMSEAT(960),{}),(0.55,"L3","gelap",HELMSEAT(900,embun=1),{})],
}

EXTRAS={"C5":[("extra-ojol",300,430,905)],"C9":[("extra-ojol",1620,430,905),("extra-pejalan",330,400,900)],
"C16":[("extra-pejalan",1690,390,895)],"C20":[("extra-pejalan",240,390,895)],
"C28":[("extra-pelanggan",430,420,920),("extra-pejalan",1640,390,895)],
"C35":[("extra-tetangga",290,400,900)],"C37":[("extra-tetangga",290,400,900)],
"C52":[("extra-pejalan",420,380,890)]}
ORDER=[f"C{i}" for i in range(2,80)]
def shot_at(t):
    if t<COLD: return ("C0",PLAN["C0"][0],0.0,t/COLD)
    for lab in ORDER:
        c=CH[lab]; start=c["episode_start"]-c.get("gap_before_s",0.8)+ (0 if lab=="C2" else 0)
        # shot mulai di akhir chunk sebelumnya (gap = hening, visual chunk ini masuk)
        idx=ORDER.index(lab)
        start=COLD if lab=="C2" else CH[ORDER[idx-1]]["episode_end"]
        end=CH[ORDER[idx+1]]["episode_start"]-CH[ORDER[idx+1]].get("gap_before_s",0) if idx+1<len(ORDER) else TOTAL
        end=max(end,c["episode_end"])
        if start<=t<end or (lab=="C79" and t>=start):
            dur=max(0.1,end-start); frac=(t-start)/dur
            shots=PLAN[lab]; cur=shots[0]
            for s in shots:
                if frac>=s[0]: cur=s
            return (lab,cur,start,frac)
    return ("C79",PLAN["C79"][-1],CH["C79"]["episode_start"],1.0)
FONT=None
def font(sz=33):
    global FONT
    if FONT is None: FONT=ImageFont.truetype(str(HERE/"DejaVuSans-Bold.ttf"),33)
    return FONT
_sub_cache={}
def draw_subtitle(im,t):
    for i,u in enumerate(SUBS):
        if u["start"]<=t<u["end"]:
            if i not in _sub_cache:
                layer=Image.new("RGBA",(W,140),(0,0,0,0)); d=ImageDraw.Draw(layer); f=font()
                lh=42; y=140-28-lh*len(u["lines"])
                for ln in u["lines"]:
                    w=d.textlength(ln,font=f); x=(W-w)/2
                    d.text((x,y),ln,font=f,fill=(255,255,255,255),stroke_width=2,stroke_fill=(0,0,0,255)); y+=lh
                _sub_cache[i]=layer
            im.paste(_sub_cache[i],(0,H-140),_sub_cache[i]); break
def glow_paste(im,cx,cy,r,color,alpha):
    key=("glow",r,color,alpha//16)
    if key not in _cache:
        g=Image.new("RGBA",(r*2,r*2),(0,0,0,0)); gd=ImageDraw.Draw(g)
        gd.ellipse([r//2,r//2,r*3//2,r*3//2],fill=color+(alpha,))
        _cache[key]=g.filter(ImageFilter.GaussianBlur(max(8,r//3)))
    g=_cache[key]; im.paste(g,(int(cx-r),int(cy-r)),g)

LAMPS={"L1":[(95,85,240)],"L2":[(1185,365,230),(1335,405,120)],"L3":[(1715,300,260),(1560,440,300)],
"L4":[(150,475,240),(310,570,380)],"L5":[(1235,435,220),(765,475,180)],"L6":[(1865,435,230)],
"L7":[(795,565,260)],"L8":[(995,765,260)],"L9":[(1855,300,340)]}
def lamp_pulse(im,bg,t,grade):
    if grade=="padam": return
    base=0.55 if grade=="gelap" else 1.0
    for i,(x,y,r) in enumerate(LAMPS.get(bg,[])):
        ph=t*2.513+i*1.7  # periode 2,5 dtk
        a=int((30+20*math.sin(ph))*base)
        glow_paste(im,x,y,r,(255,178,92),max(8,a))
        glow_paste(im,x,y,r*2,(255,160,80),max(4,a//3))  # spill
HOLD_SHOTS={("C39",0),("C57",0),("C75",0),("C25",0)}
def camera_move(lab,shot_idx,frac):
    if (lab,shot_idx) in HOLD_SHOTS: return (1.0,0,0)
    kind=(hash(lab)%4+shot_idx)%4
    e=frac*frac*(3-2*frac)  # smoothstep
    if kind==0: return (1.0+0.05*e,0,0)          # push-in pelan
    if kind==1: return (1.05-0.05*e,0,0)          # pull-out pelan
    if kind==2: return (1.045,int(-30+60*e),0)    # pan kanan
    return (1.045,int(30-60*e),int(-8+16*e))      # pan kiri + drift vertikal
def frame(t):
    lab,shot,start,frac=shot_at(t)
    _,bg,grade,elements,opts=shot
    shot_idx=PLAN[lab].index(shot)
    im=bg_img(bg,grade).copy()
    d=ImageDraw.Draw(im,"RGBA")
    # kabut bergerak pelan
    for i in range(3):
        y=740+i*95+16*math.sin(t*0.22+i*2.1); x=((t*13*(i+1))%(W+800))-400
        d.ellipse([x-520,y-44,x+520,y+44],fill=(185,205,215,15))
    # daun/debu melayang (pohon bergoyang terbaca lewat partikel)
    rng=np.random.default_rng(int(t*6))
    for _ in range(26):
        x=(rng.integers(0,W)+t*22)%W; y=(rng.integers(0,H)+t*9)%H
        d.ellipse([x,y,x+5,y+3],fill=(200,215,200,42))
    if opts.get("lights_out"):
        # lampu jalan mati berurutan: gelap menebal + 3 titik lampu padam bergilir
        k=min(1,frac*1.6)
        ov=Image.new("RGB",(W,H),(2,4,8)); im=Image.blend(im,ov,0.45*k); d=ImageDraw.Draw(im,"RGBA")
        for i,lx in enumerate([420,960,1500]):
            on=max(0.0,1.0-max(0.0,k*3-i))
            if on>0.05: glow_paste(im,lx,430,150,(255,180,90),int(110*on))
        d=ImageDraw.Draw(im,"RGBA")
    lamp_pulse(im,bg,t,grade); d=ImageDraw.Draw(im,"RGBA")
    elements=list(elements)
    if shot_idx==0:
        for (en,ex,eh,efy) in EXTRAS.get(lab,[]):
            if os.path.exists(HERE/"sprites"/(en+".png")):
                elements.insert(0,(en,ex,eh,efy,{"alpha":0.92,"extra":1}))
    jump_scale=1.0
    for jt in JUMPS:
        if jt<=t<jt+0.6: jump_scale=1.0+0.5*math.exp(-(t-jt)*7)
    for (name,cx,h,fy,o) in elements:
        if o.get("appear") and t<o["appear"]: continue
        hh=int(h*(jump_scale if o.get("jump") else 1.0))
        bob=sway=0
        if o.get("speak"): bob=int(4*math.sin(t*6.0)+2*math.sin(t*11.0))
        if o.get("tremble"): bob=int(2.5*math.sin(t*17.0)); sway=int(2*math.sin(t*13.0))
        if o.get("walk"): sway=int(24*math.sin(t*1.1)); bob=int(abs(6*math.sin(t*4.4)))
        if name.startswith("perempuan"): bob=int(3*math.sin(t*0.9+cx))
        else: bob+=int(2*math.sin(t*1.8+cx*0.01))  # napas
        s=spr(name,hh)
        if o.get("alpha",1)<1:
            key=(name,hh,o["alpha"])
            if key not in _cache:
                s2=s.copy(); s2.putalpha(s2.split()[3].point(lambda v:int(v*o["alpha"]))); _cache[key]=s2
            s=_cache[key]
        x=int(cx+sway-s.width/2); y=int(fy-hh+bob)
        if fy<=1030 and not name.startswith("obj-telepon"):
            d.ellipse([cx-s.width*0.32,fy-14,cx+s.width*0.32,fy+12],fill=(0,0,0,66))
        if o.get("glow") or o.get("warm"):
            col=(255,150,70) if o.get("warm") else (255,196,110)
            a=int((70 if o.get("warm") else 44)+26*math.sin(t*2.2))
            glow_paste(im,cx,y+hh//2,int(s.width*0.75)+70,col,max(18,a))
        im.paste(s,(x,y),s); d=ImageDraw.Draw(im,"RGBA")
        if o.get("embun"):
            # embun napas menebal prosedural di sisi kaca helm
            a=int(46+52*(0.5+0.5*math.sin(t*0.85)))
            ex,ey=cx+s.width*0.16,y+hh*0.42
            glow_paste(im,ex,ey,int(s.width*0.34)+40,(225,240,245),a)
            d=ImageDraw.Draw(im,"RGBA")
        if o.get("seven"):
            f=ImageFont.truetype(str(HERE/"DejaVuSans-Bold.ttf"),120)
            d.text((cx-34,y+hh*0.30),"7",font=f,fill=(255,210,130,235),stroke_width=3,stroke_fill=(0,0,0,220))
        if o.get("clock") or o.get("clock3"):
            # jarum tegas: clock3 = pukul tiga tepat (menimpa jarum baked)
            ccx,ccy,r=cx,y+hh//2,int(hh*0.40)
            if o.get("clock3"):
                d.ellipse([ccx-r,ccy-r,ccx+r,ccy+r],fill=(238,234,220,255),outline=(20,20,20,255),width=10)
                for ang in range(0,360,30):
                    x1=ccx+(r-26)*math.sin(math.radians(ang)); y1=ccy-(r-26)*math.cos(math.radians(ang))
                    x2=ccx+(r-8)*math.sin(math.radians(ang)); y2=ccy-(r-8)*math.cos(math.radians(ang))
                    d.line([x1,y1,x2,y2],fill=(30,30,30,255),width=6)
                d.line([ccx,ccy,ccx,ccy-r*0.62],fill=(15,15,15,255),width=14)   # menit ke 12
                d.line([ccx,ccy,ccx+r*0.52,ccy],fill=(15,15,15,255),width=18)   # jam ke 3
                d.ellipse([ccx-14,ccy-14,ccx+14,ccy+14],fill=(15,15,15,255))
            else:
                d.text((cx-70,y+hh*0.16),"2:57",font=ImageFont.truetype(str(HERE/"DejaVuSans-Bold.ttf"),64),
                       fill=(255,225,170,240),stroke_width=3,stroke_fill=(0,0,0,220))
    z,panx,pany=camera_move(lab,shot_idx,frac)
    if opts.get("pushin"): z=max(z,1.0+opts["pushin"]*min(1,frac*1.5))
    if z>1.001 or panx or pany:
        nw,nh=int(W*z)+64,int(H*z)+64
        big=im.resize((nw,nh),Image.LANCZOS)
        cx0=(nw-W)//2+panx; cy0=(nh-H)//2+pany
        cx0=max(0,min(nw-W,cx0)); cy0=max(0,min(nh-H,cy0))
        im=big.crop((cx0,cy0,cx0+W,cy0+H))
    for jt in JUMPS:  # flash tunggal per jumpscare (cap strobe)
        if jt<=t<jt+0.16:
            a=int(190*(1-(t-jt)/0.16)); im=Image.blend(im,Image.new("RGB",(W,H),(255,244,220)),a/255*0.75)
    fade=0.0
    if t<1.0: fade=max(fade,1-t/1.0)
    if COLD-1.0<=t<COLD: fade=max(fade,(t-(COLD-1.0))*0.85)
    TAIL=AL["episode"].get("tail_black_fade_s",2.5)
    if t>TOTAL-TAIL: fade=max(fade,(t-(TOTAL-TAIL))/TAIL)
    if fade>0: im=Image.blend(im,Image.new("RGB",(W,H),(0,0,0)),min(1,fade))
    draw_subtitle(im,t)
    return im
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--t0",type=float); ap.add_argument("--t1",type=float)
    ap.add_argument("--out"); ap.add_argument("--stills"); ap.add_argument("--plan-json",action="store_true")
    a=ap.parse_args()
    if a.plan_json:
        shots=sum(len(v) for v in PLAN.values())
        print(json.dumps({"total":TOTAL,"chunks":len(PLAN),"shots":shots,"jumps":JUMPS,"dentum":DENTUM,"subs":len(SUBS)})); return
    if a.stills:
        out=Path(a.stills); out.mkdir(parents=True,exist_ok=True)
        times=[("C0",2.5)]+[(f"C{i}",CH[f"C{i}"]["episode_start"]+2.5) for i in range(2,80)]
        times+=[("JUMP1",JUMPS[0]+0.35),("JUMP2",JUMPS[1]+0.35),("DENTUM",DENTUM+2.0),("C52sub",685.0)]
        for lab,t in times: frame(t).resize((960,540)).save(out/f"still-{lab}-{t:.0f}.jpg",quality=85)
        print("stills",len(times)); return
    t0,t1=a.t0,a.t1; n=int(round((t1-t0)*FPS))
    proc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-vf","noise=alls=5:allf=t",
        "-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",
        "-threads","2",a.out],stdin=subprocess.PIPE)
    for i in range(n): proc.stdin.write(frame(t0+i/FPS).tobytes())
    proc.stdin.close(); proc.wait(); print("rendered",a.out,n)
if __name__=="__main__": main()
