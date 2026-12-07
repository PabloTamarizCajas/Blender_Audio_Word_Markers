# Audio Word Markers (Blender)

Blender 4.2+ add-on that syncs voiceover audio with the Video Sequencer (VSE) and creates word-by-word Timeline markers using local offline `whisper.cpp` transcription or existing `.json` / `.srt` transcripts.

## Video

Demo video link will be added here.

## Features

- **Audio Sync & Word Markers**: Transcribes `.wav` or `.mp3` files locally offline, caches `*_words.json`, inserts the audio strip into the VSE with `AUDIO_SYNC`, and places one named Timeline marker per word.
- **Range Filtering**: Import `All Audio`, `By Seconds` (time window), or `By Words` (word index range).
- **Absolute vs. Relative Alignment**: Keep global master timeline offsets (`Global (Master Timeline)`) or align the first selected word to your shot's `Start Frame` (`Align to Shot (Relative)`) with automatic VSE strip offset.
- **Project Auto-Detection**: Searches relative to the active `.blend` file to locate audio and cached `*_words.json` files.
- **Transcript Support**: Reads cached `*_words.json`, raw Whisper JSON, or `.srt` subtitle files.
- **Timeline & Viewport Access**: Available in both `Dope Sheet / Timeline` and `3D Viewport` sidebars (`N-Panel > Audio Markers`).

## Installation

### 1. Install the Add-on

#### Blender 4.2+ (Extension)
1. Download the release `.zip` (or compress the repository folder as `audio_word_markers.zip`).
2. Open `Edit > Preferences > Get Extensions`.
3. Open the top-right menu (`Install from Disk...`) and select the `.zip` file.

#### Manual Folder Install
1. Copy `audio_word_markers` into your Blender add-ons directory:
   - Windows: `%APPDATA%\Blender Foundation\Blender\<version>\scripts\addons\`
   - macOS: `~/Library/Application Support/Blender/<version>/scripts/addons/`
   - Linux: `~/.config/blender/<version>/scripts/addons/`
2. Restart Blender and enable **Audio Word Markers**.

### 2. Local Whisper.cpp Setup (Required for Audio Transcription)

Whisper binaries and GGML models exceed GitHub's 100 MB limit and are not included in this repository.

1. Download `whisper-cli` (and required `.dll` files on Windows) from [whisper.cpp Releases](https://github.com/ggml-org/whisper.cpp/releases).
2. Download a GGML model such as `ggml-base.en.bin` (or any `ggml-*.bin` model) from [Hugging Face - ggerganov/whisper.cpp](https://huggingface.co/ggerganov/whisper.cpp/tree/main).
3. Place `whisper-cli` (plus DLLs on Windows) and the `.bin` model inside a `whisper/` subfolder inside the installed add-on directory:

```text
audio_word_markers/
|-- __init__.py
|-- blender_manifest.toml
`-- whisper/
    |-- whisper-cli.exe     # or whisper-cli on macOS/Linux
    `-- ggml-base.en.bin
```

Alternatively, set `WHISPER_CLI_PATH` and `WHISPER_MODEL_PATH` environment variables or add `whisper-cli` to `PATH`.

## Usage

1. Open the `Audio Markers` tab in the Timeline or 3D Viewport sidebar (`N`).
2. Click `Auto-detect in Project` or select a `.wav` / `.mp3` file.
3. Set `Start Frame` and `Range Mode` (`All Audio`, `By Seconds`, or `By Words`).
4. Click `Sync Audio & Generate Markers`.

## License

GNU General Public License v3.0 (GPL-3.0). See [LICENSE](LICENSE).

## Author

Pablo Tamariz — Character Rigger, Character Animator, Technical Animator
- Portfolio: https://pablotamariz.com
- GitHub: https://github.com/PabloTamarizCajas
- LinkedIn: https://www.linkedin.com/in/pablotamariz
- ArtStation: https://www.artstation.com/pablotamariz
