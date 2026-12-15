# MusicStudio

在浏览器里试听同一首曲子的三种主奏，打开混音台，把钢琴、木吉他、弦乐、贝司和鼓组一轨一轨调到合适的位置。用 Python 写一次编曲，就能同时得到混音、纯伴奏、独立音轨和主奏 MIDI。

**[下载完整示例与源码](https://github.com/mengcx0209/MusicStudio/archive/refs/heads/main.zip)** · [编曲示例](studio/examples.py) · [添加自己的曲子](docs/arranging.md) · [English](#english)

## 试听演示

下载 ZIP 并解压，打开 `demo/index.html`。保留整个 `demo` 文件夹即可离线试听，无需安装 Python 或音源。下表提供的是 MusicStudio 在本地制作的全长器乐改编，歌手栏标注原唱。

| 演示曲目 | 原唱 | 时长 | 调性与速度 | 小提琴 | 木吉他 | 钢琴 | 纯伴奏 |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| 小情歌 | 苏打绿 | 4:34 | D · 66 BPM | [MP3](demo/output/little-love-song/violin.mp3) | [MP3](demo/output/little-love-song/guitar.mp3) | [MP3](demo/output/little-love-song/piano.mp3) | [MP3](demo/output/little-love-song/backing.mp3) |
| 下一个天亮 | 郭静 | 4:27 | C → D♭ · 61 BPM | [MP3](demo/output/next-dawn/violin.mp3) | [MP3](demo/output/next-dawn/guitar.mp3) | [MP3](demo/output/next-dawn/piano.mp3) | [MP3](demo/output/next-dawn/backing.mp3) |

**《小情歌》** · 吴青峰作曲。点「第一遍副歌」，按 **1 / 2 / 3 / 4** 切换小提琴、木吉他、钢琴和纯伴奏，听同一乐句在不同音色间的变化。这首保留了合并伴奏，提供曲库试听。

![MusicStudio 曲库中的小情歌](docs/library.jpg)

**《下一个天亮》** · 陈小霞作曲。点「升调副歌」可以听到从 C 到 D♭ 的变化。点「进入混音台」，给「贝司与鼓」按下 **S** 单听节奏，再点「清除 M / S」恢复全曲。双击推子可归位。

混音演示把本地六轨合成三组。第一组包含主奏、钢琴和少量木吉他，第二组为其余木吉他与弦乐，第三组为贝司与鼓。选择「纯伴奏」可去掉主奏，保留第一组里的伴奏。

![下一个天亮的分组混音演示](docs/mixer.jpg)

- 曲库支持搜索、段落定位、段落循环和下载。切换到多音轨时保留当前位置。
- 混音台支持波形定位、静音、独奏、声像、音量和本地混音方案。可拖入自己的音频，或替换单条音轨。
- 浏览器导出 WAV 时会应用混音参数，监听音量不影响文件。临时导入的音频只保留在当前页面，请在刷新前导出。

## 从源码生成六轨练习

需要 Python 3.11+ 和能在命令行运行的 FFmpeg，包含 libmp3lame、FLAC 和 ebur128。建议使用虚拟环境。

```bash
git clone https://github.com/mengcx0209/MusicStudio.git
cd MusicStudio
python -m pip install -r requirements.txt
python -m studio examples
python -m studio check
python -m unittest discover -s tests -v
```

生成后打开根目录的 `index.html` 或 `mixer.html`。该命令用内置合成器生成一段独立的六轨练习，供开发和测试使用。上面的两首器乐演示直接从预制音频播放。从源码生成时，主混音与独立分轨以 48 kHz、24 bit 立体声 WAV 保存，另有 320 kbps MP3 成品与 MIDI。

| 想做什么 | 命令 |
| --- | --- |
| 只更新练习工程的吉他主奏 | `python -m studio render practice guitar` |
| 查看所有已生成的曲子 | `python -m studio list` |
| 只重建页面 | `python -m studio player` |
| 用本地编曲生成新歌 | `python -m studio arrange my-song` |
| 用现有演示音频刷新试听页 | `python -m studio.preview` |

`examples` 会重新生成 `practice`。请用独立 ID 保存自己的项目。发布前请检查 `demo/` 的内容，尤其是在接入外部音源之后。

## 代码导览

| 模块 | 作用 |
| --- | --- |
| [乐谱与时间轴](studio/score.py) · [MIDI](studio/midi.py) | 校验旋律、速度和段落，按演奏时间导出音符 |
| [乐器](studio/instruments) · [六轨编曲](studio/session_band.py) | 从音符、和弦与演奏参数生成立体声声部 |
| [分轨](studio/stems.py) · [混音](studio/render.py) | 每个主奏只演奏一次，成品和混音台共用同一次演奏 |
| [曲库](studio/player.py) · [工作区](studio/workspace.js) · [混音台](studio/mixer.js) | 生成本地页面，用 Web Audio 播放、混音和导出 |
| [可选视频模板](video) | Windows + CUDA 12 + NVENC，需自备背景和字体，详见[说明](docs/arranging.md) |

## English

MusicStudio is an offline music library and a multitrack mixer backed by a Python arrangement engine. [Download the ZIP](https://github.com/mengcx0209/MusicStudio/archive/refs/heads/main.zip), extract it and open **`demo/index.html`** in Chrome or Edge. No server, account or sample library is needed. The interface is in Chinese.

Choose **曲库** for the library, **多音轨** for the mixer, **S** to solo, **M** to mute and **导出** to export. Both instrumental arrangements include violin, acoustic guitar, piano and backing-only mixes. The second track also offers three grouped channels in the mixer. The Python commands generate a separate six-channel practice session.

## 授权与署名

[MIT 许可证](LICENSE)适用于项目代码。两首演示曲的词曲、录音和分组音频不随代码按 MIT 授权。曲目与音源说明见[演示说明](demo/README.md)。

[MIT](LICENSE) · Copyright © 2026 mengcx0209. The MIT license covers the source code. The musical compositions and audio demonstrations in `demo/output/` are excluded. Third-party sample libraries are not bundled.
