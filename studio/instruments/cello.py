"""Bowed cello continuo using the existing Karoryfer x bigcat recordings."""
import base64
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from .. import RATE, ROOT
from ..audio import hall, pitched, place, rms


@lru_cache(1)
def bank():
    data = {}
    src = ROOT/'samples/cello-samples.js'
    # Read just the JSON recording lines. The rest of the JS is not executed.
    with src.open(encoding='utf8') as file:
        for line in file:
            if line.startswith('['):
                key, _, cents, pcm = json.loads(line.rstrip().rstrip(','))
                raw = np.frombuffer(base64.b64decode(pcm), '<i2').astype('f')/32768
                data.setdefault(key, []).append((cents, raw))
    if not data:
        raise ValueError(f'No cello samples in {src}')
    return data


def render(rows, size, seed=1680):
    samples = bank()
    rng = np.random.default_rng(seed)
    y = np.zeros((size, 2), dtype='f')
    for i, n in enumerate(rows):
        pitch, velocity = n['pitch'], n['level']
        key = min(samples, key=lambda k: abs(k-pitch))
        takes = samples[key]
        # Alternate bow direction and choose a nearby intensity on each pass.
        layer = int(np.clip(np.rint(.93 + velocity*.20 + rng.normal(0,.36)),0,2))
        cents,x = takes[min(len(takes)-1,2*layer+(i%2))]
        length = n['end']-n['start']
        tail = .35 if i==len(rows)-1 else .102
        shift = pitch-key + (rng.uniform(-1.9,1.9)-cents)/100
        offset = round(rng.uniform(.001,.022)*32000)
        tone = pitched(x[offset:,None],32000,shift,length+tail)[:,0]
        t = np.arange(len(tone))/RATE
        attack = rng.uniform(.038,.078)
        env = np.sin(np.pi*.5*np.clip(t/attack,0,1))
        env *= np.sin(np.pi*.5*np.clip((length+tail-t)/(tail+.09),0,1))
        env *= np.interp(t/length,[0,.16,.46,.78,1],[.75,1,.95,.88,.60])
        tone *= env
        tone *= .078*10**(velocity*.53/20)/max(.001,rms(tone))
        place(y,tone[:,None],n['start']-.045)
    y = sosfilt(butter(2,41,fs=RATE,btype='highpass',output='sos'),y,axis=0).astype('f')
    return hall(y,3)
