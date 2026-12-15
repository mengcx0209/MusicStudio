"""Render a tiny real arrangement outside the user's library."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from studio import arrange, score, player, render, stems, ROOT
from studio.instruments import BANK


class OnePass(unittest.TestCase):
    def test_fresh_arrangement_and_one_lead_update(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            folder=base/'songs'/'demo'
            folder.mkdir(parents=True)
            meta=dict(title='试音',key='D',bpm=88)
            melody=[dict(pitch=69,start=.42,end=1.05),dict(pitch=71,start=1.06,end=1.85,tie=True)]
            events=[dict(instrument='piano',start=.02,pitches=[50,57,62],duration=1.15,gain=.42),
                    dict(instrument='guitar',start=1.2,pitches=[43,50,59],duration=1,gain=.42)]
            for key,obj in [('song',meta),('notes',melody),('arrangement',dict(events=events,seconds=3))]:
                (folder/(key+'.json')).write_text(json.dumps(obj),encoding='utf8')
            with patch.object(score,'ROOT',base),patch.object(stems,'ROOT',base),patch.object(arrange,'ROOT',base), \
                 patch.object(player,'build') as update,patch.object(render,'render_lead',wraps=render.render_lead) as lead:
                arrange.build('demo')
                update.assert_called_once()
                self.assertEqual([args.args[1] for args in lead.call_args_list],list(BANK))
                song=score.Song.load('demo')
                out=song.output
                for name in BANK:
                    for file in ('mix.wav','mix.mp3','melody.mid'):
                        self.assertGreater((out/name/file).stat().st_size,0)
                d=out/'stems'
                info=json.loads((d/'manifest.json').read_text(encoding='utf8'))
                self.assertEqual([s['id'] for s in info['tracks']],['piano','guitar'])
                self.assertEqual(len(info['leads']),3)
                bed=stems.pcm(d/'piano.wav')+stems.pcm(d/'guitar.wav')
                np.testing.assert_allclose(bed,info['base']*stems.pcm(song.backing),atol=2e-6)
                before={p:p.stat().st_mtime_ns for p in d.glob('*.wav') if p.name!='lead-guitar.wav'}
                lead.reset_mock()
                stems.render_versions(song,['guitar'])
                lead.assert_called_once_with(song,'guitar')
                for p,mtime in before.items():
                    self.assertEqual(p.stat().st_mtime_ns,mtime)
                info=json.loads((d/'manifest.json').read_text(encoding='utf8'))
                self.assertEqual(len(info['leads']),3)
                self.assertEqual(len(info['tracks']),2)
