from source import *
from shots import focus
from hud import draw
import socket,threading,queue,traceback
from PIL import Image

def render(c,r):
    total=start(c,r)
    path=focus(r,total)
    out=TMP/f'{r}-raw.mp4'
    assert not out.exists(),out
    t0=time.perf_counter()
    sock=c.ws.sock
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,4*1024*1024)
    buf=c.ws.frame_buffer
    def recvn(n):
        stream=bytearray(n)
        part=memoryview(stream)
        while len(part):
            count=sock.recv_into(part)
            if not count:raise EOFError
            part=part[count:]
        return bytes(stream)
    assert not buf.recv_buffer
    buf.recv_strict=recvn
    args=['ffmpeg','-hide_banner','-loglevel','error','-n','-f','rawvideo','-pix_fmt','bgr24',
        '-video_size','1920x1080','-framerate','112/5','-i','pipe:0','-an',
        '-vf','scale=out_color_matrix=bt709:out_range=tv:flags=fast_bilinear,format=yuv420p',
        '-c:v','h264_nvenc','-preset','p4','-tune','hq','-rc','vbr','-cq','19','-b:v','8M',
        '-maxrate','16M','-bufsize','24M','-g','112','-bf','2','-profile:v','high',
        '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
        '-video_track_timescale','22400','-movflags','+faststart',str(out)]
    enc=subprocess.Popen(args,stdin=subprocess.PIPE,bufsize=0)
    q=queue.Queue(6)
    def writer():
        try:
            while True:
                image=q.get()
                if image is None:return
                data=memoryview(image).cast('B')
                while data:data=data[enc.stdin.write(data):]
        finally:enc.stdin.close()
    worker=threading.Thread(target=writer,daemon=True)
    worker.start()
    def push(x):
        while worker.is_alive():
            try:q.put(x,timeout=1);return
            except queue.Full:continue
        raise RuntimeError(('encoder stopped',enc.poll()))
    targets={1,320,860,1300,2112,2500,3200,3770,4900,5600,7400,total//2,total-16,total}
    def progress(n):
        elapsed=time.perf_counter()-t0
        report=dict(race=r,loops=n,total=total,elapsed=round(elapsed,3),fps=round(n/elapsed,2),
            remaining_seconds=round((total-n)*elapsed/n,1),filename=str(out))
        print(report,flush=True)
        run.save(TMP/(r+'-progress.json'),report)
    with (TMP/f'{r}-camera.csv').open('w',encoding='utf8',buffering=1) as fp:
        print('loop,x,y,distance',file=fp)
        try:
            for n in range(1,total+1):
                x,y,z=path[n]
                try:
                    camera(c,x,y,z)
                    f=frame(c,1)
                except RuntimeError as exc:
                    # Replay duration can include up to one final bot step after victory.
                    if 'Game has already ended' in str(exc) and total-n<8:
                        print('Reached the replay end at',n-1,'of',total)
                        break
                    raise
                assert f.game_loop==n,(n,f.game_loop)
                image=draw(f,r,n,total)
                push(image)
                print(f'{n},{x:.3f},{y:.3f},{z:.2f}',file=fp)
                if n in targets:
                    Image.fromarray(image[:,:,::-1]).resize((1152,648)).save(TMP/f'{r}-{n:05}.png')
                if n==1 or n%224==0:progress(n)
        finally:
            push(None)
            worker.join()
            assert enc.wait(timeout=90)==0
    progress(f.game_loop)

if __name__=='__main__':
    with run.local_game() as client:
        render(client,sys.argv[1])
