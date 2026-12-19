"""Stream-copy SC2 observer renders into three files and a chaptered compilation."""
from source import *
import hashlib
import csv
import argparse
from fractions import Fraction

FILES={'T':'01_对人族_TvT.mp4','P':'02_对神族_TvP.mp4','Z':'03_对虫族_TvZ.mp4',
       'all':'04_三族连播_TvT-TvP-TvZ.mp4'}
TITLE={'T':'人族 · TvT','P':'神族 · TvP','Z':'虫族 · TvZ','all':'人族、神族、虫族 · 三族连播'}
COUNTS={r:metadata(r)['replay_info']['game_duration_loops'] for r in INDEX}
COUNTS['all']=sum(COUNTS.values())
RATE=Fraction(112,5)
SOUND=Path(r'E:\cladue缓存\sc2-mmm-sound')

def command(args, **kw):
    return subprocess.run([str(i) for i in args],check=True,**kw)

def probe(path):
    return json.loads(command(['ffprobe','-v','error','-show_format','-show_streams','-show_chapters',
                               '-of','json',path],stdout=subprocess.PIPE).stdout.decode('utf8'))

def checksum(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()

def timeline(path):
    output=command(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                 'packet=pts,dts,duration,size','-of','csv=p=0',path],stdout=subprocess.PIPE)
    return [tuple(map(int,line.split(b',')[:4])) for line in output.stdout.splitlines() if line]

def check(r,path,decode=True,final=True):
    info=probe(path)
    video=next(v for v in info['streams'] if v['codec_type']=='video')
    aud=[v for v in info['streams'] if v['codec_type']=='audio']
    ticks=COUNTS[r]
    assert video['codec_name']=='h264' and video['pix_fmt']=='yuv420p'
    assert (video['width'],video['height'])==(1920,1080)
    assert int(video['nb_frames'])==ticks
    assert abs(float(video['duration'])-ticks/RATE)<.0001
    packets=timeline(path)
    assert len(packets)==ticks
    step=1/RATE/Fraction(video['time_base'])
    assert sorted(t[0] for t in packets)==[i*step for i in range(ticks)]
    assert all(t[1]==packets[0][1]+i*step and t[2]==step and t[3]>0 for i,t in enumerate(packets))
    if final:
        assert len(aud)==1 and aud[0]['codec_name']=='aac'
        audio=aud[0]
        assert audio['sample_rate']=='48000' and audio['channels']==2
        assert float(audio['start_time'])==float(video['start_time'])==0
        assert abs(float(audio['duration'])-ticks/RATE)<.002,(audio['duration'],video['duration'])
    if r=='all':
        assert len(info['chapters'])==3
        clock=0
        for ch,race in zip(info['chapters'],INDEX):
            assert abs(float(ch['start_time'])-clock/RATE)<.002
            assert ch['tags']['title']==TITLE[race]
            clock+=COUNTS[race]
            assert abs(float(ch['end_time'])-clock/RATE)<.002
    if decode:
        command(['ffmpeg','-nostdin','-v','error','-xerror','-hwaccel','cuda','-hwaccel_output_format','cuda',
                '-i',path,'-map','0:v:0','-map','0:a?','-f','null','-'])
    print('PASS',path.name,video['nb_frames'],video['duration'],'audio',len(aud),flush=True)
    return dict(filename=FILES[r],frames=ticks,duration=float(video['duration']),time_base=video['time_base'],
          fps=video['avg_frame_rate'],audio=[a['codec_name'] for a in aud],chapters=info['chapters'],
          audio_seconds=[float(a['duration']) for a in aud],
          size=path.stat().st_size,sha256=checksum(path),full_decode=decode,checked_video_pts_dts=True)

def audit_source(r):
    src=TMP/f'{r}-full.mp4'
    log=json.loads((TMP/f'{r}-edges.json').read_text('utf8'))
    assert 1+log['stepped']+log['hold']==COUNTS[r]
    with (TMP/f'{r}-camera.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    assert [int(t['loop']) for t in rows]==list(range(1,log.get('observed',log['stepped'])+1))
    return src

def package(r):
    dst=OUT/FILES[r]
    if dst.exists():raise FileExistsError(dst)
    parts=TMP/'package'
    parts.mkdir(exist_ok=True)
    work=parts/FILES[r]
    args=['ffmpeg','-v','error','-nostdin','-y']
    if r=='all':
        listing=['ffconcat version 1.0']
        chapters=[';FFMETADATA1']
        elapsed=0
        for race in INDEX:
            src=audit_source(race)
            listing.extend([f"file '{src.as_posix()}'",f'duration {float(COUNTS[race]/RATE):.9f}'])
            chapters.extend(['[CHAPTER]','TIMEBASE=1/22400',f'START={elapsed*1000}',
                          f'END={(elapsed+COUNTS[race])*1000}',f'title={TITLE[race]}'])
            elapsed+=COUNTS[race]
        ff=parts/'list.ffconcat'
        fmt=parts/'chapters.ffmeta'
        ff.write_text('\n'.join(listing)+'\n','utf8')
        fmt.write_text('\n'.join(chapters)+'\n','utf8')
        args+=['-f','concat','-safe','0','-auto_convert','0','-i',ff,'-f','ffmetadata','-i',fmt]
    else:
        args+=['-i',audit_source(r)]
    # Inputs are uncompressed stereo stems. Concatenate PCM first so that the two
    # internal chapter cuts introduce no additional AAC encoder delay.
    filters=[]
    tags=[]
    for i,race in enumerate(INDEX if r=='all' else [r],2 if r=='all' else 1):
        stem=SOUND/f'{race}.wav'
        samples=round(COUNTS[race]*48000/RATE)
        stream=probe(stem)['streams'][0]
        assert stream['sample_rate']=='48000' and stream['channels']==2
        assert abs(float(stream['duration'])-samples/48000)<.05
        args+=['-i',stem]
        tag=f'[a{i}]'
        filters.append(f'[{i}:a:0]apad,atrim=end_sample={samples},asetpts=PTS-STARTPTS'+tag)
        tags.append(tag)
    filters.append(''.join(tags)+f'concat=n={len(tags)}:v=0:a=1[mix]')
    if r=='all':args+=['-map_chapters','1']
    args+=['-filter_complex',';'.join(filters),'-map','0:v:0','-map','[mix]',
             '-c:a','aac','-b:a','320k','-ar','48000','-ac','2',
             '-metadata:s:a:0','title=游戏原音效后期混音',
             '-metadata','comment=本机星际争霸 II 原生回放。声音使用游戏音效后期制作。',
             '-c:v','copy','-video_track_timescale','22400','-movie_timescale','336000',
             '-metadata','title=星际争霸 II · '+TITLE[r],'-metadata','artist=Astra MMM',
             '-movflags','+faststart',work]
    command(args)
    detailed=check(r,work)
    # The final name appears only after a verified copy, even across volumes.
    staging=OUT/(FILES[r]+'.partial')
    if staging.exists(): raise FileExistsError(staging)
    import shutil
    shutil.copyfile(work,staging)
    assert checksum(staging)==detailed['sha256']
    staging.rename(dst)
    run.save(TMP/f'{r}-checked.json',detailed)
    return detailed

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('items',nargs='+',choices=list(FILES))
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--raw',action='store_true')
    args=parser.parse_args()
    for race in args.items:
        if args.raw: run.save(TMP/f'{race}-raw-checked.json',check(race,audit_source(race),final=False))
        elif args.check: check(race,OUT/FILES[race])
        else: package(race)
