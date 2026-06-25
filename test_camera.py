import subprocess
import os

FFMPEG = r"C:\Users\DELL\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"

CAMERA_IP = os.getenv("CAMERA_IP")
USERNAME = "admin"
PASSWORD = os.getenv("CAMERA_PASSWORD")

rtsp_url = f"rtsp://{USERNAME}:{PASSWORD}@{CAMERA_IP}:554/Streaming/Channels/101"

print("📸 Capturing frame... (takes up to 60 seconds)")

command = [
    FFMPEG,
    "-rtsp_transport", "tcp",
    "-i", rtsp_url,
    "-vframes", "1",
    "test_frame.jpg",
    "-y",
    "-loglevel", "quiet"
]

try:
    subprocess.run(command, timeout=60)  # ← increased to 60 seconds
    
    if os.path.exists("test_frame.jpg") and os.path.getsize("test_frame.jpg") > 0:
        print(f"✅ Photo saved! ({os.path.getsize('test_frame.jpg')} bytes)")
        print("Open your CamSummary folder to see it!")
    else:
        print("❌ Photo not saved")
        
except subprocess.TimeoutExpired:
    print("❌ Still timed out - camera stream too slow")