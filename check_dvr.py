import requests
from requests.auth import HTTPDigestAuth
import urllib3
urllib3.disable_warnings()

DVR_URL = "https://boozy-blooper-linoleum.ngrok-free.dev"
auth = HTTPDigestAuth("admin", os.getenv("HIK_PASSWORD"))

# Check what channels are available
print("Checking DVR channels...")

for ch in ["101", "201", "301", "401"]:
    url = f"{DVR_URL}/ISAPI/Streaming/channels/{ch}"
    r = requests.get(url, auth=auth, verify=False, timeout=10)
    print(f"Channel {ch}: {r.status_code}")

# Check recording status
print("\nChecking recordings...")
url = f"{DVR_URL}/ISAPI/ContentMgmt/record/tracks"
r = requests.get(url, auth=auth, verify=False, timeout=10)
print(f"Status: {r.status_code}")
print(f"Response: {r.text[:500]}")