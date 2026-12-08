
import os
import json
import requests

from dotenv import load_dotenv

load_dotenv(override=True)

ACCESS_TOKEN = os.getenv("INSTAGRAM_ACCESS_TOKEN")
INSTAGRAM_USER_ID = os.getenv("INSTAGRAM_USER_ID")
API_VERSION = os.getenv("META_API_VERSION", "v27.0")

BASE_URL = f"https://graph.facebook.com/{API_VERSION}"


def api_get(endpoint, params=None):

    response = requests.get(
        f"{BASE_URL}/{endpoint}",
        headers={
            "Authorization": f"Bearer {ACCESS_TOKEN}"
        },
        params=params,
        timeout=30
    )

    data = response.json()

    if not response.ok or "error" in data:

        error = data.get("error", {})

        raise RuntimeError(
            f"API Error: {error.get('message')} | "
            f"Code: {error.get('code')}"
        )

    return data


def verify_credentials():

    if not ACCESS_TOKEN:
        raise ValueError("INSTAGRAM_ACCESS_TOKEN is missing")

    if not INSTAGRAM_USER_ID:
        raise ValueError("INSTAGRAM_USER_ID is missing")

    print("\n===== FACEBOOK PAGE VERIFICATION =====")

    page = api_get(
        "me",
        {"fields": "id,name"}
    )

    print(json.dumps(page, indent=4))

    print("\n===== INSTAGRAM ACCOUNT VERIFICATION =====")

    account = api_get(
        INSTAGRAM_USER_ID,
        {
            "fields": (
                "id,username,media_count,"
                "followers_count"
            )
        }
    )

    print(json.dumps(account, indent=4))

    print("\nInstagram authentication SUCCESSFUL")

    print("\n===== PUBLISHING LIMIT =====")

    quota = api_get(
        f"{INSTAGRAM_USER_ID}/content_publishing_limit",
        {"fields": "quota_usage,config"}
    )

    print(json.dumps(quota, indent=4))

    print("\nPublishing quota check SUCCESSFUL")


if __name__ == "__main__":

    try:
        verify_credentials()

    except Exception as error:

        print("\n===== TEST FAILED =====")
        print(str(error))

        raise SystemExit(1)
