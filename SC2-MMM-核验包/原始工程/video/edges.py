"""Add native loop 0. Preserve the engine's final image over fractional-step release padding."""
from package import *
from PIL import Image
import numpy as np

def main(r):
    raw=TMP/f'{r}-raw.mp4'
    full=TMP/f'{r}-full.mp4'
    first=TMP/f'{r}-00000.png'
    opening=TMP/f'{r}-opening.mp4'
    count=int(probe(raw)['streams'][0]['nb_frames'])
    observed=count
    hold=COUNTS[r]-count-1
    assert -1<=hold<8,(r,count,hold)
    if hold==-1:
        # Stepped observer includes the duration endpoint (outside the last presentation interval).
        count-=1
        hold=0
    sample=np.array(Image.open(TMP/f'{r}-00001.png'),dtype=np.float32)
    zero=np.array(Image.open(first).resize((1152,648)),dtype=np.float32)
    mad=np.mean(abs(sample-zero))
    assert mad<12,mad
    encode=['-an','-c:v','h264_nvenc','-preset','p4','-tune','hq','-rc','vbr','-cq','19',
      '-b:v','8M','-maxrate','16M','-bufsize','24M','-g','112','-bf','2','-profile:v','high',
      '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-video_track_timescale','22400']
    ff=['ffmpeg','-v','error','-nostdin','-y']
    command(ff+['-framerate','112/5','-i',first,'-frames:v','1',
             '-vf','scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p']+encode+[opening])
    runs=[(opening,1),(raw,count)]
    if observed>count:
        # The available terminal frame is a state at exactly the end timestamp.
        # Clip the last GOP on presentation order, preserving all preceding packets.
        cut=(count//112)*112
        main_part=TMP/f'{r}-main.mp4'
        last_part=TMP/f'{r}-last.mp4'
        command(ff+['-i',raw,'-map','0:v:0','-c:v','copy','-frames:v',str(cut),
                    '-video_track_timescale','22400',main_part])
        command(ff+['-ss',f'{float(cut/RATE):.9f}','-i',raw,
                    '-frames:v',str(count-cut)]+encode+[last_part])
        runs=[(opening,1),(main_part,cut),(last_part,count-cut)]
    if hold:
        last=TMP/f'{r}-tail.mp4'
        command(ff+['-ss',f'{float((count-1.25)/RATE):.8f}','-i',raw,'-vf',f'tpad=stop_mode=clone:stop={hold}',
              '-frames:v',str(hold)]+encode+[last])
        runs.append((last,hold))
    listing=TMP/f'{r}-edges.ffconcat'
    listing.write_text('ffconcat version 1.0\n'+''.join(
        f"file '{path.as_posix()}'\nduration {float(n/RATE):.9f}\n" for path,n in runs),'utf8')
    command(ff+['-f','concat','-auto_convert','0','-safe','0','-i',listing,'-map','0:v','-c:v','copy',
          '-frames:v',str(COUNTS[r]),'-video_track_timescale','22400','-movie_timescale','336000',full])
    report=dict(zero=str(first),stepped=count,observed=observed,hold=hold,opening_mad=float(mad),total=COUNTS[r])
    print(report,flush=True)
    run.save(TMP/f'{r}-edges.json',report)
    run.save(TMP/f'{r}-raw-checked.json',check(r,audit_source(r),final=False))

for race in sys.argv[1:]:main(race)
