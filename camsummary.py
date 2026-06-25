import subprocess
import os
import base64
import cv2
import time
import threading
from openai import OpenAI
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime

# ── YOUR DETAILS ──────────────────────────────
FFMPEG = r"C:\Users\DELL\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"
CAMERA_IP = os.getenv("CAMERA_IP")
USERNAME = "admin"
PASSWORD = os.getenv("CAMERA_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")      # ← new key
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # ← new token
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# ── ALL 4 CAMERAS ─────────────────────────────
CAMERAS = [
    {"channel": "101", "name": "Camera 1"},
    {"channel": "201", "name": "Camera 2"},
    {"channel": "301", "name": "Camera 3"},
    {"channel": "401", "name": "Camera 4"},
]

# ── SETTINGS ──────────────────────────────────
MOTION_THRESHOLD = 500
PHOTOS_FOLDER = "motion_photos"
os.makedirs(PHOTOS_FOLDER, exist_ok=True)

client = OpenAI(api_key=OPENAI_API_KEY)

# Stores best motion score photo per camera per hour
# Format: { "Camera1_08": {"score": 1200, "path": "..."}, ... }
hourly_best = {}
hourly_lock = threading.Lock()


# ── MOTION DETECTION FOR ONE CAMERA ──────────

def watch_camera(camera):
    """
    Watches one camera continuously.
    Every time motion is detected, checks if it's
    the strongest motion this hour — if yes, saves it
    as the best shot for that hour.
    """
    channel = camera["channel"]
    name = camera["name"]
    rtsp_url = f"rtsp://{USERNAME}:{PASSWORD}@{CAMERA_IP}:554/Streaming/Channels/{channel}"

    print(f"👁️ Watching {name} for motion...")

    prev_frame = None

    while True:
        try:
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)

            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray = cv2.GaussianBlur(gray, (21, 21), 0)

                if prev_frame is None:
                    prev_frame = gray
                    continue

                # Detect motion
                diff = cv2.absdiff(prev_frame, gray)
                thresh = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]
                motion_score = thresh.sum() / 255

                if motion_score > MOTION_THRESHOLD:
                    now = datetime.now()
                    hour_key = f"{name}_{now.strftime('%H')}"

                    with hourly_lock:
                        # Save only if this is the strongest motion this hour
                        if hour_key not in hourly_best or motion_score > hourly_best[hour_key]["score"]:

                            # Delete previous best for this hour
                            if hour_key in hourly_best:
                                try:
                                    os.remove(hourly_best[hour_key]["path"])
                                except:
                                    pass

                            # Save new best
                            timestamp = now.strftime("%Y%m%d_%H%M%S")
                            filename = f"{PHOTOS_FOLDER}/{name}_{timestamp}.jpg"
                            cv2.imwrite(filename, frame)

                            hourly_best[hour_key] = {
                                "score": motion_score,
                                "path": filename,
                                "time": now.strftime("%I:%M %p"),
                                "hour": now.strftime("%I %p"),
                                "camera": name
                            }

                            print(f"  ⭐ Best shot updated — {name} at {now.strftime('%I:%M %p')} (score: {int(motion_score)})")

                prev_frame = gray

            cap.release()

        except Exception as e:
            print(f"  ⚠️ {name} error: {e} — reconnecting in 10s...")
            time.sleep(10)


# ── NIGHTLY SUMMARY ───────────────────────────

def send_nightly_summary():
    """
    Runs at 11 PM.
    Takes the best shot from each camera each hour,
    sends to AI, generates full day summary.
    """
    print(f"\n🌙 Generating nightly summary — {datetime.now()}")

    with hourly_lock:
        shots = list(hourly_best.values())

    print(f"📁 Found {len(shots)} hourly best shots")

    if not shots:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": f"🏠 Daily Security Summary\n📅 {datetime.now().strftime('%d %B %Y')}\n\n✅ All quiet today! No motion detected on any camera."
            }
        )
        print("✅ Quiet day summary sent!")
        return

    # Sort shots by time
    shots = sorted(shots, key=lambda x: x["path"])

    # Analyse each hourly best shot
    print("🤖 Analysing hourly best shots with AI...")
    descriptions = []

    for shot in shots:
        try:
            with open(shot["path"], "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[{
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
                            "text": f"{shot['camera']} at {shot['time']}. Motion detected. Briefly describe what you see in 1 sentence."
                        }
                    ]
                }]
            )

            description = response.choices[0].message.content
            descriptions.append(
                f"⏰ {shot['time']} | {shot['camera']}: {description}"
            )
            print(f"  ✅ {shot['camera']} at {shot['time']} analysed")

        except Exception as e:
            print(f"  ⚠️ Could not analyse shot: {e}")

    # Group by time period
    morning = [d for d in descriptions if any(h in d for h in ["06:", "07:", "08:", "09:", "10:", "11:", "06 AM", "07 AM", "08 AM", "09 AM", "10 AM", "11 AM"])]
    afternoon = [d for d in descriptions if any(h in d for h in ["12:", "01:", "02:", "03:", "04:", "05:", "12 PM", "01 PM", "02 PM", "03 PM", "04 PM", "05 PM"])]
    evening = [d for d in descriptions if any(h in d for h in ["06:", "07:", "08:", "09:", "10:", "11:", "06 PM", "07 PM", "08 PM", "09 PM", "10 PM", "11 PM"])]

    # Generate full day summary
    print("✍️ Writing full day summary...")

    combined = "\n".join(descriptions)

    summary_response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{
            "role": "user",
            "content": f"""You are a friendly home security assistant.
Write a full day security summary based on hourly camera observations.

Structure it exactly like this:

🌅 Morning
[what happened in the morning]

☀️ Afternoon  
[what happened in the afternoon]

🌙 Evening
[what happened in the evening]

📊 Day Overview
[2-3 sentence overall summary]

⚠️ Anything To Note
[unusual activity or "All clear — nothing unusual"]

Camera observations:
{combined}

Date: {datetime.now().strftime('%A, %d %B %Y')}
Total motion events: {len(shots)}
Keep it friendly and easy to read."""
        }]
    )

    summary = summary_response.choices[0].message.content

    # Send to Telegram
    message = f"🏠 Daily Security Summary\n📅 {datetime.now().strftime('%d %B %Y')}\n📷 4 cameras | ⭐ {len(shots)} hourly snapshots\n\n{summary}"

    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message
        }
    )

    print("✅ Full day summary sent to Telegram!")

    # Clean up photos
    with hourly_lock:
        for shot in shots:
            try:
                os.remove(shot["path"])
            except:
                pass
        hourly_best.clear()

    print("🗑️ Photos cleaned up — ready for tomorrow!")


# ── START EVERYTHING ──────────────────────────

print("🚀 CamSummary Starting...")
print(f"📷 Monitoring 4 cameras")
print(f"⭐ Saving best motion shot every hour per camera")
print(f"🌙 Full day summary sends at 11 PM\n")

# Start all 4 camera threads
for camera in CAMERAS:
    thread = threading.Thread(
        target=watch_camera,
        args=(camera,),
        daemon=True
    )
    thread.start()
    time.sleep(1)

print("✅ All cameras being monitored!\n")

# Schedule nightly summary
scheduler = BackgroundScheduler()
scheduler.add_job(send_nightly_summary, 'cron', hour=23, minute=0)
scheduler.start()

print("⏰ Summary scheduled for 11 PM every night")
print("💡 Type 'test' to trigger summary right now")
print("Press Ctrl+C to stop\n")

# Keep running
while True:
    user_input = input()
    if user_input.strip().lower() == "test":
        print("🧪 Running summary now...")
        send_nightly_summary()