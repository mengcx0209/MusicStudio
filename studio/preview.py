"""Refresh the public listening page without reading any private projects."""
import json

from . import ROOT
from .player import write_pages


def build():
    folder = ROOT / 'demo'
    data = json.loads((folder / 'catalog.json').read_text(encoding='utf8'))
    songs, projects = data['songs'], data['projects']
    for song in songs:
        for track in song['tracks']:
            for src in [track['src'], *track['files'].values()]:
                if not (folder / src).is_file():
                    raise FileNotFoundError(src)
        if song['mixer'] and song['id'] not in projects:
            raise ValueError(song['id'])
    for key, project in projects.items():
        for group in project['leads'] + project['tracks']:
            path = folder / 'output' / key / 'stems' / (group['id'] + '.js')
            if not path.is_file():
                raise FileNotFoundError(path)
    write_pages(songs, projects, preview=True)


if __name__ == '__main__':
    build()
