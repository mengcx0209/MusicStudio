"""Acoustic rhythm section and an expressive melody on the same beat clock."""
from functools import lru_cache
import json
import re
import subprocess
import warnings
from xml.etree import ElementTree

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from . import RATE as S, ROOT, stems
from .audio import pitched, rms, place, master
from .instruments.samples import sample
from .instruments.synth import rhythm, bowed
from .score import validate_notes

# Scale degrees in C, including lower neighbours, plus chromatic passing tones.
DEG = dict(zip('wxy1234567ABCDEFG', [55,57,59,60,62,64,65,67,69,71,72,74,76,77,79,81,83]))
DEG.update(j=70, k=75, l=77, m=80, n=73, o=78, r=68, s=63)
# Bass note, then a voicing for guitar and keyboard.
CH = dict(C=[36,48,55,60,64,67], B=[35,47,55,59,62,67],
  E=[40,47,52,56,62,64], Em=[40,47,52,55,59,62], Am=[33,45,52,57,60,64],
  F=[41,48,53,57,60,65], Fm=[41,48,53,56,60,65], G=[31,43,50,55,59,62],
  Gs=[31,43,50,55,60,62], Dm=[38,45,50,53,57,62], Bb=[34,46,53,58,62,65],
  Eb=[39,46,51,55,58,63], Gm=[31,43,50,55,58,62], Ab=[32,44,51,56,60,63],
  Cm=[36,48,55,58,63,67], D=[38,45,50,54,57,62], Cs=[37,49,56,61,65,68])
LABELS={'piano':'钢琴','guitar':'木吉他','strings':'弦乐群','bass':'电贝司','drums':'鼓组'}

@lru_cache(85)
def key_sample(k,p):
    return sosfilt(butter(1,4500 if k=='g' else 3850,fs=S,output='sos'),
                   sample(k,p),axis=0).astype('f')

@lru_cache(None)
def clip(name):
    if not (ROOT/'samples/rhythm'/(name+'.mp3')).is_file():
        return rhythm(name)
    buf=subprocess.check_output(['ffmpeg','-v','error','-i',str(ROOT/'samples/rhythm'/(name+'.mp3')),
        '-ac','2','-ar',str(S),'-f','f32le','-'])
    return np.frombuffer(buf,'<f4').reshape(-1,2)

@lru_cache(None)
def bass(p):
    i=max(0,min(8,round((p-28)/3)))
    x=clip('E1 G1 As1 Cs2 E2 G2 As2 Cs3 E3'.split()[i])[1160:]
    a=pitched(x,S,p-28-3*i,5)
    a=sosfilt(butter(2,680,fs=S,output='sos'),a,axis=0).astype('f')
    a*=.075/rms(a[:16000])
    return a

@lru_cache(None)
def drum(k):
    name,lo,hi,d={'K':('kick',36,1700,5),'S':('snare',170,6700,9),
        'H':('hihat',5100,13000,19),'O':('hihat',4000,14000,3),
        'T':('tom1',82,3800,7),'U':('tom2',65,3300,6),'V':('tom3',60,3000,5)}[k]
    a=sosfilt(butter(2,[lo,hi],btype='bandpass',fs=S,output='sos'),clip(name),axis=0)
    a*=np.exp(-d*np.arange(len(a))/S)[:,None]
    return (a/rms(a[:2500])).astype('f')

@lru_cache(1)
def string_bank():
    preset=next((ROOT/'samples/strings').rglob('*.dspreset'),None)
    if not preset: return []
    group=next(g for g in ElementTree.parse(preset).findall(".//group[@enabled='true']")
               if 'M01_Mix' in g.get('name'))
    return [(int(z.get('rootNote')),preset.parent/z.get('path')) for z in group.findall('sample')]

@lru_cache(6)
def load_strings(path):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',wavfile.WavFileWarning)
        sr,x=wavfile.read(path)
    return sr,x.astype('f')/np.float32(2**(8*x.dtype.itemsize-1))

