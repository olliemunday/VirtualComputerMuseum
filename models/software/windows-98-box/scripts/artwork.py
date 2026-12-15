"""Redraw the North American First Edition print artwork, without photo textures."""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
import math

import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'textures'
OUT.mkdir(exist_ok=True)
LOGOS = ROOT/'reference'/'logos'
PEER = ROOT.parent/'windows-95-box'
FONTS = PEER/'fonts'
BOOK = 'Franklin-Gothic-Book.ttf'
DEMI = 'Franklin-Gothic-Demi.ttf'
COND = 'Franklin-Gothic-Demi-Cond.ttf'
SERIF = 'AppleGaramond.ttf'
ITALIC = 'AppleGaramond-Italic.ttf'
BLACK = '#161716'
PAPER = '#eee6d1'
NS = '{http://www.w3.org/2000/svg}'
ET.register_namespace('', NS[1:-1])


def save(im, name):
    im.convert('RGB').save(OUT/f'{name}.png')


@lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(FONTS/name), size)


def type_(im, x, y, s, size, f=BOOK, color=BLACK, anchor='lt'):
    ImageDraw.Draw(im).text((x,y), s, font=font(f,size), fill=color, anchor=anchor)


def block(im, x, y, s, size, width, f=BOOK, color=BLACK, leading=1.09):
    d = ImageDraw.Draw(im)
    ff = font(f,size)
    for para in s.split('\n'):
        line = ''
        for word in para.split():
            nxt = (line+' '+word).strip()
            if line and d.textlength(nxt,font=ff) > width:
                type_(im,x,y,line,size,f,color)
                y += round(size*leading)
                line = word
            else:
                line = nxt
        if line:
            type_(im,x,y,line,size,f,color)
        y += round(size*leading)
    return y


def stock(w,h,color,seed):
    a = np.asarray(Image.new('RGB',(w,h),color),dtype=np.float32)
    a += np.random.default_rng(seed).normal(0,.85,(h,w,1))
    return Image.fromarray(np.uint8(np.clip(a,0,255)))


def sky(w,h,seed,glow=True):
    rng = np.random.default_rng(seed)
    x = np.linspace(0,1,w)[None,:]; y = np.linspace(0,1,h)[:,None]
    dx,dy = (x-.53), (y-.47)*1.25
    theta = np.arctan2(dy,dx)
    r = np.sqrt(dx*dx+dy*dy)
    clouds = np.zeros((h,w),np.float32)
    for i, amp in ((5,.47),(10,.26),(22,.14),(45,.08),(90,.045)):
        grid = Image.fromarray(np.uint8(rng.uniform(0,255,(max(3,round(i*h/w)),i))))
        clouds += amp*np.asarray(grid.resize((w,h),Image.Resampling.BICUBIC))/255
    base = np.array([68,96,150]) + np.array([148,145,133])*np.maximum(0,(clouds-.27))[...,None]
    if glow:
        rays = np.zeros_like(r)
        for frequency in (12,19,34,59,91):
            rays += .065*np.sin(frequency*theta+rng.uniform(0,6.28))
        radiance = np.exp(-3.5*r)*(1.25+2.4*rays)+.22*np.exp(-1.7*r)*np.maximum(0,np.sin(theta*24+.9))
        radiance += .55*np.exp(-((dx+.21)**2/.039+(dy+.19)**2/.025))
        radiance = np.clip(radiance,0,.94)
        warm = np.stack(np.broadcast_arrays(254-47*np.clip(dx,0,1),202+55*np.clip(dx,0,1),139+55*np.clip(dx,0,1)),axis=-1)
        base = base*(1-radiance[...,None])+warm*radiance[...,None]
    base += rng.normal(0,1.1,(h,w,1))
    return Image.fromarray(np.uint8(np.clip(base,0,255)))


