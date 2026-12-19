"""Terran bio for Bel'Shir Vestige. Only the participant's raw observations are used."""
import collections
import json
import math
from s2clientprotocol import sc2api_pb2 as s, query_pb2 as q, error_pb2 as err
from sc2.ids.unit_typeid import UnitTypeId as U

def xy(a):
    if isinstance(a,tuple): return a
    return a.pos.x,a.pos.y

def dist(a,b):
    x,y=xy(a)
    i,j=xy(b)
    return math.hypot(i-x,j-y)

def to(a,b,d):
    x,y=xy(a)
    i,j=xy(b)
    k=d/max(.001,math.hypot(i-x,j-y))
    return x+k*(i-x),y+k*(j-y)

def closest(a,items):
    return min(items,key=lambda x:dist(a,x),default=None)

def name(k):
    try: return U(k).name
    except ValueError: return str(k)

def ready(u):
    return u.build_progress>=1

def costed(ability):
    return ability in COSTS

# ability -> minerals, gas, supply. No other production or defensive structures.
COSTS={318:(400,0,0),319:(100,0,0),320:(75,0,0),321:(150,0,0),322:(125,0,0),
       328:(150,100,0),329:(150,100,0),421:(50,25,0),422:(50,50,0),524:(50,0,1),
       560:(50,0,1),563:(100,25,2),620:(100,100,2),652:(100,100,0),656:(100,100,0),
       730:(100,100,0),731:(100,100,0),732:(50,50,0),1516:(150,0,0)}
ALLOWED={1,16,23,171,195,203,253,295,380,386,399,556,2116,*COSTS}
BUILD={318:18,319:19,320:20,321:21,322:22,328:27,329:28}
BIO={48,51}
LEGAL=BIO|{45,54,268,18,19,20,21,22,27,28,37,38,47,132,5,6} # detached Tech Lab or Reactor
IGNORE={U.LARVA.value,U.EGG.value,U.OVERLORD.value,U.OVERSEER.value}
WORKERS={45,84,104}
SPLASH={4,9,32,33,U.DISRUPTOR.value,U.HIGHTEMPLAR.value,U.ARCHON.value,U.LURKERMPBURROWED.value}
TARGETS={4:8,9:14,32:10,33:9,55:9,54:3,U.DISRUPTOR.value:9,U.HIGHTEMPLAR.value:9,
         U.SENTRY.value:5,U.RAVAGER.value:6,U.HYDRALISK.value:4,U.IMMORTAL.value:4,
         U.QUEEN.value:3,U.ZERGLING.value:2,48:3}

