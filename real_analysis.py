import subprocess
import os
import base64
from openai import OpenAI
import requests

# ── YOUR DETAILS ──────────────────────────────
FFMPEG = r"C:\Users\DELL\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"
CAMERA_IP = os.getenv("CAMERA_IP")
USERNAME = "admin"
PASSWORD = os.getenv("CAMERA_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")       # ← paste your key
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")   # ← paste your token
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")        # ← paste your chat id

# ── STEP 1: CAPTURE PHOTO FROM CAMERA ─────────
print("📸 Capturing photo from camera...")

rtsp_url = f"rtsp://{USERNAME}:{PASSWORD}@{CAMERA_IP}:554/Streaming/Channels/101"

subprocess.run([
    FFMPEG,
    "-rtsp_transport", "tcp",
    "-i", rtsp_url,
    "-vframes", "1",
    "live_frame.jpg",
    "-y",
    "-loglevel", "quiet"
], timeout=60)

if not os.path.exists("live_frame.jpg"):
    print("❌ Could not capture photo")
    exit()

print("✅ Photo captured!")

# ── STEP 2: SEND TO AI FOR ANALYSIS ───────────
print("🤖 Sending to AI for analysis...")

with open("live_frame.jpg", "rb") as f:
    image_data = base64.b64encode(f.read()).decode("utf-8")

client = OpenAI(api_key=OPENAI_API_KEY)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{image_data}",
                        "detail": "low"
                    }
                },
                {
                    "type": "text",
                    "text": "This is a frame from a home security camera. Describe what you see — any people, objects, movement, or activity. Keep it concise."
                }
            ]
        }
    ]
)

analysis = response.choices[0].message.content
print(f"\n🔍 AI says: {analysis}\n")

# ── STEP 3: SEND TO TELEGRAM ───────────────────
print("📨 Sending to Telegram...")

requests.post(
    f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
    json={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": f"📷 Live Camera Update\n\n{analysis}"
    }
)

print("✅ Sent to Telegram! Check your phone!")