"""Include the replay's loop zero before the stepped loop-one capture."""
from source import *
from hud import draw
from PIL import Image
with run.local_game() as c:
    for r in 'PZT':
        total=start(c,r)
        camera(c,115.,24.5,31.)
        f=frame(c,0)
        assert f.game_loop==0
        image=draw(f,r,0,total)
        Image.fromarray(image[:,:,::-1]).save(TMP/f'{r}-00000.png')
        print(r,f.game_loop,'loop zero',flush=True)
        c.call('leave_game')
