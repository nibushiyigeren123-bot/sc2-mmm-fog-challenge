"""Read only the three selected local replay files using the game's observer API."""
from pathlib import Path
import sys,subprocess,time,os,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import run
from s2clientprotocol import sc2api_pb2 as s
TMP=run.TMP=Path(r'E:\cladue缓存\sc2-mmm-video')
OUT=ROOT/'视频导出'
INDEX={'T':'194934','P':'195204','Z':'195234'}

def folder(r):
    return next((ROOT/'runs').glob('20261219-'+INDEX[r]+'-*'))

def metadata(r):
    return json.loads((folder(r)/'summary.json').read_text('utf8'))

def start(c,r,width=1920,height=1080,mini=240,player=0):
    meta=metadata(r)
    replay=folder(r)/meta['replay']
    assert run.sha(replay)==meta['replay_sha256'] and run.sha(run.MAP)==run.MAP_SHA
    opt=s.InterfaceOptions(raw=True,score=True)
    if width:
        opt.render.resolution.x=width
        opt.render.resolution.y=height
        opt.render.minimap_resolution.x=mini
        opt.render.minimap_resolution.y=mini
    req=s.RequestStartReplay(replay_data=replay.read_bytes(),map_data=run.MAP.read_bytes(),
                         observed_player_id=player,realtime=False,options=opt)
    c.call('start_replay',req)
    print('started',r,c.call('game_info').map_name,flush=True)
    return meta['replay_info']['game_duration_loops']

def camera(c,x,y,zoom=32):
    req=s.RequestObserverAction()
    move=req.actions.add().camera_move
    move.world_pos.x,move.world_pos.y=x,y
    if zoom:move.distance=zoom
    return c.call('obs_action',req)

def frame(c,n):
    if n:c.call('step',s.RequestStep(count=n))
    return c.call('observation').observation

def save(im,tag):
    x,y=im.size.x,im.size.y
    print(tag,x,y,im.bits_per_pixel,len(im.data))
    if not x: return
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
                    '-video_size',f'{x}x{y}','-i','pipe:','-vframes','1',str(TMP/(tag+'.png'))],
                    input=im.data,check=True)

if __name__=='__main__':
    r='P'
    with run.local_game() as c:
        start(c,r)
        f=frame(c,0)
        print('first',f.game_loop,f.raw_data.player.camera,len(f.raw_data.units),flush=True)
        print('move',camera(c,114,26,32))
        f=frame(c,4)
        save(f.render_data.map,'opening')
        save(f.render_data.minimap,'mini')
        print('center',f.game_loop,f.raw_data.player.camera)
        print('move',camera(c,42,129,32))
        f=frame(c,3900)
        save(f.render_data.map,'battle')
        print('center',f.game_loop,f.raw_data.player.camera,flush=True)
        t=time.perf_counter()
        for i in range(100):
            camera(c,42-i*.04,129,36)
            f=frame(c,1)
        print('FPS',100/(time.perf_counter()-t),'end',f.game_loop,f.raw_data.player.camera,flush=True)
        save(f.render_data.map,'battle2')
