import requests
from requests.auth import HTTPDigestAuth
from datetime import datetime
import urllib3
urllib3.disable_warnings()

DVR_URL = "https://boozy-blooper-linoleum.ngrok-free.dev"
auth = HTTPDigestAuth("admin", os.getenv("HIK_PASSWORD"))

today = datetime.now()
start = today.strftime("%Y-%m-%dT00:00:00Z")
end = today.strftime("%Y-%m-%dT23:59:59Z")

print(f"Searching recordings from {start} to {end}")

payload = "<CMSearchDescription>"
payload += "<searchID>1</searchID>"
payload += "<trackList>"
payload += "<trackID>101</trackID>"
payload += "</trackList>"
payload += "<timeSpanList>"
payload += "<timeSpan>"
payload += f"<startTime>{start}</startTime>"
payload += f"<endTime>{end}</endTime>"
payload += "</timeSpan>"
payload += "</timeSpanList>"
payload += "<maxResults>100</maxResults>"
payload += "<searchResultPostion>0</searchResultPostion>"
payload += "</CMSearchDescription>"

r = requests.post(
    f"{DVR_URL}/ISAPI/ContentMgmt/search",
    data=payload,
    auth=auth,
    verify=False,
    headers={"Content-Type": "application/xml"},
    timeout=30
)

print(f"Status: {r.status_code}")
print(f"Response: {r.text[:2000]}")