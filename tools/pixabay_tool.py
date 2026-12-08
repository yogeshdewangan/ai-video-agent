import json

from crewai.tools import tool
from services.media_service import MediaService


@tool("Search Pixabay Photos")
def search_pixabay_photos(query: str) -> str:
    """Find real photographs related to a search query."""

    service = MediaService()

    results = service.search_photos(query)

    return json.dumps(
        [
            asset.model_dump()
            for asset in results
        ]
    )


@tool("Search Pixabay Videos")
def search_pixabay_videos(query: str) -> str:
    """Find real stock video footage for a scene."""

    service = MediaService()

    results = service.search_videos(query)

    return json.dumps(
        [
            asset.model_dump()
            for asset in results
        ]
    )