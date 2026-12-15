"""A song's backing and notes share one clock, in playback seconds."""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import wave

from . import ROOT, RATE


def song_ids():
    return sorted(p.parent.name for p in (ROOT / 'songs').glob('*/song.json'))


def validate_notes(rows, seconds, bpm):
    if not rows:
        raise ValueError('曲谱为空')
    last = -1
    for index, note in enumerate(rows, 1):
        a, b, p = (note.get(k) for k in ('start', 'end', 'pitch'))
        if not (isinstance(a, (float, int)) and isinstance(b, (float, int))
                and 0 <= a < b <= seconds and a > last and b-a >= .05
                and type(p) is int and 0 <= p <= 127):
            raise ValueError(f'第 {index} 个音的时间、顺序或音高有误 {note}')
        last = a
        note.setdefault('beat', a*bpm/60)
        note.setdefault('length', (b-a)*bpm/60)
        note.setdefault('tie', False)
        note.setdefault('level', 0)
        if (not isinstance(note['tie'], bool) or not -30 <= note['level'] <= 30
                or not math.isfinite(note['beat']) or not note['length'] > 0):
            raise ValueError(f'第 {index} 个音的演奏参数有误')
    return rows


@dataclass
class Song:
    id: str
    meta: dict
    notes: list
    frames: int
    backing: Path

    @property
    def seconds(self):
        return self.frames / RATE

    @property
    def output(self):
        return ROOT / 'output' / self.id

    @classmethod
    def load(cls, name, *, backing=None):
        if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
            raise ValueError('请使用英文、数字、连字符或下划线作为歌曲目录名')
        folder = ROOT / 'songs' / name
        meta = json.loads((folder / 'song.json').read_text(encoding='utf-8-sig'))
        notes = json.loads((folder / 'notes.json').read_text(encoding='utf-8-sig'))
        path = backing if backing is not None else folder / 'backing.wav'
        with wave.open(str(path), 'rb') as f:
            frames = f.getnframes()
            if f.getframerate() != RATE or f.getnchannels() != 2 or f.getsampwidth() not in (2, 3, 4):
                raise ValueError(f'{path} 请使用 48 kHz 双声道 PCM WAV')
        if not meta['title'] or not meta['key'] or not 4 <= meta['bpm'] <= 400:
            raise ValueError(f'{name} 歌名、调性或速度有误')
        previous = -1
        for label, at in meta.setdefault('cues', [['开始', 0]]):
            if not label or not 0 <= at < frames/RATE or at < previous:
                raise ValueError(f'段落位置有误 {label}')
            previous = at
        validate_notes(notes, frames/RATE, meta['bpm'])
        return cls(name, meta, notes, frames, path)
