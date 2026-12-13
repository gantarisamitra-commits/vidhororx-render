#!/usr/bin/env python3
"""DAY 03 Kartu Absensi renderer. BG AI + sticker sprites + code anim.
Usage: --t0 --t1 --out | --stills DIR | --plan-json"""
import json, math, subprocess, sys, argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
W,H,FPS=1920,1080,24
HERE=Path(__file__).resolve().parent
T=json.load(open(HERE/"timings.json")); TOTAL=T["total"]; CH={c["label"]:c for c in T["chunks"]}
SUBS=json.load(open(HERE/"subtitles.json"))
ANCH=T["anchors"]; JUMPS=[ANCH["jumpscare1"],ANCH["jumpscare2"]]
BGF={"L1":"bg-l1","L2":"bg-l2","L3":"bg-l3","L4":"bg-l4","L5":"bg-l5","L6":"bg-l6","L7":"bg-l7",
"L8":"bg-l8","L9":"bg-l9","L10":"bg-l10","L11":"bg-l11","L12":"bg-l12","L13":"bg-l13"}
GRADES={"siang":(1.14,(1.02,1.02,1.0)),"pagi":(1.08,(1.04,1.02,0.96)),"sore":(0.98,(1.09,0.99,0.88)),
"malam":(0.84,(0.97,0.99,1.04)),"gelap":(0.62,(0.94,0.98,1.06)),"padam":(0.38,(0.92,0.97,1.07)),
"terang":(1.2,(1.03,1.02,0.98))}
_cache={}
def bg_img(name,grade):
    key=(name,grade)
    if key in _cache: return _cache[key]
    im=Image.open(HERE/"bg"/(BGF[name]+".jpg")).convert("RGB").resize((W,H))
    b,tint=GRADES[grade]; a=np.asarray(im).astype(np.float32)*b*np.array(tint)
    im=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
    _cache[key]=im; return im
def spr(name,h):
    key=(name,h)
    if key in _cache: return _cache[key]
    im=Image.open(HERE/"sprites-v2"/(name+".png")).convert("RGBA")
    w=max(1,int(im.width*h/im.height)); im=im.resize((w,h),Image.LANCZOS)
    _cache[key]=im; return im
