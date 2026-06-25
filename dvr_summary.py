import requests, os, base64, urllib3
from datetime import datetime
from openai import OpenAI
from requests.auth import HTTPDigestAuth
urllib3.disable_warnings()

DVR_URL = "https://boozy-blooper-linoleum.ngrok-free.dev"
USERNAME = "admin"
PASSWORD = os.getenv("CAMERA_PASSWORD")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

client = OpenAI(api_key=OPENAI_API_KEY)
auth = HTTPDigestAuth(USERNAME, PASSWORD)
CAMERAS = ["1","2","3","4"]

def run_summary():
    print("Starting summary...")
    descriptions = []
    os.makedirs("snapshots", exist_ok=True)
    for ch in CAMERAS:
        url = f"{DVR_URL}/ISAPI/Streaming/channels/{ch}01/picture"
        r = requests.get(url, auth=auth, verify=False, timeout=30)
        print(f"Camera {ch}: {r.status_code}")
        if r.status_code == 200:
            fname = f"snapshots/cam_{ch}.jpg"
            open(fname, "wb").write(r.content)
            with open(fname, "rb") as f:
                img = base64.b64encode(f.read()).decode()
            resp = client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role":"user","content":[
                    {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}","detail":"low"}},
                    {"type":"text","text":f"Camera {ch} home security. Describe in 1 sentence."}
                ]}]
            )
            desc = resp.choices[0].message.content
            descriptions.append(f"Camera {ch}: {desc}")
            print(f"Analysed: {desc[:50]}")
            os.remove(fname)
    if not descriptions:
        print("No cameras responded")
        return
    combined = "\n".join(descriptions)
    summary = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":f"Home security assistant. Write friendly daily summary. {combined}. Date: {datetime.now().strftime('%A %d %B %Y')}"}]
    ).choices[0].message.content
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        json={"chat_id":TELEGRAM_CHAT_ID,"text":f"Daily Summary\n\n{summary}"}
    )
    print("Done! Check Telegram!")

run_summary()
from apscheduler.schedulers.blocking import BlockingScheduler

scheduler = BlockingScheduler()
scheduler.add_job(run_summary, 'cron', hour=23, minute=0)
print("Scheduler running - summary sends at 11PM every night")
print("Type Ctrl+C to stop")
scheduler.start()
