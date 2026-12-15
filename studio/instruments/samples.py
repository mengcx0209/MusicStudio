"""Local piano and steel-string sample banks."""
from fractions import Fraction
from functools import lru_cache
import subprocess

import numpy as np
from scipy.signal import butter, sosfilt, resample_poly

from .. import RATE as S, ROOT

REF = ROOT / "samples"


def key(path):
    return (1+int(path.stem[-1]))*12 + {'C':0,'Ds':3,'E':4,'Fs':6,'G':7,'A':9}[path.stem[1:-1]]
samples={i:{key(p):p for p in REF.glob(i+'*.mp3')} for i in 'pg'}

@lru_cache(64)
def sample(i,n):
    bank=samples[i]
    if not bank:
        from .synth import keys
        return keys(i,n)
    # Preserve the original sample choice for equidistant keys across filesystems.
    src=min(bank,key=lambda k:(abs(k-n),bank[k].name))
    buf=subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(bank[src]),
                                 '-ar',str(S),'-ac','2','-f','f32le','-'])
    a=np.frombuffer(buf,'<f4').reshape(-1,2)[:S*12]
    a=a[round(S*(.044 if i=='g' else .005)):]
    ratio=Fraction(2**((src-n)/12)).limit_denominator(750)
    a=resample_poly(a,ratio.numerator,ratio.denominator,axis=0)
    a=sosfilt(butter(2,42 if i=='g' else 30,btype='highpass',fs=S,output='sos'),a,axis=0).astype('f')
    a*=.082/np.sqrt(np.mean(a[:round(S*.41)]**2))
    a[:160]*=np.linspace(0,1,160)[:,None]
    return a
