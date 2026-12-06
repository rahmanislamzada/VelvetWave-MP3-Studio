# VelvetWave MP3 Studio

A modern desktop YouTube MP3 downloader with a Filee-inspired sidebar UI, live animations, batch queue support, customizable themes, and persistent settings.

## Features
- **Single Track, Batch Queue & Full Playlist** conversion to MP3
- **Selectable Bitrate** (`128`, `192`, `320 kbps`) and **File Naming** (`Title Only` or `Artist - Title`)
- **Optional Cover Art & Metadata** embedding
- **Filee-Style Theme Customizer** (`Filee Soft` & `Material You`, `System` / `Dark` / `Light`, vibrant swatches, pastel presets, custom HEX, and live preview)
- **Zero Modal Pop-ups** on completion, with live waveform, progress bar, activity log, and recent conversions list

## Requirements
- **FFmpeg** installed on system `PATH` or `ffmpeg.exe` placed next to the app for MP3 encoding and cover art embedding.

## Run from Source
```bash
pip install -r requirements.txt
python main.py