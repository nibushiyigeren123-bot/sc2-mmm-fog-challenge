import sys,collections,json,math,random
from assets import *
deps=base.parent/'sc2-mmm-qc/deps'
sys.path.extend([str(deps),str(deps/'s2protocol/versions'),str(Path(__file__).resolve().parent.parent)])
import mpyq,protocol98745 as proto
from shots import focus
from source import folder,metadata,TMP
def tracker(r):
 p=folder(r)/metadata(r)['replay']
 return list(proto.decode_replay_tracker_events(mpyq.MPQArchive(str(p)).read_file('replay.tracker.events')))
if __name__=='__main__':
 events=tracker('P')
 for event in set(e['_event'] for e in events):
  print(next(e for e in events if e['_event']==event and e['_gameloop']>0) if 'Unit' in event and any(e['_event']==event and e['_gameloop']>0 for e in events) else event)
 print([e for e in events if 'UnitDied' in e['_event']][-2:])
 print(json.loads((TMP/'track_P.json').read_text())[0][1][:3])
