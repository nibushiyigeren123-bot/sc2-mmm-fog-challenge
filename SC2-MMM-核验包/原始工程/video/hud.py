"""Compact TV score strip and native minimap with a live unit tally."""
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import collections

def font(px,heavy=True):
    return ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd.ttc' if heavy else 'msyh.ttc'),px)
bold=font(24)
small=font(20)
timefont=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',32)
gold='#ffe19a'
white='#f5f7fb'
base='#0b1722'
red='#ff6261'
blue='#53b3ff'
labels={'T':'人族','P':'神族','Z':'虫族'}
def bgr(img):
    return np.ascontiguousarray(np.array(img)[:,:,::-1])

@lru_cache(12)
def head(r,sec):
    img=Image.new('RGB',(644,55),base)
    pen=ImageDraw.Draw(img)
    pen.rectangle((0,0,252,3),fill=red)
    pen.rectangle((391,0,644,3),fill=blue)
    pen.rectangle((253,0,390,54),fill='#182c3b')
    pen.text((22,28),'人族',font=bold,fill=red,anchor='lm')
    pen.text((224,28),'Astra MMM',font=bold,fill=white,anchor='rm')
    pen.text((322,28),f'{sec//60:02}:{sec%60:02}',font=timefont,fill=white,anchor='mm')
    pen.text((414,28),labels[r],font=bold,fill=blue,anchor='lm')
    pen.text((623,28),'最高难度电脑',font=small,fill=white,anchor='rm')
    return bgr(img)

@lru_cache(64)
def panel(m,a,v):
    img=Image.new('RGB',(244,64),base)
    pen=ImageDraw.Draw(img)
    for x,title,n in ((40,'枪兵',m),(118,'光头',a),(200,'医疗船',v)):
        pen.text((x,17),title,anchor='mm',fill='#c5d4e3',font=small)
        pen.text((x,45),str(n),anchor='mm',fill=white,font=bold)
    return bgr(img)

@lru_cache(1)
def result():
    img=Image.new('RGB',(244,50),base)
    pen=ImageDraw.Draw(img)
    pen.rectangle((0,0,244,3),fill=gold)
    pen.text((122,25),'Astra   胜利',font=bold,fill=gold,anchor='mm')
    return bgr(img)

def draw(f,r,loop,total):
    raw=f.render_data
    frame=np.frombuffer(raw.map.data,np.uint8).reshape(1080,1920,3).copy()
    frame[:55,638:1282]=head(r,int(loop*5//112))
    frame[754:998,22:266]=(57,45,31)
    frame[756:996,24:264]=np.frombuffer(raw.minimap.data,np.uint8).reshape(240,240,3)
    counts=collections.Counter(u.unit_type for u in f.raw_data.units if u.owner==1)
    frame[998:1062,22:266]=panel(counts[48],counts[51],counts[54])
    if total-loop<=56:frame[704:754,22:266]=result()
    return frame
