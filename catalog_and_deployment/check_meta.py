import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()
v = os.getenv("GRAPH_API_VERSION", "v25.0")
waba = os.getenv("WHATSAPP_WABA_ID")
h = {"Authorization": "Bearer " + os.getenv("WHATSAPP_TOKEN", "")}
url = f"https://graph.facebook.com/{v}/{waba}/subscribed_apps"
if "--subscribe" in sys.argv:
    r = requests.post(url, headers=h, timeout=20)
    print("subscribe:", r.status_code, r.text[:300])
r = requests.get(url, headers=h, timeout=20)
print("subscribed apps:", r.status_code, r.text[:500])