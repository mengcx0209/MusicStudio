"""Piano melody with overlapping pedal resonance and damped repetitions."""
import numpy as np
from scipy.signal import butter, sosfilt

from .. import RATE
from ..audio import place, hall
from .samples import sample


def render(rows, size):
    lead = np.zeros((size, 2), dtype='f')
    following = {}
    for n in reversed(rows):
        pitch, level = n['pitch'], n['level']
        a, b = n['start'], n['end']
        duration = b - a
        # Raise the damper between repeated strikes of the same key.
        stop = min(following.get(pitch, size/RATE) - a, duration + (.87 if n['tie'] else .64))
        following[pitch] = a
        raw = sample('p', pitch)[:max(1, round(stop*RATE))]
        t = np.arange(len(raw))/RATE
        release = min(duration+.06, .8*len(raw)/RATE)
        env = np.cos(np.pi/2*np.clip((t-release)/(len(raw)/RATE-release), 0, 1))**2
        cutoff = np.clip(5300 + 225*level, 2000, 10400)
        sound = sosfilt(butter(1, cutoff, fs=RATE, output='sos'), raw, axis=0)
        place(lead, sound * (env * 10**((level*.43 - (pitch-60)*.06)/20))[:, None], a)
    return hall(lead, 1)