# element: (sprite, cx, height, feet_y, opts dict)
def E(s,cx,h=680,fy=1000,**o): return (s,cx,h,fy,o)
def WAIST(s,cx,**o): return E(s,cx,640,1130,**o)   # waist-up crop off-frame
def CARD(cx=960,h=760,fy=1010,**o): return E("obj-kartu-40",cx,h,fy,glow=1,**o)
def MESIN(cx=1250,h=700,fy=1000,**o): return E("obj-mesin",cx,h,fy,lamp=1,**o)
# shot: (frac, bg, grade, [elements], opts)
PLAN={
"C0":[(0,"L11","gelap",[MESIN(960,780,990)],{"fadein":1.2,"fadeout":1.0})],
"P01":[(0,"L1","malam",[CARD(960,800,985)],{"pushin":0.06}),(0.55,"L1","gelap",[E("obj-daftar-mati",960,760,1030,glow=1)],{})],
"P02":[(0,"L1","malam",[E("obj-amplop",820,520,1000),CARD(1250,560,1000)],{}),(0.5,"L1","malam",[E("obj-surat",960,720,1020,glow=1)],{})],
"P03":[(0,"L2","pagi",[WAIST("ratna-cemas",620),E("ibu-duduk",1250,600,1000)],{}),(0.55,"L2","pagi",[E("ibu-ulur",800,640,1000,speak=1),WAIST("ratna-bisik-flip",1300)],{})],
"P04":[(0,"L13","pagi",[WAIST("ratna-tanda-tangan",760,speak=1)],{}),(0.55,"L13","pagi",[E("obj-surat",1150,640,1010,glow=1),WAIST("ratna-tanda-tangan",560)],{})],
"P05":[(0,"L4","pagi",[E("pekerja-jahit-2",1580,540,960),E("pekerja-jahit-3",250,540,960),E("yati-sambut-flip",620,670,1000,speak=1),WAIST("ratna-cemas-flip",1300)],{}),(0.55,"L4","pagi",[E("pekerja-jahit-3",1620,540,960),E("pekerja-potong",260,560,960),E("yati-tunjuk-flip",700,780,1240,speak=1),WAIST("ratna-bisik-flip",1350)],{})],
"P06":[(0,"L3","pagi",[E("pekerja-hijab",1520,580,970,sway=1),E("pekerja-potong",330,580,970),WAIST("ratna-tertawa",800)],{}),(0.5,"L3","pagi",[E("pekerja-jahit-2",1540,540,965),WAIST("ratna-ambil-kartu",900)],{})],
"P07":[(0,"L3","pagi",[WAIST("ratna-ambil-kartu",700),CARD(1300,620,1010)],{}),(0.55,"L1","malam",[CARD(960,820,985)],{})],
"P08":[(0,"L1","malam",[CARD(960,840,985)],{"pushin":0.05}),(0.6,"L3","sore",[WAIST("ratna-cemas",900)],{})],
"P09":[(0,"L3","pagi",[E("yati-mengaku-flip",600,670,1000),WAIST("ratna-bisik-flip",1250,speak=1)],{}),(0.55,"L3","pagi",[E("pekerja-hijab",1640,560,960,sway=1),E("yati-tunjuk-flip",650,780,1240,speak=1),WAIST("ratna-ambil-kartu-flip",1320)],{})],
"P10":[(0,"L11","sore",[MESIN(1050,760,1010)],{}),(0.55,"L11","gelap",[MESIN(820,700,1000),CARD(1400,540,1000)],{})],
"P11":[(0,"L4","siang",[E("pekerja-jahit-2",300,550,965),E("pekerja-jahit-3",1620,550,965),E("ratna-jahit-duduk",800,600,1000),E("pekerja-hijab",1350,650,1000,sway=1)],{}),(0.55,"L5","malam",[E("ratna-jahit-duduk",850,600,1000)],{})],
"P12":[(0,"L6","malam",[WAIST("ratna-cermin",850)],{}),(0.6,"L6","gelap",[WAIST("ratna-cemas",985)],{})],
"P13":[(0,"L1","malam",[E("obj-surat",760,680,990),CARD(1280,600,1010)],{}),(0.55,"L1","gelap",[CARD(960,800,985)],{})],
"P14":[(0,"L4","siang",[E("pekerja-jahit-3",320,550,965),E("pekerja-potong",1660,560,965),E("ratna-jahit-duduk",820,600,1000),E("pekerja-hijab",1350,650,1000,sway=1)],{}),(0.55,"L3","sore",[CARD(960,700,990)],{"rain":1})],
"P15":[(0,"L7","siang",[E("ratna-terbaring",960,380,980)],{}),(0.55,"L3","sore",[CARD(960,680,1010)],{})],
"P16":[(0,"L8","sore",[WAIST("ratna-sobek",960)],{}),(0.5,"L3","pagi",[E("obj-kartu-sobek",700,520,1000),CARD(1300,600,1010)],{})],
"P17":[(0,"L5","malam",[E("ratna-jahit-duduk",700,600,1000)],{}),(0.55,"L5","gelap",[WAIST("ratna-bisik",700),MESIN(1450,620,1000)],{})],
"P18":[(0,"L5","malam",[WAIST("ratna-bisik",620,speak=1),E("yati-sambut",1300,670,1000)],{}),(0.5,"L5","malam",[WAIST("ratna-cemas",620),E("yati-tunjuk",1280,780,1240,speak=1)],{})],
"P19":[(0,"L3","siang",[E("pekerja-hijab",1540,580,970,sway=1),E("pekerja-jahit-3",320,540,965),WAIST("ratna-ambil-kartu",760)],{}),(0.5,"L1","sore",[E("obj-kartu-lama",960,760,1030,glow=1)],{})],
"P20":[(0,"L11","sore",[WAIST("ratna-ambil-kartu",650),MESIN(1300,720,1000)],{}),(0.5,"L11","gelap",[MESIN(1150,760,1010),E("bayangan-kartu",1500,840,1000,alpha=0.85)],{})],
"P21":[(0,"L4","siang",[E("pekerja-jahit-2",300,550,965),E("pekerja-jahit-3",1650,550,965),WAIST("ratna-cemas-flip",800),E("pekerja-hijab",1350,650,1000)],{}),(0.55,"L4","siang",[E("pekerja-jahit-2",1640,550,965),E("pekerja-hijab",900,680,1000,speak=1),WAIST("ratna-bisik-flip",1400)],{})],
"P22":[(0,"L6","sore",[E("ratna-tua-bungkuk",900,660,1000)],{}),(0.55,"L4","siang",[E("pekerja-jahit-3",1620,550,965),E("pekerja-hijab",700,650,1000,speak=1),E("ratna-tua-bungkuk-flip",1280,660,1000)],{})],
"P23":[(0,"L4","siang",[E("pekerja-jahit-2",320,550,965),E("pekerja-hijab",1600,560,965,sway=1),E("ratna-tua-jahit",850,600,1000)],{}),(0.55,"L4","siang",[E("pekerja-jahit-3",330,550,965),E("ratna-tua-bungkuk",800,660,1000),CARD(1350,540,1000)],{})],
"P24":[(0,"L2","sore",[E("ibu-ulur",680,640,1000,speak=1),E("ratna-tua-bungkuk-flip",1280,660,1000)],{}),(0.55,"L2","sore",[E("ibu-duduk",760,620,1000),E("ratna-tua-bungkuk-flip",1320,660,1000)],{})],
"P25":[(0,"L4","sore",[E("pekerja-jahit-2",1600,540,960),E("yati-mengaku-flip",640,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1300,660,1000)],{}),(0.55,"L4","sore",[E("pekerja-potong",1620,550,960),E("yati-sambut-flip",680,670,1000,speak=1),E("ratna-tua-tolak-flip",1320,660,1000)],{})],
"P26":[(0,"L7","malam",[E("ratna-tua-uang",850,560,1000)],{}),(0.55,"L7","gelap",[E("ratna-tua-bungkuk",900,660,1000)],{})],
"P27":[(0,"L12","siang",[E("ratna-tua-jalan",800,660,1000,walk=1)],{}),(0.55,"L12","sore",[E("ratna-tua-bungkuk",950,660,1000),CARD(1450,500,1000)],{})],
"P28":[(0,"L12","sore",[E("ratna-tua-jalan",750,660,1000,walk=1)],{}),(0.5,"L11","gelap",[E("ratna-tua-jalan",700,660,1000,walk=1),MESIN(1400,640,1000)],{})],
"P29":[(0,"L11","gelap",[E("ratna-tua-bungkuk",650,660,1000),E("obj-daftar-mati",1250,680,1010,glow=1)],{}),(0.55,"L11","gelap",[E("obj-daftar-mati",960,800,1040,glow=1)],{})],
"P30":[(0,"L11","gelap",[E("obj-daftar-mati",960,820,1050,glow=1)],{"pushin":0.05}),(0.6,"L11","gelap",[E("ratna-tua-bungkuk",800,660,1000),E("obj-daftar-mati",1350,600,1010)],{})],
"P31":[(0,"L11","malam",[E("yati-tutup-daftar",800,640,1000),E("ratna-tua-bungkuk-flip",1350,660,1000)],{"flicker":1}),(0.55,"L11","gelap",[E("yati-sambut-flip",750,670,1000),E("ratna-tua-bungkuk-flip",1330,660,1000),MESIN(1620,560,1000)],{})],
"P32":[(0,"L13","pagi",[WAIST("ratna-tanda-tangan",780)],{}),(0.55,"L11","sore",[E("obj-daftar-mati",960,760,1030,glow=1)],{})],
"P33":[(0,"L5","malam",[E("ratna-tua-jahit",800,600,1000)],{}),(0.55,"L5","gelap",[E("ratna-tua-bungkuk",700,660,1000),E("bayangan-kartu",1500,760,1000,alpha=0.4)],{})],
"P34":[(0,"L5","gelap",[E("ratna-tua-bungkuk",650,660,1000)],{}),(0.13,"L5","gelap",[E("ratna-tua-bungkuk",600,660,1000),E("bayangan-kartu",1380,820,1000,jump=1)],{})],
"P35":[(0,"L5","malam",[E("ratna-tua-lantai",800,560,1000),E("yati-lari",1400,670,1000,walk=1)],{}),(0.5,"L5","malam",[E("ratna-tua-lantai",780,560,1000),E("yati-mengaku-flip",1330,670,1000,speak=1)],{})],
"P36":[(0,"L8","sore",[E("ratna-tua-jalan",800,660,1000,walk=1),E("satpam",1500,620,1000)],{}),(0.55,"L8","sore",[E("ratna-tua-bungkuk",850,660,1000),E("bayangan-daftar",1450,760,1000,alpha=0.5)],{})],
"P37":[(0,"L2","siang",[E("ibu-duduk",700,620,1000,speak=1),E("ratna-tua-jalan-flip",1300,660,1000)],{}),(0.55,"L2","siang",[E("ibu-ulur",720,640,1000),E("ratna-tua-tolak-flip",1300,660,1000,speak=1)],{})],
"P38":[(0,"L9","siang",[E("perawat",720,620,1000),E("ratna-tua-bungkuk-flip",1300,660,1000)],{}),(0.55,"L9","siang",[E("perawat-flip",800,640,1000,speak=1),E("ratna-tua-tolak-flip",1350,660,1000)],{})],
"P39":[(0,"L4","siang",[E("pekerja-jahit-3",320,550,965),E("pekerja-jahit-2",1620,550,965),E("ratna-tua-jahit",850,600,1000)],{}),(0.55,"L6","sore",[E("ratna-tua-bungkuk",900,660,1000)],{})],
"P40":[(0,"L8","sore",[E("ratna-tua-bungkuk",650,660,1000,speak=1),E("yati-mengaku",1300,670,1000)],{}),(0.55,"L8","sore",[E("ratna-tua-tolak",680,660,1000,speak=1),E("yati-sambut",1280,670,1000)],{})],
"P41":[(0,"L8","sore",[E("yati-foto-flip",800,720,1160),E("ratna-tua-bungkuk-flip",1350,660,1000)],{}),(0.55,"L1","sore",[E("obj-foto",960,700,1020,glow=1)],{})],
"P42":[(0,"L8","sore",[E("yati-mengaku-flip",700,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1320,660,1000)],{}),(0.55,"L8","sore",[E("yati-foto-flip",720,720,1160,speak=1),E("ratna-tua-bungkuk-flip",1320,660,1000)],{})],
"P43":[(0,"L8","sore",[E("yati-serah-flip",700,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1320,660,1000)],{}),(0.55,"L13","sore",[WAIST("ratna-tanda-tangan",800),E("yati-serah",1400,670,1000)],{})],
"P44":[(0,"L8","sore",[E("ratna-tua-tolak",680,660,1000,speak=1),E("yati-mengaku",1300,670,1000)],{}),(0.55,"L8","malam",[E("ratna-tua-lantai",800,560,1000),E("yati-mengaku",1350,670,1000)],{})],
"P45":[(0,"L8","sore",[E("yati-sambut-flip",680,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1320,660,1000)],{}),(0.55,"L8","sore",[E("yati-mengaku-flip",700,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1320,660,1000)],{})],
"P46":[(0,"L7","malam",[E("ratna-tua-uang",900,580,1000)],{}),(0.55,"L7","gelap",[E("ratna-tua-uang",800,560,1000),CARD(1400,500,1000)],{})],
"P47":[(0,"L3","pagi",[CARD(960,780,985)],{}),(0.55,"L3","pagi",[E("ratna-tua-bungkuk",700,660,1000),CARD(1320,620,1010)],{})],
"P48":[(0,"L5","malam",[E("pekerja-jahit-2",350,600,990,walk=1),E("pekerja-hijab",650,650,1000,walk=1),E("ratna-tua-jahit",1250,600,1000)],{}),(0.55,"L5","gelap",[E("ratna-tua-jalan",900,660,1000,walk=1)],{})],
"P49":[(0,"L5","gelap",[E("ratna-tua-bungkuk",700,660,1000)],{"flicker":1}),(0.5,"L11","gelap",[MESIN(1100,760,1010),E("ratna-tua-bungkuk",600,660,1000)],{})],
"P50":[(0,"L11","gelap",[MESIN(1250,700,1000),E("bayangan-daftar",880,880,1010)],{"hold":1})],
"P51":[(0,"L11","gelap",[E("bayangan-tawar",750,860,1010),E("ratna-tua-bungkuk-flip",1400,660,1000)],{}),(0.55,"L11","gelap",[E("bayangan-tawar",700,860,1010),E("obj-daftar-mati",1300,640,1010,glow=1)],{})],
"P52":[(0,"L11","gelap",[E("ratna-tua-tolak",850,680,1000,speak=1),E("bayangan-daftar",1450,820,1010,alpha=0.85)],{}),(0.55,"L11","gelap",[E("ratna-tua-bungkuk",800,660,1000),E("obj-daftar-mati",1350,600,1010)],{})],
"P53":[(0,"L1","malam",[E("obj-surat",960,740,1030,glow=1)],{}),(0.55,"L11","gelap",[E("ratna-tua-bungkuk",700,660,1000),E("bayangan-daftar",1400,820,1010,alpha=0.7)],{})],
"P54":[(0,"L11","pagi",[E("yati-serah-flip",680,670,1000),E("ratna-tua-bungkuk-flip",1300,660,1000)],{}),(0.55,"L11","pagi",[E("obj-surat",760,620,1010),E("obj-daftar-mati",1280,640,1010,glow=1)],{})],
"P55":[(0,"L11","pagi",[E("yati-sambut-flip",620,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1280,660,1000)],{}),(0.5,"L11","pagi",[E("obj-daftar-mati",720,660,1020,glow=1),E("obj-surat",1250,620,1010)],{})],
"P56":[(0,"L11","sore",[E("yati-tunjuk-bayangan-flip",650,670,1000,speak=1),E("bayangan-daftar",1450,840,1010)],{}),(0.55,"L11","sore",[E("yati-tunjuk-bayangan-flip",600,670,1000,speak=1),E("ratna-tua-bungkuk-flip",1050,660,1000),E("bayangan-daftar",1550,840,1010)],{})],
"P57":[(0,"L11","sore",[E("ratna-tua-tulis",850,620,1000)],{"pushin":0.04}),(0.55,"L11","sore",[E("obj-daftar-mati",760,680,1020,glow=1),E("obj-surat",1300,620,1010)],{})],
"P58":[(0,"L11","gelap",[E("bayangan-daftar",1050,900,1020,jump=1),E("ratna-tua-bungkuk-flip",1550,660,1000)],{}),(0.45,"L11","padam",[MESIN(1000,720,1000)],{"flicker":1})],
"P59":[(0,"L11","terang",[E("ratna-tua-bungkuk",700,660,1000),CARD(1300,580,1010)],{}),(0.55,"L11","pagi",[E("obj-daftar-mati",960,700,1020,alpha=0.55)],{})],
"P60":[(0,"L8","siang",[E("ratna-tua-pergi",850,660,1000,walk=1)],{}),(0.55,"L8","siang",[E("ratna-tua-pergi",1100,660,1000,walk=1),E("satpam",550,620,1000)],{})],
"P61":[(0,"L2","siang",[E("ibu-jahit",720,620,1000,speak=1),E("ratna-tua-jahit-flip",1300,600,1000)],{}),(0.55,"L2","siang",[E("ibu-duduk",760,620,1000),E("ratna-tua-bungkuk-flip",1320,660,1000)],{})],
"P62":[(0,"L3","sore",[E("yati-lari-flip",900,670,1000,walk=1)],{}),(0.5,"L8","sore",[E("yati-mengaku",900,670,1000,walk=1),E("satpam",1500,600,990)],{})],
"P63":[(0,"L1","malam",[E("obj-amplop",800,540,1000),CARD(1280,560,1010)],{}),(0.55,"L1","malam",[E("obj-surat",960,720,1020,glow=1)],{})],
"P64":[(0,"L10","siang",[E("pekerja-potong",1550,600,980),E("ratna-tua-jalan",800,660,1000,walk=1)],{}),(0.55,"L10","siang",[E("pekerja-hijab",1520,600,980,sway=1),E("pekerja-potong",330,580,975),E("ratna-tua-tulis",900,620,1000)],{})],
"P65":[(0,"L10","pagi",[E("obj-tas",760,560,1000),E("ratna-tua-bungkuk-flip",1350,660,1000)],{}),(0.5,"L10","pagi",[E("obj-kartu-baru",960,760,1030,glow=1)],{})],
"P66":[(0,"L10","sore",[E("ratna-tua-bungkuk",700,660,1000),E("bayangan-tawar",1400,840,1010,alpha=0.8)],{}),(0.55,"L10","gelap",[E("bayangan-tawar",1150,880,990)],{})],
"P67":[(0,"L1","malam",[E("obj-surat",850,720,1020,glow=1)],{}),(0.55,"L1","malam",[E("obj-amplop",960,620,1010)],{})],
"P68":[(0,"L1","pagi",[CARD(760,640,990),E("obj-surat",1250,620,1010)],{}),(0.6,"L2","pagi",[E("ibu-jahit",800,620,1000),E("ratna-tua-jahit-flip",1350,600,1000)],{})],
"P69":[(0,"L1","malam",[E("obj-amplop",800,560,1000),CARD(1280,600,1010)],{"fadeout":2.5}),(0.55,"L1","gelap",[CARD(960,720,985)],{"fadeout":2.5})],
}
# yati-jalan does not exist; alias
ALIAS={"yati-jalan":"yati-mengaku-flip"}
def shot_at(t):
    if t<T["cold_open"]:
        s=PLAN["C0"][0]; return ("C0",s,0.0,t/T["cold_open"],0)
    for lab in [f"P{i:02d}" for i in range(1,70)]:
        c=CH[lab]; start=c["cursor_before"]+c["insert_before"]
        end=c["end"]+c.get("hold_after",0)
        if start<=t<end or (lab=="P69" and t>=start):
            dur=max(0.1,end-start); frac=(t-start)/dur
            shots=PLAN[lab]; cur=shots[0]; idx=0
            for i,s in enumerate(shots):
                if frac>=s[0]: cur=s; idx=i
            # shot-local fraction
            sfrac=frac
            nxt=shots[idx+1][0] if idx+1<len(shots) else 1.0
            sfrac=min(1.0,max(0.0,(frac-cur[0])/max(0.01,nxt-cur[0])))
            return (lab,cur,start,sfrac,idx)
    lab="P69"; return (lab,PLAN[lab][-1],CH[lab]["start"],1.0,len(PLAN[lab])-1)
