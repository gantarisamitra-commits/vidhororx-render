"""Shot plan Day 05 — v2 aturan visual 2026-12-13 (koreksi global gantari).
Elemen: name,cx,base,h|w,who,tremble,alpha,move,flip,dark,blur,
tilt,tilt_anim,sway_tilt,sway,fade_in,fade_out,jump,wet,box.
Shot: bg,grade,els,note + opsional push=(z0,z1), cc, hl, hold, flicker,
blackout, fog, cam ("push"|"pull"|"pan_l"|"pan_r"|"parallax"|"static").
Kamera: renderer memberi gerak halus default ke SEMUA shot non-hold
(push/pull/pan/parallax bergantian deterministik, amplitudo kecil);
cam eksplisit di plan menimpa default. hold=True = hold kunci tercatat
(C46 penampakan penuh push sangat pelan; C63 moral statis + fog).
Posisi baku: meja kasir kanan L2/L6 (timbangan cx1520 base712 w430),
tokoh lantai base1000 h660-680, pose setengah badan Danu base1090 h730.
Sprite: sprites-v2/ utama, fallback sprites/ (renderer). Nama -dekat
DILARANG (tidak ada di v2). Figuran baru v2: figuran-ngobrol,
figuran-pesan, figuran-duduk-hijab (+flip via flag flip).
Populasi (aturan 3): chunk di POPULASI wajib figuran latar 2-4 pose
bervariasi tidak menghalangi tokoh; chunk SEPI (malam sepi/tutup/
terkunci/ruangan kosong eksplisit narasi) boleh tanpa figuran.
Pose (aturan 4): tokoh utama tidak mengulang pose sama di shot
berurutan; pengecualian narasi-diam tercatat di POSE_DIAM_OK.
Objek bernama 1x/shot: wiryo-masuk sudah bawa timbangan+karung;
danu-tawar-uang/danu-hitung-uang/wulan-menabung sudah bawa uang;
danu-baca-buku/wulan-rebut-buku sudah bawa buku — tanpa overlay sama.
"""
BG_FILES={
 "L1":"media-generation-ref-l1-meja-kasir-gelap-0-c0e08e77-409d-4255-8f23-9cc27ce86213",
 "L2":"media-generation-ref-l2-interior-warung-malam-0-6c4bd16e-7e8b-4096-b8d6-84ce6bfd9399",
 "L3":"media-generation-ref-l3-eksterior-warung-malam-0-f8ae4dfd-c325-4541-8248-d400472d76d9",
 "L4":"media-generation-ref-l4-pasar-kios-tertutup-0-f728819c-fc1b-4682-9b46-dbda7d6d2c11",
 "L5":"media-generation-ref-l5-beranda-rumah-wiryo-0-ac7e95e3-5eb6-4beb-9223-659c0c79762f",
 "L6":"media-generation-ref-l6-interior-warung-sepi-re-0-be2416c4-f314-47df-910b-06e7485ba57d",
 "L7":"media-generation-ref-l7-interior-warung-baru-0-35b94ac2-a49a-4abb-9e8a-8043b48ec02c",
 "L8":"media-generation-ref-l8-ruang-kontrakan-gudang-0-df929560-021f-4ce3-8892-decb1ae7fbdc",
}
SPEAKER={"C9":"wiryo","C11":"danu","C12":"wulan","C21":"wulan","C27":None,
"C29":"danu","C31":"danu","C32":"wulan","C37":"wiryo","C38":"wiryo","C39":"wiryo",
"C40":"wulan","C42":None,"C43":"danu","C47":None,"C49":"wulan","C50":"danu",
"C55":"danu","C61":"pemilik","C62":"danu"}

