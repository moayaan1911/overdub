# Overdub

Any video, in English, in time.

Takes a YouTube URL in any language and writes out the same video with a natural English voice in place of the original audio. The video stream is copied rather than re-encoded, so the picture and its timing stay exactly as they were.

## How it works

| Stage | What it does |
|-------|--------------|
| Fetch | Downloads the video and its audio into a local cache |
| Transcribe | Transcribes the speech and translates it into English with per segment timestamps |
| Synthesize | Generates one English audio clip per segment |
| Align | Places every clip at its original timestamp, nudging it so lines do not drift |
| Mux | Replaces the audio track, copying the video stream untouched |

Every stage writes its artifact to `cache/`, so a re-run skips the work already done.

## Requirements

- Python 3.10 or newer. Current yt-dlp releases dropped 3.9, and 3.14.5 is what this was built and verified on
- ffmpeg on the PATH

## Setup

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Usage

```
.venv/bin/python dub.py <youtube-url>
```

## Status

Scaffolding and the download path are in place. The pipeline stages land next.

## Versions verified on this machine

| Item | Version |
|------|---------|
| Python | 3.14.5 |
| ffmpeg | 8.1.1 |
| yt-dlp | 2026.12.12 |
| faster-whisper | 1.2.1 |
| ctranslate2 | 4.9.3 |
| edge-tts | 7.4.2 |
| av | 19.1.0 |
