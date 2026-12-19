"""Pass 1. Cache spatial samples from the observer to plan shots."""
from source import *
import collections
def track(c,r):
    total=start(c,r,width=0)
    samples=[]
    prev=0
    started=time.perf_counter()
    for n in [*range(0,total,8),total]:
        f=frame(c,n-prev)
        prev=n
        if not n:print(collections.Counter((u.owner,u.unit_type) for u in f.raw_data.units))
        rows=[(u.owner,u.unit_type,u.tag,round(u.pos.x,2),round(u.pos.y,2),
               round(u.health+u.shield,1),int(u.weapon_cooldown),round(u.build_progress,3))
              for u in f.raw_data.units if u.owner in (1,2)]
        if rows:samples.append((f.game_loop,rows))
    print('track',r,len(samples),samples[-1][0],time.perf_counter()-started,flush=True)
    (TMP/f'track_{r}.json').write_text(json.dumps(samples,separators=(',',':')))
    c.call('leave_game')
with run.local_game() as c:
    for r in sys.argv[1:] or list(INDEX):
        track(c,r)