POPULASI={
 "C2":(3,"antre sampai trotoar tujuh malam"),
 "C3":(2,"hook di warung yang antre tujuh malam, figuran latar kiri"),
 "C5":(2,"sore warung baru buka, pelanggan awal latar"),
 "C13":(4,"malam pertama warung penuh, pelanggan silih berganti"),
 "C16":(4,"antrean menutup jalan masuk pasar"),
 "C22":(3,"pasar pagi, pedagang sebelah + pembeli latar"),
 "C23":(4,"pelanggan memenuhi bangku walau setengah pintu"),
 "C24":(3,"di tengah keramaian itu (eksplisit narasi)"),
 "C25":(2,"kontinuitas keramaian malam ketiga, latar kiri"),
 "C26":(2,"warung beroperasi malam ketiga, latar"),
 "C28":(3,"pelanggan berdiri di trotoar"),
 "C33":(4,"malam kelima warung tetap ramai, antrean"),
 "C34":(2,"kontinuitas ramai malam kelima, latar kiri jauh dari jumpscare"),
 "C40":(2,"sore jalan pulang, ruang publik latar"),
 "C41":(4,"pelanggan tetap berdatangan duduk diam"),
 "C42":(4,"seluruh pelanggan menoleh bersamaan"),
 "C43":(3,"pelanggan berdiri pergi satu-satu"),
 "C54":(3,"pagi/siang kedai orang beroperasi"),
 "C55":(3,"tetangga dan pelanggan lama bertanya, sore"),
 "C60":(4,"warung baru antre sampai trotoar"),
 "C61":(2,"kontinuitas warung antre C60, latar kanan kecil"),
 "C64":(4,"CTA warung mendadak ramai, eksterior antre"),
}
SEPI={"C0","C4","C6","C7","C8","C9","C10","C11","C12","C14","C15","C17",
"C18","C19","C20","C21","C27","C29","C30","C31","C32","C35","C36","C37",
"C38","C39","C44","C45","C46","C47","C48","C49","C50","C51","C52","C53",
"C56","C57","C58","C59","C62","C63"}
POSE_DIAM_OK={}

def E(name,cx,base=1000,h=None,w=None,**kw):
    d={"name":name,"cx":cx,"base":base,"h":h,"w":w}; d.update(kw); return d
def DANU(name,cx,**kw):  # setengah badan v2: h560 base1060 (kepala sebanding tokoh lain)
    kw.setdefault("h",560); return E(name,cx,kw.pop("base",1060),who="danu",**kw)
def DANUF(name,cx,**kw):
    kw.setdefault("h",680); return E(name,cx,kw.pop("base",1000),who="danu",**kw)
def WUL(name,cx,**kw):
    kw.setdefault("h",660); return E(name,cx,kw.pop("base",1000),who="wulan",**kw)
def WIR(name,cx,**kw):
    kw.setdefault("h",650); return E(name,cx,kw.pop("base",1000),who="wiryo",**kw)
def FIG(name,cx,**kw):
    kw.setdefault("h",660); return E(name,cx,kw.pop("base",1000),who="figuran",**kw)
def TIMB(cx=1520,base=712,w=430,**kw):
    kw.setdefault("sway_tilt",0.7)
    return E("obj-timbangan-condong",cx,base,w=w,**kw)
def TIMB0(cx=1520,base=712,w=430,**kw):
    return E("obj-timbangan-nol",cx,base,w=w,**kw)
def TUYUL(cx=1665,base=650,**kw):  # pantat di piring kanan (~y505), kaki menjuntai
    kw.setdefault("h",340); return E("tuyul-duduk",cx,base,who="tuyul",sway=1.0,**kw)
def SH(bg,grade="malam",els=(),**kw):
    d={"bg":bg,"grade":grade,"els":list(els)}; d.update(kw); return d

