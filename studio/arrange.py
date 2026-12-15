"""Render a written piano/guitar accompaniment for a new song."""
import json

import numpy as np
from scipy.signal import butter, sosfilt

from . import RATE, ROOT
from .audio import place, master
from . import stems
from .instruments.samples import sample


def expand(events):
    for event in events:
        inst = event['instrument']
        keys = event['pitches']
        duration = event['duration']
        pan = event.get('pan', -.1 if inst == 'piano' else .25)
        gain = event.get('gain', 1)
        roll = event.get('roll', .015)
        if (inst not in ('piano', 'guitar') or not keys or duration < .05
                or not -1 <= pan <= 1 or event['start'] < 0 or roll < 0 or not 0 < gain <= 4):
            raise ValueError(f'伴奏参数有误 {event}')
        for j, pitch in enumerate(keys):
            low, high = (33, 96) if inst == 'piano' else (40, 76)
            if not isinstance(pitch, int) or not low <= pitch <= high:
                raise ValueError(f'{inst} 音高超出支持范围 {pitch}')
            weight = 1 if j in (0, len(keys)-1) else .77
            yield inst, event['start']+roll*j, pitch, duration, gain*weight, pan


def instrument_layers(events, seconds, seed=1224):
    frames = round(seconds*RATE)
    layers = {}
    rng = np.random.default_rng(seed)
    for inst, at, pitch, duration, gain, pan in expand(events):
        if inst not in layers:
            layers[inst] = np.zeros((frames, 2), 'f')
        piano = inst == 'piano'
        time = max(0, at+rng.normal(0, .008))
        if time >= seconds:
            raise ValueError(f'伴奏起音超出总时长 {at}')
        release = (.45 if duration < 1.3 else .76) if piano else .22
        x = sample('p' if piano else 'g', pitch)[:round((duration+release)*RATE)].copy()
        r = min(len(x)//2, round(release*RATE))
        x[-r:] *= np.cos(np.linspace(0, np.pi/2, r))[:, None]**2
        if piano:
            gain *= 10**(-.10*max(pitch-68, 0)/20)
        else:
            gain *= .85
            x[:3600] *= np.interp(np.arange(3600), [0,400,1600,3599], [.5,.71,.94,1])[:,None]
        place(layers[inst], x*gain*rng.uniform(.96,1.04)*np.sqrt([1-pan,1+pan]), time)
    if not layers or not any(np.any(x) for x in layers.values()):
        raise ValueError('伴奏为空')
    stems.shared_hall(list(layers.values()), 2)
    tail = min(frames//4, RATE)
    for x in layers.values():
        x += .28*(sosfilt(butter(1,4800,fs=RATE,output='sos'),x,axis=0)-x)
        x[-tail:] *= np.linspace(1,0,tail)[:,None]
    master(sum(layers.values()), -18, layers=layers.values())
    return layers


def accompaniment(events, seconds, seed=1224):
    return sum(instrument_layers(events, seconds, seed).values())


def build(song_id):
    folder = ROOT/'songs'/song_id
    target = folder/'backing.wav'
    if target.exists():
        raise FileExistsError('保留现有伴奏，请在新歌曲目录中创建编配')
    data = json.loads((folder/'arrangement.json').read_text(encoding='utf-8-sig'))
    layers = instrument_layers(data['events'], data['seconds'], data.get('seed', 1224))
    labels={'piano':'钢琴','guitar':'木吉他'}
    stems.build(song_id,layers,{k:labels[k] for k in layers})
