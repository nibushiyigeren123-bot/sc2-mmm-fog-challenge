"""Read the MPQ files themselves, without any SC2 API observations or match summaries."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import mpyq
import s2protocol

# Load the version-specific reader directly so this works without the old imp module.
sys.path.insert(0, str(Path(s2protocol.__file__).parent/'versions'))
import protocol98745 as proto
ROOT = Path(__file__).resolve().parents[1]

def parse(path):
    mpq = mpyq.MPQArchive(str(path))
    meta = json.loads(mpq.read_file('replay.gamemetadata.json'))
    assert meta['BaseBuild'] == 'Base98745'
    details = proto.decode_replay_details(mpq.read_file('replay.details'))
    sync = proto.decode_replay_initdata(mpq.read_file('replay.initData'))['m_syncLobbyState']
    game = sync['m_gameDescription']
    flags = game['m_gameOptions']
    players = [{k: p[k].decode() if isinstance(p[k],bytes) else p[k]
                for k in ('m_name','m_race','m_handicap','m_result','m_observe')}
               for p in details['m_playerList']]
    units = Counter()
    for event in proto.decode_replay_tracker_events(mpq.read_file('replay.tracker.events')):
        if event['_event'].endswith('.SUnitBornEvent') and event['m_controlPlayerId'] == 1:
            units[event['m_unitTypeName'].decode()] += 1
    return {
        'file': path.name, 'sha256': sha256(path.read_bytes()).hexdigest(),
        'GameVersion': meta['GameVersion'], 'Title': meta['Title'], 'MapName': meta['MapName'],
        'm_isRealtimeMode': game['m_isRealtimeMode'], 'm_fog': flags['m_fog'],
        'm_clientDebugFlags': flags['m_clientDebugFlags'],
        'attributes_bytes': len(mpq.read_file('replay.attributes.events') or b''),
        'details_players': players, 'tracker_P1_UnitBorn': dict(sorted(units.items())),
    }

def main():
    if not __debug__:
        raise RuntimeError('Disable Python -O to enable checks')
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true', help='regenerate the JSON summary')
    args = parser.parse_args()
    records = [parse(path) for path in sorted((ROOT/'原始工程/runs').glob('*/*.SC2Replay'))]
    assert len(records) == 15
    for item in records:
        counts = [item['tracker_P1_UnitBorn'].get(k,0) for k in ('Marine','Marauder','Medivac')]
        print(item['file'][9:15], 'm_fog', item['m_fog'], 'MMM', counts)
    out = ROOT/'证据摘要/录像字段.json'
    if args.write:
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    assert records == json.loads(out.read_text('utf-8'))
    print('PASS 15 original SC2Replay files decoded independently')

if __name__ == '__main__':
    main()
