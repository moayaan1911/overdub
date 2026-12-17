<p align="center">
  <img src="docs/hero.png" alt="Overdub, any video in English in time" width="100%">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="yt-dlp" src="https://img.shields.io/badge/yt--dlp-2026.12.12-FF0033?style=for-the-badge&logo=youtube&logoColor=white">
  <img alt="faster-whisper" src="https://img.shields.io/badge/faster--whisper-1.2.1-6a9bcc?style=for-the-badge">
  <img alt="edge-tts" src="https://img.shields.io/badge/edge--tts-7.4.2-4f6138?style=for-the-badge">
  <img alt="ffmpeg" src="https://img.shields.io/badge/ffmpeg-8.1.1-2f7d32?style=for-the-badge&logo=ffmpeg&logoColor=white">
  <br>
  <img alt="Runs locally" src="https://img.shields.io/badge/runs-100%25%20locally-d97757?style=for-the-badge">
  <img alt="API keys" src="https://img.shields.io/badge/API%20keys-none-4f6138?style=for-the-badge">
  <img alt="Video re-encoded" src="https://img.shields.io/badge/video%20re--encoded-never-a1441c?style=for-the-badge">
</p>

<p align="center">
  Give it a YouTube URL in any language. Get back the same video, in English, with the
  picture untouched and the voice in sync. One command, nothing to host.
</p>

```
.venv/bin/python dub.py "https://www.youtube.com/watch?v=..."
```

---

## 📋 Contents

