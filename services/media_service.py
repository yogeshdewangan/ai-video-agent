
import os
import time
import shutil
import math
import re
import requests
import requests_cache

from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from config import Config
from models import MediaAsset


class MediaRateLimitError(RuntimeError):

    def __init__(self, message, retry_after=1800):

        super().__init__(message)

        self.retry_after = retry_after


class MediaService:

    IMAGE_API = "https://pixabay.com/api/"

    VIDEO_API = "https://pixabay.com/api/videos/"

    # ==========================================
    # INITIALIZATION
    # ==========================================

    def __init__(self):

        self.api_key = Config.PIXABAY_API_KEY

        if not self.api_key:

            raise RuntimeError(
                "PIXABAY_API_KEY is missing"
            )

        self.cache_dir = Path("cache")

        self.media_cache_dir = (
            self.cache_dir / "media"
        )

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.media_cache_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.used_assets = set()
        self.max_attempts = 4

        self.request_delay = int(
            os.getenv("PIXABAY_REQUEST_DELAY", "5")
        )

        self.download_delay = int(
            os.getenv("PIXABAY_DOWNLOAD_DELAY", "10")
        )

        self.cooldown = int(
            os.getenv("PIXABAY_COOLDOWN", "1800")
        )

        # Persistent API response cache

        self.session = requests_cache.CachedSession(
            str(self.cache_dir / "pixabay"),
            expire_after=86400,
            allowable_methods=("GET",),
            allowable_codes=(200,),
            ignored_parameters=["key"]
        )

        # Separate session for media downloads

        self.download_session = requests.Session()

        print("MediaService initialized")

        print(
            f"Target resolution: "
            f"{Config.VIDEO_WIDTH}x"
            f"{Config.VIDEO_HEIGHT}"
        )


    # ==========================================
    # RETRY DELAY CALCULATION
    # ==========================================

    def _get_retry_delay(
        self,
        response,
        attempt
    ):

        delay = 60 * (2 ** (attempt - 1))

        retry_after = response.headers.get(
            "Retry-After"
        )

        if retry_after:

            try:

                delay = max(
                    delay,
                    int(retry_after)
                )

            except ValueError:

                try:

                    retry_time = (
                        parsedate_to_datetime(
                            retry_after
                        )
                    )

                    if retry_time.tzinfo is None:

                        retry_time = (
                            retry_time.replace(
                                tzinfo=timezone.utc
                            )
                        )

                    seconds = (
                        retry_time
                        - datetime.now(timezone.utc)
                    ).total_seconds()

                    delay = max(
                        delay,
                        math.ceil(seconds)
                    )

                except (
                    ValueError,
                    TypeError,
                    OverflowError
                ):

                    pass

        return max(delay, 1)


    # ==========================================
    # COMMON API REQUEST METHOD
    # ==========================================

    def _make_request(self, url, params):

        for attempt in range(
            1,
            self.max_attempts + 1
        ):

            try:

                with self.session.get(
                    url,
                    params=params,
                    timeout=(15, 60)
                ) as response:

                    # Handle API rate limiting

                    if response.status_code == 429:

                        delay = self._get_retry_delay(
                            response,
                            attempt
                        )

                        if (
                            attempt == self.max_attempts
                            or delay > self.cooldown
                        ):

                            raise MediaRateLimitError(
                                "Pixabay search API "
                                "rate limit reached",
                                retry_after=max(
                                    delay,
                                    self.cooldown
                                )
                            )

                        print(
                            f"Pixabay search rate limited. "
                            f"Waiting {delay} seconds."
                        )

                        response.close()

                        time.sleep(delay)

                        continue

                    # Retry temporary server errors

                    if response.status_code in (
                        500, 502, 503, 504
                    ):

                        if attempt == self.max_attempts:

                            response.raise_for_status()

                        delay = 15 * (
                            2 ** (attempt - 1)
                        )

                        print(
                            f"Pixabay server error. "
                            f"Retrying in {delay}s."
                        )

                        response.close()

                        time.sleep(delay)

                        continue

                    response.raise_for_status()

                    data = response.json()

                    from_cache = getattr(
                        response,
                        "from_cache",
                        False
                    )

                    if from_cache:

                        print(
                            "Pixabay search cache hit"
                        )

                    else:

                        remaining = response.headers.get(
                            "X-RateLimit-Remaining",
                            "Unknown"
                        )

                        print(
                            f"Remaining API requests: "
                            f"{remaining}"
                        )

                        time.sleep(
                            self.request_delay
                        )

                    return data

            except MediaRateLimitError:

                raise

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError
            ):

                if attempt == self.max_attempts:

                    raise RuntimeError(
                        "Pixabay search failed after "
                        "network retries"
                    ) from None

                delay = 30 * attempt

                print(
                    f"Network error. "
                    f"Retrying in {delay}s."
                )

                time.sleep(delay)

            except requests.exceptions.HTTPError as error:

                # Avoid exposing API keys in error URLs.

                status = error.response.status_code

                raise RuntimeError(
                    f"Pixabay search HTTP error: {status}"
                ) from None

        raise RuntimeError(
            "Pixabay API request failed"
        )


    # ==========================================
    # SEARCH PHOTOS
    # ==========================================

    def search_photos(
        self,
        query: str,
        per_page: int = 10,
        image_type: str = "photo"
    ) -> list[MediaAsset]:

        query = query.strip()[:100]

        if not query:

            return []

        print(
            f"\nSearching Pixabay photos: {query}"
        )

        per_page = max(
            3,
            min(per_page, 200)
        )

        orientation = (
            "vertical"
            if Config.VIDEO_HEIGHT > Config.VIDEO_WIDTH
            else "horizontal"
        )

        params = {
            "key": self.api_key,
            "q": query,
            "image_type": image_type,
            "orientation": orientation,
            "safesearch": "true",
            "order": "popular",
            "per_page": per_page,
            "min_width": 600,
            "min_height": 600
        }

        data = self._make_request(
            self.IMAGE_API,
            params
        )

        hits = data.get("hits", [])

        # Fallback to all orientations

        if not hits:

            print(
                "No matching orientation found. "
                "Searching all orientations."
            )

            params["orientation"] = "all"

            data = self._make_request(
                self.IMAGE_API,
                params
            )

            hits = data.get("hits", [])

        assets = []

        for item in hits:

            download_url = (
                item.get("largeImageURL")
                or item.get("webformatURL")
            )

            if not download_url or "id" not in item:

                continue

            asset = MediaAsset(

                asset_id=str(item["id"]),

                media_type="photo",

                download_url=download_url,

                source_url=item.get(
                    "pageURL", ""
                ),

                creator=item.get(
                    "user", ""
                ),

                tags=item.get(
                    "tags", ""
                ),

                width=item.get(
                    "imageWidth", 0
                ),

                height=item.get(
                    "imageHeight", 0
                )
            )

            assets.append(asset)

        assets = self._rank_assets(assets)

        print(
            f"Found {len(assets)} photos"
        )

        return assets


    # ==========================================
    # SEARCH VIDEOS
    # ==========================================

    def search_videos(
        self,
        query: str,
        per_page: int = 15,
        video_type: str = "film"
    ) -> list[MediaAsset]:

        query = query.strip()[:100]

        if not query:

            return []

        print(
            f"\nSearching Pixabay videos: {query}"
        )

        per_page = max(
            3,
            min(per_page, 200)
        )

        params = {
            "key": self.api_key,
            "q": query,
            "video_type": video_type,
            "safesearch": "true",
            "order": "popular",
            "per_page": per_page
        }

        data = self._make_request(
            self.VIDEO_API,
            params
        )

        hits = data.get("hits", [])

        assets = []

        for item in hits:

            available_videos = item.get(
                "videos", {}
            )

            selected_video = None

            # Prefer medium quality to reduce
            # download size and bandwidth.

            for quality in [
                "medium",
                "large",
                "small",
                "tiny"
            ]:

                candidate = available_videos.get(
                    quality, {}
                )

                if candidate.get("url"):

                    selected_video = candidate

                    break

            if (
                not selected_video
                or "id" not in item
            ):

                continue

            asset = MediaAsset(

                asset_id=str(item["id"]),

                media_type="video",

                download_url=selected_video["url"],

                source_url=item.get(
                    "pageURL", ""
                ),

                creator=item.get(
                    "user", ""
                ),

                tags=item.get(
                    "tags", ""
                ),

                width=selected_video.get(
                    "width", 0
                ),

                height=selected_video.get(
                    "height", 0
                )
            )

            assets.append(asset)

        assets = self._rank_assets(assets)

        print(
            f"Found {len(assets)} videos"
        )

        return assets


    # ==========================================
    # RANK MEDIA ASSETS
    # ==========================================

    def _rank_assets(
        self,
        assets: list[MediaAsset]
    ) -> list[MediaAsset]:

        target_ratio = (
            Config.VIDEO_WIDTH
            / Config.VIDEO_HEIGHT
        )

        def score(asset):

            if (
                asset.width <= 0
                or asset.height <= 0
            ):

                return float("inf")

            asset_ratio = (
                asset.width / asset.height
            )

            return abs(
                math.log(
                    asset_ratio / target_ratio
                )
            )

        return sorted(
            assets,
            key=score
        )


    # ==========================================
    # CACHE FILE HELPERS
    # ==========================================

    def _get_filename(self, asset):

        extension = (
            ".jpg"
            if asset.media_type == "photo"
            else ".mp4"
        )

        return (
            f"{asset.media_type}_"
            f"{asset.asset_id}"
            f"{extension}"
        )


    def _get_cached_file(self, asset):

        return (
            self.media_cache_dir
            / self._get_filename(asset)
        )


    def _is_cached(self, asset):

        cached_file = self._get_cached_file(
            asset
        )

        return (
            cached_file.is_file()
            and cached_file.stat().st_size > 0
        )


    # ==========================================
    # SELECT MEDIA FOR A SCENE
    # ==========================================

    def select_media(self, scene) -> MediaAsset:
        queries = list(dict.fromkeys([scene.search_query, scene.fallback_query]))
        def words(value):
            return set(re.findall(r"[a-z]+", value.lower())) - {"a","an","the","of","in","on","for","with","real","modern"}
        primary = words(scene.search_query)
        indian = bool(primary & {"india","indian"})
        colours = primary & {"blue","red","green","white","black","yellow","orange","pink","purple","brown","cream","grey","gray","gold","beige"}
        subjects = primary - colours - {"india","indian","north","south","east","west"}
        for query in queries:
            if not query or not query.strip():
                continue
            print(f"Selecting media for scene {scene.scene_id}: {query}")
            for kind in (("video","photo") if scene.media_type == "video" else ("photo","video")):
                assets = self.search_videos(query) if kind == "video" else self.search_photos(query)
                def relevance(asset):
                    tags = words(asset.tags)
                    return (len(tags & subjects)*4 + len(tags & colours)*5
                            + (4 if indian and tags & {"india","indian"} else 0))
                candidates = [asset for asset in assets
                              if (asset.media_type, asset.asset_id) not in self.used_assets
                              and (not subjects or words(asset.tags) & subjects)
                              and (not colours or colours <= words(asset.tags))]
                if candidates:
                    asset = max(candidates, key=relevance)
                    self.used_assets.add((asset.media_type, asset.asset_id))
                    print(f"Selected {asset.media_type}: {asset.asset_id}; tags: {asset.tags}")
                    return asset
        raise RuntimeError(f"No relevant unused media found for scene {scene.scene_id}: {scene.search_query}")

    # ==========================================
    # DOWNLOAD MEDIA
    # ==========================================

    def download(
        self,
        asset: MediaAsset,
        output_dir
    ) -> str:

        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        filename = self._get_filename(
            asset
        )

        output_file = (
            output_dir / filename
        )

        cached_file = (
            self.media_cache_dir / filename
        )

        temp_file = (
            self.media_cache_dir
            / f"{filename}.part"
        )

        # --------------------------------------
        # Check existing output file
        # --------------------------------------

        if (
            output_file.is_file()
            and output_file.stat().st_size > 0
        ):

            print(
                f"Using existing file: "
                f"{output_file}"
            )

            return str(output_file)

        # --------------------------------------
        # Check persistent media cache
        # --------------------------------------

        if self._is_cached(asset):

            print(
                f"Media cache hit: "
                f"{cached_file}"
            )

            shutil.copyfile(
                cached_file,
                output_file
            )

            return str(output_file)

        # --------------------------------------
        # Download from Pixabay
        # --------------------------------------

        for attempt in range(
            1,
            self.max_attempts + 1
        ):

            try:

                print(
                    f"\nDownloading: {filename}"
                )

                print(
                    f"Attempt {attempt}/"
                    f"{self.max_attempts}"
                )

                with self.download_session.get(
                    asset.download_url,
                    stream=True,
                    timeout=(20, 180)
                ) as response:

                    # Handle download rate limit

                    if response.status_code == 429:

                        delay = self._get_retry_delay(
                            response,
                            attempt
                        )

                        if (
                            attempt == self.max_attempts
                            or delay > self.cooldown
                        ):

                            raise MediaRateLimitError(
                                "Pixabay media download "
                                "rate limit reached",
                                retry_after=max(
                                    delay,
                                    self.cooldown
                                )
                            )

                        print(
                            f"Download rate limited. "
                            f"Waiting {delay}s."
                        )

                        response.close()

                        time.sleep(delay)

                        continue

                    # Retry temporary server errors

                    if response.status_code in (
                        500, 502, 503, 504
                    ):

                        if attempt == self.max_attempts:

                            response.raise_for_status()

                        delay = 15 * (
                            2 ** (attempt - 1)
                        )

                        response.close()

                        time.sleep(delay)

                        continue

                    response.raise_for_status()

                    # Validate content type

                    content_type = (
                        response.headers.get(
                            "Content-Type", ""
                        )
                        .split(";")[0]
                        .strip()
                        .lower()
                    )

                    if asset.media_type == "photo":

                        valid_type = (
                            content_type.startswith(
                                "image/"
                            )
                        )

                    else:

                        valid_type = (
                            content_type.startswith(
                                "video/"
                            )
                        )

                    if content_type in (
                        "",
                        "application/octet-stream"
                    ):

                        valid_type = True

                    if not valid_type:

                        raise RuntimeError(
                            f"Unexpected content type: "
                            f"{content_type}"
                        )

                    # Download into temporary file

                    with open(
                        temp_file, "wb"
                    ) as file:

                        for chunk in (
                            response.iter_content(
                                chunk_size=1024 * 1024
                            )
                        ):

                            if chunk:

                                file.write(chunk)

                # Validate downloaded file

                if (
                    not temp_file.is_file()
                    or temp_file.stat().st_size == 0
                ):

                    raise RuntimeError(
                        "Downloaded media is empty"
                    )

                # Atomic rename

                temp_file.replace(
                    cached_file
                )

                # Copy cached media to scene folder

                shutil.copyfile(
                    cached_file,
                    output_file
                )

                size_mb = (
                    output_file.stat().st_size
                    / (1024 * 1024)
                )

                print(
                    f"Download successful: "
                    f"{output_file}"
                )

                print(
                    f"File size: {size_mb:.2f} MB"
                )

                # Throttle next media request

                time.sleep(
                    self.download_delay
                )

                return str(output_file)

            except MediaRateLimitError:

                raise

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError
            ):

                if attempt == self.max_attempts:

                    raise RuntimeError(
                        f"Media download failed: "
                        f"{filename}"
                    ) from None

                delay = 30 * attempt

                print(
                    f"Download network error. "
                    f"Retrying in {delay}s."
                )

                time.sleep(delay)

            finally:

                temp_file.unlink(
                    missing_ok=True
                )

        raise RuntimeError(
            f"Unable to download media: "
            f"{filename}"
        )


    # ==========================================
    # CACHE STATISTICS
    # ==========================================

    def get_cache_stats(self):

        files = [
            file
            for file in self.media_cache_dir.iterdir()
            if file.is_file()
            and file.suffix in (".jpg", ".mp4")
        ]

        photos = [
            file
            for file in files
            if file.suffix == ".jpg"
        ]

        videos = [
            file
            for file in files
            if file.suffix == ".mp4"
        ]

        total_bytes = sum(
            file.stat().st_size
            for file in files
        )

        return {
            "total_files": len(files),
            "photos": len(photos),
            "videos": len(videos),
            "total_size_mb": round(
                total_bytes / (1024 * 1024),
                2
            )
        }


    # ==========================================
    # CLOSE HTTP SESSIONS
    # ==========================================

    def close(self):

        self.session.close()

        self.download_session.close()
