"""Standard-library integrity and local link check. Does not start StarCraft or access the network."""
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import json

ROOT = Path(__file__).resolve().parent

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.anchors = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.anchors.add(attrs['id'])
        for name in ('src','href'):
            if name in attrs:
                self.links.append(attrs[name])

def validate():
    if not __debug__:
        raise RuntimeError('Disable Python -O to enable checks')
    manifest = ROOT/'SHA256SUMS.txt'
    checked = set()
    for line in manifest.read_text('utf-8').splitlines():
        digest, name = line.split('  ',1)
        file = (ROOT/name).resolve()
        assert ROOT in file.parents and file not in checked, name
        assert file.is_file() and sha256(file.read_bytes()).hexdigest() == digest, name
        checked.add(file)
    assert len(checked) >= 200
    for f in ROOT.rglob('*'):
        if f.is_file() and f != manifest and f.resolve() not in checked:
            if '__pycache__' not in f.parts:
                raise ValueError('Not in manifest: '+str(f.relative_to(ROOT)))
    page = Links()
    page.feed((ROOT/'先看这里.html').read_text('utf-8'))
    for link in page.links:
        u = urlsplit(link)
        assert not u.scheme and not u.netloc, link
        if u.fragment:
            assert u.fragment in page.anchors, link
        if u.path:
            p = (ROOT/unquote(u.path)).resolve()
            assert ROOT in p.parents and p.exists(), link
    games = sorted((ROOT/'原始工程/runs').glob('*/*.SC2Replay'))
    assert len(games) == 15
    for game in games:
        record = json.loads((game.parent/'summary.json').read_text('utf-8'))
        assert game.name == record['replay'] and sha256(game.read_bytes()).hexdigest() == record['replay_sha256'], game
        assert game.read_bytes()[:4] == b'MPQ\x1b', game
        for item in ('run.py','mmm.py','timeline.jsonl','game_info.pb','replay_info.pb'):
            assert (game.parent/item) in checked
    print('PASS',len(checked),'SHA-256 checks,',len(page.links),'local links, 15 replay hashes')

if __name__ == '__main__':
    validate()