class Band:
    def __init__(self,folder,title,composer,key,tempo,seconds,clock,shift,order,style):
        self.folder,self.clock,self.shift=folder,clock,shift
        self.seconds,self.style=seconds,style
        self.rng=np.random.default_rng(2008+order)
        self.events=[]
        self.meta=dict(title=title,composer=composer,artist=composer,key=key,bpm=tempo,order=order,
            credit='MusicStudio · 器乐重编',cues=[['前奏',0]],mix=dict(
            violin=dict(lead_lufs=-17.65,backing_db=-1.65),
            guitar=dict(lead_lufs=-17.9,backing_db=-2.6,transpose=-12),
            piano=dict(lead_lufs=-17.9,backing_db=-2.85,transpose=0)))
        self.layers={k:np.zeros((int(S*seconds),2),'f') for k in LABELS}
        self.pads=[]

    def cue(self,title,b):
        self.meta['cues'].append([title,round(self.clock(b)-.085,3)])

    def line(self,b,pattern,db=0,instrument=None,pan=.12,octave=0):
        # Sixteenth-note grid. A hyphen extends, a dot breathes.
        parts=pattern.replace(' ','').split('|')
        for i,part in enumerate(parts):
            if len(parts)>1 and len(part)!=16:
                raise ValueError((b,i,part,len(part)))
        for match in re.finditer(r'([^.\-])(-*)',''.join(parts)):
            t=b+match.start()/4
            d=len(match[0])/4
            p=DEG[match[1]]+self.shift(t)+12*octave
            if instrument:
                self.play(instrument,t,p,d+.16,db*(.87 if d<.4 else 1),pan)
            else:
                self.events.append((t,p,d,db))

    def score(self):
        rows=[]
        for b,p,d,g in sorted(self.events):
            start=self.clock(b)+self.rng.normal(.014,.007)+(.016 if d>.73 else 0)
            end=self.clock(b+d)-.024
            tie=False
            if rows:
                last=rows[-1]
                gap=b-last['beat']-last['length']
                if gap<-.0001: raise ValueError((b,p,last))
                if gap<.01:
                    tie=bool(0<abs(p-last['pitch'])<=8 and start-last['start']>.207 and end-start>.153)
                    last['end']=start-(.002 if tie else .027)
            level=g+.57*np.sin((b%8)*np.pi/8)+(.1 if d>.4 else -.63)+self.rng.uniform(-.29,.27)
            rows.append(dict(start=start,end=end,pitch=p,beat=b,length=d,level=round(level,3),tie=tie))
        validate_notes(rows,self.seconds,self.meta['bpm'])
        print(self.meta['title'],len(rows),'notes',rows[0]['start'],rows[-1]['end'],flush=True)
        return rows

    def play(self,k,b,p,d,v,pan,delay=0):
        span=self.clock(b+d)-self.clock(b)
        tail={'p':.36,'g':.155,'b':.075}[k]
        src=bass(p) if k=='b' else key_sample(k,p)
        x=src[:round(S*(span+tail))].copy()
        n=min(len(x)//2,round(S*tail))
        x[-n:]*=np.cos(np.linspace(0,np.pi/2,n))[:,None]**2
        x[:240]*=np.linspace(.08,1,240)[:,None]
        t=self.clock(b)+self.rng.normal(.003,.004)+delay
        place(self.layers[{'p':'piano','g':'guitar','b':'bass'}[k]],
              x*np.sqrt([1-pan,1+pan])*v*self.rng.uniform(.95,1.05),t)

    def roll(self,k,b,ps,d,v,pan,lag=.011):
        for i,p in enumerate(ps):
            self.play(k,b,p,d,v*(1 if i==len(ps)-1 else .86),pan,i*lag)

    def strings(self):
        # Keep shared notes sounding across chord changes.
        runs={}
        for b,d,ps,v in self.pads:
            for i,p in enumerate(ps):
                lane=runs.setdefault(p,[])
                if lane and lane[-1][1]==b and b-lane[-1][0]<4 and abs(lane[-1][2]-v)<.004:
                    lane[-1][1]+=d
                else:
                    lane.append([b,b+d,v,[-.55,.1,.5][i]])
        zones=string_bank()
        for p,lane in runs.items():
            root=min(zones,key=lambda z:abs(z[0]-p))[0] if zones else p
            paths=[path for n,path in zones if n==root]
            for b,e,v,pan in lane:
                span=self.clock(e)-self.clock(b)+.47
                if paths:
                    sr,raw=load_strings(paths[self.rng.integers(len(paths))])
                    x=pitched(raw[int(sr*self.rng.uniform(.75,1.85)):],sr,p-root,span)
                else:
                    x=bowed(p,span,self.rng.integers(100000),pad=True)
                t=np.arange(len(x))/S
                env=np.sin(np.pi/2*np.clip(t/.42,0,1))*np.sin(np.pi/2*np.clip((span-t)/.55,0,1))
                place(self.layers['strings'],x*(env*v/rms(x))[:,None]*np.sqrt([1-pan,1+pan]),self.clock(b)-.18)
        load_strings.cache_clear()

    def kit(self,b,g,fill=False,crash=False,beats=4):
        bounce=self.style=='pop'
        def hit(t,k,a,pan=0):
            if t>=beats: return
            lag=(.016 if k=='S' else .009 if bounce and t%1 else 0)
            place(self.layers['drums'],drum(k)*a*g*np.sqrt([1-pan,1+pan])*self.rng.uniform(.93,1.06),
                  self.clock(b+t)+self.rng.normal(lag,.003))
        if crash: hit(0,'O',.022,.45)
        for i in range(4*beats-(4 if fill else 0)):
            if i%2 and (not bounce or i%4==1): continue
            hit(i/4,'H',(.008,.004,.006,.004)[i%4],-.32)
        for t in ([0,.75,1.5,2.5,3.75] if bounce else [0,1.5,2,2.75]):
            if not fill or t<beats-1: hit(t,'K',.067 if t%1==0 else .043)
        for t in [1,3]:
            if not fill or t<beats-1: hit(t,'S',.037,.08)
        if fill:
            for i,k in enumerate('STUV'):
                hit(beats-1+i*.25,k,[.033,.021,.026,.033][i],-.24+i*.18)

    def bar(self,b,symbols,mode='verse',g=1,fill=False,crash=False,beats=4):
        pop=self.style=='pop'
        full=mode in ('chorus','lift')
        bare=mode in ('intro','bare','end')
        if mode in ('chorus','lift','groove','bridge'):
            self.kit(b,g*(.94 if full else .65),fill,crash,beats)
        chords=symbols.split()
        lengths={1:[beats],2:[beats/2]*2,3:[1,1,2],4:[1]*4}[len(chords)]
        for sym,d in zip(chords,lengths):
            root,*ps=[p+self.shift(b) for p in CH[sym]]
            if mode not in ('intro','bare'):
                self.pads.append((b,d,ps[-3:],g*(.014 if full else .0085)))
            if not bare:
                self.play('b',b,root,min(d-.09,1.22) if full or pop else d-.14,.63*g,0)
                if (full or pop) and d>=2:
                    self.play('b',b+1.5,root+7 if sym!='B' else root,.39,.42*g,0)
                    if d==4: self.play('b',b+2,root,1.79,.54*g,0)
            if mode=='end':
                self.roll('p',b,[root,*ps[-4:]],d+.9,.25*g,.13,.029)
                self.roll('g',b,ps,d,.17*g,-.45,.022)
                b+=d
                continue
            # Open voicings leave the centre clear for the melody.
            pv=(.165 if pop else .23)*g
            self.roll('p',b,[root,ps[1],ps[2],ps[3]],d-.09,pv,.24,.014)
            if d>=2 and not pop:
                for t,i in [(.5,1),(1,3),(1.5,2),(2,0),(2.5,2),(3,4),(3.5,3)]:
                    if t<d:self.play('p',b+t,ps[i],.91,pv*(.76 if t%1 else .93),.27)
            if pop and mode!='intro':
                self.roll('p',b+.75,ps[-3:],.28,pv*.73,.31)
                if d>=2:self.play('p',b+1.5,ps[-1],.48,pv,.34)
            if mode!='intro':
                for j in range(0,int(d),2):
                    if full:
                        pattern=[(0,.68,.203),( .75,.17,.092),(1,.36,.158),(1.5,.26,.116)]
                        for t,span,v in pattern:
                            if j+t>=d:continue
                            self.roll('g',b+j+t,ps if t%1==0 else ps[-1:-4:-1],span,g*v,-.47,.008)
                    else:
                        pat=[(0,0),(.5,2),(.75,3),(1.25,4),(1.5,2),(1.75,3)] if pop else [(0,0),(.5,2),(1,4),(1.5,3)]
                        for t,i in pat:
                            if j+t<d:self.play('g',b+j+t,ps[i],.67,g*(.3 if i in (0,4) else .23),-.41)
            b+=d

    def publish(self,check=False):
        rows=self.score()
        if check:return
        self.strings()
        stems.shared_hall([self.layers[k] for k in ('piano','guitar','strings')],2)
        for x in self.layers.values():
            x[-3*S:]*=np.linspace(1,0,3*S)[:,None]
        master(sum(self.layers.values()),-18.5,layers=self.layers.values())
        for name,data in [('notes',rows),('song',self.meta)]:
            (self.folder/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        stems.build(self.folder.name,self.layers,LABELS)
