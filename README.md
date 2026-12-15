# MusicStudio

在浏览器里试听同一首曲子的三种主奏，打开混音台，把钢琴、木吉他、弦乐、贝司和鼓组一轨一轨调到合适的位置。用 Python 写一次编曲，就能同时得到混音、纯伴奏、独立音轨和主奏 MIDI。

**[下载完整示例与源码](https://github.com/mengcx0209/MusicStudio/archive/refs/heads/main.zip)** · [编曲示例](studio/examples.py) · [添加自己的曲子](docs/arranging.md) · [English](#english)

![MusicStudio 六轨混音台，正在播放灯火小径的变奏段](docs/mixer.jpg)

## 先听一段

下载 ZIP 并解压，双击 `demo/index.html`。页面可以离线运行，无需 Python、服务器、账号或外部音源。请保留整个 `demo` 文件夹。

| 原创示例 | 时长 | 节拍 | 小提琴 | 木吉他 | 钢琴 | 伴奏 |
| --- | ---: | --- | --- | --- | --- | --- |
| 灯火小径 | 0:24 | D 大调 · 88 BPM | [MP3](demo/output/lantern/violin.mp3) | [MP3](demo/output/lantern/guitar.mp3) | [MP3](demo/output/lantern/piano.mp3) | [MP3](demo/output/lantern/backing.mp3) |
| 风筝来信 | 0:18 | C 大调 · 116 BPM | [MP3](demo/output/kite/violin.mp3) | [MP3](demo/output/kite/guitar.mp3) | [MP3](demo/output/kite/piano.mp3) | [MP3](demo/output/kite/backing.mp3) |

试试《灯火小径》的「变奏」。播放时按 **1 / 2 / 3 / 4** 切换小提琴、木吉他、钢琴和纯伴奏。点「进入混音台」，给贝司和鼓组同时按下 **S**，听清节奏后再点「清除 M / S」。双击推子可以归位。

- 曲库支持搜索、段落定位、段落循环和下载。切换到多音轨时保留当前位置。
- 混音台支持波形定位、静音、独奏、声像、音量和本地混音方案。可拖入自己的音频，或替换单条音轨。
- 浏览器导出 WAV 时会应用混音参数，监听音量不影响文件。临时导入的音频只保留在当前页面，请在刷新前导出。

![MusicStudio 曲库与主奏切换](docs/library.jpg)

## 从源码生成

需要 Python 3.11+ 和能在命令行运行的 FFmpeg，包含 libmp3lame、FLAC 和 ebur128。建议使用虚拟环境。

```bash
git clone https://github.com/mengcx0209/MusicStudio.git
cd MusicStudio
python -m pip install -r requirements.txt
python -m studio examples
python -m studio check
python -m unittest discover -s tests -v
```

生成后打开根目录的 `index.html` 或 `mixer.html`。示例使用内置合成音色，支持在本机接入自备采样。预览目录用 MP3 压缩以减小下载体积。从源码生成时，主混音与独立分轨以 48 kHz、24 bit 立体声 WAV 保存，另有 320 kbps MP3 成品与 MIDI。

| 想做什么 | 命令 |
| --- | --- |
| 只更新《灯火小径》的吉他主奏 | `python -m studio render lantern guitar` |
| 查看所有已生成的曲子 | `python -m studio list` |
| 只重建页面 | `python -m studio player` |
| 用本地编曲生成新歌 | `python -m studio arrange my-song` |
| 重新打包两首示例供离线试听 | `python -m studio.preview` |

`examples` 会重新生成 `lantern` 和 `kite`。请用独立 ID 保存自己的项目。发布前请检查 `demo/` 的内容，尤其是在接入外部音源之后。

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

Choose **曲库** for the library, **多音轨** for the mixer, **S** to solo, **M** to mute and **导出** to export. Both original demos include three interchangeable leads and five backing channels. Run the setup commands above to generate the full-resolution projects with Python 3.11+ and FFmpeg.

## License

[MIT](LICENSE) · Copyright © 2026 mengcx0209. Includes the project's source and original demo studies. Third-party sample libraries, browser MP3 encoders and proprietary media are not bundled.
