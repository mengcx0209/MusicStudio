"""Small deterministic instrument models. No recordings or network needed."""
import numpy as np
from scipy.signal import butter, sosfilt

from .. import RATE as S
from ..audio import hall, place, rms


def stereo(y, delay=11):
    right = np.zeros_like(y)
    right[delay:] = y[:-delay]
    return np.column_stack((y, .8*y+.2*right)).astype('f')


def keys(kind, note):
    piano = kind == 'p'
    rng = np.random.default_rng(1100+note+int(piano))
    t = np.arange(S*6)/S
    hz = 440*2**((note-69)/12)
    y = np.zeros_like(t)
    for i in range(1, 17):
        if i*hz > 15500:
            break
        f = hz*i*np.sqrt(1+(.000075 if piano else .000014)*(i*i-1))
        amp = (1 if piano else np.sin(.53*i)) / i**1.32
        decay = .51 + hz*.00053 + i*(.16 if piano else .29)
        phase = np.pi*2*f*t + rng.uniform(-.4,.4)
        if piano:
            partial = .63*np.sin(phase)+.37*np.sin(phase*1.0011)
        else:
            partial = np.sin(phase-.15*i*np.exp(-t*47))
        y += amp*partial*np.exp(-t*decay)
    tap = sosfilt(butter(2,3100,fs=S,output='sos'),rng.normal(size=len(t)))
    y += (.038 if piano else .09)*tap*np.exp(-t*68)
    y *= (1-np.exp(-t*(340 if piano else 970))) * np.clip(6-t,0,1)
    return stereo(y*.082/rms(y[:S*2//5]))


def bowed(note, duration, seed, pad=False):
    rng = np.random.default_rng(seed)
    t = np.arange(round(duration*S))/S
    f = 440*2**((note-69)/12)
    vibrato = np.sin(2*np.pi*t*rng.uniform(4.85,5.55)+rng.uniform(0,6))
    bend = vibrato*.008*np.clip((t-.12)/.31,0,1)-.009*np.exp(-t*36)
    phase = 2*np.pi*f*np.cumsum(1+bend)/S
    y = np.zeros_like(t)
    for i in range(1, 21):
        if f*i>10500:
            break
        weight = 1+.47*np.exp(-((f*i-530)/220)**2)+.62*np.exp(-((f*i-2450)/810)**2)
        y += np.sin(i*phase+rng.uniform(-.4,.4))*weight/i**(1.65 if pad else 1.27)
    noise = sosfilt(butter(2,[850,5300],btype='bandpass',fs=S,output='sos'),rng.normal(size=len(t)))
    y += noise*(.028+.14*np.exp(-t*32))
    return stereo(y/rms(y),23 if pad else 9)


def violin(rows, size, seed):
    y = np.zeros((size,2),'f')
    for i,n in enumerate(rows):
        d = n['end']-n['start']
        tail = .055 if i+1<len(rows) and rows[i+1]['start']-n['end']<.09 else .23
        x = bowed(n['pitch'],d+tail,seed+i)
        t = np.arange(len(x))/S
        attack = min(d*.43,.043 if n['tie'] else .091)
        env = np.sin(np.pi*.5*np.clip(t/attack,0,1))**1.35
        env *= np.cos(np.pi*.5*np.clip((t-d)/tail,0,1))**2
        env *= (.85+.15*np.sin(np.pi*t/(d+tail)))*10**((.52*n['level']-.11*(n['pitch']-66))/20)
        place(y,x*env[:,None],n['start']-.018)
    return hall(y,1)


def rhythm(name):
    t = np.arange(2*S)/S
    noise = np.random.default_rng(73).normal(size=len(t))
    if name == 'kick':
        y = np.sin(2*np.pi*(52*t+2.3*(1-np.exp(-t*54))))*np.exp(-t*11)
    elif name == 'snare':
        y = (.66*noise+np.sin(2*np.pi*185*t))*np.exp(-t*14)
    elif name.startswith('tom'):
        y = np.sin(2*np.pi*(190-31*int(name[-1]))*t)*np.exp(-t*10)
    elif name == 'hihat':
        y = noise*np.exp(-t*12)
    else:
        p = 28+3*'E1 G1 As1 Cs2 E2 G2 As2 Cs3 E3'.split().index(name)
        t = np.arange(6*S)/S
        a = 2*np.pi*440*2**((p-69)/12)*t
        y = (.8*np.sin(a)+.35*np.sin(2*a)+.16*np.sin(3*a))*np.exp(-t*1.1)
    return stereo(y,2)
