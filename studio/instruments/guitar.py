"""Fingerstyle, with legato slides and finger vibrato."""
import numpy as np
from scipy.signal import butter, sosfilt

from .. import RATE as S, audio as va
from .samples import sample


def render(rows,size):
    rng=np.random.default_rng(813)
    events=[]
    for i,n in enumerate(rows):
        a=n['start']
        b=n['end']
        p=n['pitch']
        interval=p-events[-1][2] if i else 0
        slur=n['tie'] and 0<abs(interval)<=2 and (n['beat']%1!=0 or n['length']>1)
        if n['length']<=.26 and i:slur=True
        events.append((a,b,p,slur,n['level']))
    lead=np.zeros((size,2),dtype='f')
    for i,(a,b,p,slur,level) in enumerate(events):
        d=b-a
        nxt=events[i+1] if i+1<len(events) else None
        space=nxt[0]-b if nxt else 1.
        stop=space>.1
        interval=p-events[i-1][2] if i else 0
        same=nxt is not None and nxt[2]==p
        release=.39 if stop else (.047 if same else .064 if nxt[3] else .112)
        cut=d+(.05 if stop else -.037 if same else -.016)
        t=np.arange(round(S*(cut+release)))/S
        # Fret changes: a short approach from the previous pitch on selected
        # slides, a little finger vibrato only after a held note has settled.
        slide=slur and d>.42 and abs(interval)<=2
        cents=rng.normal(0,1.6)+rng.uniform(2.4,5.8)*np.exp(-t/.044)
        if slide:cents-=interval*91*np.maximum(0,1-t/.047)**2
        if d>.55:
            cents+=np.minimum(1,np.maximum(0,(t-.24)/.33))*rng.uniform(3,7)*np.sin(t*2*np.pi*rng.uniform(4.4,5.4))
        source=sample('g',p)
        start=max(0,np.argmax(abs(source[:1600]).max(axis=1)>.006)-85)
        pos=start+np.cumsum(2**(cents/1200))-1
        if pos[-1]>=len(source)-1:
            limit=np.searchsorted(pos,len(source)-1)
            pos,t=pos[:limit],t[:limit]
            cut=min(cut,t[-1]-.075)
            release=min(release,.075)
        index=pos.astype(int)
        y=source[index]+(source[index+1]-source[index])*(pos-index)[:,None]
        # Rounded fingertip attacks for hammer-ons and pull-offs.
        tone=sosfilt(butter(1,rng.uniform(2300,3200) if slur else rng.uniform(4400,6100),
                            fs=S,output='sos'),y,axis=0)
        y+=(tone-y)*(.68 if slur else .27)
        env=np.sin(np.pi*.5*np.clip(t/(.017 if slur else .0023),0,1))
        env*=np.cos(np.pi*.5*np.clip((t-cut)/release,0,1))**2
        # Keep the body of a plucked note audible without looping the decay.
        env*=10**(np.interp(t,[0,.025,.12,.54,1.4,2.6],[-2.1,-1.7,0,2.1,4.9,6.2])/20)
        y*=env[:,None]
        energy=va.weighted(y[:min(len(y),round(.28*S))])
        measured=va.db(np.mean(energy))
        target=-20.5+.255*level+(.55 if d>.7 else 0)-(.9 if slur else 0)+rng.normal(0,.24)
        if d<.20:target-=1.35
        y*=10**((target-measured)/20)
        va.place(lead,y*np.array([1.04,.958]),a-.004)
    wet=va.hall(lead,1)
    return lead+1.34*(wet-lead)
