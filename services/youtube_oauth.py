import os
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = Path(__file__).resolve().parent.parent
TOKEN = ROOT / "database" / "youtube_oauth.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def configured(name, default):
    return ROOT / (os.getenv(name) or default)

def store(path, cred):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(cred.to_json(), encoding="utf-8")
    temp.replace(path)

def connect():
    client = configured("YOUTUBE_CLIENT_SECRET_FILE", "client_secret.json")
    flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES, autogenerate_code_verifier=True)
    cred = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=180, prompt="consent", access_type="offline")
    store(TOKEN, cred)
    print("YouTube browser authorization saved.")

def credentials():
    legacy = configured("YOUTUBE_TOKEN_FILE", "token.json")
    paths = [TOKEN, legacy]
    if legacy.name == "youtube_token.json":
        paths.append(legacy.with_name("token.json"))
    for path in paths:
        if not path.is_file():
            continue
        try:
            cred = Credentials.from_authorized_user_file(str(path), SCOPES)
            if not cred.valid and cred.refresh_token:
                cred.refresh(Request())
                store(path, cred)
            if cred.valid:
                if path != TOKEN and TOKEN.exists():
                    raise RuntimeError("Connected account needs reauthorization; disconnect explicitly before using legacy credentials.")
                return cred
        except Exception:
            if path == TOKEN:
                raise RuntimeError("Connected YouTube authorization failed. Reconnect or explicitly select legacy credentials.") from None
    raise RuntimeError("YouTube authorization unavailable. Open Authentication and sign in.")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=True)
    connect()
