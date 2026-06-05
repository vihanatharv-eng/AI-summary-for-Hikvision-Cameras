import os
from dotenv import load_dotenv
from openai import OpenAI
import requests
from apscheduler.schedulers.blocking import BlockingScheduler
from datetime import datetime

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_daily_summary():
    print(f"\n🌙 Running daily summary job at {datetime.now()}")

    try:
        # Step 1 - Generate AI summary
        print("🤖 Generating summary...")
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

        # Step 2 - Send to Telegram
        print("📨 Sending to Telegram...")
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={
                "chat_id": CHAT_ID,
                "text": f"🏠 *Daily Camera Summary*\n\n{summary}"
            }
        )

        print("✅ Summary sent successfully!")

    except Exception as e:
        print(f"❌ Something went wrong: {e}")


# ── SCHEDULE IT ───────────────────────────────────────────────────

scheduler = BlockingScheduler()

# Run every day at 11:00 PM
scheduler.add_job(send_daily_summary, 'cron', hour=23, minute=00)

print("⏰ Scheduler started!")
print("📅 Summary will send every night at 11:00 PM")
print("💡 To test RIGHT NOW, change hour=23 to your current hour")
print("   Press Ctrl+C to stop\n")

scheduler.start()