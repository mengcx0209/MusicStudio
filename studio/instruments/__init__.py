"""Instrument modules expose render(notes, frames) -> stereo float array."""
from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Instrument:
    name: str
    label: str
    transpose: int
    lowest: int
    highest: int
    program: int
    lead_lufs: float
    backing_db: float

    def score(self, song):
        shift = song.meta.get('mix', {}).get(self.name, {}).get('transpose', self.transpose)
        notes = [dict(n, pitch=n['pitch'] + shift) for n in song.notes]
        for i, note in enumerate(notes, 1):
            if type(note['pitch']) is not int or not self.lowest <= note['pitch'] <= self.highest:
                raise ValueError(f'{song.id} 第 {i} 个音超出{self.label}音域，请调整 transpose')
        return notes

    def render(self, notes, frames):
        return import_module('.'+self.name, __name__).render(notes, frames)


BANK = {inst.name: inst for inst in (
    Instrument('violin', '小提琴', 0, 55, 88, 40, -17.6, -2.1),
    Instrument('guitar', '木吉他', -12, 40, 76, 25, -18.35, -2.65),
    Instrument('piano', '钢琴', -12, 33, 96, 0, -18, -3),
)}
