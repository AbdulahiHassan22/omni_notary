import json
import urllib.error
import urllib.request

body = json.dumps({"email": "admin@lexguard.demo", "password": "DemoPass123!"}).encode()
req = urllib.request.Request(
    "http://127.0.0.1:8000/api/v1/auth/login/",
    data=body,
    headers={"Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(req) as r:
        print(r.status)
        print(r.read()[:800].decode())
except urllib.error.HTTPError as e:
    print("status", e.code)
    print(e.read().decode()[:2000])
