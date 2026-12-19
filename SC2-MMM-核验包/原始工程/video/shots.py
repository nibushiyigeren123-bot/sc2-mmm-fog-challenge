"""Use the earlier observer pass to center each engagement without following single reinforcements."""
from source import *
import numpy as np
from scipy.ndimage import gaussian_filter1d
from math import dist

def focus(r,tot):
    data=json.loads((TMP/f'track_{r}.json').read_text())
    lines=[]
    last=(63,106)
    firsttag=None
    for n,units in data:
        t=n/22.4
        rows=[u for u in units if u[0]==1]
        bio=[u for u in rows if u[1] in (48,51)]
        if t<44 and not firsttag:
            w=min([u for u in rows if u[1]==45],key=lambda w:dist(w[3:5],(64,106)))
            if dist((114,25),w[3:5])>12:firsttag=w[2]
        scout=next((u[3:5] for u in rows if u[2]==firsttag),(64,106))
        shoot=[u for u in bio if u[6]]
        if bio:
            primary=shoot if shoot else bio
            group=max(primary,key=lambda u:sum(dist(u[3:5],v[3:5])<8 for v in primary)+
                .35*(1-dist(u[3:5],last)/35)-.01*dist(u[3:5],(30,134)))
            allies=[u[3:5] for u in primary if dist(u[3:5],group[3:5])<10]
            centroid=np.mean(allies,axis=0)
            near=[u[3:5] for u in units if u[0]==2 and dist(centroid,u[3:5])<8 and u[1] not in (106,151)]
            if near:centroid=centroid*.64+np.mean(near,axis=0)*.36
            last=tuple(centroid)
        lines.append([n,*scout,*last,len(bio)])
    a=np.array(lines)
    x=np.arange(tot+1)
    cols=[np.interp(x,a[:,0],a[:,i]) for i in range(1,6)]
    scoutx,scouty,cx,cy,size=cols
    cam=np.array([cx,cy,32+np.clip(size/5,0,7)]).T
    sec=x/22.4
    def cue(begin,end,pos):
        cam[(sec>=begin)&(sec<end)]=pos
    cam[:,:2]=gaussian_filter1d(cam[:,:2],sigma=21,axis=0)
    cam[:,2]=gaussian_filter1d(cam[:,2],sigma=65)
    cue(0,15,[115,24.5,31])
    scout=np.array([scoutx,scouty]).T
    scout[sec>=40]=(64,106)
    span=(sec>=15)&(sec<40)
    cam[span,:2]=gaussian_filter1d(scout,16,axis=0)[span]
    cue(40,62,[64,106,32])
    cue(62,75,[30,134,33])
    cue(75,92,[113,26,34])
    cue(92,108,[63,106,33])
    if r=='T':
        cue(268,283,[112,26,34])
        cue(283,289,[63,106,33])
        cue(432,447,[62,125,36])
        cue(494,502,[60,134,36])
    elif r=='Z':
        cue(124,139,[62,136,33])
        cue(153,168,[30,134,33])
        cue(183,196,[113,26,33])
    return cam
