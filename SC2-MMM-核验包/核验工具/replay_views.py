"""Replay-only visibility comparison. Uses no creation, player commands or debug requests."""
import os, sys, json, argparse, tempfile, hashlib
from collections import Counter
from pathlib import Path
from PIL import Image
from sc2.ids.unit_typeid import UnitTypeId as Unit
from s2clientprotocol import sc2api_pb2 as s,raw_pb2 as raw

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'原始工程'
sys.path.insert(0,str(SRC))
import run
SPOTS={'T':('194934',3808,(39,130)), 'P':('195204',4039,(40,130)), 'Z':('195234',4928,(64,123))}
def label(n):
    try: return Unit(n).name
    except ValueError: return str(n)

def examine(c,r,player,dest):
    clock,battle,center=SPOTS[r]
    source=next((SRC/'runs').glob('20261219-'+clock+'-*'))
    folder=dest/r/('P1' if player==1 else 'Observer')
    folder.mkdir(parents=True,exist_ok=False)
    meta=json.loads((source/'summary.json').read_text('utf8'))
    original=s.ResponseObservation.FromString((source/'final.pb').read_bytes()).observation
    original_grid=original.raw_data.map_state.visibility.data
    replay=source/meta['replay']
    assert run.sha(replay)==meta['replay_sha256'] and run.sha(run.MAP)==run.MAP_SHA
    opt=s.InterfaceOptions(raw=True,score=True,show_cloaked=False,show_burrowed_shadows=False)
    opt.render.resolution.x,opt.render.resolution.y=800,450
    opt.render.minimap_resolution.x,opt.render.minimap_resolution.y=144,144
    req=s.RequestStartReplay(replay_data=replay.read_bytes(),map_data=run.MAP.read_bytes(),
                            observed_player_id=player,disable_fog=False,realtime=False,options=opt)
    c.call('start_replay',req)
    log={x['loop']:x for x in map(json.loads,(source/'timeline.jsonl').read_text('utf8').splitlines())}
    end=original.game_loop
    data=dict(race=r,source=replay.name,sha256=run.sha(replay),observed_player_id=player,
              disable_fog=req.disable_fog,version=run.js(c.version),opening=meta['events'][0],
              battle_loop=battle,recorded_end_loop=end,records=[])
    previous=0
    for n in sorted(set(log)|{end}):
        point=center if n==battle else tuple(meta['events'][0]['enemy_start'])
        if n in (0,battle):
            camera=s.RequestObserverAction()
            move=camera.actions.add().camera_move
            move.world_pos.x,move.world_pos.y=point
            move.distance=32
            c.call('obs_action',camera)
        try:
            if n>previous:c.call('step',s.RequestStep(count=n-previous))
            f=c.call('observation',s.RequestObservation(disable_fog=False))
        except RuntimeError as error:
            if n==end and 'already ended' in str(error):
                data['end_note']=str(error)
                break
            raise
        obs=f.observation
        assert obs.game_loop==n
        previous=n
        grid=obs.raw_data.map_state.visibility
        visible=dict(Counter(label(u.unit_type) for u in obs.raw_data.units
                           if u.owner==2 and u.display_type==raw.Visible))
        item=dict(loop=n,seconds=round(n/22.4,3),player_id=obs.player_common.player_id,
              visible=visible,count=sum(visible.values()),grid_size=[grid.size.x,grid.size.y],
              grid_counts=dict(Counter(grid.data)),grid_sha256=hashlib.sha256(grid.data).hexdigest())
        if n in log:
            item['live_visible']=log[n]['visible']
            item['same_as_live']=visible==log[n]['visible']
        if n==end:item['same_grid_as_live_final']=grid.data==original_grid
        if n in (0,battle,end):
            stem='opening' if n==0 else 'battle' if n==battle else 'end'
            (folder/(stem+'.pb')).write_bytes(f.SerializeToString())
            (folder/(stem+'.visibility.bin')).write_bytes(grid.data)
            if n!=end:
                item['camera']=[*point,32]
                im=obs.render_data.map
                assert im.bits_per_pixel==24
                Image.frombytes('RGB',(im.size.x,im.size.y),im.data,'raw','BGR').save(folder/(stem+'.png'))
            print(r,player,stem,item,flush=True)
        data['records'].append(item)
    data['matching_samples']=sum(z.get('same_as_live',False) for z in data['records'])
    data['logged_samples']=len(log)
    print(r,player,data['matching_samples'],len(log),flush=True)
    run.save(folder/'observations.json',data)
    c.call('leave_game')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sc2',type=Path,default=run.ROOT)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--races',choices=tuple(SPOTS),nargs='+',default=list(SPOTS))
    p.add_argument('--perspectives',type=int,choices=(0,1),nargs='+',default=[1,0])
    a=p.parse_args()
    run.ROOT=a.sc2.resolve()
    run.TMP=Path(tempfile.gettempdir())/'SC2-replay-verification'
    with run.local_game() as c:
        for r in a.races:
            for player in a.perspectives:examine(c,r,player,a.out)

if __name__=='__main__':main()
