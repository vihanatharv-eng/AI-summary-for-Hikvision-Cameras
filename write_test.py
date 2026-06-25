code = """import requests
from requests.auth import HTTPDigestAuth
from datetime import datetime
import urllib3
urllib3.disable_warnings()

DVR_URL = "https://boozy-blooper-linoleum.ngrok-free.dev"
auth = HTTPDigestAuth("admin", os.getenv("HIK_PASSWORD"))

today = datetime.now().strftime("%Y-%m-%d")
time_str = f"{today}T08:00:00Z"

urls = [
    f"{DVR_URL}/ISAPI/ContentMgmt/StreamingProxy/channels/101/playback/picture?startTime={time_str}",
    f"{DVR_URL}/ISAPI/Streaming/channels/101/picture?startTime={time_str}",
    f"{DVR_URL}/cgi-bin/snapshot.cgi?channel=1&time={time_str}",
    f"{DVR_URL}/ISAPI/ContentMgmt/download?startTime={time_str}&endTime={time_str}&channelID=1",
    f"{DVR_URL}/ISAPI/Streaming/channels/101/playback/picture?startTime={time_str}",
]

for url in urls:
    r = requests.get(url, auth=auth, verify=False, timeout=10)
    print(f"{r.status_code} - {len(r.content)} bytes - {url.split(DVR_URL)[1][:60]}")
"""

with open("test_urls.py", "w", encoding="utf-8") as f:
    f.write(code)
print("Written!")