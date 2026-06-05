import os
from dotenv import load_dotenv
import requests

# Load your keys from .env file
load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Send a test message
response = requests.post(
    f"https://api.telegram.org/bot{TOKEN}/sendMessage",
    json={
        "chat_id": CHAT_ID,
        "text": "🎉 CamSummary is working! Your daily camera summaries will arrive here."
    }
)

if response.status_code == 200:
    print("✅ SUCCESS! Check your Telegram!")
else:
    print("❌ Something went wrong:")
    print(response.text)
    