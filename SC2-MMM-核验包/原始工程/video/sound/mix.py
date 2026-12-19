from events import *
import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import maximum_filter1d,gaussian_filter1d
from functools import lru_cache
sys.path.append(r'D:\AI\工作室共用\运行环境\媒体检查\Lib\site-packages')
import soundfile as sf

RATE=48000
FPS=22.4
files=collections.defaultdict(list)
for p in sorted((base/'fx').glob('*')):files[key(p)].append(p)
@lru_cache(maxsize=320)
def load(p):
    x,sr=sf.read(str(p),always_2d=True,dtype='float32')
    if x.shape[1]>2:x=x[:,:2]
    if sr!=RATE:
        g=math.gcd(RATE,sr)
        x=resample_poly(x,RATE//g,sr//g,axis=0)
    n=4800
    rms=np.sqrt((x[:len(x)//n*n]**2).reshape(len(x)//n,-1).mean(1)).max()
    x/=max(rms,abs(x).max()/8,.0002)
    fade=min(700,len(x)//4)
    x[-fade:]*=np.linspace(1,0,fade)[:,None]
    x[:50]*=np.linspace(0,1,50)[:,None]
    return x

shots={
 48:'marine_attacklaunch',51:'marauder_attacklaunch',32:'siegetank_siegeattacklaunch',33:'siegetank_attacklaunch',53:'hellion_attacklaunch',45:'scv_attacklaunch',23:'missileturret_attacklaunch',34:'viking_assaultattacklaunch',31:'raven_autoturretattack',
 73:'zealot_attacklaunch',74:'stalker_attacklaunch',84:'probe_attacklaunch',311:'adept_attacklaunch',
 104:'drone_attacklaunch',105:'zergling_attacklaunch',110:'roach_attacklaunchranged',126:'queen_attack',289:'broodling_attack'}
impacts={32:'siegetank_siegeattackimpact',33:'terran_explosionsmall',51:'terran_explosionsmall',53:'hellion_attackimpact',74:'stalker_attackimpact',84:'probe_attackimpact',73:'protoss_attackimpactmediumslice',311:'adept_attackimpact',110:'roach_attackimpactranged',126:'queen_attackimpactranged',104:'drone_attackimpact',105:'zerg_attackimpactsmallpiercing'}
dead=dict(SCV='terran_explosionsmall',MULE='mule_explode',Marauder='marauder_explode',Medivac='medivac_death',SiegeTank='siegetank_death',SiegeTankSieged='siegetank_death',Probe='probe_death',Stalker='stalker_explode_fall',Zealot='protoss_deathfx',Adept='adept_deathfx',Drone='drone_death',Zergling='zergling_death',Roach='roach_death',Queen='queen_death',Broodling='broodling_death',Overlord='overlord_death')
race={'P':'protoss','Z':'zerg','T':'terran'}
totals={'P':8338,'T':12692,'Z':9344}
class Mix:
    def __init__(self,r):
        self.r=r
        self.rand=random.Random(1219+ord(r))
        self.last={};self.prev={}
        self.events=[]
        self.total=totals[r];self.duration=self.total/FPS
        camera=TMP/f"{r}-camera.csv"
        frames=np.loadtxt(camera,delimiter=",",skiprows=1)
        self.cam=np.vstack((frames[0,1:4],frames[:,1:4])) if len(frames)==self.total else focus(r,self.total)
        self.track=json.loads((TMP/f'track_{r}.json').read_text())
        self.buf=np.zeros((round(self.duration*RATE),2),dtype='float32')
        print('camera ready',r,flush=True)
    def space(self,t,x,y):
        cx,cy,z=self.cam[min(self.total,max(0,round(t*FPS)))]
        dx=(x-cx)*32/z;dy=(y-cy)*32/z
        d=math.hypot(dx,dy*1.25)
        return max(-.9,min(.9,dx/15)), max(0,d-4)*.58+max(0,d-13)*1.6
    def add(self,k,t,db,pos=None,gap=0,limit=0,pan=0,tag=None):
        if not k or t<0 or t>=self.duration:return
        if pos is not None:
            pan,loss=self.space(t,*pos)
            db-=loss
            if db<-49:return
        label=tag or k
        if gap and t-self.last.get(label,-10)<gap:return
        self.last[label]=t
        opts=files[k]
        p=self.rand.choice(opts)
        if len(opts)>1 and self.prev.get(k)==p:p=opts[(opts.index(p)+1)%len(opts)]
        self.prev[k]=p
        a=load(p)
        start=round(t*RATE)
        end=min(len(self.buf),start+(round(limit*RATE) if limit else len(a)),start+len(a))
        x=a[:end-start]
        if len(x)<len(a):
            x=x.copy()
            n=min(9500,len(x))
            if n:x[-n:]*=np.linspace(1,0,n)[:,None]
        gain=10**((db+self.rand.uniform(-1,1))/20)
        self.buf[start:end]+=x*(np.asarray([math.sqrt(1-pan),math.sqrt(1+pan)],dtype='float32')*gain)
        self.events.append((round(t,4),k,round(db,2),round(pan,3),p.name))
    def setting(self):
        a=load(files['ambience_belshir'][0])
        start=round({'P':0,'T':41,'Z':75}[self.r]*RATE)
        n=len(self.buf)
        for i in range(-start,n,len(a)):
            j=max(0,i);m=min(i+len(a),n)
            self.buf[j:m]+=a[j-i:m-i]*.034
        t=self.rand.uniform(2,7)
        while t<self.duration:
            self.add('emitter_junglebirdcall',t,-36,pan=self.rand.uniform(-.65,.65))
            t+=self.rand.uniform(17,34)
    def life(self):
        seen={}
        for e in tracker(self.r):
            if 'm_unitTagIndex' not in e:continue
            n=e['_gameloop'];t=n/FPS
            tag=e['m_unitTagIndex'],e['m_unitTagRecycle']
            kind=e['_eventid']
            if kind in (1,6):
                owner=e['m_controlPlayerId']
                if owner not in (1,2):continue
                seen[tag]=[e['m_unitTypeName'].decode(),(e['m_x'],e['m_y']),race['T' if owner==1 else self.r]]
            if tag not in seen or n==0:continue
            u,pos,fac=seen[tag]
            if kind==1:
                fx={'SCV':'scv_wake','Marine':'marine_land','Medivac':'medivac_movement'}.get(u)
                self.add(fx,t,-30,pos,.5)
            if kind in (6,7):
                fx=dict(terran=['terran_constructionstart','terran_constructionend'],protoss=['protoss_buildingwarpstart','protoss_buildingwarpfinish'],zerg=['zerg_buildingmorphstart','zerg_buildingmorphend'])[fac][kind-6]
                self.add(fx,t,-23,pos,.6)
            if kind==4:
                u=seen[tag][0]=e['m_unitTypeName'].decode()
                fx={'SiegeTankSieged':'siegetank_morphtosiege','SiegeTank':'siegetank_morphtotank','OrbitalCommand':'commandcenter_upgradetoorbitalcommand'}.get(u)
                if fx:
                    row=next((s for s in self.track[min(n//8,len(self.track)-1)][1] if s[2]%(1<<32)==proto.unit_tag(*tag)),None)
                    self.add(fx,t,-23,row[3:5] if row else pos,.5)
            if kind==2:
                if u in ('Larva','Egg','MULE','AdeptPhaseShift'):continue
                pos=e['m_x'],e['m_y']
                big=u in 'Nexus Hatchery Lair CommandCenter OrbitalCommand Barracks Factory Gateway WarpGate RoboticsFacility Starport CyberneticsCore'.split()
                fx=dead.get(u,fac+('_explosionlarge' if big else '_explosionsmall'))
                if u=='Marine':fx='marine_death_bodyfall_'+self.rand.choice('abc')
                self.add(fx,t,-15 if big else -22 if u!='Marine' else -24,pos,.1)
    def activity(self):
        prev={}
        for n,rows in self.track:
            t=n/FPS
            for owner,k,tag,x,y,hp,cool,progress in rows:
                pos=(x,y)
                old=prev.get(tag)
                if not old:continue
                if k in (45,84,104,268) and not cool and math.dist(pos,old[3:5])<.35:
                    if any(v[1] in (18,132,59,86,100) and 4<math.dist(v[3:5],pos)<11 for v in rows):
                        fx={45:'scv_gatherminerals',84:'probe_gatherminerals',104:'drone_mine',268:'mule_gatherminerals'}[k]
                        if self.rand.random()<.22:self.add(fx,t+self.rand.random()*.27,-28,pos,.65 if k!=268 else 5)
                if progress<1 and k<45 and hp>old[5]:
                    if progress>=.5>old[7]:self.add('terran_constructionstage',t,-25,pos,1)
                    if self.rand.random()<.30:self.add('scv_repair',t,-29,pos,1.25)
                if k==54 and math.dist(pos,old[3:5])>.3:
                    self.add('medivac_movement',t,-29,pos,5)
                if k in (48,51) and hp>old[5]+.5 and any(v[1]==54 and v[0]==owner and math.dist(v[3:5],pos)<6 for v in rows):
                    self.add('medivac_healstart',t,-24,pos,2.1)
                    self.add('medivac_healloop',t,-29,pos,2.4,2.55)
                if k in (86,100):self.add('zerg_colonyinfestationloop',t,-31,pos,7)
            prev={v[2]:v for v in rows}
    def fight(self):
        shoot=json.loads((TMP/f'shoot_{self.r}.json').read_text())
        groups=collections.defaultdict(list)
        for n,owner,k,tag,x,y,cool in shoot:
            t=n/FPS
            if k not in shots:continue
            groups[n,k].append((self.space(t,x,y)[1],owner,x,y))
        for (n,k),group in sorted(groups.items()):
            t=n/FPS
            loss,owner,x,y=min(group)
            if loss>27:continue
            fx=shots[k]
            level={48:-23,51:-22,32:-17,33:-21,53:-20,73:-20,74:-18,311:-18,110:-18}.get(k,-21)
            level+=min(2.2,math.log2(len(group))*.8)
            last=len(self.events)
            if k==48 and t-self.last.get(fx,-2)>.65:level+=1.5
            gap=self.rand.uniform(.22,.39) if k==48 else .48 if k==51 else .15
            self.add(fx,t,level,(x,y),gap,self.rand.uniform(.45,.65) if k==48 else 0)
            if last==len(self.events):continue
            rows=self.track[min(round(n/8),len(self.track)-1)][1]
            targets=[v for v in rows if v[0]!=owner and v[1] not in (103,151)]
            if not targets:continue
            v=min(targets,key=lambda v:math.dist(v[3:5],(x,y)))
            dst=v[3:5]
            d=math.dist((x,y),dst)
            if d>17:continue
            delay=.045 if k==48 else min(.33,.045+d/29)
            hit=impacts.get(k,'terran_multiplebulletattackimpact' if len(group)>1 else 'terran_singlebulletattackimpact')
            if k==48 and self.r=='P' and owner==1 and self.rand.random()<.28:hit='protoss_shieldimpact'
            self.add(hit,t+delay,-19 if k==32 else -26 if k!=48 else -27,dst,.23 if k==48 else .17,tag='impact'+str(k))
    def finish(self):
        a=self.buf
        # Preserve the last explosion. The video has no post-roll for a victory cue.
        a[:2000]*=np.linspace(0,1,2000)[:,None]
        a[-5800:]*=np.linspace(1,0,5800)[:,None]
        n=480
        p=np.max(abs(a[:len(a)//n*n].reshape(-1,n,2)),axis=(1,2))
        p=np.r_[p,abs(a[-n:]).max()]
        env=gaussian_filter1d(maximum_filter1d(p,31),5)
        gain=1.34/np.maximum(1.,env/.57)**.84
        for i in range(0,len(a),RATE*10):
            x=a[i:i+RATE*10]
            x*=np.interp(np.arange(i,i+len(x)),np.arange(len(gain))*n,gain).astype('float32')[:,None]
            x[:]=.85*np.tanh(x/.85)
        rms=np.sqrt(np.mean(a[:len(a)//RATE*RATE].reshape(-1,RATE,2)**2,axis=(1,2)))
        stats=dict(samples=len(a),duration=len(a)/RATE,channels=a.shape[1],peakdb=round(float(20*np.log10(abs(a).max())),3),rmsdb=np.round(np.percentile(20*np.log10(rms),[0,10,50,90,100]),2).tolist(),fx=dict(collections.Counter(x[1] for x in self.events)))
        print(self.r,stats,flush=True)
        (base/f'{self.r}-mix-stats.json').write_text(json.dumps(stats,indent=2))
        (base/f'{self.r}-mix-events.json').write_text(json.dumps(sorted(self.events)))
        wav=base/f'{self.r}-final-writing.wav'
        sf.write(str(wav),a,RATE,subtype='PCM_24')
        wav.replace(base/f'{self.r}.wav')
        print('ready',self.r,flush=True)
if __name__=='__main__':
    import time
    for r in sys.argv[1:]:
        m=Mix(r)
        m.setting();m.life();m.activity()
        print('ready for combat',r,flush=True)
        for j in range(160):
            if (TMP/f'shoot_{r}.json').exists():break
            time.sleep(1)
        m.fight();m.finish();del m


