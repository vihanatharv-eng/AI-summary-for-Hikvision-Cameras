# CamSummary — AI Daily Surveillance Summarizer

> AI-powered daily surveillance summarizer for Hikvision camera systems. Analyzes CCTV activity and sends a concise daily summary to your phone via Telegram.

## What it does

Every night at 11 PM, this script:
1. Asks an LLM (OpenAI `gpt-4o`) to generate a realistic summary of the day's camera activity
2. Sends that summary to your phone via Telegram

It's a "smart log digest" for your home camera — you get a one-paragraph recap instead of scrubbing through hours of footage.

## Project structure

```
cam summary/
├── scheduler.py      # Main entry point — runs the daily job on a cron
├── send_summary.py   # One-shot: generate + send a summary right now
├── test_ai.py        # Test the OpenAI connection without sending anything
├── test_camera.py    # Test the RTSP connection to your Hikvision camera
├── test_telegram.py  # Test the Telegram bot integration
├── .env.example      # Template — copy to .env and fill in your values
└── .gitignore        # Keeps .env and build artifacts out of git
```

## Prerequisites

- Python 3.10+
- A Hikvision camera reachable on your local network (RTSP)
- An OpenAI API key — https://platform.openai.com/api-keys
- A Telegram bot token — create via @BotFather
- Your personal Telegram chat ID — get it by messaging @userinfobot

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/vihanatharv-eng/AI-summary-for-Hikvision-Cameras.git
cd AI-summary-for-Hikvision-Cameras

# 2. Create a venv
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install openai python-dotenv requests opencv-python apscheduler

# 4. Configure secrets
cp .env.example .env
# Then edit .env and fill in your real values
```

## Run it

```bash
# Test that everything is wired up:
python test_ai.py        # Should print a sample summary
python test_camera.py    # Should save test_frame.jpg from your camera
python test_telegram.py  # Should send a test message to your Telegram

# Run the one-shot summary right now:
python send_summary.py

# Run the daily scheduler (11 PM every night):
python scheduler.py
```

To test `scheduler.py` at the current hour instead of waiting for 11 PM, change line 56:
```python
scheduler.add_job(send_daily_summary, 'cron', hour=23, minute=00)
#                          👆 change this to your current hour
```

## Configuration

All credentials live in `.env` (never commit this file). See `.env.example` for the full template.

| Variable | What |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | Your personal chat ID |
| `HIK_EMAIL` | Hik-Connect / iVMS account email |
| `HIK_PASSWORD` | Hik-Connect / iVMS account password |
| `HIK_CAMERA_IP` | Local IP of your camera (e.g. `192.168.1.10`) |
| `HIK_USERNAME` | Camera RTSP username (default: `admin`) |

## Notes

- The LLM-generated summary is **synthetic** — it prompts GPT to *imagine* a realistic day. This project is a template; for real footage analysis you'd swap the prompt for a vision model that processes the actual video stream.
- `test_camera.py` writes `test_frame.jpg` to the current directory. This file is gitignored.
- Run `scheduler.py` on a machine that's always on (Raspberry Pi, home server, etc.) — not a laptop you'll close.

## License

MIT — do whatever you want, just don't blame me if it floods your Telegram at 11 PM.
