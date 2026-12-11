"""Run separately from MSI behind HTTPS; single process, short-lived sessions."""
import os
import secrets
import time
import json
import html
import threading
from urllib.parse import urlencode, parse_qs
from wsgiref.simple_server import make_server
import requests

APP = os.environ["META_APP_ID"]
SECRET = os.environ["META_APP_SECRET"]
BASE = os.environ["META_OAUTH_PUBLIC_URL"].rstrip("/")
VERSION = os.getenv("META_API_VERSION", "v27.0")
CALLBACK = BASE + "/callback"
GRAPH = "https://graph.facebook.com/" + VERSION
SESSIONS = {}
LOCK = threading.Lock()

def graph(path, token=None, **params):
    headers = {"Authorization": "Bearer " + token} if token else {}
    response = requests.get(GRAPH + path, params=params, headers=headers, timeout=20, allow_redirects=False)
    data = response.json()
    if not response.ok or "error" in data:
        raise RuntimeError("Meta request failed")
    return data

def application(env, start):
    def reply(data, status="200 OK", mime="application/json"):
        body = json.dumps(data).encode() if mime == "application/json" else data.encode()
        start(status, [("Content-Type",mime+"; charset=utf-8"),("Cache-Control","no-store"),("Referrer-Policy","no-referrer"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","default-src 'none'; form-action 'self'; frame-ancestors 'none'")])
        return [body]
    try:
        path = env["PATH_INFO"]
        method = env["REQUEST_METHOD"]
        query = parse_qs(env.get("QUERY_STRING",""))
        with LOCK:
            for key in list(SESSIONS):
                if SESSIONS[key]["expires"] < time.time():
                    del SESSIONS[key]
            if path == "/start" and method == "POST":
                if len(SESSIONS) >= 200:
                    return reply({"error":"busy"},"503 Service Unavailable")
                ticket, state = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
                SESSIONS[ticket] = {"state":state,"expires":time.time()+300,"status":"pending"}
                url = "https://www.facebook.com/"+VERSION+"/dialog/oauth?"+urlencode({"client_id":APP,"redirect_uri":CALLBACK,"state":state,"response_type":"code","scope":"pages_show_list,pages_read_engagement,instagram_basic,instagram_content_publish"})
                return reply({"ticket":ticket,"url":url})
            if path == "/poll" and method == "POST":
                size = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 < size <= 4096:
                    return reply({"status":"failed"},"400 Bad Request")
                ticket = json.loads(env["wsgi.input"].read(size))["ticket"]
                session = SESSIONS.get(ticket)
                if not session:
                    return reply({"status":"failed"})
                if session["status"] == "complete":
                    del SESSIONS[ticket]
                    return reply({"status":"complete","account":session["account"]})
                return reply({"status":session["status"]})
            if path == "/callback" and method == "GET":
                state = query.get("state",[""])[0]
                session = next((s for s in SESSIONS.values() if secrets.compare_digest(s["state"],state)),None)
                if not session or session.get("used"):
                    return reply("Invalid or expired login.","400 Bad Request","text/plain")
                session["used"] = True
                try:
                    code = query["code"][0]
                    token = graph("/oauth/access_token",client_id=APP,client_secret=SECRET,redirect_uri=CALLBACK,code=code)["access_token"]
                    token = graph("/oauth/access_token",grant_type="fb_exchange_token",client_id=APP,client_secret=SECRET,fb_exchange_token=token)["access_token"]
                    accounts = []
                    after = None
                    for _ in range(20):
                        params = {"fields":"id,name,access_token,instagram_business_account{id,username}","limit":100}
                        if after:
                            params["after"] = after
                        result = graph("/me/accounts",token,**params)
                        for page in result.get("data",[]):
                            ig = page.get("instagram_business_account")
                            if ig and page.get("access_token"):
                                accounts.append({"id":ig["id"],"username":ig["username"],"access_token":page["access_token"]})
                        if not result.get("paging",{}).get("next"):
                            break
                        after = result["paging"]["cursors"]["after"]
                    if not accounts:
                        raise RuntimeError("No eligible account")
                    session["accounts"] = accounts
                    session["selection"] = secrets.token_urlsafe(32)
                    options = "".join('<option value="%d">%s</option>'%(i,html.escape(a["username"])) for i,a in enumerate(accounts))
                    return reply('<h1>Select Instagram account</h1><form method="post" action="/select"><input type="hidden" name="selection" value="'+session["selection"]+'"><select name="index">'+options+'</select><button>Connect</button></form>',mime="text/html")
                except Exception:
                    session["status"]="failed"
                    return reply("Authorization failed. Check app permissions and linked professional accounts.","400 Bad Request","text/plain")
            if path == "/select" and method == "POST":
                size = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 < size <= 4096:
                    return reply("Invalid request","400 Bad Request","text/plain")
                form = parse_qs(env["wsgi.input"].read(size).decode())
                selection = form["selection"][0]
                session = next((s for s in SESSIONS.values() if s.get("selection") and secrets.compare_digest(s["selection"],selection)),None)
                if not session or session["status"] != "pending":
                    return reply("Expired selection","400 Bad Request","text/plain")
                index = int(form["index"][0])
                if not 0 <= index < len(session["accounts"]):
                    return reply("Invalid account","400 Bad Request","text/plain")
                session["account"] = session.pop("accounts")[index]
                session.pop("selection")
                session["status"] = "complete"
                return reply("Connected. Return to AI Video Studio.",mime="text/plain")
        return reply({"error":"not found"},"404 Not Found")
    except Exception:
        return reply({"error":"request failed"},"400 Bad Request")

if __name__ == "__main__":
    from wsgiref.simple_server import WSGIRequestHandler
    class Quiet(WSGIRequestHandler):
        def log_message(self,*args):
            pass
    make_server("127.0.0.1", int(os.getenv("PORT","8765")), application, handler_class=Quiet).serve_forever()
