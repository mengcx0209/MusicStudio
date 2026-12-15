"""Two short original studies for the included six-channel band."""
from . import ROOT
from .session_band import Band


def session(key,title,bpm,style,steps,order):
    folder=ROOT/'songs'/key
    folder.mkdir(parents=True, exist_ok=True)
    clock=lambda b: .12+60*b/bpm
    s=Band(folder,title,'MusicStudio',('D' if steps else 'C'),bpm,round(clock(32)+1.8),
           clock,lambda b:steps,order,style)
    s.cue('主题',4)
    s.cue('变奏',16)
    s.cue('收束',28)
    return s


def lantern():
    s=session('lantern','灯火小径',88,'ballad',2,0)
    s.line(0,'3-5- A--- 6-5- 3---',.48,'p',-.15)
    s.line(4,'5--- 6-A- B--- A-5-|6--- 3-2- 3--- --..|4-6- A--- 5--- 2-3-',-.72)
    s.line(16,'5-6- C--- B-A- 5---|6--A 6-3- 4--- 3-2-|1-3- 6--- 5-2- 3---',.47)
    s.line(28,'A--- -------- ....',-.75)
    for i,sym in enumerate(['C','Em','Am','F G','C B','Am F','Dm G','C']):
        mode=['intro','verse','verse','groove','chorus','chorus','groove','end'][i]
        s.bar(i*4,sym,mode,.93,fill=i==3,crash=i==4)
    s.roll('p',29,[62,66,69,74],3,.23,.15,.072)
    s.publish()


def kite():
    s=session('kite','风筝来信',116,'pop',0,1)
    s.line(0,'6-3- 5--3 2-1- 2-3-',.42,'g',-.15)
    s.line(4,'..36 6-5- 3--2 1-2-|3--5 6-5- 3--- ..35|6-6- 5--3 2-3- 5-..',-.53)
    s.line(16,'..5A A--6 5-3- 5-6-|C--B A-6- 5--- ..32|1-3- 4--6 5-2- 3-5-',.71)
    s.line(28,'A----5-- 3-1- --..',-.32)
    for i,sym in enumerate(['F G','Am G','C Em','F G','F G','Am Em','Dm G','C']):
        mode=['intro','groove','groove','groove','chorus','chorus','chorus','end'][i]
        s.bar(i*4,sym,mode,.96,fill=i in (3,6),crash=i==4)
    s.publish()


def build():
    lantern()
    kite()
