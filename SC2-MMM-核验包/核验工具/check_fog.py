"""Cross-check live final observations, visibility maps and historical samples.

Default operation is read only. Pass --views to check a fresh replay_views.py run.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from PIL import Image
from sc2.ids.unit_typeid import UnitTypeId
from s2clientprotocol import sc2api_pb2 as sc, raw_pb2 as raw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / '原始工程'
WINS = {'T': '194934', 'P': '195204', 'Z': '195234'}

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def observation(path):
    return sc.ResponseObservation.FromString(path.read_bytes()).observation

def label(n):
    try:
        return UnitTypeId(n).name
    except ValueError:
        return str(n)

def grid(obs):
    v = obs.raw_data.map_state.visibility
    assert (v.size.x, v.size.y, v.bits_per_pixel) == (144, 160, 8)
    assert len(v.data) == 23040 and set(v.data) <= {0, 1, 2}
    return v.data

def plot(b):
    im = Image.frombytes('P', (144,160), b)
    im.putpalette(bytes.fromhex('142333 55718d ffc658'))
    return im.convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize(
        (432,480), Image.Resampling.NEAREST)

def check_side(path, side, live, final, timeline):
    d = read(path/'observations.json')
    assert d['sha256'] == live['replay_sha256'] and d['source'] == live['replay']
    assert d['observed_player_id'] == side and d['disable_fog'] is False
    rows = {r['loop']:r for r in d['records']}
    assert len(rows) == len(d['records'])
    assert set(rows) == set(timeline) | {final.game_loop}
    n = 0
    for loop, old in timeline.items():
        x = rows[loop]
        assert x['player_id'] == side and x['live_visible'] == old
        same = x['visible'] == old
        assert x['same_as_live'] == same and sum(x['visible'].values()) == x['count']
        n += int(same)
    assert n == d['matching_samples'] and len(timeline) == d['logged_samples']
    cameras = []
    for stem, loop in [('opening',0), ('battle',d['battle_loop']), ('end',final.game_loop)]:
        x = rows[loop]
        obs = observation(path/(stem+'.pb'))
        assert obs.player_common.player_id == side and obs.game_loop == loop
        g = grid(obs)
        assert g == (path/(stem+'.visibility.bin')).read_bytes()
        assert hashlib.sha256(g).hexdigest() == x['grid_sha256']
        assert {str(k): v for k, v in Counter(g).items()} == x['grid_counts']
        visible = Counter(label(u.unit_type) for u in obs.raw_data.units
                          if u.owner == 2 and u.display_type == raw.Visible)
        assert dict(visible) == x['visible']
        if stem == 'end':
            assert (g == grid(final)) == x['same_grid_as_live_final'] == bool(side)
        else:
            img = obs.render_data.map
            rgb = Image.frombytes('RGB', (img.size.x,img.size.y), img.data,'raw','BGR')
            with Image.open(path/(stem+'.png')) as check:
                assert check.size == rgb.size and check.convert('RGB').tobytes() == rgb.tobytes()
            cameras.append((loop, x['camera']))
    return n, cameras

def main():
    if not __debug__:
        raise RuntimeError('Disable Python -O to enable checks')
    p = argparse.ArgumentParser()
    p.add_argument('--views', type=Path, default=ROOT/'事后复验')
    p.add_argument('--write-maps', action='store_true', help='regenerate final visibility plots')
    a = p.parse_args()
    runs = {d.name.split('-')[1]: d for d in (SRC/'runs').glob('20261219-*') if d.is_dir()}
    assert len(runs) == 15
    finished = 0
    for key, path in sorted(runs.items()):
        live = read(path/'summary.json')
        assert live['create']['disable_fog'] is False and live['create']['realtime'] is False
        assert live['game_info']['player'] == 1
        if not (path/'final.pb').exists():
            assert key == '194424' and live['result'] == 'Unfinished'
            continue
        obs = observation(path/'final.pb')
        b = grid(obs)
        assert obs.player_common.player_id == 1 and {0,1} <= set(b)
        finished += 1
        print(key, 'P1', obs.game_loop, dict(sorted(Counter(b).items())))
    assert finished == 14
    totals = Counter()
    for race, key in WINS.items():
        path = runs[key]
        live = read(path/'summary.json')
        obs = observation(path/'final.pb')
        b = grid(obs)
        assert b[25*144+114] == 2
        image = ROOT/'证据摘要'/(race+'.png')
        if a.write_maps:
            image.parent.mkdir(exist_ok=True)
            plot(b).save(image)
        with Image.open(image) as saved:
            assert plot(b).tobytes() == saved.convert('RGB').tobytes()
        rows = (path/'timeline.jsonl').read_text('utf-8').splitlines()
        timeline = {r['loop']:r['visible'] for r in map(json.loads,rows)}
        assert len(rows) == len(timeline) and timeline[0] == {}
        counts = []
        cameras = []
        for side, name in [(1,'P1'),(0,'Observer')]:
            n, camera = check_side(a.views/race/name, side, live, obs, timeline)
            cameras.append(camera)
            counts.append(n)
            totals[name] += n
        assert cameras[0] == cameras[1] and counts == [len(rows),0]
        totals['samples'] += len(rows)
        print(key, 'P1', counts[0], 'Observer', counts[1], 'samples', len(rows), 'end grid identical',len(b))
    assert totals['samples'] == totals['P1'] == 137 and totals['Observer'] == 0
    print('PASS 14 live grids, P1 137/137, observer 0/137, 3 x 23040 exact end bytes')

if __name__ == '__main__':
    main()