class Bio:
    def __init__(self,client,info,data,path,profile,race):
        self.client,self.path,self.profile,self.race=client,path,profile,race
        self.meta={u.unit_id:u for u in data.units}
        self.struct={i for i,u in self.meta.items() if 8 in u.attributes}
        self.start_options=[(u.x,u.y) for u in info.start_raw.start_locations]
        self.home=None
        self.combat=False
        self.pushed=False
        self.tc=0
        self.last_log=-1000
        self.last_macro=-1000
        self.last_scan=-1000
        self.last_stim={}
        self.counters=collections.Counter()
        self.last_goal=None
        self.errors=collections.Counter()
        self.trained=collections.Counter()
        self.seen=set()
        self.first={}
        self.foes=collections.Counter()
        self.upgrades={}
        self.gas_workers={}
        self.pending=[]
        self.attack_order={}
        self.ordered={}
        self.enemy_buildings={}
        self.sweep=0
        self.at_enemy=False
        self.logs=[]
        self.reserved=[]
        self.stuck={}
        self.last_plant=-1000
        self.proxy=profile.startswith('proxy')
        self.builders=[]

    def report(self):
        return dict(loop_last=self.tc, game_seconds_last=round(self.tc/22.4,2),
            born=dict(self.trained), first_seen_seconds=self.first, actions=dict(self.counters),
            upgrades_seconds=self.upgrades, max_visible_by_type=dict(self.foes),
            command_failures=dict(self.errors),events=self.logs)

    def event(self,kind,**kwargs):
        msg=dict(t=round(self.tc/22.4,1),event=kind,**kwargs)
        self.logs.append(msg)
        print(msg,flush=True)

    def failed(self,ability,error):
        self.errors[f'{ability}/{error}']+=1

    def order(self,unit,ability,target=None,queue=False):
        assert ability in ALLOWED and unit.alliance==1
        if unit.unit_type in (45,268):
            assert ability in (*BUILD,295,16) or (ability==1 and target.alliance==1 and target.unit_type in BUILD.values() and not ready(target))
        if ability==23: assert unit.unit_type in BIO
        if costed(ability):
            m,g,p=COSTS[ability]
            if self.m<m or self.g<g or self.free<p: return False
            self.m-=m
            self.g-=g
            self.free-=p
        cmd=self.actions.actions.add().action_raw.unit_command
        cmd.ability_id=ability
        cmd.unit_tags.append(unit.tag)
        cmd.queue_command=queue
        if isinstance(target,tuple):
            cmd.target_world_space_pos.x,cmd.target_world_space_pos.y=target
        elif target is not None:
            cmd.target_unit_tag=target.tag
        self.ordered[unit.tag]=ability
        return True

    def step(self,frame):
        self.actions=s.RequestAction()
        self.ordered={}
        obs=frame.observation
        self.tc=obs.game_loop
        self.sec=self.tc/22.4
        self.p=obs.player_common
        self.m,self.g=self.p.minerals,self.p.vespene
        self.free=self.p.food_cap-self.p.food_used
        self.by=collections.defaultdict(list)
        self.enemies=[]
        self.buildings=[]
        self.minerals=[]
        self.gases=[]
        self.mine={}
        for e in frame.action_errors:
            self.failed(e.ability_id,err.ActionResult.Name(e.result))
        for u in obs.raw_data.units:
            k=u.unit_type
            if u.alliance==1:
                if k not in LEGAL:
                    raise RuntimeError(('Unexpected participant unit',name(k)))
                self.by[k].append(u)
                self.mine[u.tag]=u
                if u.tag not in self.seen:
                    self.seen.add(u.tag)
                    self.trained[name(k)]+=1
                    self.first.setdefault(name(k),round(self.sec,1))
            elif u.alliance==3:
                if u.mineral_contents>0 or 'MINERALFIELD' in name(k): self.minerals.append(u)
                if 'GEYSER' in name(k): self.gases.append(u)
            elif u.alliance==4 and u.display_type==1:
                if k in self.struct:
                    self.buildings.append(u)
                    self.enemy_buildings[u.tag]=xy(u)
                else: self.enemies.append(u)
        for t in obs.raw_data.event.dead_units:
            self.enemy_buildings.pop(t,None)
        self.foes |= collections.Counter(name(u.unit_type) for u in self.enemies+self.buildings)
        self.halls=self.by[18]+self.by[132]
        self.units=self.by[48]+self.by[51]
        if self.home is None:
            assert len(self.halls)==1 and len(self.by[45])==12 and self.m==50
            self.home=xy(self.halls[0])
            self.enemy=max(self.start_options,key=lambda p:dist(p,self.home))
            self.sign=1 if self.home[0]<70 else -1
            self.rally=to(self.home,self.enemy,11)
            if self.proxy:
                self.front=(80.5,53.5) if self.sign>0 else (63.5,106.5)
                self.rally=to(self.front,self.enemy,3)
                self.builders=[w.tag for w in sorted(self.by[45],key=lambda w:dist(w,self.front))[:3]]
            self.event('start',home=self.home,enemy_start=self.enemy,scvs=len(self.by[45]),minerals=self.m)
        self.done=set(obs.raw_data.player.upgrade_ids)
        for up in self.done:
            self.upgrades.setdefault(str(up),round(self.sec,1))
        if self.tc-self.last_macro>=8:
            self.macro()
            self.last_macro=self.tc
        self.micro()
        if self.tc-self.last_log>=224:
            self.last_log=self.tc
            desc=dict(t=round(self.sec,1),loop=self.tc,m=self.p.minerals,g=self.p.vespene,
                food=[self.p.food_used,self.p.food_cap],own={name(k):len(v) for k,v in self.by.items() if v},
                visible=dict(collections.Counter(name(u.unit_type) for u in self.enemies+self.buildings)),
                army_center=self.center,upgrades=sorted(self.done),orders=dict(self.counters),
                score=[obs.score.score_details.killed_value_units,obs.score.score_details.killed_value_structures],
                failures=dict(self.errors))
            print(json.dumps(desc),file=self.log)
            if self.tc%672<8:
                print('t',desc['t'],self.p.food_used,self.p.food_cap,self.p.minerals,self.p.vespene,
                      desc['own'],desc['visible'],desc['score'],flush=True)
        return self.actions

    def placement(self,ability):
        h,v=self.home
        forward=self.proxy and ability in (321,329) and self.sec<310
        if forward: h,v=self.front
        d=self.sign
        addon=ability==321
        depot=ability==319
        size=1 if depot else 1.5
        spots=[]
        step=2 if depot else 1
        for i in range(-12,21,step):
            for j in range(-12,21,step):
                x,y=h+i*d,v-j*d
                if depot: x+=.5; y+=.5
                if dist((x,y),self.home)<5.6: continue
                if i<0 and j<0: continue
                if not forward and dist((x,y),self.rally)<5.5:continue
                if any(dist((x,y),xy(m))<4 for m in self.local_min+self.local_gas): continue
                rect=(x-size,y-size,x+size+2*addon,y+size)
                if any(rect[0]<r[2] and rect[1]<r[3] and rect[2]>r[0] and rect[3]>r[1] for r in self.reserved): continue
                score=math.hypot(i-3,j-3)+max(0,-min(i,j))*.2
                if forward:score=math.hypot(i,j)
                elif depot: score+=min(i,j)*.5
                elif abs(i-j)<2: score+=6
                spots.append((score,(x,y),rect))
        query=q.RequestQuery(ignore_resource_requirements=True)
        options=sorted(spots)[:150]
        if not options: return None
        for _,(x,y),_ in options:
            a=query.placements.add(ability_id=ability)
            a.target_pos.x,a.target_pos.y=x,y
            if addon:
                a=query.placements.add(ability_id=319)
                a.target_pos.x,a.target_pos.y=x+2.5,y-.5
        results=self.client.call('query',query).placements
        for i,(_,p,r) in enumerate(options):
            if results[i*(1+addon)].result!=err.Success: continue
            if addon and results[i*2+1].result!=err.Success: continue
            return p,r

    def plant(self,ability):
        m,g,_=COSTS[ability]
        if self.m<m or self.g<g: return False
        if self.tc-self.last_plant<8: return False
        forward=self.proxy and ability in (321,329) and self.sec<310
        workers=[w for w in self.by[45] if (w.tag not in self.busy or forward and w.tag in self.builders and
                  not any(o.ability_id in BUILD for o in w.orders)) and w.tag not in self.gas_workers]
        if not forward:workers=[w for w in workers if w.tag not in self.builders]
        if not workers: return False
        if ability==320:
            geysers=[g for g in self.local_gas if all(dist(g,u)>2 for u in self.by[20])
                     and all(dist(g,t[2])>2 for t in self.pending)]
            if not geysers:return False
            target=closest(self.home,geysers)
            p=xy(target)
        else:
            placement=self.placement(ability)
            if not placement:return False
            p,r=placement
            self.reserved.append(r)
            target=p
        worker=closest(p,workers)
        self.order(worker,ability,target)
        self.busy.add(worker.tag)
        self.pending.append((self.tc,ability,p,worker.tag))
        self.last_plant=self.tc
        return True

    def macro(self):
        b=self.by
        self.local_min=[m for m in self.minerals if dist(m,self.home)<11]
        self.local_gas=[m for m in self.gases if dist(m,self.home)<11]
        self.pending=[(t,a,p,w) for t,a,p,w in self.pending if self.tc-t<(980 if a in (321,329) else 260) and w in self.mine and
                      all(dist(p,u)>1 for u in b[BUILD[a]]+(b[47] if a==319 else []))]
        self.busy={w for _,_,_,w in self.pending}
        self.busy.update(w.tag for w in b[45] if any(o.ability_id in BUILD or o.ability_id==1 for o in w.orders))
        for u in list(self.mine.values()):
            if u.unit_type not in BUILD.values() or ready(u):continue
            last,progress=self.stuck.get(u.tag,(self.tc,0))
            if progress<u.build_progress:
                self.stuck[u.tag]=(self.tc,u.build_progress)
            elif self.tc-last>44:
                worker=closest(u,[w for w in b[45] if w.tag not in self.busy and w.tag not in self.gas_workers])
                if worker and dist(worker,u)<29:
                    self.order(worker,1,u)
                    self.busy.add(worker.tag)
                    self.counters['resume_building']+=1
                    self.stuck[u.tag]=(self.tc,u.build_progress)
        if self.proxy and self.sec<90:
            for i,tag in enumerate(self.builders):
                if tag not in self.mine or self.sec<(5,16,32)[i] or tag in self.busy:continue
                scv=self.mine[tag]
                if dist(scv,self.front)>6 and (not scv.orders or scv.orders[0].ability_id not in (16,3794)):
                    self.order(scv,16,self.front)
                self.busy.add(tag)
        if self.proxy and 90<=self.sec<280 and not b[28]:
            # Pre-position a builder beside the forward barracks to shorten the first flight.
            scv=closest(self.front,[w for w in b[45] if w.tag in self.builders])
            if scv and scv.tag not in self.busy:
                if dist(scv,self.front)>6 and (not scv.orders or scv.orders[0].ability_id not in (16,3794)):
                    self.order(scv,16,self.front)
                self.busy.add(scv.tag)
        self.gas_workers={k:v for k,v in self.gas_workers.items() if k in self.mine and v in self.mine}
        count=collections.Counter(a for t,a,p,w in self.pending)
        nrax=len(b[21])+count[321]
        ndep=len(b[19]+b[47])+count[319]
        ngas=len(b[20])+count[320]
        factories=len(b[27])+count[328]
        ports=len(b[28])+count[329]
        ebs=len(b[22])+count[322]
        rax=[r for r in b[21] if ready(r)]
        soon=count[319]+sum(not ready(u) for u in b[19])
        in_progress={o.ability_id for u in self.mine.values() for o in u.orders}
        # Supply, orbital and tech. Spend only minerals actually held this frame.
        for depot in b[19]:
            if ready(depot): self.order(depot,556)
        workers_target=22
        if self.proxy:workers_target=15 if self.sec<112 else 17 if self.sec<190 else 20 if self.sec<250 else 22
        supply_needed=self.p.food_cap<200 and self.free+8*soon<=(2 if ndep==1 else 5 if nrax<=2 else 7)
        for hall in self.halls:
            if not ready(hall): continue
            if hall.unit_type==132 and hall.energy>=50 and self.local_min:
                if self.sec<300 or hall.energy>=100:
                    self.order(hall,171,max(self.local_min,key=lambda m:m.mineral_contents))
            if hall.orders:continue
            if rax and hall.unit_type==18 and (not self.proxy or self.sec>99):
                if not self.order(hall,1516) and self.proxy:self.m=0
            elif len(b[45])<workers_target and (self.p.food_used<19 or ndep>1 or rax) and not (supply_needed and ndep>1 and self.m<150):
                self.order(hall,524)
        if not ndep and self.p.food_used>=14:
            self.plant(319)
        elif not nrax and b[19]+b[47] and any(ready(d) for d in b[19]+b[47]):
            self.plant(321)
        elif self.proxy and 1<=nrax<3:
            self.plant(321)
        elif self.proxy and self.race=='Zerg' and nrax>=3 and not ngas:
            self.plant(320)
        elif self.proxy and nrax>=3 and ndep<2:
            self.plant(319)
        elif self.proxy and nrax>=3 and self.sec<(132 if self.race=='Zerg' else 100) and not supply_needed:
            pass
        elif nrax and not ngas:
            self.plant(320)
        elif supply_needed:
            self.plant(319)
        # The forward variant funds factory and medivacs before upgrades.
        if self.proxy:
            if not factories and self.g>=92 and (self.race!='Zerg' or self.sec>196):
                if self.g>=100 and self.m>=150:
                    if self.plant(328): factories+=1
                if not factories:self.m=0
            if any(ready(f) for f in b[27]) and not ports:
                if self.g>=100 and self.m>=150:
                    if self.plant(329): ports+=1
                if not ports:self.m=0
            for st in b[28]:
                if ready(st) and not st.orders and not b[54]:
                    if not self.order(st,620):self.m=0
        has_lab=max(len(b[37]),int(421 in in_progress))
        has_reactor=max(len(b[38]),int(422 in in_progress))
        for r in rax:
            if r.orders or r.add_on_tag:continue
            if self.proxy:
                if self.g>=25 and self.race=='Zerg' and has_lab<1:
                    if self.order(r,421):has_lab+=1
                elif self.g>=25 and not has_lab and factories:
                    if self.order(r,421):has_lab+=1
                elif not factories and self.trained['MARINE']>=9 and self.g>=68 and self.race!='Zerg':
                    pass
                elif self.sec<300 and self.trained['MARAUDER']<2 and has_lab and any(ready(u) for u in b[37]) and self.m<150:
                    pass
                elif self.sec<300:
                    if not supply_needed or self.m>=150 or self.last_plant==self.tc:
                        self.order(r,560)
                elif has_reactor<1 and self.g>=50:
                    if self.order(r,422):has_reactor+=1
                elif has_lab<2 and self.g>=25:
                    if self.order(r,421):has_lab+=1
                else:self.order(r,560)
                continue
            if not has_reactor:
                if self.order(r,422): has_reactor+=1
            elif has_lab<2:
                if self.order(r,421): has_lab+=1
            elif self.order(r,422): has_reactor+=1
        for lab in b[37]:
            if not ready(lab) or lab.orders: continue
            if self.proxy and self.race=='Zerg' and 17 not in self.done and 732 not in in_progress and self.g>=70:
                self.order(lab,732)
                continue
            if self.proxy and not b[54]:continue
            for a,up in [(730,15),(731,16),(732,17)]:
                if up in self.done or a in in_progress:continue
                if a==732 and not ports:break
                if self.order(lab,a): in_progress.add(a)
                break
        if self.proxy and nrax==2 and ngas and ndep>=2:
            self.plant(321)
        elif nrax==1 and ngas and ndep>=2:
            self.plant(321)
        elif ngas==1 and nrax>=2 and (not self.proxy or self.sec>196):
            self.plant(320)
        elif nrax>=2 and not factories and (730 in in_progress or 15 in self.done):
            self.plant(328)
        elif any(ready(f) for f in b[27]) and not ports:
            self.plant(329)
        elif nrax==2 and ngas>=2 and factories:
            self.plant(321)
        elif ports and not ebs and self.m>=175:
            self.plant(322)
        elif ports and nrax<5 and self.m>=300:
            self.plant(321)
        for st in b[28]:
            if st.tag not in self.ordered and ready(st) and not st.orders and len(b[54])<max(3,len(self.units)//8): self.order(st,620)
        for eb in b[22]:
            if not ready(eb) or eb.orders or not b[54]:continue
            if 7 not in self.done: self.order(eb,652)
            elif 11 not in self.done:self.order(eb,656)
        reserve=0
        if self.p.food_cap<200 and self.free+8*soon<=5:reserve=100
        if nrax>=2 and not factories and (730 in in_progress or 15 in self.done) and self.g>=65:reserve=150
        if any(ready(f) for f in b[27]) and not ports:reserve=150
        if any(ready(st) and not st.orders and st.tag not in self.ordered for st in b[28]) and len(b[54])<2:reserve=100
        if any(ready(lab) and not lab.orders and lab.tag not in self.ordered for lab in b[37]) and 15 not in self.done and self.g>=75 and not self.proxy:reserve=100
        self.m-=reserve
        for r in sorted(rax,key=lambda r:0 if r.add_on_tag in {x.tag for x in b[37]} else 1):
            if r.tag in self.ordered:continue
            addon=self.mine.get(r.add_on_tag)
            if not addon or not ready(addon): continue
            if addon.unit_type==38 and len(r.orders)<2:
                if self.order(r,560,queue=bool(r.orders)) and not r.orders:
                    self.order(r,560,queue=True)
            elif addon.unit_type==37 and not r.orders:
                if len(b[51])<max(3 if self.race=='Zerg' else 1,len(b[48])//4) and self.order(r,563):continue
                self.order(r,560)
        # Saturate close patches first. Route returning builders back to minerals.
        for gas in b[20]:
            if not ready(gas): continue
            need=3-sum(t==gas.tag for t in self.gas_workers.values())
            pool=sorted((w for w in b[45] if w.tag not in self.busy and w.tag not in self.gas_workers),
                        key=lambda w:dist(w,gas))
            for w in pool[:max(0,need)]:
                self.order(w,295,gas)
                self.gas_workers[w.tag]=gas.tag
        load=collections.Counter(w.orders[0].target_unit_tag for w in b[45] if w.orders)
        for w in b[45]:
            if w.tag in self.busy or w.tag in self.ordered:continue
            if w.tag in self.gas_workers:
                if not w.orders:self.order(w,295,self.mine[self.gas_workers[w.tag]])
                continue
            if self.local_min and (not w.orders or self.tc==0):
                patch=min(self.local_min,key=lambda m:dist(w,m)+dist(self.home,m)+8*load[m.tag])
                load[patch.tag]+=1
                self.order(w,295,patch)

    def micro(self):
        self.center=None
        self.combat=False
        if not self.units: return
        b=self.by
        army=self.units
        spear=sorted(army,key=lambda u:dist(u,self.enemy))[:max(5,len(army)//2)]
        anchor=spear[len(spear)//2]
        self.center=xy(anchor)
        enemies=[e for e in self.enemies if e.unit_type not in IGNORE and e.health>0]
        threats=[e for e in enemies if e.unit_type not in WORKERS]
        if not self.pushed and ((self.proxy and len(army)>=(10 if self.race=='Zerg' else 5)) or (b[54] and b[51] and 15 in self.done and len(army)>=18)):
            self.pushed=True
            self.event('move_out',marines=len(b[48]),marauders=len(b[51]),medivacs=len(b[54]))
        goal=self.enemy if self.pushed else self.rally
        if self.race=='Zerg' and self.proxy and self.pushed and self.sec<270:
            goal=(82.,27.) if self.sign>0 else (62.,133.)
        if self.pushed and any(dist(u,self.enemy)<8 for u in army):
            self.at_enemy=True
        if self.at_enemy:
            if self.enemy_buildings:
                goal=closest(self.center,self.enemy_buildings.values())
            else:
                points=[(60,136),(27,97),(117,63),(84,24),(99,138),(45,22),(70,80)]
                if self.sign>0:points=points[::-1]
                goal=points[self.sweep%len(points)]
                if dist(self.center,goal)<9:self.sweep+=1
        local=[e for e in enemies if dist(e,self.home)<22]
        if local and (not self.pushed or dist(self.center,self.home)<42):
            goal=xy(closest(self.home,local))
        wounded=[]
        counts=collections.Counter()
        for u in army:
            typ=u.unit_type
            pool=[e for e in enemies if typ==48 or not e.is_flying]
            nearest=closest(u,pool)
            distance=dist(u,nearest) if nearest is not None else 99
            if u.health<u.health_max:wounded.append(u)
            if distance<10:
                self.combat=True
                stimmed=24 in u.buff_ids or 27 in u.buff_ids
                if distance<7.6 and not stimmed and 15 in self.done and u.health>u.health_max*.58 and self.tc-self.last_stim.get(u.tag,-120)>32:
                    self.order(u,380 if typ==48 else 253)
                    self.last_stim[u.tag]=self.tc
                    self.counters['stim']+=1
                if u.weapon_cooldown>3 and (nearest.unit_type not in WORKERS or distance<2.2):
                    buddies=[f for f in army if u.tag!=f.tag and dist(u,f)<1.6]
                    if self.race=='Zerg' and distance<(5.0 if typ==48 else 5.8) and nearest.unit_type not in WORKERS:
                        x,y=to(u,nearest,-2.1)
                        if buddies:
                            x+=.3*sum(u.pos.x-f.pos.x for f in buddies)
                            y+=.3*sum(u.pos.y-f.pos.y for f in buddies)
                            self.counters['spread_marine' if typ==48 else 'spread_marauder']+=1
                        self.order(u,16,(x,y))
                        self.counters['kite']+=1
                        continue
                    if buddies and dist(u,nearest)<7:
                        # Fan out orthogonally to the attack line while weapons recharge.
                        x,y=xy(u)
                        dx=sum(x-f.pos.x for f in buddies)
                        dy=sum(y-f.pos.y for f in buddies)
                        k=math.hypot(dx,dy) or 1
                        step=1.5 if any(e.unit_type in SPLASH for e in pool) else 1.0
                        tx,ty=to(u,nearest,-1.15 if distance<4.5 else .15)
                        self.order(u,16,(tx+step*dx/k,ty+step*dy/k))
                        self.counters['spread_marine' if typ==48 else 'spread_marauder']+=1
                        continue
                    if distance<3.6:
                        self.order(u,16,to(u,nearest,-2.5))
                        self.counters['kite']+=1
                        continue
                hits=[e for e in pool if dist(u,e)<(5 if typ==48 else 6)+u.radius+e.radius+.12]
                if hits:
                    def prio(e):
                        val=e.health+e.shield-counts[e.tag]
                        return (30 if val<=0 else 0)+max(0,val)/45+dist(u,e)*.2-TARGETS.get(e.unit_type,0)+(5 if e.unit_type in WORKERS else 0)
                    target=min(hits,key=prio)
                    counts[target.tag]+=6 if typ==48 else 12
                    if not u.orders or u.orders[0].target_unit_tag!=target.tag:
                        self.order(u,23,target)
                        self.counters['focus_fire']+=1
                    continue
            if self.pushed and distance>7:
                priority=[e for e in self.buildings if e.unit_type in {60,98,66,24,23,32,99} and dist(u,e)<7]
                if priority:
                    target=min(priority,key=lambda e:e.health+e.shield)
                    if not u.orders or u.orders[0].target_unit_tag!=target.tag:
                        self.order(u,23,target)
                        self.counters['focus_structure']+=1
                    continue
            if not self.pushed and not local and dist(u,goal)<4.5 and not u.orders: continue
            if not u.orders or self.attack_order.get(u.tag)!=goal or u.orders[0].ability_id not in (23,3674):
                self.order(u,23,goal)
                self.attack_order[u.tag]=goal
        healing=set()
        for med in b[54]:
            far=dist(med,self.center)
            if far>16 and med.tag not in self.last_stim:
                self.order(med,2116)
                self.last_stim[med.tag]=self.tc
                self.counters['boost']+=1
            if wounded and med.energy>5:
                patient=closest(med,[u for u in wounded if u.tag not in healing])
                if patient and dist(patient,med)<7:
                    healing.add(patient.tag)
                    if not med.orders or med.orders[0].target_unit_tag!=patient.tag:
                        self.order(med,386,patient)
                        self.counters['heal_orders']+=1
                    continue
            if far>3 and (not med.orders or med.orders[0].target_unit_tag!=anchor.tag):
                self.order(med,16,anchor)
                self.counters['escort']+=1
