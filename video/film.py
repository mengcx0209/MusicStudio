"""Render the continuous sunny lakeside shot and mux the existing audio master."""
import ctypes as ct
from pathlib import Path
import math,os,subprocess as sp,sys,time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter1d
from scipy.io import wavfile
cu=ct.WinDLL('nvcuda.dll')
ptr=ct.c_void_p
def check(rc):
    if rc: raise RuntimeError('CUDA result '+str(rc))

class Buffer:
    def __init__(self,n):
        self.addr=ptr()
        self.size=n
        check(cu.cuMemAlloc_v2(ct.byref(self.addr),ct.c_size_t(n)))
    def upload(self,src):
        assert src.flags.c_contiguous and src.nbytes<=self.size
        check(cu.cuMemcpyHtoD_v2(self.addr,ptr(src.ctypes.data),ct.c_size_t(src.nbytes)))
        return self

BASE=Path(__file__).resolve().parent
WAV=Path(sys.argv[1]).resolve()
name=str(Path(sys.argv[2]).resolve())
title_text,caption=sys.argv[3:5]
wide='--wide' in sys.argv
W,H,FPS=(1920,1080,30) if wide else (1080,1920,30)
os.chdir(BASE)
SR,audio=wavfile.read(WAV)
# Align the first audible transient with the one-second mark.
attack=int(np.argmax(np.abs(audio[:SR].astype(float)).max(axis=1)>2**31*10**(-55/20)))
DELAY=SR-attack
audio=np.pad(audio,((DELAY,0),(0,0)))
LENGTH=len(audio)/SR
print('Music onset, delay, length:',attack/SR,DELAY/SR,LENGTH)
FRAMES=math.ceil(FPS*LENGTH)

def compile_cuda():
    dll=os.add_dll_directory(os.environ['CUDA_PATH']+'/bin')
    nv=ct.WinDLL('nvrtc64_120_0.dll')
    program=ct.c_void_p()
    assert not nv.nvrtcCreateProgram(ct.byref(program),Path('morning.cu').read_bytes(),b'morning.cu',0,None,None)
    opts=[f'-DW={W}'.encode(),f'-DH={H}'.encode(),b'--use_fast_math',b'--gpu-architecture=compute_86']
    rc=nv.nvrtcCompileProgram(program,len(opts),(ct.c_char_p*len(opts))(*opts))
    size=ct.c_size_t()
    if rc:
        nv.nvrtcGetProgramLogSize(program,ct.byref(size))
        log=ct.create_string_buffer(size.value)
        nv.nvrtcGetProgramLog(program,log)
        raise ValueError(log.value.decode())
    nv.nvrtcGetPTXSize(program,ct.byref(size))
    ptx=ct.create_string_buffer(size.value)
    assert not nv.nvrtcGetPTX(program,ptx)
    nv.nvrtcDestroyProgram(ct.byref(program))
    check(cu.cuInit(0))
    ctx=ptr()
    check(cu.cuCtxCreate_v2(ct.byref(ctx),0,0))
    mod=ptr()
    check(cu.cuModuleLoadData(ct.byref(mod),ptx))
    return mod

