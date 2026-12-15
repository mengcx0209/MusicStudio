"""Split an arrangement at its instrument buses and package it for file:// playback."""
import base64
import json
import re
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from . import RATE, ROOT, midi, render
from .audio import hall, write_wave
from .instruments import BANK
from .score import Song


def shared_hall(layers, room):
    """Use the ensemble's wet gain for every instrument, retaining linear summation."""
    wet = [hall(x, room, return_wet=True) for x in layers]
    scale = np.std(sum(layers)) / max(1e-8, np.std(sum(wet)))
    for x, w in zip(layers, wet):
        w *= scale
        x += w * [.14, .185, .16, .15][room-1]


def pcm(path):
    sr, x = wavfile.read(path)
    if sr != RATE:
        raise ValueError(path)
    return x.astype('f') / np.float32(2**(x.dtype.itemsize*8-1))


def package(folder, name, label, x):
    """A local classic script carries lossless FLAC without file-origin fetch permissions."""
    wav = folder/(name+'.wav')
    write_wave(wav, np.ascontiguousarray(x))
    subprocess.run(['ffmpeg','-v','error','-i',str(wav),'-c:a','flac','-compression_level','3',
                    '-sample_fmt','s32',str(wav.with_suffix('.flac'))],check=True)
    with wav.with_suffix('.flac').open('rb') as f, wav.with_suffix('.js').open('wb') as out:
        out.write(('receiveStem("'+name+'",[').encode())
        while chunk := f.read(3*262144):
            out.write(b'"'+base64.b64encode(chunk)+b'",\n')
        out.write(b']);\n')
    wav.with_suffix('.flac').unlink()
    # One peak per bin. Silence is a real zero, including the opening rest of the soloist.
    step = len(x)//1200
    peak = np.max(abs(x[:step*1200].reshape(1200,step,2)),axis=(1,2))
    wave = np.rint((peak/max(.00001,peak.max()))**.61*100).astype(int)
    print(name,'peak',round(float(abs(x).max()),4))
    return dict(id=name,label=label,wave=wave.tolist())


def _previous(song, folder, backing, digest):
    """Keep existing accompaniment files when only a lead changes."""
    file=folder/'manifest.json'
    if not file.exists():
        return None
    old=json.loads(file.read_text(encoding='utf8'))
    if old.get('backing_hash') == digest:
        return old
    # Upgrade the two original projects without rerendering their performances.
    if 'backing_hash' not in old and old['seconds']==song.seconds:
        summed=sum(pcm(folder/(t['id']+'.wav')) for t in old['tracks'])
        scale=float(np.sum(summed*backing,dtype='d')/max(1e-15,np.sum(backing*backing,dtype='d')))
        if scale>0 and np.max(abs(summed-scale*backing))<.0001:
            old['base']=scale
            return old
    if len(old['tracks'])>1:
        raise ValueError('伴奏已修改，请用这首歌的 produce.py 一次更新全部分轨。')
    return None


def _produce(song, names, backing, stage, layers=None, labels=None):
    folder=stage/'stems'
    folder.mkdir()
    with song.backing.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
    old=None if layers is not None else _previous(song,song.output/'stems',backing,digest)
    if old is None and layers is None:
        # A pre-mixed accompaniment has no individual instrument buses.
        layers={'backing':backing}
        labels={'backing':'伴奏'}
    manifest=dict(id=song.id,title=song.meta['title'],artist=song.meta.get('artist',''),
                  bpm=song.meta['bpm'],key=song.meta['key'],seconds=song.seconds,
                  cues=song.meta['cues'],rate=RATE,backing_hash=digest)
    leads={x['id']:x for x in old['leads']} if old else {}
    base=old['base'] if old else None
    for name in names:
        instrument=BANK[name]
        lead=render.render_lead(song,name)
        mix, scale, bed_gain=render.mix_version(song,name,lead,backing)
        dest=stage/name
        render.export_mix(song,name,mix,dest)
        (dest/'melody.mid').write_bytes(midi.encode(song,name))
        del mix
        if base is None:
            base=bed_gain*scale
        label=song.meta.get('mix',{}).get(name,{}).get('label',instrument.label)
        item=package(folder,'lead-'+name,label,lead*scale)
        item['backing']=bed_gain*scale/base
        leads[item['id']]=item
        del lead
    if not leads:
        raise ValueError('没有可用主奏')
    manifest.update(base=base,leads=[leads['lead-'+k] for k in BANK if 'lead-'+k in leads])
    manifest['tracks']=old['tracks'] if old else [
        package(folder,k,labels[k],layer*base) for k,layer in layers.items()]
    (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf8')


def _publish(stage, output):
    files=[p for p in stage.glob('*/*') if p.is_file()]
    for p in sorted(files,key=lambda p:p.name=='manifest.json'):
        dest=output/p.relative_to(stage)
        dest.parent.mkdir(exist_ok=True,parents=True)
        p.replace(dest)


def render_versions(song,names):
    """Render exactly the requested leads, keeping the other mixer channels."""
    song.output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=song.output) as tmp:
        stage=Path(tmp)
        _produce(song,names,pcm(song.backing),stage)
        _publish(stage,song.output)


def build(key, stems, labels):
    """Publish one performance of each instrument to all formats, then index once."""
    from . import player
    if not re.fullmatch(r'[A-Za-z0-9_-]+',key) or not stems:
        raise ValueError('歌曲 ID 无效或没有伴奏轨')
    if set(stems)!=set(labels) or any(not re.fullmatch(r'[A-Za-z0-9_]+',k) for k in stems):
        raise ValueError('伴奏轨 ID 和显示名称不匹配')
    shape=next(iter(stems.values())).shape
    if len(shape)!=2 or shape[1]!=2 or any(x.shape!=shape for x in stems.values()):
        raise ValueError('分轨应是长度一致的双声道音频')
    output=ROOT/'output'/key
    output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output) as tmp:
        stage=Path(tmp)
        wav=stage/'backing.wav'
        backing=sum(stems.values())
        write_wave(wav,np.ascontiguousarray(backing))
        song=Song.load(key,backing=wav)
        _produce(song,BANK,backing,stage,stems,labels)
        wav.replace(ROOT/'songs'/key/'backing.wav')
        _publish(stage,output)
    player.build()
