"""Local synth exercise for testing the six-channel renderer without sample libraries."""
from . import ROOT
from .session_band import Band


def build():
    folder = ROOT / 'songs' / 'practice'
    folder.mkdir(parents=True, exist_ok=True)

    def clock(beat):
        return .12 + 60*beat/96

    band = Band(folder, '六轨练习', 'MusicStudio', 'C', 96, 12,
                clock, lambda beat: 0, 0, 'ballad')
    band.cue('合奏', 4)
    band.line(0, '1-3- 5--6 3--- --..|4--5 6-5- 4--- 2-1-', -.7)
    band.line(8, '2-4- 6--- 5--2 3---|1--- ---- ---- ....', .42)
    for i, chord in enumerate(['C', 'F', 'Dm G', 'C']):
        band.bar(i*4, chord, ['verse', 'groove', 'chorus', 'end'][i], .89)
    band.publish()
