import os
from dotenv import load_dotenv
from openai import OpenAI
import requests

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

print("🤖 Asking AI to generate summary...")

# Step 1 - Get AI summary
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {
            "role": "user",
            "content": """You are a home security assistant. 
            Generate a daily camera summary for a home with 1 camera at the front door.
            Make it realistic with times and events. Keep it concise."""
        }
    ]
)

summary = response.choices[0].message.content
print("✅ Summary generated!\n")
print(summary)

# Step 2 - Send to Telegram
print("\n📨 Sending to Telegram...")

requests.post(
    f"https://api.telegram.org/bot{TOKEN}/sendMessage",
    json={
        "chat_id": CHAT_ID,
        "text": f"🏠 *Daily Camera Summary*\n\n{summary}"
    }
)

print("✅ Sent to Telegram! Check your phone!")