"""Verify timebase and levels on the exact audio files sent for muxing."""
from assets import base,sys
import json
import numpy as np
sys.path.append(r'D:\AI\工作室共用\运行环境\媒体检查\Lib\site-packages')
import soundfile as sf
out={}
for r,n in zip('TPZ',[12692,8338,9344]):
    mix=json.loads((base/f'{r}-mix-events.json').read_text())
    shots=json.loads((base.parent/f'sc2-mmm-video/shoot_{r}.json').read_text())
    triggers={e[0] for e in shots}
    fired=[round(e[0]*22.4) for e in mix if e[1] in ('marine_attacklaunch','marauder_attacklaunch','siegetank_siegeattacklaunch')]
    assert set(fired)<=triggers
    with sf.SoundFile(str(base/f'{r}.wav')) as f:
        assert f.frames==round(n/22.4*48000) and f.samplerate==48000 and f.channels==2
        peaks=[];side=[];rms=[]
        for b in f.blocks(48000,dtype='float32'):
            peaks.append(float(np.abs(b).max()))
            side.append(float(np.abs(b[:,0]-b[:,1]).max()))
            rms.append(float(np.sqrt(np.mean(b**2))))
        assert max(peaks)<.90 and min(side)>0 and min(rms)>0.001
        out[r]=dict(samples=f.frames,rate=f.samplerate,bits=f.subtype,channels=f.channels,
            peak_dbfs=round(float(20*np.log10(max(peaks))),3),quietest_second_dbfs=round(float(20*np.log10(min(rms))),3),
            launch_fx=len(fired),first_combat_loop=min(triggers),first_mixed_combat_loop=min(fired),
            mix_events=len(mix),time_error_us=round(1e6*(f.frames/f.samplerate-n/22.4),3))
print(out)
(base/'audio-verified.json').write_text(json.dumps(out,indent=2))
