import os
import requests

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ["PIXABAY_API_KEY"]


def search_images(query):

    response = requests.get(
        "https://pixabay.com/api/",
        params={
            "key": API_KEY,
            "q": query,
            "image_type": "photo",
            "orientation": "vertical",
            "safesearch": "true",
            "per_page": 5
        },
        timeout=30
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Pixabay API error: {response.status_code}"
        )

    for image in response.json()["hits"]:

        print("Tags:", image["tags"])
        print("Image:", image["largeImageURL"])
        print("Creator:", image["user"])
        print("Source:", image["pageURL"])
        print("-" * 50)


def search_videos(query):

    response = requests.get(
        "https://pixabay.com/api/videos/",
        params={
            "key": API_KEY,
            "q": query,
            "video_type": "film",
            "safesearch": "true",
            "per_page": 5
        },
        timeout=30
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Pixabay API error: {response.status_code}"
        )

    for video in response.json()["hits"]:

        print("Tags:", video["tags"])
        print("Duration:", video["duration"])
        print("Video:", video["videos"]["medium"]["url"])
        print("Creator:", video["user"])
        print("Source:", video["pageURL"])
        print("-" * 50)


if __name__ == "__main__":

    print("\nSearching photographs...\n")
    search_images("wooden house entrance")

    print("\nSearching videos...\n")
    search_videos("beautiful house entrance")