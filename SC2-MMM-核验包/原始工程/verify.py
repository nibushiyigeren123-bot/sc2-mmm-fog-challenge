"""Verify the archived SC2 challenge using the engine's saved response protobufs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from s2clientprotocol import sc2api_pb2 as s, common_pb2 as c

root=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
folders={d.name.split('-')[1]:d for d in sorted((root/'runs').glob('20261219-19*')) if d.is_dir() and d.name.split('-')[1]<='195234'}
sources={'194724':'194542','195006':'194911'}
assert len(folders)==15
total=Counter()
qualified=set()
map_hash=sha(root/'maps/BelShirVestigeLE.SC2Map')
for clock,d in folders.items():
    r=json.loads((d/'summary.json').read_text('utf-8'))
    bot=folders[sources.get(clock,clock)]/'mmm.py'
    assert bot.is_file() and map_hash==r['map_sha256']
    rp=d/r['replay']
    assert sha(rp)==r['replay_sha256']
    assert not r['create']['disable_fog'] and not r['create']['realtime']
    assert r['events'][0]['scvs']==12 and r['events'][0]['minerals']==50
    game=s.ResponseGameInfo.FromString((d/'game_info.pb').read_bytes())
    replay=s.ResponseReplayInfo.FromString((d/'replay_info.pb').read_bytes())
    a,b=replay.player_info
    assert game.map_name==replay.map_name=="Bel'Shir Vestige LE (Void)"
    assert replay.base_build==98745 and a.player_info.race_actual==c.Terran
    assert b.player_info.type==s.Computer and b.player_info.ai_build==s.RandomBuild
    assert b.player_info.difficulty==game.player_info[1].difficulty==s.CheatInsane
    race=c.Race.Name(b.player_info.race_actual)
    assert race==r['create']['player_setup'][1]['race']
    result=r['result']
    total[result]+=1
    heal=None
    counts=[r['born'].get(k,0) for k in ('MARINE','MARAUDER','MEDIVAC')]
    if result=='Unfinished':
        assert clock=='194424' and 'TECHLAB' in r['error']
    else:
        final=s.ResponseObservation.FromString((d/'final.pb').read_bytes())
        assert final.observation.game_loop==replay.game_duration_loops
        assert {p.player_id:p.result for p in final.player_result}=={1:a.player_result.result,2:b.player_result.result}
        assert result==s.Result.Name(a.player_result.result)
        heal=round(final.observation.score.score_details.total_healed.life,2)
        if result=='Victory' and all(counts) and heal>0 and r['actions']['spread_marine']>0:
            qualified.add(race)
    print(clock,race,result,counts,heal,sha(bot)[:10])
assert total=={'Victory':6,'Defeat':8,'Unfinished':1}
assert qualified=={'Terran','Protoss','Zerg'}
print('PASS',total,sorted(qualified))
