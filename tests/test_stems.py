import json
import unittest
import wave

import numpy as np
from studio import ROOT, RATE
from studio.audio import hall, master
from studio.score import Song
from studio.stems import shared_hall


class StemTests(unittest.TestCase):
    def test_linear_mix(self):
        rng = np.random.default_rng(44)
        channels = [rng.normal(0, .04, (RATE,2)).astype('f') for _ in range(3)]
        expected = hall(sum(channels),1)
        shared_hall(channels,1)
        np.testing.assert_allclose(sum(channels),expected,atol=.000001)
        total = master(sum(channels),-18,layers=channels)
        np.testing.assert_allclose(sum(channels),total,atol=.000001)

    def test_manifest(self):
        song=Song.load('practice')
        folder=song.output/'stems'
        manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))
        self.assertEqual(len(manifest['tracks']),5)
        self.assertEqual(len(manifest['leads']),3)
        for data in manifest['tracks']+manifest['leads']:
            self.assertEqual(len(data['wave']),1200)
            self.assertTrue((folder/(data['id']+'.js')).is_file())
            with wave.open(str(folder/(data['id']+'.wav'))) as f:
                self.assertEqual((f.getnframes(),f.getframerate(),f.getnchannels(),f.getsampwidth()),
                                 (song.frames,RATE,2,3))
        for page in ['mixer.html','mixer-practice.html','index.html']:
            html=(ROOT/page).read_text(encoding='utf8')
            self.assertNotIn('@@',html)
            self.assertIn('六轨练习',html)
