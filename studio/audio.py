"""Stereo signal processing at 48 kHz."""
from fractions import Fraction
import re
import subprocess
import wave

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.signal import butter, sosfilt, resample_poly, oaconvolve

from . import RATE

HOP = 240
FPS = RATE // HOP


def rms(x):
    return np.sqrt(np.mean(x*x) + 1e-13)


def place(out, sample, start):
    a = round(start*RATE)
    lo, hi = max(a, 0), min(a+len(sample), len(out))
    if hi > lo:
        out[lo:hi] += sample[lo-a:hi-a]


def pitched(x, source_rate, semitones, length):
    rate = RATE/source_rate * 2**(-semitones/12)
    ratio = Fraction(rate).limit_denominator(1200)
    count = round(length*RATE)
    y = resample_poly(x[:int(count/rate)+40], ratio.numerator, ratio.denominator, axis=0)
    if len(y) < count:
        y[-min(2400,len(y)):] *= np.linspace(1,0,min(2400,len(y)))[:,None]
        y = np.pad(y, ((0,count-len(y)),(0,0)))
    return y[:count]


def hall(y,number,*,return_wet=False):
    """One short hall around the players. Keep the early sound directional."""
    n = round(RATE*1.65)
    t = np.arange(n)/RATE
    env = (1-np.exp(-t/.022))*np.exp(-t*4.34)
    rng = np.random.default_rng(55)
    dry = y.mean(axis=1)
    wet = np.empty_like(y)
    for c in range(2):
        ir = sosfilt(butter(2,[190,5400],fs=RATE,btype='bandpass',output='sos'),
                     rng.normal(size=n)*env)
        ir /= np.linalg.norm(ir)
        delay = int((.024+number*.0016+(-1)**c*.001)*RATE)
        wet[:,c] = oaconvolve(dry,np.pad(ir,(delay,0)),mode='full')[:len(y)]
    if return_wet:
        return wet
    wet *= np.std(y)/max(1e-8,np.std(wet))
    return y+wet*[.14,.185,.16,.15][number-1]


def power(y):
    blocks=y[:len(y)//HOP*HOP].reshape(-1,HOP,2)
    return np.mean(blocks**2,axis=(1,2),dtype=np.float64)


def weighted(y):
    # BS.1770 K-weighting at 48 kHz. Filter one stereo channel at a time.
    sos=np.array([[1.53512486,-2.69169619,1.19839281,1.,-1.69065929,.73248077],
                  [1.,-2.,1.,1.,-1.99004745,.99007225]])
    return sum(power(sosfilt(sos,ch)[:,None].repeat(2,axis=1))*.5 for ch in y.T)


def db(p):
    return 10*np.log10(p+1e-13)


def gain(y,levels):
    # Apply a stereo-linked curve, avoiding a separate full-song gain buffer.
    axis=(np.arange(len(levels))+.5)*HOP
    for start in range(0,len(y),RATE*8):
        chunk=y[start:start+RATE*8]
        curve=np.interp(start+np.arange(len(chunk)),axis,levels)
        chunk*=10**(curve[:,None]/20)


def loudness(y):
    result = subprocess.run(['ffmpeg','-hide_banner','-nostats','-f','f32le',
        '-ar',str(RATE),'-ac','2','-i','-','-af','ebur128=framelog=verbose',
        '-f','null','-'], input=y.astype('<f4').tobytes(), stderr=subprocess.PIPE, check=True)
    return float(re.findall(rb'I:\s+([-0-9.]+) LUFS',result.stderr)[-1])


def write_wave(path, signal):
    if not np.isfinite(signal).all() or abs(signal).max() >= 1:
        raise ValueError('Invalid signal or clipping')
    pcm = np.rint(signal * 8388607).astype('<i4').view('u1').reshape(-1,4)
    with wave.open(str(path), 'wb') as f:
        f.setparams((2,3,RATE,0,'NONE',''))
        f.writeframes(pcm[:,:3].tobytes())


def master(y,target=-16.2,*,layers=()):
    """Apply the same linked master envelope to optional independent stems."""
    initial = 10**((target-loudness(y))/20)
    y*=initial
    peak=abs(y[:len(y)//HOP*HOP]).reshape(-1,HOP,2).max(axis=(1,2))
    curve=maximum_filter1d(peak,17)
    trim=gaussian_filter1d(np.minimum(0,20*np.log10(.825/(curve+1e-8))),2.9)
    gain(y,trim)
    final=min(.86/abs(y).max(),10**((target-loudness(y))/20))
    y*=final
    for layer in layers:
        layer*=initial
        gain(layer,trim)
        layer*=final
    print('peak',round(float(abs(y).max()),3),'LUFS',loudness(y),len(y)/RATE)
    return y
