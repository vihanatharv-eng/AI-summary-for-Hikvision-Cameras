# CamSummary — AI Daily Surveillance Summarizer

> AI-powered daily surveillance summarizer for Hikvision camera systems.
> Analyzes CCTV activity and sends a concise daily summary to your phone via Telegram.

## What it does

A scheduled job (typically nightly) polls your Hikvision NVR, samples frames
from each camera, detects motion-vs-still changes, and uses an LLM (OpenAI
`gpt-4o` or compatible) to write a one-paragraph natural-language summary of
the day's activity. The summary is then sent to your phone via Telegram.

It's a "smart log digest" for your home camera — you get a paragraph instead
of scrubbing through hours of footage.

## Two pipelines, one project

This repo grew over time and now contains **two parallel approaches**:

### Approach A — RTSP / ffmpeg (frame-diff based)

Scripts in this category pull live RTSP streams from each camera and use
`cv2` + `ffmpeg` to detect motion via pixel-difference thresholding, then
send frames to OpenAI for description.

| Script | Purpose |
|---|---|
| `camsummary.py` | Single-camera version with motion threshold + ffmpeg snapshot |
| `ultimate_summary.py` | Multi-camera, full-day RTSP pull with motion detection + AI summary |
| `smart_summary.py` | Frame-diff based per-camera summarizer |
| `dvr_summary.py` | Older single-shot version |
| `final_summary.py` | Multi-camera end-of-day final summary |
| `full_day_summary.py` | Full-day batch summary across all cameras |
| `real_analysis.py` | Real-time analysis mode (continuous RTSP) |

### Approach B — ISAPI / NVR snapshot API (HTTP based)

Scripts in this category use Hikvision's ISAPI over HTTP to grab recorded
snapshots from the NVR at specific timestamps, then summarize.

| Script | Purpose |
|---|---|
| `check_dvr.py` | Test ISAPI connectivity |
| `check_recordings.py` | List recordings available on the NVR |
| `write_check.py` | Snapshot grabber (single test) |
| `write_ultimate.py` | Multi-camera snapshot grabber (production) |
| `write_smart.py` | Smart snapshot scheduler |
| `write_final.py` | Final-of-day snapshot batch |
| `write_fullday.py` | Full-day snapshot harvester |
| `write_code.py` | Code-only utility (no AI calls) |
| `write_test.py` | Test snapshot grabber |

### Utilities (shared between both)

| Script | Purpose |
|---|---|
| `scheduler.py` | APScheduler-based daily cron entry point |
| `send_summary.py` | One-shot: generate + send a summary right now |
| `test_ai.py` | Test OpenAI connection without sending anything |
| `test_camera.py` | Test RTSP connection to one camera |
| `test_telegram.py` | Test Telegram bot integration |
| `test_urls.py` | Test ISAPI endpoint URLs |
| `real_analysis.py` | Continuous RTSP analysis mode |

## Which approach to use

| Use… | When |
|---|---|
| **Approach A** (RTSP/ffmpeg) | Cameras are on your LAN, you have admin RTSP creds, real-time or near-real-time summaries |
| **Approach B** (ISAPI) | Cameras are on a remote NVR (e.g. via ngrok), you only need end-of-day summaries from recorded footage, or your RTSP bandwidth is limited |

Approach B is generally more robust for nightly summaries because it pulls
already-recorded footage from the NVR rather than depending on RTSP being
up at the moment of summarization.

## Prerequisites

- Python 3.10+
- A Hikvision NVR / cameras reachable from this machine (LAN or via tunnel)
- An OpenAI API key — <https://platform.openai.com/api-keys>
- A Telegram bot token + your chat ID (see `.env.example`)
- `ffmpeg` installed and on PATH (or set `FFMPEG=` in `.env`)

## Setup

```bash
# Clone
git clone https://github.com/vihanatharv-eng/AI-summary-for-Hikvision-Cameras.git
cd AI-summary-for-Hikvision-Cameras

# Install dependencies
pip install openai requests opencv-python apscheduler urllib3 python-telegram-bot

# Copy and fill in environment
cp .env.example .env
$EDITOR .env   # fill in OPENAI_API_KEY, TELEGRAM_*, HIK_*, CAMERA_*, DVR_*

# Test connectivity
python test_ai.py        # verify OpenAI works
python test_camera.py    # verify RTSP works (Approach A)
python test_telegram.py  # verify Telegram bot works
```

## Running

```bash
# Approach A — RTSP nightly summary
python scheduler.py            # runs APScheduler, fires nightly job

# Approach B — ISAPI snapshot + summary
python write_ultimate.py       # grab full-day snapshots + AI summarize
python send_summary.py         # one-shot: summarize now
```

## Configuration reference

See `.env.example` for the full list of supported environment variables.
Every script reads credentials exclusively from environment variables —
nothing is hardcoded in source.

## Security

- All credentials are loaded from `.env` (git-ignored). Never commit `.env`.
- `env` files / captured camera frames (`*.jpg`, `snapshots/`, `motion_photos/`,
  `changes/`) are git-ignored to prevent accidental leaks of home-camera footage.
- The repo is public — **review every file before pushing** to make sure no
  hardcoded values slipped through.

## License

MIT (or whatever — not specified yet, ask the owner).