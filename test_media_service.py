
import json

from pathlib import Path

from config import Config
from services.media_service import (
    MediaService,
    MediaRateLimitError
)


Config.VIDEO_WIDTH = 1080
Config.VIDEO_HEIGHT = 1920

service = MediaService()

try:

    print("\n===== PHOTO SEARCH =====")

    photos = service.search_photos(
        "modern bedroom interior"
    )

    for photo in photos[:3]:

        print(
            f"ID: {photo.asset_id} | "
            f"Size: {photo.width}x{photo.height} | "
            f"Tags: {photo.tags}"
        )

    print("\n===== VIDEO SEARCH =====")

    videos = service.search_videos(
        "modern bedroom interior"
    )

    for video in videos[:3]:

        print(
            f"ID: {video.asset_id} | "
            f"Size: {video.width}x{video.height} | "
            f"Tags: {video.tags}"
        )

    print("\n===== CACHE TEST =====")

    service.search_photos(
        "modern bedroom interior"
    )

    print("\n===== DOWNLOAD TEST =====")

    if photos:

        output_file = service.download(
            photos[0],
            Path("output/test_media")
        )

        print(f"Downloaded: {output_file}")

        # Second download should reuse cache

        service.download(
            photos[0],
            Path("output/test_media_cache")
        )

    print("\n===== CACHE STATISTICS =====")

    print(
        json.dumps(
            service.get_cache_stats(),
            indent=4
        )
    )

except MediaRateLimitError as error:

    print(f"Rate limited: {error}")

    print(
        f"Retry after "
        f"{error.retry_after} seconds"
    )

finally:

    service.close()
