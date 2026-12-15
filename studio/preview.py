"""Package the example projects as a portable compressed listening copy."""
import base64
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from . import ROOT


def encode(src, dest, quality):
    dest.parent.mkdir(exist_ok=True,parents=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(src),'-map_metadata','-1',
                    '-c:a','libmp3lame','-q:a',str(quality),'-ar','48000','-ac','2',str(dest)],check=True)


def compress(songs,projects):
    demo=ROOT/'demo'
    for song in songs:
        name=song['id']
        folder=demo/'output'/name
        song['mixer']='#mix/'+name
        for item in song['tracks']:
            source=ROOT/item['src']
            target=folder/(item['id']+'.mp3')
            encode(source.with_suffix('.wav'),target,4)
            item['src']=target.relative_to(demo).as_posix()
            files={'MP3':item['src']}
            if '主奏 MIDI' in item['files']:
                midi=target.with_suffix('.mid')
                shutil.copyfile(ROOT/item['files']['主奏 MIDI'],midi)
                files['主奏 MIDI']=midi.relative_to(demo).as_posix()
            item['files']=files
        project=projects[name]
        project['preview']=True
        stems=folder/'stems'
        stems.mkdir(exist_ok=True)
        with TemporaryDirectory() as tmp:
            for track in project['leads']+project['tracks']:
                key=track['id']
                out=Path(tmp)/'part.mp3'
                encode(ROOT/'output'/name/'stems'/(key+'.wav'),out,6)
                data=base64.b64encode(out.read_bytes()).decode('ascii')
                (stems/(key+'.js')).write_text(f'receiveStem("{key}",["{data}"]);',encoding='ascii')


if __name__=='__main__':
    from .player import build
    build(preview=True)