| | | |
|---|---|---|
| [**01** What it does](#01--what-it-does) | [**02** Architecture](#02--architecture) | [**03** Timing](#03--timing-is-the-whole-problem) |
| [**04** Measured runs](#04--measured-runs) | [**05** Quick start](#05--quick-start) | [**06** Options](#06--options) |
| [**07** Decisions](#07--design-decisions) | [**08** Limits](#08--what-it-does-not-do) | [**09** Sample content](#09--sample-content-notice) |
| [**10** Versions](#10-versions-verified) | [**11** Layout](#11--project-layout) | [**12** Tests](#12-tests) |

---

## 01 · What it does

| Feature | Behaviour |
|---|---|
| 🎬 **Input** | A YouTube URL, passed as an argument or answered at a prompt |
| 🌍 **Language** | Detected from the audio. Hindi, German, French, anything Whisper knows |
| 🔊 **Output** | `output/<video-id>_en.mp4`, same picture, English speech |
| 📺 **Picture** | Never re-encoded. The video stream is copied, so the source codec survives |
| 💬 **Progress** | Every stage prints as it runs, with timings and per-line fit counts |
| ♻️ **Re-runs** | Every stage caches its artifact, so a second run skips finished work |
| 🔑 **Keys** | None. No account, no API token, no service to keep running |

---

## 02 · Architecture

<p align="center">
  <img src="docs/architecture.png" alt="Five stages, one cache" width="100%">
</p>

| Stage | Module | What it produces |
|:--|:--|:--|
| **01 Fetch** | `dubbing/fetch.py` | The video, plus its measured duration, resolution, codecs and size |
| **02 Transcribe** | `dubbing/transcribe.py` | English lines with their original timestamps, into `transcript.json` |
| **03 Synthesize** | `dubbing/synthesize.py` | One English clip per line, cached by a hash of its own text |
| **04 Align** | `dubbing/align.py` | One continuous English track, exactly as long as the source |
| **05 Mux** | `dubbing/mux.py` | The finished video: new audio, copied video stream |

```
        YouTube URL
             |
        [1] fetch  ---------->  cache/<id>/<id>.mp4
             |                  (H.264 + M4A preferred, capped at 720p)
        [2] transcribe  ------>  cache/<id>/transcript.json
             |                  (English text, per line start and end)
        [3] synthesize  ------>  cache/<id>/segments/<hash>.mp3
             |                  (one clip per line, named by its own text)
        [4] align  ---------->  cache/<id>/english_track.wav
             |                  (24 kHz mono, exactly as long as the video)
        [5] mux  ------------>  output/<id>_en.mp4
                                (-c:v copy, so the picture is never re-encoded)
```

---

## 03 · Timing is the whole problem

<p align="center">
  <img src="docs/timing.png" alt="Overlap before and after merging fragments" width="100%">
</p>

Whisper splits on short pauses, so continuous speech arrives as roughly two second
fragments. Speaking each fragment inside its own tiny slot forces the voice to rush,
and half the lines crash into the next one.

The fix is to merge neighbouring fragments whose silence gap is under `--merge-gap`
into blocks capped by `--max-span`, then let the voice speak the whole block across
the whole span.

| | Before merging | After merging |
|:--|--:|--:|
| 31 minute lecture | **46%** of lines overlapped | **10%** |
| 2 hour film | not measured | **5.6%** |

| Guard | Value | Why |
|:--|:--|:--|
| `--merge-gap` | `0.35 s` | Longest silence that still counts as one breath |
| `--max-span` | `12 s` | Longest block a single voice turn can cover |
| `--max-speedup` | `1.25x` | Past a quarter faster the voice stops sounding human |

Underlap is padded with silence. Overlap is accepted rather than solved by squeezing
the voice further. Neither is hidden, both are counted and printed per run.

---

## 04 · Measured runs

<p align="center">
  <img src="docs/runs.png" alt="Two real runs, measured on an M1 MacBook Air" width="100%">
</p>

| Slot | Source | Raw lines | Blocks | Transcript | Voice stage | **Total** | Output |
|:--|--:|--:|--:|--:|--:|--:|--:|
| ~30 min | 1879.5 s | 921 | 168 | 216.5 s | 1858.9 s | **1903.7 s** | 50 MB |
| ~2 h | 7250.3 s | 2772 | 1067 | 1097.5 s | 5173.2 s | **6439.8 s** | 627 MB |

Cost tracks **how much speech is in the source**, not how many clips there are. The
voice stage is where the time goes: 98 percent of the 31 minute run, 80 percent of
the 2 hour run. Across both, processing sits between 0.89 and 1.01 seconds per second
of source, so the planning figure is that a run costs roughly as long as the video.

Predicting runtime from clip count understates it badly. 921 fragments became 168
blocks on one run and 2772 fragments became 1067 blocks on the other, while the wall
clock tracked the source length both times.

---

## 05 · Quick start

```bash
# 1. requirements: python 3.10+ and ffmpeg on PATH
python3 --version && ffmpeg -version | head -1

# 2. environment
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3. dub something
.venv/bin/python dub.py "https://www.youtube.com/watch?v=..."
```

Output lands at `output/<video-id>_en.mp4`. The first run of a source also pays the
transcript cost, roughly 3 to 4 minutes per 30 minutes of audio. Every run after that
reuses the cache.

---

## 06 · Options

| Option | Default | What it changes |
|:--|:--|:--|
| `--model` | `small` | Whisper size: `tiny`, `base`, `small`, `medium`, `large-v3` |
| `--voice` | `en-US-AndrewNeural` | edge-tts voice for the English track |
| `--out` | `output/<video-id>_en.mp4` | Where the finished video is written |
| `--force` | off | Re-download the source instead of reusing the cache |
| `--merge-gap` | `0.35` | Largest silence, in seconds, that still counts as one breath |
| `--max-span` | `12.0` | Longest merged block, in seconds |
| `--max-speedup` | `1.25` | Ceiling on time compression per line |

Every stage is cached, and the cache keys follow the thing that changed. A `--voice`
change re-renders clips but keeps the transcript. A `--merge-gap` change keeps the
transcript and re-renders too, because clip names follow their own text rather than
their position.

---

## 07 · Design decisions

| Decision | Reason |
|:--|:--|
| **ffmpeg decodes, PyAV does not** | faster-whisper passes `metadata_errors` to `av.open`, which current PyAV rejects, so the library's decoder raises before reading a word. The stage decodes to 16 kHz mono PCM itself and hands Whisper an array. |
| **Whisper translates straight to English** | `task="translate"` returns English with timestamps, so no second model and no separate alignment pass. IndicTrans2 stays a documented fallback, not a dependency. |
| **The model stays `small`** | Measuring settled it. On a 31 minute source `small` transcribed 921 lines in 216.5 s while the voice stage took 1858.9 s. Time lives in text to speech, so model size is not the lever it looks like. |
| **Clips are cached by content** | Clip files are named from a hash of their own text. Index naming would quietly reuse a clip rendered for different words after a merge change. |
| **Video stream is copied** | The dub changes audio, so only audio is rebuilt. The run prints whether the output codec matches the source, so this is checkable rather than claimed. |
| **Levels are matched per line** | The voice service returns clips at different loudness. A track that jumps in volume sounds broken even when the timing is right, so each clip is scaled to a target with a ceiling so nothing clips. |
| **Cadence chosen for neutrality** | `en-US-AndrewNeural` suits narration and dialogue alike. A voice has to carry a tutorial and a film, so a strongly characterised voice was avoided. |
| **Tempo is capped, not solved** | A line can be sped up, but past about 1.25x it stops sounding like a person. An overlong line is allowed to overlap instead. |

---

## 08 · What it does not do

| Limit | Detail |
|:--|:--|
| 👤 **One voice** | Every line is the same voice. Multi-speaker dubbing and voice cloning are out of scope on purpose. |
| 🔀 **Overlap stays possible** | A line whose compressed form still runs long bleeds into the next one. It is measured and reported, not prevented. |
| 🌐 **English output only** | The translation target is fixed. |
| 🎚 **Translation tracks the source** | Clean narration reads well. Dialogue over music, heavy accents and crosstalk are harder. |
| 💾 **Cache size** | A 2 hour source leaves about 1.5 GB of intermediates in `cache/`. It is gitignored and safe to delete. |

---

## 09 · Sample content notice

| Slot | Source | Link |
|:--|:--|:--|
| ~30 min | CodeWithHarry, HTML course tutorial (Hindi) | https://www.youtube.com/watch?v=tVzUXW6siu0 |
| ~2 h | The DON, Hindi dubbed feature film, third-party upload | https://www.youtube.com/watch?v=dKYQE1WH0VI |

Neither video belongs to this project. They were chosen because Hindi is the harder
case for a dubbing tool and because their lengths match the two runs that were needed.
The dubbed copies reproduce the original footage and exist to show what the pipeline
produces. They are not for redistribution. All rights in the source material remain
with its owners, and no claim is made over it.

---

## 10 · Versions verified

| | | | |
|:--|:--|:--|:--|
| **Python** 3.14.5 | **ffmpeg** 8.1.1 | **yt-dlp** 2026.12.12 | **faster-whisper** 1.2.1 |
| **ctranslate2** 4.9.3 | **edge-tts** 7.4.2 | **av** 19.1.0 | **hardware** M1 MacBook Air |

---

## 11 · Project layout

```
dub.py                  command line entry point
dubbing/models.py       Segment, MediaInfo, PipelineError
dubbing/fetch.py        stage 1, download and probe
dubbing/transcribe.py   stage 2, transcribe, translate, merge
dubbing/synthesize.py   stage 3, one English clip per line
dubbing/align.py        stage 4, one continuous track, timing preserved
dubbing/mux.py          stage 5, audio swapped, video copied
docs/                   the diagrams at the top of this page
output/                 finished videos, gitignored
cache/                  downloads, transcripts, clips, gitignored
```

---

## 12 · Tests

```bash
# syntax and import surface
.venv/bin/python -m compileall dub.py dubbing/
.venv/bin/python dub.py --help
```

A full end to end check on a short source is the honest test:

```bash
.venv/bin/python dub.py "<short url>" --out output/check.mp4
ffprobe -v error -show_entries stream=codec_name -of csv=p=0 output/check.mp4
```

The second command should print the same video codec as the source, which is how the
"copied, not re-encoded" claim is verified rather than asserted.

---

<br>

# 👨‍💻 About the Developer

<p align="center">
  <img src="docs/dev-ayaan.png" alt="Mohammad Ayaan Siddiqui" width="200" />
</p>

Assalamualaikum guys! 🙌 This is Mohammad Ayaan Siddiqui (♦moayaan.eth♦). I’m a **Full Stack Blockchain Developer** , **Crypto Investor** and **MBA in Blockchain Management** with **2 years of experience** rocking the Web3 world! 🚀 I’ve worn many hats:

- Research Intern at a Hong Kong-based firm 🇭🇰
- Founding Engineer at a Netherlands-based firm 🇳🇱
- Full Stack Intern at a Singapore-based crypto hardware wallet firm 🇸🇬
- Blockchain Developer at a US-based Bitcoin DeFi project 🇺🇸
- PG Diploma in Blockchain Management from Cambridge International Qualifications (CIQ) 🇬🇧
- MBA in Blockchain Management from University of Studies Guglielmo Marconi, Italy 🇮🇹

Let’s connect and build something epic! Find me at [moayaan.com](https://moayaan.com) 🌐 or on [X @moayaan1911](https://x.com/moayaan1911)