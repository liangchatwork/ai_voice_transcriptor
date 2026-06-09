# AI Voice Transcriptor

## Introduction

**AI Voice Transcriptor** is a desktop subtitle generation tool that converts audio and video files into `.srt` subtitle files.

It provides a simple local workflow for selecting media files, running Whisper-based speech recognition, and exporting editable subtitles.
The current version focuses on Taiwan Mandarin / Traditional Chinese subtitle generation.

![demo](./demo.gif)

---

## Version Status

### 2026/06/09 - v1.0.0

* [x] Desktop GUI
* [x] Audio / video file selection
* [x] `.srt` subtitle export
* [x] Output path and filename selection
* [x] Language selection

  * [x] Taiwan Mandarin / Traditional Chinese `(zh-TW)`
  * [x] English `(en)`
  * [x] Auto Detect
* [x] Official Whisper model support

  * [x] Official Whisper Large v3
  * [x] Official Whisper Turbo
* [x] Device selection

  * [x] Auto
  * [x] CPU
  * [x] GPU / CUDA
* [x] Chunk-based transcription
* [x] Chunk overlap handling
* [x] Basic duplicate cleanup around chunk boundaries
* [x] Traditional Chinese subtitle segmentation
* [x] Progress bar and current task display
* [x] Model loading animation
* [x] Long media warning
* [x] Output overwrite confirmation
* [x] Temporary cache cleanup
* [x] Model cache cleanup
* [x] Windows executable packaging support

### Planned Updates

* [ ] Native long-form Whisper mode for better long-video quality
* [ ] BELLE-2 Chinese-enhanced Whisper backend
* [ ] Simplified-to-Traditional Chinese normalization
* [ ] Taiwan Mandarin prompt presets
* [ ] Better subtitle timing after text segmentation
* [ ] Optional FFmpeg bundling
* [ ] Installer package
* [ ] More export formats, such as `.vtt`

---

## Structure

```text
ai_voice_transcriptor/
├── app/
│   ├── config/
│   │   ├── language_config.py
│   │   └── model_config.py
│   ├── core/
│   │   ├── audio_utils.py
│   │   ├── cache_utils.py
│   │   ├── chunk_utils.py
│   │   ├── model_manager.py
│   │   ├── subtitle_writer.py
│   │   ├── transcriber.py
│   │   └── zh_tw_segmenter.py
│   ├── gui/
│   │   ├── main_window.py
│   │   └── widgets.py
│   └── utils/
│       ├── file_utils.py
│       └── time_utils.py
├── assets/
│   └── icon.png
├── outputs/
│   └── .gitkeep
├── samples/
│   └── README.md
├── tests/
│   ├── test_audio_utils.py
│   ├── test_srt_demo.py
│   ├── test_subtitle_writer.py
│   ├── test_time_utils.py
│   ├── test_transcriber_demo.py
│   └── test_zh_tw_segmenter.py
├── AIVoiceTranscriptor.spec
├── build_windows.ps1
├── main.py
├── README.md
├── requirements.txt
└── requirements-dev.txt
```

---

## Tech Stack

### Frontend

<p>
  <img src="https://img.shields.io/badge/CUSTOMTKINTER-2B2B2B?style=for-the-badge&logo=python&logoColor=white" />
</p>

### Backend

<p>
  <img src="https://img.shields.io/badge/PYTHON-3776AB?style=for-the-badge&logo=python&logoColor=white" />
</p>

### Core

<p>
  <img src="https://img.shields.io/badge/OPENAI%20WHISPER-412991?style=for-the-badge&logo=openai&logoColor=white" />
  <img src="https://img.shields.io/badge/PYTORCH-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white" />
  <img src="https://img.shields.io/badge/FFMPEG-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" />
</p>

**OpenAI Whisper**
Used as the main ASR engine for converting speech into text.
v1 supports Official Whisper Large v3 and Official Whisper Turbo.

**PyTorch**
Runs Whisper model inference and supports CPU / CUDA execution.

**FFmpeg / FFprobe**
Used for media processing, audio chunk generation, and media duration detection.

**Chunk-based Transcription**
Splits long media into smaller audio chunks for progress tracking and safer long-file processing.

**Traditional Chinese Subtitle Segmentation**
Post-processes raw ASR segments into shorter subtitle lines for Taiwan Mandarin / Traditional Chinese subtitles.

**SRT Writer**
Exports final subtitle segments into standard `.srt` format.

---

## Usage

### 1. Clone the Repository

```bash
git clone https://github.com/liangchatwork/ai_voice_transcriptor.git
cd ai_voice_transcriptor
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install FFmpeg

This project requires `ffmpeg` and `ffprobe`.

```powershell
winget install Gyan.FFmpeg
```

Check installation:

```bash
ffmpeg -version
ffprobe -version
```

### 5. Run the App

```bash
python main.py
```

### 6. Basic Workflow

1. Select an input audio or video file.
2. Choose language.
3. Choose ASR model.
4. Choose device.
5. Select output `.srt` file path.
6. Click `Start Transcription`.
7. Open the generated `.srt` file.

### Recommended Settings

For Taiwan Mandarin / Traditional Chinese:

```text
Language: Taiwan Mandarin / Traditional Chinese (zh-TW)
ASR Model: Official Whisper Large v3
Device: Auto
```

For faster testing:

```text
ASR Model: Official Whisper Turbo
```

For English:

```text
Language: English (en)
ASR Model: Official Whisper Large v3
Device: Auto
```

---

## References

[1] A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavey, and I. Sutskever, “Robust Speech Recognition via Large-Scale Weak Supervision,” *Proceedings of the 40th International Conference on Machine Learning*, 2023.

[2] OpenAI, “Whisper,” GitHub repository. Available: https://github.com/openai/whisper

[3] R. C. Souza, “PyTranscriber,” GitHub repository. Available: https://github.com/raryelcostasouza/pyTranscriber

[4] FFmpeg Developers, “FFmpeg,” software project. Available: https://ffmpeg.org/

[5] PyInstaller Development Team, “PyInstaller Manual,” software documentation. Available: https://pyinstaller.org/

[6] T. Schimansky, “CustomTkinter,” GitHub repository. Available: https://github.com/TomSchimansky/CustomTkinter
