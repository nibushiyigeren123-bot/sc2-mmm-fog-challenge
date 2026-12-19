"""Measure weapon-cooldown rises from a separate read-only SC2 replay observer."""
from source import *
def collect(c,r):
    dest=TMP/f'shoot_{r}.json'
    assert not dest.exists()
    total=start(c,r,width=0)
    marks=[]
    previous={}
    t=time.perf_counter()
    step=1
    prev_frame=-1
    n=0
    while True:
        try:
            f=frame(c,min(n-prev_frame,n))
        except RuntimeError as exc:
            if 'Game has already ended' in str(exc) and total-prev_frame<=8:
                print('Last available loop',prev_frame,'replay count',total,flush=True)
                (TMP/f'shoot_{r}.progress').write_text(json.dumps(dict(loop=prev_frame,total=total,elapsed=time.perf_counter()-t,stride=step,finished=True)))
                break
            raise
        assert f.game_loop==n
        previous_frame={}
        for u in f.raw_data.units:
            if u.owner not in (1,2):continue
            if u.weapon_cooldown>0:
                previous_frame[u.tag]=u.weapon_cooldown
                if u.weapon_cooldown>previous.get(u.tag,0)+.01:
                    marks.append([n,u.owner,u.unit_type,u.tag,round(u.pos.x,3),round(u.pos.y,3),round(u.weapon_cooldown,3)])
        previous=previous_frame
        if n and (n%560==0 or n==total):
            elapsed=time.perf_counter()-t
            print(r,n,total,len(marks),round(elapsed,2),round(n/elapsed,2),flush=True)
            if n==560 and n/elapsed<98:
                step=2
                print('Using two-loop steps for the remaining samples',flush=True)
            (TMP/f'shoot_{r}.progress').write_text(json.dumps(dict(loop=n,total=total,elapsed=elapsed,stride=step)))
        if n==total:break
        prev_frame=n
        n=min(n+step,total)
    draft=dest.with_suffix('.partial')
    draft.write_text(json.dumps(marks,separators=(',',':')))
    draft.rename(dest)
    print('saved',dest,'events',len(marks),'example',marks[:2],flush=True)
    c.call('leave_game')

if __name__=='__main__':
    with run.local_game() as c:
        for r in sys.argv[1:] or ['P','Z','T']:
            collect(c,r)
