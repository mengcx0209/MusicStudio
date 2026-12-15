import json
import unittest
import wave

import numpy as np

from studio import RATE, ROOT
from studio.arrange import expand, accompaniment
from studio.audio import place
from studio.instruments import BANK
from studio.midi import encode, variable_length
from studio.score import Song, validate_notes


class StudioTests(unittest.TestCase):
    def test_invalid_score(self):
        for events in ([], [(1, 0)], [(-1, 1)], [(0, 11)], [(1, 2), (0, 1)]):
            with self.assertRaises(ValueError):
                validate_notes([dict(start=a, end=b, pitch=60) for a,b in events], 10, 88)

    def test_shared_score(self):
        s = Song.load('practice')
        self.assertGreater(len(s.notes), 12)
        self.assertGreater(s.notes[0]['start'],0)
        self.assertGreater(s.seconds,s.notes[-1]['end'])
        v, g = BANK['violin'].score(s), BANK['guitar'].score(s)
        self.assertEqual([n['start'] for n in v], [n['start'] for n in g])
        self.assertTrue(all(a['pitch']-b['pitch']==12 for a,b in zip(v,g)))
        self.assertEqual(v, s.notes)

    def test_clip_at_edges(self):
        y = np.zeros((10,2))
        place(y, np.ones((6,2)), -3/RATE)
        place(y, np.ones((6,2)), 8/RATE)
        self.assertEqual(y.sum(), 10)
        self.assertEqual(y[3:8].sum(), 0)

    def test_midi(self):
        self.assertEqual(variable_length(128), b'\x81\x00')
        song = Song.load('practice')
        data = encode(song, 'piano')
        self.assertEqual(data[:4], b'MThd')
        self.assertEqual(int.from_bytes(data[18:22], 'big'), len(data)-22)
        self.assertTrue(data.endswith(b'\xff\x2f\0'))

    def test_arrangement(self):
        chords = [dict(instrument='piano', pitches=[48,55,60], start=0, duration=1),
                  dict(instrument='guitar', pitches=[52,55,60], start=1, duration=.65)]
        self.assertEqual(len(list(expand(chords))), 6)
        mix = accompaniment(chords, 3)
        self.assertEqual(mix.shape, (RATE*3,2))
        self.assertTrue(.1 < abs(mix).max() < 1)

    def test_public_demo(self):
        demo = ROOT / 'demo'
        data = json.loads((demo/'catalog.json').read_text(encoding='utf8'))
        html = (demo/'index.html').read_text(encoding='utf8')
        self.assertNotIn('@@',html)
        for song in data['songs']:
            self.assertIn(song['title'],html)
            self.assertEqual([t['id'] for t in song['tracks']], [*BANK,'backing'])
            for t in song['tracks']:
                self.assertTrue((demo/t['src']).is_file())
                self.assertIn(t['src'],html)
        for key, project in data['projects'].items():
            for track in project['leads']+project['tracks']:
                self.assertTrue((demo/'output'/key/'stems'/(track['id']+'.js')).is_file())

    def test_library(self):
        page = (ROOT/'index.html').read_text(encoding='utf8')
        self.assertNotIn('morning.png', page)
        self.assertNotIn('@@', page)
        for asset in ['player.css', 'player.js']:
            self.assertIn((ROOT/'studio'/asset).read_text(encoding='utf8'), page)
        catalog = json.JSONDecoder().raw_decode(page.split('const songs=',1)[1])[0]
        for entry in catalog:
            s = Song.load(entry['id'])
            self.assertEqual(entry['artist'], s.meta.get('artist', ''))
            for track in entry['tracks']:
                self.assertTrue((ROOT/track['src']).is_file())
                self.assertEqual(len(track['wave']), 240)
                for file in track['files'].values():
                    self.assertTrue((ROOT/file).is_file(), file)
                if track['id']=='backing':
                    continue
                with wave.open(str(ROOT/track['files']['WAV']), 'rb') as wav:
                    self.assertEqual((wav.getnframes(),wav.getnchannels(),wav.getsampwidth(),
                                      wav.getframerate()), (s.frames,2,3,RATE))
                mid = track['files'].get('主奏 MIDI')
                if mid:
                    self.assertEqual((ROOT/mid).read_bytes(), encode(s, track['id']))


if __name__ == '__main__':
    unittest.main()
