"""Read MIDI 0/1 files as note events measured in quarter notes."""
from collections import defaultdict, deque
from io import BytesIO
from pathlib import Path
from struct import unpack


def number(stream):
    n = 0
    for _ in range(4):
        b = stream.read(1)[0]
        n = n * 128 + (b & 127)
        if b < 128:
            return n
    raise ValueError('Invalid MIDI variable length')


def read(path):
    f = BytesIO(Path(path).read_bytes())
    marker, length, fmt, count, ppq = unpack('>4sIHHH', f.read(14))
    if marker != b'MThd' or fmt > 1 or not 0 < ppq < 32768:
        raise ValueError('Expected MIDI type 0 or 1 with metrical timing')
    f.seek(8+length)
    tracks = []
    tempos = []
    for _ in range(count):
        token, length = unpack('>4sI', f.read(8))
        if token != b'MTrk':
            raise ValueError('Invalid track')
        stream = BytesIO(f.read(length))
        notes, programs, labels = [], [], []
        active = defaultdict(deque)
        tick = status = 0
        name = ''
        while stream.tell() < length:
            tick += number(stream)
            beat = tick / ppq
            b = stream.read(1)[0]
            if b == 255:
                kind = stream.read(1)[0]
                value = stream.read(number(stream))
                if kind == 81:
                    tempos.append((beat, 60000000/int.from_bytes(value, 'big')))
                if kind == 3:
                    name = value.decode('latin1').strip()
                if kind == 6:
                    labels.append((beat, value.decode('latin1')))
                if kind == 47:
                    break
                continue
            if b in (240,247):
                stream.read(number(stream))
                continue
            if b >= 128:
                status = b
                b = stream.read(1)[0]
            cmd, ch = status >> 4, status & 15
            v = 0 if cmd in (12,13) else stream.read(1)[0]
            if cmd == 12:
                programs.append((beat, ch, b))
            if cmd == 9 and v:
                active[ch,b].append((beat,v))
            elif cmd in (8,9) and active[ch,b]:
                start, velocity = active[ch,b].popleft()
                notes.append((start,b,beat-start,velocity,ch))
        tracks.append(dict(name=name, programs=programs, notes=sorted(notes), markers=labels))
    return tracks, sorted(tempos)
