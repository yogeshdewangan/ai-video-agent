"""Desktop client for the separately hosted Meta OAuth broker."""
import json
import os
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit
import requests

ROOT = Path(__file__).resolve().parent.parent
TOKEN = ROOT / "database" / "instagram_oauth.json"

def connect():
    base = os.getenv("META_OAUTH_BROKER_URL", "").rstrip("/")
    if urlsplit(base).scheme != "https" or not urlsplit(base).hostname:
        raise RuntimeError("Configure META_OAUTH_BROKER_URL with your HTTPS OAuth broker.")
    def call(endpoint, data):
        try:
            response = requests.post(base + endpoint, json=data, timeout=20, allow_redirects=False)
            if response.status_code != 200:
                raise RuntimeError("OAuth broker rejected the request.")
            return response.json()
        except requests.RequestException:
            raise RuntimeError("Cannot reach OAuth broker.") from None
    session = call("/start", {})
    webbrowser.open(session["url"])
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        time.sleep(3)
        result = call("/poll", {"ticket": session["ticket"]})
        if result.get("status") == "pending":
            continue
        if result.get("status") != "complete":
            raise RuntimeError("Facebook authorization failed or was cancelled.")
        account = result["account"]
        if not account["id"].isdigit() or not account["access_token"]:
            raise RuntimeError("Invalid account returned.")
        TOKEN.parent.mkdir(exist_ok=True)
        temp = TOKEN.with_suffix(".tmp")
        temp.write_text(json.dumps(account), encoding="utf-8")
        temp.replace(TOKEN)
        print("Connected Instagram account: @" + account["username"])
        return
    raise RuntimeError("Facebook authorization timed out.")

def credentials():
    if TOKEN.exists():
        account = json.loads(TOKEN.read_text(encoding="utf-8"))
        return account["access_token"], account["id"]
    return os.getenv("INSTAGRAM_ACCESS_TOKEN"), os.getenv("INSTAGRAM_USER_ID")
