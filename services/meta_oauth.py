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

def connect(provider='facebook'):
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
    session = call("/start", {"provider":provider})
    webbrowser.open(session["url"])
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        time.sleep(3)
        result = call("/poll", {"ticket": session["ticket"]})
        if result.get("status") == "pending":
            continue
        if result.get("status") != "complete":
            raise RuntimeError("Instagram authorization failed or was cancelled.")
        account = result["account"]
        if not account["id"].isdigit() or not account["access_token"]:
            raise RuntimeError("Invalid account returned.")
        save_account(account)
        print("Connected Instagram account: @" + account["username"])
        return
    raise RuntimeError("Facebook authorization timed out.")

def save_account(account):
    TOKEN.parent.mkdir(exist_ok=True)
    temp = TOKEN.with_suffix(".tmp")
    temp.write_text(json.dumps(account), encoding="utf-8")
    temp.replace(TOKEN)

def import_token(token):
    """Validate and renew a manually obtained direct Instagram long-lived token."""
    token = token.strip()
    if not token:
        raise ValueError("Enter a direct Instagram long-lived token.")
    try:
        response = requests.get("https://graph.instagram.com/refresh_access_token",
            params={"grant_type":"ig_refresh_token","access_token":token},
            timeout=30,allow_redirects=False)
        data = response.json()
        if not response.ok or not data.get("access_token") or int(data.get("expires_in",0)) <= 0:
            raise RuntimeError("Token renewal rejected. Use a valid direct Instagram long-lived token at least 24 hours old, not a Facebook Page token.")
        now = time.time()
        response = requests.get("https://graph.instagram.com/"+os.getenv("META_API_VERSION","v27.0")+"/me",
            params={"fields":"user_id,username"},headers={"Authorization":"Bearer "+data["access_token"]},
            timeout=30,allow_redirects=False)
        profile = response.json()
        if not response.ok or not profile.get("user_id") or not profile.get("username"):
            raise RuntimeError("Instagram account discovery failed.")
        account = {"provider":"instagram","id":str(profile["user_id"]),"username":profile["username"],
                   "access_token":data["access_token"],"issued_at":now,"expires_at":now+int(data["expires_in"])}
        return account
    except requests.RequestException:
        raise RuntimeError("Instagram token validation unavailable; check network.") from None
    except (ValueError,KeyError):
        raise RuntimeError("Unexpected Instagram token response.") from None

def refresh(force=False):
    if not TOKEN.exists():
        raise RuntimeError("Import a direct Instagram long-lived token first.")
    account = json.loads(TOKEN.read_text(encoding="utf-8"))
    if account.get("provider") != "instagram":
        raise RuntimeError("Facebook tokens cannot use Instagram renewal. Sign in with Instagram.")
    now = time.time()
    expiry = float(account["expires_at"])
    if expiry <= now:
        raise RuntimeError("Instagram token expired. Sign in with Instagram again.")
    if now - float(account["issued_at"]) < 86400:
        print("Instagram token is less than 24 hours old; renewal not needed.")
        return account
    if not force and expiry - now > 30*86400:
        return account
    try:
        response = requests.get("https://graph.instagram.com/refresh_access_token", params={"grant_type":"ig_refresh_token","access_token":account["access_token"]}, timeout=30, allow_redirects=False)
        data = response.json()
        if not response.ok or not data.get("access_token") or int(data.get("expires_in",0)) <= 0:
            raise RuntimeError("Instagram renewal rejected; check account access or sign in again.")
    except requests.RequestException:
        raise RuntimeError("Instagram renewal unavailable; check network and retry.") from None
    account.update(access_token=data["access_token"],issued_at=now,expires_at=now+int(data["expires_in"]))
    save_account(account)
    print("Instagram token renewed successfully.")
    return account

def account_credentials():
    if TOKEN.exists():
        account = json.loads(TOKEN.read_text(encoding="utf-8"))
        if account.get("provider") == "instagram":
            account = refresh()
            print("Instagram token validity: %d days remaining" % ((account["expires_at"]-time.time())/86400))
        return account
    return {"access_token":os.getenv("INSTAGRAM_ACCESS_TOKEN"),"id":os.getenv("INSTAGRAM_USER_ID"),"provider":"facebook"}

def credentials():
    account = account_credentials()
    return account["access_token"], account["id"]
