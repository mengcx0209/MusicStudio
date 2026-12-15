"""Render and master one arrangement, without overwriting the source song."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from . import audio, RATE
from .instruments import BANK


def render_lead(song, name):
    instrument = BANK[name]
    settings = song.meta.get('mix', {}).get(name, {})
    rows = instrument.score(song)
    print(f'{song.meta["title"]} / {instrument.label} · {len(rows)} 个音', flush=True)
    # Tune just the lead to an already tuned backing without moving the cues.
    cents = song.meta.get('lead_cents', 0)
    if cents:
        ratio = 2 ** (cents / 1200)
        timed = [dict(n, start=n['start']*ratio, end=n['end']*ratio) for n in rows]
        lead = instrument.render(timed, round(song.frames * ratio))
        lead = audio.pitched(lead, RATE, cents/100, song.seconds)
    else:
        lead = instrument.render(rows, song.frames)
    target = settings.get('lead_lufs', instrument.lead_lufs)
    if 'pan' in settings:
        pan = float(settings['pan'])
        if not -1 <= pan <= 1:
            raise ValueError('pan must be between -1 and 1')
        lead *= np.sqrt([1-pan, 1+pan])
    lead *= 10**((target-audio.loudness(lead))/20)
    return lead


def mix_version(song, name, lead, backing):
    """Use this take both for the stereo release and the interactive mixer."""
    settings = song.meta.get('mix', {}).get(name, {})
    if lead.shape != backing.shape or backing.shape != (song.frames, 2):
        raise ValueError('主奏和伴奏的声道或时长不一致')
    bed_gain = 10**(settings.get('backing_db', BANK[name].backing_db)/20)
    dry = backing * bed_gain
    dry += lead
    mix = audio.master(dry.copy(), song.meta.get('master_lufs', -16.2))
    # A linked peak limiter is nonlinear. Fit only a constant gain to the live
    # buses, so a muted instrument can never bleed into a soloed track.
    energy = np.sum(dry*dry, dtype='d')
    scale = float(np.sum(dry*mix, dtype='d') / max(energy, 1e-15))
    return mix, scale, bed_gain


def export_mix(song, name, mix, out):
    instrument = BANK[name]
    settings = song.meta.get('mix', {}).get(name, {})
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        wav = Path(tmp) / 'mix.wav'
        mp3 = Path(tmp) / 'mix.mp3'
        audio.write_wave(wav, np.ascontiguousarray(mix))
        label = settings.get('label', instrument.label)
        tags = {'title': song.meta['title']+' · '+label, 'composer':song.meta.get('composer'),
                'comment':song.meta.get('credit')}
        metadata = [arg for key,val in tags.items() if val for arg in ('-metadata', key+'='+val)]
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-b:a', '320k',
                        *metadata, str(mp3)], check=True)
        for f in (mp3, wav):
            f.replace(out / f.name)
    return out


def render(song, name):
    """Keep the single-version API in sync with the multitrack project."""
    from .stems import render_versions
    render_versions(song, [name])
    return song.output / name