def lettering():
    scale=3
    mask=Image.new("L",(W*scale,H*scale))
    d=ImageDraw.Draw(mask)
    cx=537 if wide else 540
    label=372 if wide else 539
    def line(word,y,size,spacing,face,weight=None):
        font=ImageFont.truetype('C:/Windows/Fonts/'+face,size*scale)
        if weight:font.set_variation_by_axes([weight])
        for j,c in enumerate(word):
            x=cx+(j-(len(word)-1)*.5)*(size+spacing)
            l,top,r,bottom=d.textbbox((0,0),c,font=font)
            d.text((scale*x-(l+r)*.5,scale*y-(top+bottom)*.5),c,font=font,fill=255)
    line(title_text,227 if wide else 359,min(182 if wide else 228,900//len(title_text)-16),16,'STXINGKA.TTF')
    line(caption,label,34 if wide else 36,17,'NotoSerifSC-VF.ttf',480)
    for sign in (-1,1):
        x=cx+sign*157
        d.line((x*3,label*3,(x+sign*49)*3,label*3),fill=185,width=3)
        d.polygon([((x+a)*3,(label+b)*3) for a,b in [(-5,0),(0,-3),(5,0),(0,3)]],fill=244)
    return np.array(mask.resize((W,H),Image.Resampling.LANCZOS))

def features():
    hop=SR//FPS
    voice=audio.astype('f').mean(axis=1)/2147483648.
    buf=np.pad(voice,(4096,8192))
    window=np.hanning(8192)
    hz=np.fft.rfftfreq(8192,1/SR)
    bands=np.geomspace(160,6400,48)
    filters=np.exp(-.5*((np.log2(np.maximum(hz,1)[None,:]/bands[:,None]))/.093)**2)
    spec=[]
    for i in range(0,FRAMES,96):
        frames=np.lib.stride_tricks.sliding_window_view(buf[i*hop:],8192)[::hop][:min(96,FRAMES-i)]
        spec.extend(abs(np.fft.rfft(window*frames,axis=1))**2 @ filters.T)
    v=np.sqrt(spec)
    power=np.sqrt((v*v).sum(1))
    power=gaussian_filter1d(np.clip(power/np.percentile(power,94),0,1),10)
    levels=np.clip((20*np.log10(v/(np.percentile(v,97,axis=0)+.0001)+1e-7)+28)/31,0,1)
    levels=gaussian_filter1d(gaussian_filter1d(levels,1.35,axis=0),.61,axis=1)
    levels*=np.cos(np.linspace(0,np.pi/2,48))**.88
    bars=1.2+28*levels**1.72
    return np.ascontiguousarray(np.concatenate([bars[:,::-1],bars[:,1:]],axis=1),dtype='f'),power

class Flight:
    def __init__(self):
        rng=np.random.default_rng(420)
        self.flock=rng.random((7,6)).tolist()
        self.glints=rng.random((145,5)).tolist()
    def draw(self,t,power,night):
        pts=[]
        for u,v,w,a,b in self.glints:
            x=1283+(u-.5)*(160+v*233)
            y=722+v*260
            if x>1490-1.5*(y-855):continue
            k=max(0,math.sin(t*(1.75+a*2.9)+6.28*b))**8
            if k<.03:continue
            x+=6*math.sin(t*.67+w*6.28)
            y+=1.5*math.sin(t*1.4+u*6.28)
            if not wide:
                x=(x*1672/1920-816)*1920/941
                y=y*1920/1080
            pts.append((x,y,(.86+1.6*a)*(1 if wide else 1.53),k*(.27+.59*w),1,0,0,0))
        for start,dur,count,direction,height in [(0,23,4,1,951),(39,24,3,-1,991),(68,25,5,1,869),
                  (102,20,3,-1,984),(131,25,6,1,880),(162,19,3,-1,941),(184,21,4,1,1012)]:
            if not start<t<start+dur:continue
            q=(t-start)/dur
            for j,(a,b,c,d,e,f) in enumerate(self.flock[:count]):
                x=W/2+direction*((q-.5)*(W+530)-j*42-17*a+11*math.sin(t*.91+b*6))
                if x<-30 or x>W+30:continue
                y=(height if not wide else 547+(height-900)*.47)+(b-.5)*70-49*math.sin(q*3.14)+12*math.sin(q*5+j*.88)
                strength=min(1,(1-q)*12,q*12)*(.64+.23*a)
                bank=.23*math.sin(.78*t+6*b)
                stroke=(.5+.5*math.sin(t*1.12+6*a))**2
                flap=-.18+.12*math.sin(.77*t+6*d)+stroke*.94*math.sin(t*(10+2*e)+6*f)
                pts.append((x,y,(9+9*c)*(.83 if wide else 1),strength,2,flap,math.cos(bank),math.sin(bank)))
        return np.asarray(pts,dtype='f')

def render(mode):
    scale=f'scale={W}:{H}:flags=lanczos'
    vf=scale if wide else 'crop=529:941:816:0,'+scale
    artbytes=sp.check_output(['ffmpeg','-v','error','-i','morning.png','-vf',vf,
                '-pix_fmt','rgba','-f','rawvideo','pipe:1'])
    mod=compile_cuda()
    functions={s:ptr() for s in ['scene','objects','encode']}
    for s,handle in functions.items():
        check(cu.cuModuleGetFunction(ct.byref(handle),mod,s.encode()))
    def run(name,grid,block,*args):
        values=[v.addr if isinstance(v,Buffer) else ct.c_float(v) for v in args]
        params=(ptr*len(values))(*(ct.addressof(v) for v in values))
        check(cu.cuLaunchKernel(functions[name],*grid,1,*block,1,0,ptr(),params,ptr()))
    img=Buffer(H*W*16)
    frame=Buffer(H*W*3//2)
    host=np.empty(frame.size,np.uint8)
    art=Buffer(W*H*4).upload(np.frombuffer(artbytes,np.uint8))
    title=Buffer(W*H).upload(lettering())
    small=Buffer(95*4)
    obj=Buffer(330*8*4)
    flight=Flight()
    frames,vol=features()
    def one(i):
        t=i/FPS
        power=vol[i]
        night=.08+.62*(t/LENGTH)**1.45+.09*math.sin(.039*t)
        items=flight.draw(t,power,night)
        small.upload(frames[i])
        obj.upload(items)
        alpha=min(1,max(0,(LENGTH-t-1.5)/3))
        fade=min(1,(LENGTH-t)/2.23)
        run('scene',((W+31)//32,(H+7)//8),(32,8),art,title,small,img,t,power,night,alpha*alpha*(3-2*alpha))
        if len(items):run('objects',(len(items),1),(128,1),img,obj)

        run('encode',((W+63)//64,(H+15)//16),(32,8),img,frame,fade*fade*(3-2*fade))
        check(cu.cuMemcpyDtoH_v2(ptr(host.ctypes.data),frame.addr,ct.c_size_t(frame.size)))
        return memoryview(host).cast('B')
    raw=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','nv12','-s',f'{W}x{H}',
         '-framerate',str(FPS),'-colorspace','bt709','-i','pipe:0']
    if mode=='preview':
        for i in (min(FRAMES-1,11*FPS),):
            sp.run(raw+['-frames:v','1',f'{name}-{i//FPS}.png'],input=one(i),check=True)
        return
    target=name+'.mp4' if mode=='full' else 'test.mp4'
    count=FRAMES if mode=='full' else FPS*6
    cmd=raw+['-i',str(WAV),'-map','0:v','-map','1:a','-c:v','h264_nvenc','-preset','p5',
        '-rc','vbr','-cq','18','-b:v','0','-maxrate','12M','-bufsize','24M','-g','60','-bf','3',
        '-profile:v','high','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
        '-af',f'adelay={DELAY}S:all=1','-c:a','aac','-b:a','320k','-ar','48000','-movflags','+faststart',
        '-metadata','title='+title_text+' · '+caption]
    if mode!='full': cmd+=['-t','6']
    proc=sp.Popen(cmd+[target],stdin=sp.PIPE,bufsize=8*1024*1024)
    start=time.monotonic()
    for i in range(count):
        proc.stdin.write(one(i))
        if (i+1)%600==0:print(i+1,count,round((i+1)/(time.monotonic()-start),2),'fps',flush=True)
    proc.stdin.close()
    if proc.wait(): raise RuntimeError('FFmpeg 导出失败')
    print(target,round(time.monotonic()-start,2),'seconds',flush=True)

if __name__=='__main__':
    render('preview' if '--preview' in sys.argv else 'full')