@lru_cache(None)
def logo(key):
    if key == 'company':
        src = (PEER/'reference'/'logos'/'Microsoft_logo_(1987).svg').read_bytes()
    else:
        root = ET.parse(LOGOS/'win98-stacked.svg').getroot()
        if key != 'stack':
            group = root[0]
            group.remove(group[0 if key == 'word' else 1])
            if key in ('shadow','silhouette'):
                for p in group.iter(NS+'path'):
                    # On the disc the flag is rendered as an unprinted knockout.
                    if key == 'silhouette' and p.get('fill') in ('#3d87cf','#fac705','#66c557','#f3632e') and p in list(group[0])[:4]:
                        p.set('fill','#7893a1')
                    else:
                        p.set('fill','#ede9da' if key == 'silhouette' else '#241c36')
            if key == 'flag':
                # Slightly darker inks match the retail carton rather than the screen logo.
                colors = {'#3d87cf':'#3863a4','#fac705':'#f8b728','#66c557':'#9abd4d','#f3632e':'#ed6b28'}
                for p in group.iter(NS+'path'):
                    if p.get('fill') in colors:
                        p.set('fill',colors[p.get('fill')])
        src = ET.tostring(root)
    im = Image.open(BytesIO(cairosvg.svg2png(bytestring=src,output_width=1460))).convert('RGBA')
    return im.crop(im.getbbox())


def paste(im, layer, xy):
    im.paste(layer,xy,layer if layer.mode=='RGBA' else None)


def mark(im,key,x,y,w,h=None):
    glyph = logo(key)
    if h is None:
        h = round(w*glyph.height/glyph.width)
    paste(im,glyph.resize((w,h),Image.Resampling.LANCZOS),(x,y))


