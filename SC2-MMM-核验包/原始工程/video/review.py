"""Check frames around every chapter cut and alignment with each PCM sound mix."""
from package import *
from PIL import Image
import numpy as np

def capture(path,n):
    seconds=max(0,float((n-.2)/RATE))
    args=['ffmpeg','-nostdin','-v','error','-ss',f'{seconds:.8f}','-i',path,
          '-an','-frames:v','1','-vf','scale=512:288','-pix_fmt','rgb24','-f','rawvideo','-']
    pixels=command(args,stdout=subprocess.PIPE).stdout
    return Image.frombytes('RGB',(512,288),pixels)

def audio(path,t):
    args=['ffmpeg','-nostdin','-v','error','-ss',f'{t:.9f}','-i',path,
          '-vn','-t','3','-ar','24000','-ac','1','-f','f32le','-']
    return np.frombuffer(command(args,stdout=subprocess.PIPE).stdout,dtype=np.float32)

from scipy.signal import correlate
grid=Image.new('RGB',(1536,864))
allfile=OUT/FILES['all']
if not allfile.exists():allfile=TMP/'package'/FILES['all']
assert allfile.exists()
base=0
checks=[]
for i,r in enumerate(INDEX):
    single=OUT/FILES[r]
    battle={'T':435,'P':168,'Z':218}[r]
    for j,frame_num in enumerate([0,round(battle*RATE),COUNTS[r]-1]):
        original=capture(single,frame_num)
        combined=capture(allfile,base+frame_num)
        assert original.tobytes()==combined.tobytes(),(r,frame_num)
        grid.paste(combined,(512*j,288*i))
    source=audio(SOUND/f'{r}.wav',battle)
    for movie,sec in [(single,battle),(allfile,float(base/RATE)+battle)]:
        actual=audio(movie,sec)
        corr=correlate(actual,source,mode='full',method='fft')/(np.linalg.norm(actual)*np.linalg.norm(source))
        lag=int(np.argmax(corr))-len(source)+1
        checks.append(dict(race=r,file=movie.name,at=sec,correlation=float(corr.max()),lag_samples_24k=lag))
        print(checks[-1],flush=True)
        assert abs(lag)<=5 and corr.max()>.9
    base+=COUNTS[r]
grid.save(TMP/'review.png')
run.save(TMP/'review.json',checks)
