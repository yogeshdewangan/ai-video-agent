
import os
import requests

from dotenv import load_dotenv

load_dotenv()

version = os.environ["META_API_VERSION"]

token = os.environ["FACEBOOK_USER_ACCESS_TOKEN"]

base_url = (
    f"https://graph.facebook.com/{version}"
)

response = requests.get(
    f"{base_url}/me/accounts",
    headers={
        "Authorization": f"Bearer {token}"
    },
    params={
        "fields": (
            "id,name,access_token,"
            "instagram_business_account"
        )
    },
    timeout=30
)

response.raise_for_status()

pages = response.json().get("data", [])

if not pages:

    raise RuntimeError(
        "No Facebook Pages found"
    )

for page in pages:

    instagram = page.get(
        "instagram_business_account"
    )

    print("\n==========================")
    print("Facebook Page:", page["name"])
    print("Facebook Page ID:", page["id"])

    if instagram:

        print(
            "Instagram User ID:",
            instagram["id"]
        )

        print(
            "Page Access Token:",
            page["access_token"]
        )

    else:

        print(
            "No Instagram account linked"
        )