FONT=None
def font():
    global FONT
    if FONT is None:
        for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",str(HERE/"DejaVuSans-Bold.ttf")]:
            try: FONT=ImageFont.truetype(p,33); break
            except Exception: pass
    return FONT
def draw_subtitle(im,t):
    for u in SUBS:
        if u["start"]<=t<u["end"]:
            d=ImageDraw.Draw(im); f=font(); lines=u["lines"]
            lh=42; y=H-70-lh*len(lines)
            for ln in lines:
                w=d.textlength(ln,font=f); x=(W-w)/2
                d.text((x,y),ln,font=f,fill=(255,255,255),stroke_width=2,stroke_fill=(0,0,0))
                y+=lh
            break
def frame(t):
    lab,shot,start,frac,sidx=shot_at(t)
    _,bg,grade,elements,opts=shot
    im=bg_img(bg,grade).copy()
    # ambient light pulse + fog
    pulse=1.0+0.02*math.sin(t*0.7)
    if opts.get("flicker"):
        pulse*= 0.72+0.28*(1 if math.sin(t*23)>-0.2 else 0.25)*(0.85+0.15*math.sin(t*7.3))
    if abs(pulse-1)>0.003:
        im=Image.fromarray(np.clip(np.asarray(im).astype(np.float32)*pulse,0,255).astype(np.uint8))
    d=ImageDraw.Draw(im,"RGBA")
    # drifting fog bands
    for i in range(3):
        y=760+i*90+18*math.sin(t*0.25+i*2.1); x=((t*14*(i+1))%(W+700))-350
        d.ellipse([x-500,y-46,x+500,y+46],fill=(190,205,215,16))
    if opts.get("rain"):
        rng=np.random.default_rng(int(t*FPS))
        for _ in range(90):
            x=rng.integers(0,W); y=rng.integers(0,H); d.line([x,y,x-6,y+26],fill=(180,205,225,90),width=2)
    jump_scale=1.0
    for jt in JUMPS:
        if jt<=t<jt+0.55: jump_scale=1.0+0.55*math.exp(-(t-jt)*7)
    for (name,cx,h,fy,o) in elements:
        name=ALIAS.get(name,name)
        hh=int(h*(jump_scale if o.get("jump") else 1.0))
        bob=0; sway=0
        if o.get("speak"): bob=int(4*math.sin(t*6.0)+2*math.sin(t*11.0))
        if o.get("sway"): sway=int(5*math.sin(t*1.6+cx))
        if o.get("walk"): sway=int(26*math.sin(t*1.1)); bob=int(abs(6*math.sin(t*4.4)))
        if name.startswith("bayangan"): bob=int(3*math.sin(t*0.9+cx))
        s=spr(name,hh)
        if o.get("alpha",1)<1:
            s=s.copy(); a=s.split()[3].point(lambda v:int(v*o["alpha"])); s.putalpha(a)
        x=int(cx+sway-s.width/2); y=int(fy-hh+bob)
        # contact shadow
        if fy<=1030:
            d.ellipse([cx-s.width*0.32,fy-16,cx+s.width*0.32,fy+14],fill=(0,0,0,70))
        if o.get("glow"):
            g=Image.new("RGBA",(s.width+120,s.height+120),(0,0,0,0))
            gd=ImageDraw.Draw(g); pulse_g=90+40*math.sin(t*2.2)
            gd.ellipse([10,10,g.width-10,g.height-10],fill=(255,196,110,int(pulse_g*0.35)))
            g=g.filter(ImageFilter.GaussianBlur(38)); im.paste(g,(x-60,y-60),g)
        im.paste(s,(x,y),s)
        if o.get("lamp"):
            # machine lamp flicker glow at round window approx center
            lx,ly=cx-10,y+hh*0.55; on=0.5+0.5*math.sin(t*9.0)*math.sin(t*3.7)
            if lab in ("P49","P50","C0"): on=0.75+0.25*math.sin(t*13)
            r=int(60+40*on)
            g=Image.new("RGBA",(r*4,r*4),(0,0,0,0)); gd=ImageDraw.Draw(g)
            gd.ellipse([r,r,r*3,r*3],fill=(255,214,140,int(120*on)))
            g=g.filter(ImageFilter.GaussianBlur(24)); im.paste(g,(int(lx-r*2),int(ly-r*2)),g)
    # lamp pulse + spill (objek lampu hidup, koreksi visual 6)
    LAMPS={"L3":[(480,150),(1440,150)],"L4":[(420,140),(960,120),(1500,140)],"L5":[(480,140),(1440,140)],
           "L11":[(960,130)],"L2":[(1650,220)],"L7":[(300,200)],"L8":[(1620,260)],"L10":[(960,150)],
           "L12":[(960,140)],"L13":[(960,140)],"L9":[(960,130)],"L6":[(960,150)]}
    if bg in LAMPS and grade not in ("padam",):
        base=0.16 if grade in ("siang","pagi","terang") else 0.34
        for li,(lx,ly) in enumerate(LAMPS[bg]):
            on=0.72+0.28*math.sin(t*2.6+li*1.7+lx*0.01)*math.sin(t*0.9+li)
            if opts.get("flicker"): on*=0.55+0.45*(1 if math.sin(t*23+li*3)>-0.2 else 0.2)
            r=int(300+70*on)
            g=Image.new("RGBA",(r*2,r*2),(0,0,0,0)); gd=ImageDraw.Draw(g)
            gd.ellipse([0,0,r*2,r*2],fill=(255,205,130,int(255*base*on)))
            g=g.filter(ImageFilter.GaussianBlur(90)); im.paste(g,(lx-r,ly-r),g)
            r2=int(60+22*on)
            g2=Image.new("RGBA",(r2*2,r2*2),(0,0,0,0)); gd2=ImageDraw.Draw(g2)
            gd2.ellipse([0,0,r2*2,r2*2],fill=(255,226,170,int(150*on)))
            g2=g2.filter(ImageFilter.GaussianBlur(28)); im.paste(g2,(lx-r2,ly-r2),g2)
    # camera dynamism (koreksi visual 5): gerak halus tiap shot
    seed=(sum(ord(c) for c in lab)*7+sidx*13)%4
    ease=frac*frac*(3-2*frac)
    if opts.get("hold"):
        z=1.0+0.018*ease; cx_off=0  # hold kunci tercatat: push sangat pelan
    elif opts.get("pushin"):
        z=1.0+opts["pushin"]*min(1,frac*1.6); cx_off=0
    elif seed==0: z=1.0+0.045*ease; cx_off=0            # push-in
    elif seed==1: z=1.045-0.045*ease; cx_off=0          # pull-out
    elif seed==2: z=1.05; cx_off=int(-30+60*ease)        # pan kanan
    else: z=1.05; cx_off=int(30-60*ease)                 # pan kiri
    if z>1.001 or cx_off:
        nw,nh=int(W*z),int(H*z)
        x0=min(max(0,(nw-W)//2+cx_off),nw-W); y0=(nh-H)//2
        im=im.resize((nw,nh),Image.LANCZOS).crop((x0,y0,x0+W,y0+H))
    # jumpscare flash
    for jt in JUMPS:
        if jt<=t<jt+0.16:
            a=int(200*(1-(t-jt)/0.16)); ov=Image.new("RGB",(W,H),(255,244,220))
            im=Image.blend(im,ov,a/255*0.8)
    # fades
    fade=0.0
    if t<1.2: fade=max(fade,1-t/1.2)
    if T["cold_open"]-1.0<=t<T["cold_open"]: fade=max(fade,(t-(T["cold_open"]-1.0)))
    if t>TOTAL-3.0: fade=max(fade,(t-(TOTAL-3.0))/3.0)
    if fade>0: im=Image.blend(im,Image.new("RGB",(W,H),(0,0,0)),min(1,fade))
    draw_subtitle(im,t)
    return im
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--t0",type=float); ap.add_argument("--t1",type=float)
    ap.add_argument("--out"); ap.add_argument("--stills"); ap.add_argument("--plan-json",action="store_true")
    a=ap.parse_args()
    if a.plan_json:
        print(json.dumps({"total":TOTAL,"chunks":len(PLAN),"jumps":JUMPS})); return
    if a.stills:
        out=Path(a.stills); out.mkdir(parents=True,exist_ok=True)
        times=[2.5]+[CH[f"P{i:02d}"]["start"]+2.0 for i in range(1,70)]
        for i,t in enumerate(times):
            frame(t).resize((960,540)).save(out/f"still-{i:02d}-{t:.0f}.jpg",quality=85)
        print("stills",len(times)); return
    t0,t1=a.t0,a.t1; n=int(round((t1-t0)*FPS))
    proc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","medium",
        "-crf","19","-pix_fmt","yuv420p",a.out],stdin=subprocess.PIPE)
    for i in range(n):
        proc.stdin.write(frame(t0+i/FPS).tobytes())
    proc.stdin.close(); proc.wait()
    print("rendered",a.out,n)
if __name__=="__main__": main()
