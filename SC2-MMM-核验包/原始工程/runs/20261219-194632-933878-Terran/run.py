"""Play a local 1v1 over the retail client's loopback API. No keyboard, mouse or UI."""
import argparse
import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import time
import traceback

import psutil
import websocket
from google.protobuf.json_format import MessageToDict
from s2clientprotocol import common_pb2 as common, sc2api_pb2 as s, error_pb2 as errors

HERE = Path(__file__).resolve().parent
ROOT = Path(r'G:\game\blizzard\StarCraft II')
TMP = Path(r'E:\cladue缓存\sc2-mmm')
MAP = HERE / 'maps/BelShirVestigeLE.SC2Map'
MAP_SHA = '9cb078a287c76c0b55e3bc137b0e4590415231367d7c5724ab1bfd24a06a1d1e'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def js(message):
    return MessageToDict(message, preserving_proto_field_name=True)

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def stamp():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')

class Client:
    def __init__(self, ws):
        self.ws, self.seq = ws, 0

    def call(self, name, data=None):
        self.seq += 1
        req = s.Request(id=self.seq)
        if data is None:
            getattr(req, name).SetInParent()
        else:
            getattr(req, name).CopyFrom(data)
        self.ws.send_binary(req.SerializeToString())
        response = s.Response.FromString(self.ws.recv())
        if response.id != self.seq or response.WhichOneof('response') != name or response.error:
            raise RuntimeError((name, response.status, list(response.error)))
        result = getattr(response, name)
        if 'error' in result.DESCRIPTOR.fields_by_name and result.HasField('error'):
            raise RuntimeError(js(result))
        return result

@contextlib.contextmanager
def local_game():
    temp = TMP / stamp()
    temp.mkdir(parents=True)
    executable = ROOT / 'Versions/Base98745/SC2_x64.exe'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    proc = subprocess.Popen([str(executable), '-listen','127.0.0.1','-port',str(port),
        '-dataDir',str(ROOT)+'/', '-tempDir',str(temp)+'/', '-displayMode','0',
        '-windowwidth','640','-windowheight','480','-windowx','-2048','-windowy','-2048'],
        cwd=ROOT/'Support64', startupinfo=info, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('SC2_x64', proc.pid, port, temp, flush=True)
    client = None
    try:
        handle = psutil.Process(proc.pid)
        for _ in range(200):
            if proc.poll() is not None:
                raise RuntimeError(('SC2 quit during start', proc.returncode))
            if any(c.laddr == ('127.0.0.1', port) and c.status == 'LISTEN'
                   for c in handle.net_connections(kind='tcp')):
                break
            time.sleep(.25)
        else:
            raise TimeoutError('No SC2API listener on the newly started client')
        ws = websocket.create_connection(f'ws://127.0.0.1:{port}/sc2api', timeout=100,
                   http_no_proxy=['127.0.0.1'], enable_multithread=False)
        client = Client(ws)
        client.version = client.call('ping')
        assert client.version.base_build == 98745
        print(js(client.version), flush=True)
        yield client
    finally:
        if client:
            with contextlib.suppress(Exception):
                client.ws.settimeout(5)
                client.call('quit')
            client.ws.close()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)

def play(c, race, step, seed, profile):
    from mmm import Bio
    assert sha(MAP) == MAP_SHA
    path = HERE/'runs'/(stamp()+'-'+race)
    path.mkdir(parents=True)
    for filename in ('mmm.py', 'run.py'):
        shutil.copyfile(HERE/filename, path/filename)
    replay = path/(path.name+'.SC2Replay')
    create = s.RequestCreateGame(realtime=False, disable_fog=False, random_seed=seed)
    create.local_map.map_path = str(MAP)
    create.player_setup.add(type=s.Participant)
    create.player_setup.add(type=s.Computer, race=common.Race.Value(race),
                            difficulty=s.CheatInsane, ai_build=s.RandomBuild)
    join = s.RequestJoinGame(race=common.Terran, player_name='Astra MMM',
                options=s.InterfaceOptions(raw=True, score=True, show_cloaked=False,
                         show_burrowed_shadows=False, raw_affects_selection=False))
    summary = dict(client=js(c.version), map_sha256=sha(MAP), create=js(create),
                   join=js(join), profile=profile, game_step=step, result='Unfinished')
    save(path/'summary.json', summary)
    print('Opening', path, seed, profile, flush=True)
    c.call('create_game',create)
    player = c.call('join_game',join).player_id
    info = c.call('game_info')
    (path/'game_info.pb').write_bytes(info.SerializeToString())
    summary['game_info']=dict(map=info.map_name, mods=list(info.mod_names),
                              players=[js(p) for p in info.player_info], player=player)
    print(summary['game_info'],flush=True)
    save(path/'summary.json',summary)
    started = time.monotonic()
    try:
        assert player == 1 and info.player_info[1].difficulty == s.CheatInsane
        data = c.call('data',s.RequestData(unit_type_id=True,ability_id=True,upgrade_id=True))
        bot = Bio(c, info, data, path, profile, race)
        with (path/'timeline.jsonl').open('w',encoding='utf-8',buffering=1) as log:
            bot.log=log
            while True:
                frame = c.call('observation')
                if frame.player_result:
                    summary.update(player_result=[js(pr) for pr in frame.player_result],
                        result=next(s.Result.Name(pr.result) for pr in frame.player_result
                                    if pr.player_id==player))
                    (path/'final.pb').write_bytes(frame.SerializeToString())
                    break
                if frame.observation.game_loop >= 22.4*60*36:
                    summary['result']='TimeLimit'
                    break
                orders = bot.step(frame)
                if orders.actions:
                    result = c.call('action',orders)
                    for a, r in zip(orders.actions,result.result):
                        if r != errors.Success:
                            bot.failed(a.action_raw.unit_command.ability_id,errors.ActionResult.Name(r))
                stride = step if bot.combat else max(8, step)
                c.call('step',s.RequestStep(count=stride))
    except Exception:
        summary['error']=traceback.format_exc()
        raise
    finally:
        summary['elapsed_real_seconds']=round(time.monotonic()-started,2)
        if 'bot' in locals():
            summary.update(bot.report())
        save(path/'summary.json',summary)
        replay.write_bytes(c.call('save_replay').data)
        summary['replay']=replay.name
        summary['replay_sha256']=sha(replay)
        save(path/'summary.json',summary)
        print('Result', race, summary['result'], 'replay', replay.name, 'size', replay.stat().st_size, flush=True)
        c.call('leave_game')
        try:
            ri=c.call('replay_info',s.RequestReplayInfo(replay_path=str(replay),download_data=False))
            (path/'replay_info.pb').write_bytes(ri.SerializeToString())
            summary['replay_info']=js(ri)
            print('Replay verification',ri.map_name,ri.game_duration_loops,[js(p) for p in ri.player_info],flush=True)
        except Exception as exc:
            summary['replay_info_error']=str(exc)
        save(path/'summary.json',summary)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('races', nargs='+', choices=['Protoss','Zerg','Terran'])
    p.add_argument('--step',type=int,default=4)
    p.add_argument('--profile',default='stim')
    p.add_argument('--seed',type=int)
    args=p.parse_args()
    with local_game() as client:
        for race in args.races:
            play(client,race,args.step,args.seed or secrets.randbits(31),args.profile)
