from pathlib import Path
import sys,re,itertools
base=Path(r'E:\cladue缓存\sc2-mmm-sound')
cache=base.parent/'war3-de-sc2'
inv=cache/'interface-fx/sc2-assets.txt'
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'war3-de-sc2/map'))
from casc import open_casc
def store():
    return open_casc(cache/'art/War3DataExport/CascLib.dll',Path(r'G:\game\blizzard\StarCraft II'))
def entries():
    return [l.strip() for l in inv.open(encoding='utf-8-sig') if r'base.sc2assets\assets\sounds' in l and l.startswith('mods') and l.strip().endswith(('.wav','.ogg'))]
def key(l):return re.sub(r'[ _0-9-]+$','',Path(l).stem)
if __name__=='__main__':
    files=entries()
    (base/'keys.txt').write_text('\n'.join(sorted(set(key(l) for l in files))),encoding='utf8')
    with store() as s:
        a=s.read(next(l for l in files if key(l)=='marine_attacklaunch'))
        print(a[:50],len(a))
