# 编曲与导出

本地六轨练习在 [studio/examples.py](../studio/examples.py)。`python -m studio examples` 使用 [Band](../studio/session_band.py) 写入旋律和独立声部，将音轨交给 [stems.build](../studio/stems.py) 一次发布。需要自己编排和弦、弦乐和鼓点时，建议从这里开始。

## 用 JSON 写一段三轨音乐

在仓库根目录新建 `songs/my-song/`，把下面三份文件存为 UTF-8。示例时长 6 秒，拍速 80 BPM。段落和音符的时间单位均为秒。

**song.json**

```json
{
  "title": "窗边",
  "artist": "Demo",
  "key": "D",
  "bpm": 80,
  "cues": [["开始", 0], ["回应", 3]]
}
```

**notes.json**

```json
[
  {"start": 0.38, "end": 1.08, "pitch": 69, "level": -1},
  {"start": 1.10, "end": 1.47, "pitch": 71, "tie": true},
  {"start": 1.50, "end": 2.72, "pitch": 74, "tie": true},
  {"start": 3.00, "end": 3.68, "pitch": 73},
  {"start": 3.74, "end": 4.10, "pitch": 71, "tie": true},
  {"start": 4.12, "end": 5.41, "pitch": 69, "tie": true}
]
```

**arrangement.json**

```json
{
  "seconds": 6,
  "events": [
    {"instrument": "piano", "start": 0.0, "pitches": [50, 57, 62, 66], "duration": 2.8, "gain": 0.45},
    {"instrument": "guitar", "start": 0.74, "pitches": [57, 62, 66], "duration": 1.9, "roll": 0.04},
    {"instrument": "piano", "start": 3.0, "pitches": [45, 52, 57, 61], "duration": 2.3, "gain": 0.45},
    {"instrument": "guitar", "start": 3.72, "pitches": [57, 61, 64], "duration": 1.7, "roll": 0.04}
  ]
}
```

运行 `python -m studio arrange my-song`，打开根目录的 `mixer-my-song.html`。如果目录已有 `backing.wav`，编配命令会停止以保留现有伴奏。尝试不同的伴奏时请使用新的歌曲 ID。只改主旋律时，编辑 `notes.json` 后运行 `python -m studio render my-song all` 即可复用伴奏。

- 主旋律为单声部，按起音时间递增。`pitch` 使用 MIDI 音高，60 为中央 C。`level` 控制力度，`tie` 表示从上一音连奏。
- 主奏默认按谱面音高演奏小提琴，钢琴与吉他降低一个八度。可在 `song.json` 中增加 `"mix": {"piano": {"transpose": 0}}` 取消钢琴移调。
- 伴奏支持 `piano` 和 `guitar`。`roll` 是和弦相邻音的起音间隔，`pan` 从 -1 到 1。每种伴奏乐器生成一条独立音轨。
- 使用自己的音频伴奏时也可以只放入 `song.json`、`notes.json` 和一份 48 kHz 双声道 PCM `backing.wav`，再运行 `python -m studio render my-song all`。已有的合并伴奏占一轨。

## 音源与浏览器导出

默认内置的程序合成器不依赖采样。选用自己的素材时，只使用有权使用和分发的内容。

- 本地钢琴与吉他单音可放入 `samples/`，例如 `pC4.mp3`、`pDs4.mp3`、`gA3.mp3`。支持的音名为 C、Ds、E、Fs、G 和 A。加载器按最接近的音移调。
- 可选的小提琴连奏适配器针对 Solo Violin Legato 的特定 NCW 采样布局。将环境变量 `MUSICSTUDIO_PS` 指向自己的 Samples 目录，运行 `python -m studio check` 检查。库文件不随仓库分发。
- 浏览器默认导出 WAV。要在本地增加 MP3 按钮，将自行准备的 [lamejs](https://github.com/shijinyu/lamejs) 浏览器脚本放到 `studio/vendor/lamejs.js`，确保它提供 `window.lamejs.Mp3Encoder`，然后运行 `python -m studio player`。此选项不影响 Python 通过 FFmpeg 导出 MP3。
- `demo/` 是压缩试听副本。运行 `python -m studio examples` 后，根目录播放器使用本地无损分轨。公开试听页单独读取 `demo/catalog.json` 和已打包的音频。更新页面时运行 `python -m studio.preview`，不会拷贝私人项目。

## 可选视频模板

仅在支持 CUDA 12、NVRTC 和 NVENC 的 Windows 环境中使用。准备自己的 `video/morning.png`，建议用横向湖面场景。模板还使用 Windows 字体 STXINGKA.TTF 和 NotoSerifSC-VF.ttf。根据本机环境调整 [film.py](../video/film.py) 的字体设置。运行 `python -m studio video practice piano --wide --preview` 先生成预览帧，去掉 `--preview` 生成视频。此模板独立于音频和混音台。
