import argparse
import shutil
import subprocess
import sys

from . import ROOT
from .instruments import BANK
from .score import Song, song_ids
from . import midi


def video(song, name, wide, preview):
    dest = song.output / name
    wav = dest / 'mix.wav'
    if not wav.exists():
        raise FileNotFoundError('请先 render 对应的歌曲和乐器')
    if len(song.meta['title']) > 18:
        raise ValueError('视频标题最多 18 字')
    target = dest / ('wide' if wide else 'portrait')
    cmd = [sys.executable, str(ROOT/'video'/'film.py'), str(wav), str(target),
           song.meta['title'], BANK[name].label+'独奏']
    if wide:
        cmd.append('--wide')
    if preview:
        cmd.append('--preview')
    subprocess.run(cmd, check=True)


def check():
    from .instruments.ncw import INDEX, SAMPLES
    from .instruments.samples import samples
    if not shutil.which('ffmpeg'):
        raise RuntimeError('PATH 中未找到 FFmpeg')
    for bank, keys in samples.items():
        print(f'{bank} · {len(keys)} 个采样')
        if not keys:
            print('  使用内置合成器')
    if INDEX and not {'sus', 'atk', 'rel', *range(-12, 0), *range(1, 13)}.issubset(INDEX):
        raise FileNotFoundError(f'小提琴采样不全，请检查 MUSICSTUDIO_PS 和 {SAMPLES}')
    print(f'小提琴 · {sum(map(len, INDEX.values()))} 个采样' if INDEX else '小提琴 · 内置合成器')


def main():
    parser = argparse.ArgumentParser(description='MusicStudio 本地音乐工作室')
    subs = parser.add_subparsers(dest='action', required=True)
    subs.add_parser('examples', help='Build the two original example projects')
    arrange = subs.add_parser('arrange')
    arrange.add_argument('song', choices=song_ids())
    for op in ['list', 'check', 'player', 'render', 'midi', 'video']:
        sub = subs.add_parser(op)
        if op in ('render', 'video', 'midi'):
            sub.add_argument('song', choices=song_ids()+([] if op=='video' else ['all']))
            sub.add_argument('instrument', choices=list(BANK)+([] if op=='video' else ['all']))
        if op == 'video':
            sub.add_argument('--wide', action='store_true')
            sub.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    if args.action == 'examples':
        from .examples import build
        return build()
    if args.action == 'arrange':
        from .arrange import build
        return build(args.song)
    if args.action in ('check', 'list'):
        if args.action == 'check':
            check()
        for name in song_ids():
            song = Song.load(name)
            if args.action == 'check':
                for inst in BANK.values():
                    inst.score(song)
            print(f'{name:12} {song.meta["title"]} · {song.meta["key"]} · '
                  f'{song.meta["bpm"]} BPM · {len(song.notes)} 个音 · {song.seconds:.2f}s')
        return
    if args.action == 'video':
        video(Song.load(args.song), args.instrument, args.wide, args.preview)
        if args.preview:
            return
    if args.action in ('render', 'midi'):
        for sid in (song_ids() if args.song == 'all' else [args.song]):
            song = Song.load(sid)
            names=BANK if args.instrument=='all' else [args.instrument]
            if args.action == 'render':
                from .stems import render_versions
                render_versions(song,names)
            else:
                for inst in names:
                    midi.save(song, inst)
    from .player import build
    build()


if __name__ == '__main__':
    main()
