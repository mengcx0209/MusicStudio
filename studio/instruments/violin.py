"""Performance Samples solo violin with recorded legato intervals."""
import math
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import butter, sosfilt, sosfiltfilt

from ..audio import RATE, FPS, hall, place, rms, pitched, weighted, gain, power, db
from .ncw import choose, INDEX, SAMPLES

# Controller pre-roll, private to the violin. Score times start at playback zero.
LEAD = 30/72


def expression(notes):
    curves = {1: [], 11: []}
    attack = .043
    for i, row in enumerate(notes):
        nxt = notes[i + 1] if i + 1 < len(notes) else None
        gap = nxt['start'] - row['end'] if nxt else 1.
        joined = nxt and gap < .080 and nxt['tie'] and nxt['pitch'] != row['pitch']
        a = row['start'] - attack
        d = row['end'] - row['start']
        strength = row['level']
        # Keep CC1 flowing through slurred passages. Let the wheel fall toward rests.
        base = 77 + strength * 1.75
        for k, lane in curves.items():
            top = base if k == 1 else 105 + .92 * strength
            scale = 1 if k == 1 else .74
            lane.append((a - .018, top - scale * (4 if row['tie'] else 14)))
            lane.append((a + min(d * .42, .42), top))
            if d > 1:
                lane.append((a + d * .67, top + math.sin(i * .91) * 4))
            lane.append((a + d - .078, top - scale * (35 if gap > .08 else 4 if joined else 10)))
    for k, points in curves.items():
        times, values = zip(*sorted(points))
        t = np.arange(0,times[-1]+.04,.012)
        v = np.rint(np.clip(np.interp(t,times,values),1,127))
        changed = np.r_[True, np.diff(v)!=0]
        yield t[changed]-LEAD+attack, v[changed], (.072,70) if k==1 else (.115,100)


def dynamics(y, notes):
    for x,z,(slope,ref) in expression(notes):
        for pos in range(0,len(y),RATE*8):
            chunk=y[pos:pos+RATE*8]
            curve=np.interp((pos+np.arange(len(chunk)))/RATE,x,z)
            chunk*=(10**((curve-ref)*slope/20))[:,None]
    return y


def solo_lead(notes, size, seed=829):
    y = np.zeros((size,2),np.float32)
    rng = np.random.default_rng(seed)
    def blend(t, start, end):
        return np.sin(np.clip((t-start)/(end-start),0,1)*np.pi/2)
    def sample(kind, key, offset, duration):
        raw, root = choose(kind,key)
        # Start playback 'offset' seconds into the recording at the requested speed.
        start = round(offset*RATE*2**((key-root)/12))
        return pitched(raw[start:],RATE,key-root,duration)
    def connected(i):
        if not 0 < i < len(notes):
            return False
        n, prev = notes[i], notes[i-1]
        return n['tie'] and n['start']-prev['end']<.065 and 0<abs(n['pitch']-prev['pitch'])<=12
    for i,n in enumerate(notes):
        key = n['pitch']
        t0 = n['start']-LEAD
        d = n['end']-n['start']
        nxt = notes[i+1] if i+1<len(notes) else None
        ending = not nxt or nxt['start']-n['end']>.08
        arriving, leaving = connected(i), connected(i+1)
        stop = nxt['start']-n['start'] if leaving else d
        start = -.190 if arriving else -.048
        finish = stop - .045 if leaving else stop+.065 if ending else stop+.048
        length = finish-start
        t = np.arange(round(length*RATE))/RATE + start
        signal = np.zeros((len(t),2),np.float32)
        if arriving:
            # Interval files are named for the *departing* note. The bow change
            # in each file occurs about a quarter second after the file begins.
            source = notes[i-1]['pitch']
            delta = key-source
            _, root = choose(delta,source)
            offset = .261 * 2**((root-source)/12) + start
            transition = sample(delta,source,offset,min(.82,length))
            tr_t = t[:len(transition)]
            transition *= .092/max(.002,rms(transition[tr_t>.04]))
            signal[:len(transition)] = transition * blend(tr_t,-.190,-.045)[:,None]
            if finish > .59:
                signal *= blend(-t,-.585,-.365)[:,None]
        else:
            noise = sample('atk',key,.242,min(.365,length))
            noise *= .010 / max(.0002,rms(noise))
            ta = t[:len(noise)]
            signal[:len(noise)] += noise * (blend(ta,start,-.012)*blend(-ta,-.302,-.079))[:,None]
        if not arriving or finish > .59:
            sustain = sample('sus',key,rng.uniform(.32,3.7),length)
            sustain *= .095 / max(.005,rms(sustain))
            entry = blend(t,.365,.585) if arriving else blend(t,start,rng.uniform(.041,.069))**1.15
            signal += sustain * entry[:,None]
        if leaving:
            env = blend(-t,-finish,.190-stop)
        elif ending:
            env = blend(-t,-stop,-stop+.165)
            tail = sample('rel',key,.695,1.2)
            tail *= .074 / max(.003,rms(tail[:7200]))
            u = np.arange(len(tail))/RATE
            place(y,tail*(blend(u,0,.156)*blend(-u,-1.2,-.75))[:,None],t0+stop-.165)
        else:
            env = blend(-t,-finish,.074-stop)
        gain = 10**(-max(key-67,0)*.19/20)
        # t[0] is negative. Align the recorded bow change, not the beginning
        # of its pre-roll, with the note at t0. The release above is independent.
        place(y,signal*(env*gain)[:,None],t0+start)
    return dynamics(y,notes)


def render(rows,size,*,seed=829):
    if not INDEX:
        from .synth import violin
        return violin(rows,size,seed)
    rows = [dict(n,start=n["start"]+LEAD,end=n["end"]+LEAD) for n in rows]
    y=solo_lead(rows,size,seed)
    y=sosfilt(butter(2,110,fs=RATE,btype='highpass',output='sos'),y,axis=0).astype('f')
    # Same dynamic upper-mid softening as the short A mix.
    filt=butter(2,[1850,4600],fs=RATE,btype='bandpass',output='sos')
    band=np.empty_like(y)
    for c in range(2):
        band[:,c]=sosfiltfilt(filt,y[:,c])
    edge=db(gaussian_filter1d(power(band),1.9))
    gain(band,-gaussian_filter1d(np.clip((edge+28)*.215,0,1.85),6)*.55)
    for c in range(2):
        y[:,c]+=band[:,c]-sosfiltfilt(filt,y[:,c])
    del band
    original=weighted(y)
    t=(np.arange(len(original))+.5)/FPS
    short=db(gaussian_filter1d(original,3.4))
    med=median_filter(short,101)
    # Catch the high-energy departure recorded in a legato interval, ahead
    # of the new pitch. Do not turn a real breath into another sustained note.
    mask=np.zeros_like(t)
    for a,b in zip(rows,rows[1:]):
        if b['tie'] and b['start']-a['end']<.065 and b['pitch']!=a['pitch']:
            center=b['start']-LEAD
            q=slice(max(0,int((center-.23)*FPS)),int((center+.12)*FPS))
            mask[q]=np.maximum(mask[q],np.interp(t[q]-center,[-.20,-.14,-.012,.068],[0,1,1,0]))
    # Leave the recorded bow and the performance dynamics intact. Only
    # trim unusually loud legato joins. No quiet-note lifts or phrase fades.
    excess=np.maximum(short-med-2.65,0)
    trim=gaussian_filter1d(np.minimum(4.4,.81*excess)*mask,3.8)
    gain(y,-trim)
    return hall(y,1)
