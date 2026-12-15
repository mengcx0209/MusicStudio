"""Read the stereo 24-bit, delta-coded NCW recordings of Solo Violin Legato."""
from pathlib import Path
from functools import lru_cache
import os
import struct
import numpy as np

SAMPLES = Path(os.getenv("MUSICSTUDIO_PS", Path(__file__).resolve().parents[2] / "samples/violin"))
INDEX = {}
for path in SAMPLES.glob('perf002_*.ncw'):
    _, kind, *rest, note = path.stem.split('_')
    if kind == 'int':
        kind = int(rest[0][2:]) * (-1 if rest[0][:2]=='dn' else 1)
    INDEX.setdefault(kind, {})[int(note)] = path


@lru_cache(None)
def bit_positions(width):
    bits = np.arange(511, dtype=np.int32) * width
    return bits//8, bits%8


@lru_cache(80)
def decode(path):
    data = path.read_bytes()
    channels, bits, rate, n, table, start, size = struct.unpack_from('<HHIIIII',data,8)
    assert (channels,bits,rate)==(2,24,48000) and len(data)==start+size
    offsets = np.frombuffer(data,'<u4',count=(n+511)//512,offset=table)
    frames = np.empty((len(offsets),512,2),np.int32)
    mid_side = np.empty(len(offsets),bool)
    words = np.frombuffer(data+b'\0\0\0',dtype=np.uint8)
    packed = np.lib.stride_tricks.sliding_window_view(words,4).view('<u4')[:,0]
    for i,offset in enumerate(offsets):
        pos = start + int(offset)
        for channel in range(2):
            magic,base,width,flags,_ = struct.unpack_from('<IihHI',data,pos)
            assert magic==0x3e9a0c16 and 0 < width <= 24 and flags in (0,1)
            mid_side[i] = flags
            idx,shift = bit_positions(width)
            codes = (packed[pos+16+idx] >> shift) & ((1<<width)-1)
            sign = 1 << (width-1)
            frames[i,0,channel] = base
            frames[i,1:,channel] = (codes^sign)-sign
            pos += 16+width*64
    np.cumsum(frames,axis=1,dtype=np.int32,out=frames)
    m,s = frames[mid_side].transpose(2,0,1)
    frames[mid_side, :, 0] = m+s
    frames[mid_side, :, 1] = m-s
    return frames.reshape(-1,2)[:n].astype('float32')/np.float32(8388608)


def choose(kind, source):
    bank = INDEX[kind]
    original = min(bank,key=lambda k:(abs(source-k),k))
    return decode(bank[original]), original
