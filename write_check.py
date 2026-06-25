code = """import requests
from requests.auth import HTTPDigestAuth
from datetime import datetime, timedelta
import base64, os, urllib3
from openai import OpenAI

urllib3.disable_warnings()

DVR_URL = "https://boozy-blooper-linoleum.ngrok-free.dev"
auth = HTTPDigestAuth("admin", os.getenv("HIK_PASSWORD"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

client = OpenAI(api_key=OPENAI_API_KEY)
CHANNELS = ["1","2","3","4"]
os.makedirs("snapshots", exist_ok=True)

def get_playback_snapshot(channel, hour):
    time_str = datetime.now().strftime(f"%Y-%m-%dT{hour:02d}:00:00Z")
    url = f"{DVR_URL}/ISAPI/ContentMgmt/StreamingProxy/channels/{channel}01/playback/picture?startTime={time_str}"
    r = requests.get(url, auth=auth, verify=False, timeout=20)
    print(f"Channel {channel} hour {hour}: {r.status_code} ({len(r.content)} bytes)")
    if r.status_code == 200 and len(r.content) > 1000:
        fname = f"snapshots/ch{channel}_h{hour}.jpg"
        open(fname, "wb").write(r.content)
        return fname
    return None

def analyse(fname, channel, hour):
    with open(fname, "rb") as f:
        img = base64.b64encode(f.read()).decode()
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":[
            {"type":"image_url","image_url":{"url":f"data:image/jpeg;base64,{img}","detail":"low"}},
            {"type":"text","text":f"Camera {channel} at {hour}:00. Home security footage. Describe in 1 sentence."}
        ]}]
    )
    return r.choices[0].message.content

def run_full_day_summary():
    print("Starting full day summary...")
    descriptions = []
    hours = [6,8,10,12,14,16,18,20,22]
    for ch in CHANNELS:
        for hour in hours:
            fname = get_playback_snapshot(ch, hour)
            if fname:
                desc = analyse(fname, ch, hour)
                descriptions.append(f"Camera {ch} at {hour}:00 - {desc}")
                print(f"Done: {desc[:50]}")
                os.remove(fname)
    if not descriptions:
        print("No recordings found")
        return
    combined = chr(10).join(descriptions)
    summary = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":f"Home security assistant. Write a friendly full day summary organised by morning, afternoon and evening. Cameras: {combined}. Date: {datetime.now().strftime('%A %d %B %Y')}"}]
    ).choices[0].message.content
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        json={"chat_id":TELEGRAM_CHAT_ID,"text":f"Full Day Summary\\n{datetime.now().strftime('%d %B %Y')}\\n\\n{summary}"}
    )
    print("Full day summary sent!")

run_full_day_summary()
"""

with open("full_day_summary.py", "w", encoding="utf-8") as f:
    f.write(code)
print("File written!")