def hero(im,x,y,w,h):
    shade = logo('shadow').resize((w,h),Image.Resampling.LANCZOS)
    shade.putalpha(shade.getchannel('A').filter(ImageFilter.GaussianBlur(9)).point(lambda n: n//2))
    paste(im,shade,(x+7,y+12))
    flag = logo('flag').resize((w,h),Image.Resampling.LANCZOS)
    mask = flag.getchannel('A')
    bevel = ImageChops.subtract(mask,ImageChops.offset(mask,2,2)).point(lambda n: int(n*.60))
    paste(im,flag,(x,y))
    im.paste('#ffedbb',(x,y,x+w,y+h),bevel)


def badge(im,x,y,w,cd=False):
    d=ImageDraw.Draw(im); h=round(w*1.4)
    d.rectangle((x,y,x+w-1,y+h),fill=PAPER)
    mark(im,'stack',x+round(w*.09),y+round(w*.12),round(w*.82),round(w*1.12))
    if cd:
        y+=h
        d.rectangle((x,y,x+w-1,y+w),fill='#191d22')
        cx,cy=x+w/2,y+w*.40
        for i in range(100):
            a=i*3.6; t=i/100*2*math.pi
            col=tuple(int(119+83*math.sin(t+k)) for k in (0,2.1,4.2))
            r=w*.28
            d.pieslice((cx-r,cy-r,cx+r,cy+r),a,a+4,fill=col)
        for r in (.28,.23,.185,.15):
            r*=w; d.ellipse((cx-r,cy-r,cx+r,cy+r),outline='#d0c9b0',width=1)
        for r,c in ((w*.11,PAPER),(w*.047,'#202124')):
            d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=c)
        type_(im,round(cx),y+round(w*.75),'CD-ROM',round(w*.17),BOOK,PAPER,'mt')
        block(im,x+round(w*.13),y+w+8,'3.5" disks\navailable.\nSee back.',round(w*.185),w,COND)


def burst(im,cx,cy,r):
    pts=[]
    for i in range(24):
        a=math.pi*i/12-math.pi/2
        ri=r*(1 if i%2==0 else .81)
        pts.append((cx+ri*math.cos(a),cy+ri*math.sin(a)))
    ImageDraw.Draw(im).polygon(pts,fill='#d84437')
    type_(im,cx,cy-54,'NEW',55,COND,'#fff1cf','mt')
    type_(im,cx,cy+5,'VERSION!',56,COND,'#fff1cf','mt')


def barcode(im,x,y,w,h,code='0 93007 79878 0'):
    d=ImageDraw.Draw(im)
    bits='101'+''.join(('0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011')[int(c)] for c in code if c.isdecimal())+'101'
    for i,b in enumerate(bits):
        if b=='1': d.rectangle((x+round(w*i/len(bits)),y,x+round(w*(i+1)/len(bits))-1,y+h),fill=BLACK)
    type_(im,x+w//2,y+h+5,code,max(11,w//14),BOOK,BLACK,'mt')


def cover():
    im=sky(1024,1280,98)
    hero(im,70,263,883,770)
    d=ImageDraw.Draw(im)
    d.rectangle((91,0,726,148),fill='#202122')
    badge(im,0,0,92,True)
    block(im,102,15,'COMPATIBLE WITH PROGRAMS FOR WINDOWS 95, WINDOWS 3.1,\nWINDOWS FOR WORKGROUPS, AND MS-DOS.',23,619,COND,PAPER)
    mark(im,'company',766,19,238)
    type_(im,106,162,'Works Better, Plays Better',37,ITALIC)
    burst(im,866,311,137)
    mark(im,'word',42,984,923,177)
    type_(im,969,1181,'for PCs without Windows',46,BOOK,BLACK,'rt')
    return im


def desktop(w,h):
    im=Image.new('RGB',(w,h),'#293f83'); d=ImageDraw.Draw(im)
    for i,n in enumerate(('My Computer','Network','My Documents','Internet Explorer','Recycle Bin')):
        y=16+48*i
        d.rectangle((19,y,35,y+13),fill=('#c0c3b3','#a5bac6','#f5e29d','#63b5e5','#c3d4cf')[i],outline='#101728')
        d.line((18,y+14,36,y+14),fill='#e7e9e6',width=2)
        type_(im,27,y+19,n,11,BOOK,'#fff','mt')
    d.rectangle((w*.33,h*.13,w*.88,h*.73),fill='#c6c4b8',outline='#f9f1db',width=2)
    d.rectangle((w*.34,h*.14,w*.87,h*.20),fill='#404042')
    type_(im,int(w*.35),int(h*.15),'Maintenance Wizard',14,DEMI,'#fff')
    d.rectangle((w*.36,h*.24,w*.49,h*.63),fill='#b8a482')
    for i in range(24):
        type_(im,int(w*.367)+(i%4)*11,int(h*.25)+(i//4)*10,str(i+1),9,SERIF)
    d.ellipse((w*.36,h*.44,w*.48,h*.62),outline='#604a24',width=4)
    block(im,int(w*.50),int(h*.25),'Windows will perform the following tasks:\n☑ Speed up frequently used programs\n☑ Check your hard disk for errors\n☑ Delete unnecessary files',12,int(w*.35))
    for i,s in enumerate(('< Back','Finish','Cancel')):
        x=int(w*.55)+i*51; y=int(h*.63)
        d.rectangle((x,y,x+46,y+19),outline='#6c695e'); type_(im,x+23,y+4,s,11,BOOK,BLACK,'mt')
    d.rectangle((w*.22,h*.75,w*.69,h*.92),fill='#c1bdb0',outline='#f5eee0')
    d.rectangle((w*.225,h*.755,w*.685,h*.80),fill='#1e3271')
    type_(im,int(w*.24),int(h*.765),'New Hardware Found',12,BOOK,'#fff')
    type_(im,int(w*.27),int(h*.83),'USB Scanner',14)
    d.rectangle((0,h-17,w,h),fill='#c6c5bc'); type_(im,7,h-15,'▰ Start   |   Internet Explorer   |   Maintenance Wizard',12,DEMI)
    return im


def rear():
    im=stock(1024,1280,'#eee5d1',8); d=ImageDraw.Draw(im)
    type_(im,31,44,'Improve and expand your PC experience with Windows 98.',35,COND)
    block(im,31,87,'Enhance your productivity and redefine your PC’s possibilities using the Microsoft Windows 98 operating system. It provides full Internet integration, optimal performance, and support for the latest entertainment and accessory options. You’ll be amazed at all you can do!',33,779,SERIF,leading=.98)
    d.rounded_rectangle((70,251,618,739),radius=30,fill='#181a1c')
    paste(im,desktop(517,451),(85,271))
    block(im,635,322,'Automatically tune up your PC with the Maintenance Wizard.',19,160,DEMI,'#304b73')
    block(im,635,593,'Plug in and instantly use USB peripherals without rebooting!',19,161,DEMI,'#3b5942')
    for x,y,s,c in ((68,747,'works','#293f68'),(400,786,'plays','#4f5e36')):
        d.text((x,y),s,font=font(DEMI,135),anchor='lt',fill='#ede3ce',stroke_width=2,stroke_fill=c)
        type_(im,x+248,y+87,'better',37,DEMI,c)
    for x,c,hdr,txt in ((40,'#334b72','Optimizes your PC’s performance.\nConnects you to the world.',
                        '• Save time with faster application launches.\n• Store more data with a more efficient file system.\n• Keep your PC running at peak performance with the Windows Maintenance Wizard.\n• Diagnose and repair problems with new troubleshooters.\n• Browse the Web, send e-mail, and create Web pages.\n• Keep current with Windows Update.'),
                       (418,'#44583c','Do more with your PC than ever before.',
                        '• Add the latest devices, such as digital cameras, scanners, and more.\n• Connect USB peripherals without rebooting.\n• Enjoy lifelike 3-D graphics and DirectX technology.\n• Add a second monitor and see more of your work.\n• Watch television on your PC with compatible hardware.')):
        y=block(im,x,889,hdr,22,361,COND,c)
        d.line((x,y+3,x+362,y+3),fill=c)
        block(im,x,y+13,txt,18,363)
    d.line((819,25,819,1254),fill='#716757',width=2)
    y=block(im,830,31,'You must accept the enclosed License Agreement before you can use this product.',21,179,COND)
    y=block(im,830,y+21,'System requirements',21,179,DEMI)
    y=block(im,830,y+7,'To use Microsoft Windows 98, you need a PC with:\n• 486DX/66 MHz or higher processor\n• 16 MB RAM; more memory improves performance\n• Available hard-disk space; requirements vary by installation\n• CD-ROM or DVD-ROM drive\n• 3.5-inch high-density disk drive\n• VGA or higher-resolution monitor\n• Microsoft Mouse or compatible pointing device',17,172)
    y=block(im,830,y+16,'Additional items or services required to use certain features:',19,175,COND)
    block(im,830,y+4,'• Modem and Internet access\n• Sound card and speakers or headphones\n• Compatible DVD drive and decoder for DVD video\n• Compatible tuner for television reception',17,173)
    type_(im,44,1252,'0398 Part No. X03-30198',17)
    mark(im,'company',841,1214,157)
    return im


save(cover(),'box_front')
save(rear(),'box_back')
for side in ('left','right'):
    im=sky(256,1280,401 if side=='left' else 402,False)
    d=ImageDraw.Draw(im)
    if side=='left':
        badge(im,0,0,96,True)
        type_(im,128,393,'Microsoft',44,BOOK,BLACK,'mt')
        d.line((36,447,214,447),fill=BLACK,width=2)
        # Reuse the exact display letterforms, without the line above them.
        word=logo('word'); row=word.crop((0,round(word.height*.35),word.width,word.height))
        row=row.resize((553,99),Image.Resampling.LANCZOS).transpose(Image.Transpose.ROTATE_270)
        paste(im,row,(81,466))
        type_(im,128,1062,'Operating System',24,ITALIC,BLACK,'mt')
        mark(im,'flag',54,1106,146,105)
        type_(im,128,1228,'Works Better, Plays Better',18,ITALIC,BLACK,'mt')
    else:
        block(im,21,22,'© 1998 Microsoft Corporation. All rights reserved. Microsoft and Windows are registered trademarks of Microsoft Corporation.',16,216)
        type_(im,22,141,'www.microsoft.com/windows98/',15,DEMI)
        block(im,22,660,'For best performance, look for products that show the Designed for Windows logo:',18,216,DEMI)
        mark(im,'stack',73,742,109,126)
        d.rounded_rectangle((34,933,223,1256),radius=4,fill='#e6dab3',outline='#6c6249',width=2)
        for i in range(28):
            pts=[(47+j,1081+68*math.sin(j*.031+i*.11)+i*3) for j in range(159)]
            d.line(pts,fill=('#8d8d58','#766881','#a49b69')[i%3],width=1)
        type_(im,129,958,'Certificate of',23,SERIF,BLACK,'mt')
        type_(im,129,983,'Authenticity',25,SERIF,BLACK,'mt')
        mark(im,'company',62,1021,137)
        block(im,50,1202,'This label indicates that the Microsoft product is genuine.',14,158)
    save(im,'box_'+side)

im=sky(1024,256,41,False); d=ImageDraw.Draw(im)
d.rounded_rectangle((44,77,547,237),radius=14,fill='#e9ddbc')
barcode(im,67,94,208,31,'73000001'); barcode(im,355,159,163,43)
block(im,67,145,'730-00001\nWINDOWS 98 EN NA CD\nFOR DISTRIBUTION IN USA/CANADA ONLY',15,279,COND)
mark(im,'word',681,42,313,85)
save(im,'box_top')
save(sky(1024,256,43,False),'box_bottom')

im=sky(900,1100,99); badge(im,0,0,92)
type_(im,128,151,'Getting Started',57)
hero(im,70,249,762,644)
mark(im,'word',40,901,810,139)
type_(im,846,1049,'for PCs without Windows',32,BOOK,BLACK,'rt')
save(im,'book_front')
im=sky(900,1100,100,False); mark(im,'company',586,978,252)
type_(im,64,1008,'© 1998 Microsoft Corporation. All rights reserved.',19)
save(im,'book_back')
im=sky(1100,31,101,False)
type_(im,560,6,'Getting Started   •   Microsoft Windows 98',23,DEMI,BLACK,'mt')
save(im.transpose(Image.Transpose.ROTATE_90),'book_spine')

im=stock(760,768,'#e7ddc5',12)
mark(im,'word',108,344,545,137)
type_(im,642,514,'for PCs without Windows',28,BOOK,BLACK,'rt')
save(im,'sleeve_front')
im=stock(760,768,'#e7ddc5',13); d=ImageDraw.Draw(im)
d.rounded_rectangle((11,-30,747,100),radius=23,outline='#9a8a69',width=2)
block(im,40,28,'Important: You must accept the enclosed License Agreement before you can use this product.',21,671,DEMI)
block(im,40,125,'The authenticity of this CD-ROM can be verified by the presence of a holographic image near the center of the disc. The image is fully embedded in the CD-ROM and is not a sticker on the surface.',20,681,COND)
d.rounded_rectangle((115,253,645,365),radius=17,fill='#dfa454')
type_(im,136,270,'PRODUCT KEY:',24,DEMI)
type_(im,136,316,'□□□□□  –  □□□□□  –  □□□□□  –  □□□□□  –  □□□□□',22)
type_(im,380,390,'Don’t Lose This Number!',38,COND,BLACK,'mt')
type_(im,380,437,'You must use it every time you install this software.',24,BOOK,BLACK,'mt')
type_(im,380,471,'So be sure to store this case in a safe place.',24,BOOK,BLACK,'mt')
barcode(im,511,559,195,35,'0330202')
block(im,38,590,'© 1981–1998 Microsoft Corporation. All rights reserved.',17,445)
d.line((16,649,744,649),fill='#ac9d7e')
type_(im,39,703,'0298 Part No. X03-30202',17)
mark(im,'company',542,684,171)
save(im,'sleeve_back')

im=stock(960,960,'#7893a1',21); d=ImageDraw.Draw(im)
mark(im,'silhouette',-27,89,1043,804)
d.ellipse((9,9,951,951),outline='#e8e7da',width=7)
d.ellipse((298,298,662,662),fill='#e8e4d7')
d.ellipse((318,318,642,642),fill='#a6acb0')
d.ellipse((333,333,627,627),outline='#c0c9cd',width=5)
d.ellipse((351,351,609,609),outline='#7c9c9a',width=4)
mark(im,'company',555,130,223)
mark(im,'stack',116,248,96,112)
block(im,76,385,'Do Not Make Illegal\nCopies of This Disc',24,274,COND)
block(im,675,253,'© 1981–1998 Microsoft Corporation. All rights reserved.\n0398 Part No. X03-30205',15,230)
mark(im,'word',170,638,592,136)
type_(im,763,784,'for PCs without Windows',33,BOOK,BLACK,'rt')
save(im,'cd_label')

im=stock(780,583,'#eeeee2',17)
for y in range(12,583,49):
    type_(im,247,y,'Microsoft Microsoft Microsoft',41,DEMI,'#e7e7db')
im1=Image.new('RGBA',(335,116))
type_(im1,9,10,'Microsoft',55,SERIF)
type_(im1,9,65,'Windows 98',55,SERIF)
paste(im,im1.transpose(Image.Transpose.ROTATE_90),(27,170))
type_(im,33,505,'X03-45358',23,DEMI)
type_(im,230,98,'Boot Disk',35,DEMI)
type_(im,230,186,'1.44 MB',29,BOOK)
block(im,230,249,'Setup Instructions:\nIf you do not have MS-DOS on your computer:\n1. Turn off your computer.\n2. Insert the Boot Disk in drive A.\n3. Turn on your computer.\n4. Select option 1 to install Windows 98.',27,530,BOOK,leading=1.24)
type_(im,229,510,'DO NOT MAKE ILLEGAL COPIES',21,DEMI)
type_(im,229,541,'© 1981–1998 Microsoft Corporation. All rights reserved.',18)
save(im,'disk_label')
