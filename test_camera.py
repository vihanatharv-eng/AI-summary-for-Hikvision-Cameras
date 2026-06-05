import os
import cv2
from dotenv import load_dotenv

load_dotenv()

# Camera details (loaded from .env — never commit real values)
# See .env.example for the full list of variables.
CAMERA_IP = os.getenv("HIK_CAMERA_IP")
USERNAME = os.getenv("HIK_USERNAME", "admin")
PASSWORD = os.getenv("HIK_PASSWORD", "")

# Build the connection link
rtsp_url = f"rtsp://{USERNAME}:{PASSWORD}@{CAMERA_IP}:554/Streaming/Channels/101"

print(f"🔌 Connecting to camera at {CAMERA_IP}...")

# Try to connect
cap = cv2.VideoCapture(rtsp_url)

if cap.isOpened():
    print("✅ Camera connected successfully!")
    
    # Grab one frame
    ret, frame = cap.read()
    if ret:
        # Save it as an image
        cv2.imwrite("test_frame.jpg", frame)
        print("📸 Saved a photo from your camera as test_frame.jpg")
        print("   Check your CamSummary folder — you should see the image!")
    cap.release()
else:
    print("❌ Could not connect. Check IP and password.")