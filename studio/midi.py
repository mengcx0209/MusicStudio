"""Standard MIDI file type 0. Quantize playback seconds only at the final tick."""
import struct

from .instruments import BANK


def variable_length(value):
    parts = [value & 127]
    while value > 127:
        value >>= 7
        parts.append(128 | (value & 127))
    return bytes(reversed(parts))


def encode(song, name):
    inst = BANK[name]
    ppq = 960
    tempo = round(60_000_000/song.meta['bpm'])
    ticks = ppq*1_000_000/tempo
    events = []
    next_start = {}
    for note in reversed(inst.score(song)):
        p = note['pitch']
        start = round(note['start']*ticks)
        off = round(note['end']*ticks)
        stop = max(start+1, min(off, next_start.get(p, off)))
        velocity = min(127, max(1, round(76+1.65*note['level']-5*note['tie'])))
        events.append((start, bytes([144, p, velocity])))
        events.append((stop, bytes([128, p, 0])))
        next_start[p] = start
    data = bytearray(b'\0\xff\x51\x03'+tempo.to_bytes(3, 'big'))
    data.extend([0, 192, inst.program])
    last = 0
    for t, event in sorted(events):
        data.extend(variable_length(t-last))
        data.extend(event)
        last = t
    data.extend(variable_length(max(0, round(song.seconds*ticks)-last)))
    data.extend(b'\xff\x2f\0')
    return struct.pack('>4sIHHH4sI', b'MThd', 6, 0, 1, ppq, b'MTrk', len(data)) + data


def save(song, name):
    path = song.output / name / 'melody.mid'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode(song, name))
