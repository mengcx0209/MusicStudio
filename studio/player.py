"""Build a local-file compatible library. Do not embed or duplicate audio."""
import json
import wave

import numpy as np

from . import ROOT
from .score import Song, song_ids
from .instruments import BANK


def envelope(path, bins=240):
    # WAV can be 16/24/32-bit. The high two bytes suffice for display.
    with wave.open(str(path), 'rb') as src:
        width = src.getsampwidth()
        chunk = src.getnframes()//bins
        peaks = []
        for _ in range(bins):
            raw = np.frombuffer(src.readframes(chunk), dtype='u1')
            pairs = raw.reshape(-1, width)[:, -2:].copy()
            values = pairs.view('<i2').astype('f')
            peaks.append(np.sqrt(np.mean(values**2)))
    maximum = max(1, max(peaks))
    return [max(2, round(100*(x/maximum)**.64)) for x in peaks]


def relative(path):
    return path.relative_to(ROOT).as_posix()


def build(preview=False):
    assets=ROOT/'studio'
    projects = {}
    catalog = []
    ids = ['lantern', 'kite'] if preview else song_ids()
    songs = [Song.load(key) for key in ids if (ROOT/'songs'/key/'backing.wav').exists()]
    for song in sorted(songs, key=lambda s: (s.meta.get('order', 0), s.id)):
        key = song.id
        tracks = []
        for name, inst in BANK.items():
            folder = song.output/name
            wav, mp3 = folder/'mix.wav', folder/'mix.mp3'
            if not wav.is_file() or not mp3.is_file():
                continue
            files = {label: relative(folder/f) for label, f in [
                ('WAV', 'mix.wav'), ('MP3', 'mix.mp3'), ('主奏 MIDI', 'melody.mid'),
                ('横屏视频', 'wide.mp4'), ('竖屏视频', 'portrait.mp4')] if (folder/f).is_file()}
            label = song.meta.get('mix', {}).get(name, {}).get('label', inst.label)
            tracks.append(dict(id=name, label=label, src=relative(mp3),
                               files=files, wave=envelope(wav)))
        tracks.append(dict(id='backing', label=song.meta.get('backing_label','纯伴奏'), src=relative(song.backing),
                           files={'伴奏 WAV': relative(song.backing)}, wave=envelope(song.backing)))
        manifest=song.output/'stems'/'manifest.json'
        mixer=None
        if manifest.exists():
            mixer='mixer-'+key+'.html'
            project=json.loads(manifest.read_text(encoding='utf8'))
            projects[key]=project
        catalog.append(dict(id=key, tracks=tracks, seconds=song.seconds, mixer=mixer,
                            artist=song.meta.get('artist', ''),
                            start=song.notes[0]['start'], **{k:song.meta[k] for k in
                            ['title', 'key', 'bpm', 'cues']}))
    if preview:
        if set(projects)!=set(ids): raise ValueError('Missing example stems. Run python -m studio examples.')
        from .preview import compress
        compress(catalog, projects)
    def inline(obj):
        return json.dumps(obj,ensure_ascii=False,separators=(',', ':')).replace('<',r'\u003c')

    # All entry points share the shell. Audio remains external and loads on demand.
    template = (assets/'player.html').read_text(encoding='utf8')
    for token, file in [('@@MIXER@@','mixer.html'),('@@MIXCSS@@','mixer.css'),
                        ('@@STYLE@@','player.css'),('@@SCRIPT@@','player.js'),
                        ('@@MIXJS@@','mixer.js'),('@@NAV@@','workspace.js')]:
        template = template.replace(token,(assets/file).read_text(encoding='utf8'))
    encoder = 'studio/vendor/lamejs.js'
    template=template.replace('@@ENCODER@@',f'<script src="{encoder}"></script>' if not preview and (ROOT/encoder).is_file() else '')
    page=template.replace('@@CATALOG@@',inline(catalog)).replace('@@PROJECTS@@',inline(projects))
    if preview:
        (ROOT/'demo'/'index.html').write_text(page.replace('@@ROUTE@@','library'),encoding='utf8')
        return
    entries={'index.html':'library','mixer.html':'projects'}
    entries.update({'mixer-'+key+'.html':'mix/'+key for key in projects})
    for file, route in entries.items():
        (ROOT/file).write_text(page.replace('@@ROUTE@@',route),encoding='utf8')
    print(f'曲库已更新 · {ROOT / "index.html"}')