PLAN={
"C0":[(1.0,SH("L1","gelap",[E("obj-timbangan-condong",960,880,w=900,tilt_anim=(0,2.2),jump=False)],
    hl=(960,560,520),push=(1.02,1.12),cc=(960,560),note="cold open timbangan condong piring turun"))],
"C2":[(1.0,SH("L3","malam",[FIG("figuran-pesan",520,h=640),FIG("figuran-antre",820,h=640),
    FIG("figuran-ngobrol",1120,h=620),FIG("figuran-menoleh",1420,base=1040,h=560)],note="antre trotoar"))],
"C3":[(1.0,SH("L2","malam",[FIG("figuran-minum",360,base=1005,h=540),FIG("figuran-ngobrol",610,base=1005,h=580),
    DANU("danu-cemas",1010),TIMB()],hl=(1520,520,360),cam="push",note="hook timbangan, pelanggan latar"))],
"C4":[(1.0,SH("L1","remang",[E("obj-surat-foto",960,860,w=760)],push=(1.02,1.13),cc=(960,600),note="surat+foto"))],
"C5":[(1.0,SH("L2","sore",[FIG("figuran-ngobrol",340,base=1005,h=560),FIG("figuran-duduk-hijab",580,base=1005,h=540),
    DANU("danu-seduh",900),WUL("wulan-saji",1300,flip=True),
    E("__steam__",900,700)],note="perkenalan Danu Wulan, pelanggan awal latar"))],
"C6":[(1.0,SH("L6","remang",[DANU("danu-hitung-uang",960)],note="warung sepi hitung uang"))],
"C7":[(1.0,SH("L6","remang",[DANU("danu-cemas",760),WUL("wulan-cemas",1180,flip=True)],note="motif malu bangkrut"))],
"C8":[(1.0,SH("L2","gelap",[WIR("wiryo-masuk",480,base=950,h=600,move=(240,0)),DANU("danu-tangan-berhenti",1250),
    E("__rain__",0,0,box=(0,520,0,1080))],note="Wiryo masuk hujan bawa timbangan, Danu berhenti"))],
"C9":[(1.0,SH("L2","malam",[WIR("wiryo-geleng",760),DANU("danu-cemas",1180),TIMB()],
    hl=(1520,520,340),note="Wiryo tawarkan timbangan di meja"))],
"C10":[(0.55,SH("L2","malam",[WIR("wiryo-jelas",720),DANU("danu-tangan-berhenti",1150),TIMB()],note="aturan, tangan Danu berhenti dekat timbangan")),
       (1.0,SH("L1","gelap",[E("obj-timbangan-condong",960,880,w=860,sway_tilt=0.8)],
    hl=(960,540,500),cam="push",note="closeup aturan timbangan"))],
"C11":[(1.0,SH("L2","malam",[DANU("danu-cemas",820),WIR("wiryo-geleng",1240,flip=True),TIMB()],note="dialog syarat"))],
"C12":[(1.0,SH("L2","malam",[WUL("wulan-bisik",820),DANUF("danu-pegangan",1220,flip=True),TIMB()],note="Wulan bisik jangan diterima, Danu mengangguk menerima"))],
"C13":[(1.0,SH("L2","malam",[FIG("figuran-minum",340,base=1005,h=540),FIG("figuran-ngobrol",580,base=1005,h=570),
    FIG("figuran-duduk-hijab",800,base=1005,h=530),FIG("figuran-pesan",1020,h=600),
    DANU("danu-seduh",1280,h=540),WUL("wulan-saji",1560,flip=True,h=600),E("__steam__",1280,700)],note="malam pertama penuh"))],
"C14":[(1.0,SH("L2","remang",[DANU("danu-hitung-uang",1010),TIMB()],hl=(1520,520,340),note="uang laci jarum condong"))],
"C15":[(1.0,SH("L2","gelap",[DANU("danu-tangan-berhenti",980,tremble=1),TIMB(tilt_anim=(0,2.6))],
    hl=(1520,520,340),note="tangan berhenti jarum bergerak"))],
"C16":[(1.0,SH("L3","malam",[FIG("figuran-pesan",460,h=630),FIG("figuran-antre",740,h=630),
    FIG("figuran-ngobrol",1080,h=610),
    FIG("figuran-menoleh",1480,base=1040,h=540)],note="antrean pasar sampai jalan"))],
"C17":[(1.0,SH("L2","gelap",[E("__footprints__",1150,900),DANU("danu-cemas",760),TIMB()],
    note="jejak kaki mungil lantai menuju timbangan"))],
"C18":[(1.0,SH("L2","remang",[DANU("danu-baca-buku",1010),TIMB()],hl=(1010,560,320),note="buku catatan"))],
"C19":[(0.5,SH("L1","gelap",[E("obj-buku-catatan",960,860,w=820)],push=(1.02,1.12),cc=(960,600),note="closeup tumbal")),
       (1.0,SH("L2","gelap",[DANU("danu-cemas",820),WUL("wulan-rebut-buku",1240,flip=True),TIMB()],note="Wulan rebut buku, Danu tertegun (buku 1x di Wulan)"))],
"C20":[(1.0,SH("L2","remang",[DANUF("danu-pegangan",780),WUL("wulan-cemas",1200,flip=True),TIMB(w=380)],note="harga masa depan"))],
"C21":[(1.0,SH("L2","malam",[WUL("wulan-tolak",760),DANU("danu-tangan-berhenti",1120),TIMB(tilt_anim=(0,2.4))],note="timbangan berat, Danu coba angkat"))],
"C22":[(1.0,SH("L4","pagi",[FIG("figuran-ngobrol",380,base=1005,h=580),FIG("figuran-pesan",1520,h=620),
    DANUF("danu-pegangan",820),FIG("figuran-menoleh",1180,base=1040,h=540)],note="kios Wiryo kosong, pasar pagi berpopulasi"))],
"C23":[(1.0,SH("L2","gelap",[FIG("figuran-minum",330,base=1005,h=530),FIG("figuran-ngobrol",560,base=1005,h=560),
    FIG("figuran-duduk-hijab",780,base=1005,h=520),FIG("figuran-diam",980,h=600),
    DANU("danu-cemas",1240,h=540),WUL("wulan-cemas",1560,flip=True,h=600)],note="setengah pintu tetap ramai, bangku penuh"))],
"C24":[(1.0,SH("L2","gelap",[FIG("figuran-minum",330,base=1005,h=530),FIG("figuran-ngobrol",560,base=1005,h=560),
    FIG("figuran-duduk-hijab",780,base=1005,h=520),
    DANU("danu-tangan-berhenti",1120),E("obj-uang",1400,760,w=300),TIMB(w=340,cx=1640)],
    hl=(1400,680,260),note="di tengah keramaian, laci dibuka uang rapi"))],
"C25":[(1.0,SH("L2","gelap",[FIG("figuran-minum",350,base=1005,h=520),FIG("figuran-duduk-hijab",590,base=1005,h=510),
    DANU("danu-cemas",960),
    E("tuyul-melintas",1500,760,h=380,alpha=0.55,dark=True,move=(-420,-30),fade_in=(0.25,0.45),fade_out=(0.7,0.95)),TIMB(w=380)],
    note="bayangan kaca etalase kilasan, pelanggan latar"))],
"C26":[(1.0,SH("L2","remang",[FIG("figuran-ngobrol",360,base=1005,h=550),FIG("figuran-pesan",620,h=600),
    DANU("danu-seduh",1050),TIMB(tilt_anim=(0,3.0))],hl=(1520,520,340),note="piring kosong lebih berat"))],
"C27":[(1.0,SH("L2","gelap",[DANU("danu-cemas",880,tremble=1),WUL("wulan-cuci-gelas",1280,flip=True),TIMB(w=380)],note="dipanggil nama, menjelang tengah malam sepi"))],
"C28":[(1.0,SH("L3","gelap_total",[FIG("figuran-diam",560,h=640),FIG("figuran-antre",880,h=630),
    FIG("figuran-pesan",1180,h=620),FIG("figuran-menoleh",1480,base=1040,h=540)],note="pelanggan diam trotoar"))],
"C29":[(1.0,SH("L2","remang",[DANU("danu-tawar-uang",1010),TIMB()],note="negosiasi uang ke ruangan kosong"))],
"C30":[(1.0,SH("L1","gelap",[E("obj-timbangan-condong",960,880,w=880,tilt_anim=(0,3.4))],
    hl=(960,540,500),cam="push",note="tawaran ditolak piring turun"))],
"C31":[(1.0,SH("L2","remang",[DANU("danu-tolak",1010),TIMB()],flicker=(0.72,0.8),note="tawar warung lampu kedip"))],
"C32":[(1.0,SH("L2","remang",[WUL("wulan-memegang-lengan",820),DANU("danu-cemas",1240,flip=True),TIMB(w=380)],note="jawab penolakan"))],
"C33":[(1.0,SH("L2","dingin",[FIG("figuran-pesan",330,h=600),FIG("figuran-ngobrol",560,base=1005,h=560),
    FIG("figuran-duduk-hijab",780,base=1005,h=520),FIG("figuran-antre",980,h=590),
    DANU("danu-seduh",1240,h=540),WUL("wulan-saji",1560,flip=True,h=600),E("__steam__",1240,700)],note="ramai terasa utang"))],
"C34":[(1.0,SH("L2","gelap",[FIG("figuran-minum",340,base=1005,h=520),FIG("figuran-ngobrol",570,base=1005,h=540),
    DANU("danu-hitung-uang",960,tremble=1),
    E("__footprints__",1250,900,wet=True),TIMB(jump=True)],hl=(1400,700,420),
    note="JUMPSCARE1 jari dingin jejak basah"))],
"C35":[(1.0,SH("L2","gelap",[E("__footprints__",1150,900,wet=True),DANU("danu-cemas",720),
    WUL("wulan-cemas",1120,flip=True),TIMB(sway_tilt=1.6)],note="aftermath cari Wiryo"))],
"C36":[(1.0,SH("L5","sore",[WIR("wiryo-duduk",760,base=960,h=600),DANUF("danu-pegangan",1180),
    WUL("wulan-bisik",1480,flip=True,h=620)],note="rumah Wiryo, Wulan berbisik"))],
"C37":[(1.0,SH("L5","sore",[WIR("wiryo-jelas",720,base=960,h=600),DANU("danu-cemas",1150,h=540,base=1030),
    WUL("wulan-cemas",1450,flip=True,h=620)],note="Wiryo menjelaskan warisan"))],
"C38":[(1.0,SH("L5","sore",[WIR("wiryo-geleng",760,base=960,h=600),DANUF("danu-pegangan",1220,flip=True)],note="jalan keluar kalibrasi"))],
"C39":[(1.0,SH("L5","senja",[WIR("wiryo-jelas",760,base=960,h=600),DANU("danu-cemas",1180),
    E("tuyul-melintas",1560,900,h=340,alpha=0.35,dark=True)],note="kolektor tuyul dinamai"))],
"C40":[(1.0,SH("L3","sore",[FIG("figuran-pesan",340,h=600),FIG("figuran-antre",1580,h=610),
    WUL("wulan-jalan",800),DANUF("danu-pegangan",1220,flip=True)],note="pulang keputusan tutup, latar publik sore"))],
"C41":[(1.0,SH("L2","dingin",[FIG("figuran-diam",320,h=600),FIG("figuran-antre",540,h=600),
    FIG("figuran-minum",760,base=1005,h=530),FIG("figuran-duduk-hijab",960,base=1005,h=520),
    DANU("danu-cemas",1240,h=540),WUL("wulan-tolak",1560,flip=True,h=600)],note="malam keenam menunggu, Wulan menolak pesanan"))],
"C42":[(1.0,SH("L2","gelap",[FIG("figuran-menoleh",340,base=1040,h=540),FIG("figuran-ngobrol",580,base=1005,h=560),
    FIG("figuran-duduk-hijab",790,base=1005,h=520),FIG("figuran-diam",970,h=590),
    DANU("danu-tangan-berhenti",1240,tremble=1),TIMB(tilt_anim=(0,3.2))],hl=(1520,520,340),note="suara tuyul, seluruh pelanggan menoleh bersamaan"))],
"C43":[(1.0,SH("L2","remang",[DANU("danu-tolak",1080,tremble=1),TIMB(),
    FIG("figuran-diam",700,h=620,move=(-460,0),fade_out=(0.5,0.95)),
    FIG("figuran-minum",460,base=1005,h=540,move=(-300,0),fade_out=(0.35,0.8)),
    FIG("figuran-duduk-hijab",880,base=1005,h=520,move=(-520,0),fade_out=(0.65,1.0))],note="penolakan awal, pelanggan pergi satu-satu"))],
"C44":[(1.0,SH("L6","remang",[DANUF("danu-kunci-pintu",760),WUL("wulan-cemas",1120,flip=True),TIMB()],note="malam ketujuh terkunci"))],
"C45":[(1.0,SH("L6","gelap",[TIMB(w=520,cx=1420,tilt_anim=(0,2.8)),DANU("danu-cemas",820),
    WUL("wulan-memegang-lengan",1120,flip=True,h=620)],
    fog=0.12,note="hening penuh piring turun, Wulan memegang lengan Danu"))],
"C46":[(1.0,SH("L6","gelap",[DANU("danu-tangan-berhenti",700),WUL("wulan-cemas",1030,flip=True,h=620),TIMB(),TUYUL()],
    hold=True,push=(1.02,1.10),cc=(1400,520),hl=(1520,480,420),note="PENAMPAKAN PENUH tuyul di piring, hold kunci push sangat pelan"))],
"C47":[(1.0,SH("L6","gelap",[DANU("danu-cemas",780),TIMB(),E("tuyul-geleng",1665,640,h=330,who="tuyul",sway=1.0)],
    note="tuyul menunggu"))],
"C48":[(0.55,SH("L6","gelap",[DANU("danu-tawar-uang",820),TIMB(tilt_anim=(0,2.6)),
    E("tuyul-duduk",1665,650,h=340,who="tuyul",sway=1.0)],note="tawaran terakhir, tuyul duduk diam")),
       (1.0,SH("L6","gelap",[DANU("danu-cemas",820),TIMB(tilt_anim=(2.6,3.2)),
    E("tuyul-geleng",1665,640,h=330,who="tuyul",sway=1.0)],note="tuyul menggeleng pelan"))],
"C49":[(1.0,SH("L6","remang",[WUL("wulan-memegang-lengan",760,tremble=1),DANU("danu-tangan-berhenti",1120),TIMB(),TUYUL(h=330)],note="Wulan menolak tegas di samping Danu"))],
"C50":[(1.0,SH("L6","remang",[DANU("danu-tolak",880,tremble=1),WUL("wulan-tolak",560,h=620),TIMB(),
    E("tuyul-geleng",1665,640,h=330,who="tuyul",sway=1.0)],
    note="PENOLAKAN klimaks, tuyul menggeleng"))],
"C51":[(1.0,SH("L6","remang",[DANU("danu-kalibrasi",980),E("obj-timbangan-nol",1520,712,w=470,jump=True),TUYUL(h=330,fade_out=(0.55,0.8))],
    hl=(1520,500,400),note="JUMPSCARE2+DENTUM kalibrasi nol"))],
"C52":[(1.0,SH("L6","lampu_padam",[DANUF("danu-pegangan",860),WUL("wulan-memegang-lengan",1220,flip=True),TIMB0()],
    blackout=(0.08,0.42),note="lampu padam sosok hilang berpegangan"))],
"C53":[(1.0,SH("L6","remang",[DANU("danu-cemas",860),WUL("wulan-cemas",1200,flip=True),TIMB0()],note="sepi lagi utang tetap"))],
"C54":[(1.0,SH("L7","pagi",[FIG("figuran-pesan",330,h=600),FIG("figuran-ngobrol",560,base=1005,h=560),
    FIG("figuran-duduk-hijab",770,base=1005,h=520),
    DANUF("danu-nampan",1080),WUL("wulan-saji",1440,flip=True,h=620)],note="kerja kedai orang, pelanggan latar"))],
"C55":[(1.0,SH("L3","sore",[FIG("figuran-ngobrol",360,base=1005,h=570),FIG("figuran-pesan",620,h=620),
    FIG("figuran-menoleh",1560,base=1040,h=540),DANUF("danu-pegangan",1120,flip=True)],note="tetangga dan pelanggan lama bertanya"))],
"C56":[(1.0,SH("L8","sore",[WUL("wulan-menabung",860,base=1010,h=580),DANUF("danu-tulis-surat",1280,base=1010,h=640)],note="menabung lagi, Danu mencatat"))],
"C57":[(1.0,SH("L8","remang",[DANUF("danu-pegangan",800),E("obj-timbangan-bungkus",1280,1000,w=460)],note="timbangan disimpan terbungkus"))],
"C58":[(1.0,SH("L8","remang",[DANUF("danu-tulis-surat",960,base=1010,h=640)],note="surat Danu"))],
"C59":[(1.0,SH("L8","dingin",[DANU("danu-cemas",960)],note="gudang dibersihkan barang dijual"))],
"C60":[(1.0,SH("L7","gelap",[E("obj-timbangan-condong",480,712,w=430,sway_tilt=0.7),
    FIG("figuran-pesan",880,h=610),FIG("figuran-ngobrol",1120,base=1005,h=560),
    FIG("figuran-duduk-hijab",1340,base=1005,h=520),FIG("figuran-antre",1580,h=610)],
    hl=(480,520,360),cam="push",cc=(700,560),note="TWIST timbangan sama warung lain antre"))],
"C61":[(1.0,SH("L7","gelap",[E("pemilik-baru",760,1060,h=560,who="pemilik"),DANU("danu-tangan-berhenti",1180,flip=True),
    E("obj-timbangan-condong",480,712,w=400),
    FIG("figuran-minum",1620,base=1005,h=500),FIG("figuran-duduk-hijab",1420,base=1005,h=490),
    E("tuyul-melintas",1500,780,h=360,alpha=0.5,dark=True,move=(-380,-20),fade_in=(0.45,0.65),fade_out=(0.85,1.0))],
    note="pemilik baru bayangan kaca twist, pelanggan latar kanan"))],
"C62":[(1.0,SH("L1","remang",[E("obj-surat-foto",960,860,w=760)],push=(1.02,1.12),cc=(960,600),note="peringatan surat"))],
"C63":[(1.0,SH("L1","gelap",[E("obj-timbangan-condong",960,880,w=860,sway_tilt=0.5)],hold=True,cam="static",note="moral, hold kunci statis tercatat + fog"))],
"C64":[(1.0,SH("L3","malam",[FIG("figuran-pesan",520,h=630),FIG("figuran-antre",820,h=630),
    FIG("figuran-ngobrol",1120,h=610),FIG("figuran-duduk-hijab",1400,base=1005,h=550)],note="CTA eksterior antre fade"))],
}
