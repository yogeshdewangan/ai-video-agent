from services.publishing_safety import guarded, IndividualMediaError

import os
import time
import requests
import json
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv(override=True)


class MediaCreationRejected(RuntimeError):
    """Explicit Meta media_publish rejection; requires container reconciliation."""


class InstagramPublisher:

    def __init__(self):

        from services.meta_oauth import account_credentials
        account = account_credentials()
        self.access_token, self.user_id = account["access_token"], account["id"]
        self.provider = account.get("provider","facebook")

        self.api_version = os.getenv(
            "META_API_VERSION",
            "v27.0"
        )

        self.processing_timeout = int(
            os.getenv(
                "INSTAGRAM_PROCESSING_TIMEOUT",
                "900"
            )
        )

        self.share_to_feed = (
            os.getenv(
                "INSTAGRAM_SHARE_TO_FEED",
                "true"
            ).lower() == "true"
        )

        if not self.access_token:
            raise ValueError(
                "INSTAGRAM_ACCESS_TOKEN is missing"
            )

        if not self.user_id:
            raise ValueError(
                "INSTAGRAM_USER_ID is missing"
            )

        self.base_url = (
            ("https://graph.instagram.com/" if self.provider=="instagram" else "https://graph.facebook.com/") +
            f"{self.api_version}"
        )

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization":
                f"Bearer {self.access_token}"
        })

    # ==========================================
    # COMMON RESPONSE HANDLER
    # ==========================================


    def validate_video(self, video_file):
        try:
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_streams", "-show_format",
                 "-of", "json", str(video_file)],
                capture_output=True, text=True, check=True, timeout=60)
            info = json.loads(probe.stdout)
            video = next(s for s in info["streams"] if s["codec_type"] == "video")
            audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
            duration = float(info["format"]["duration"])
            if not (3 <= duration <= 900 and video["codec_name"] == "h264"
                    and (video["width"], video["height"]) == (1080, 1920)
                    and video.get("pix_fmt") == "yuv420p"
                    and audio["codec_name"] == "aac"
                    and int(audio["sample_rate"]) == 48000
                    and int(audio["channels"]) == 2):
                raise ValueError("Expected H.264 1080x1920 yuv420p, AAC stereo 48kHz, 3–900 seconds")
            print(f"Instagram media validated: {duration:.2f}s, H.264, AAC", flush=True)
        except (ValueError, KeyError, StopIteration, subprocess.SubprocessError) as error:
            raise IndividualMediaError(f"Instagram media validation failed: {error}") from None

    def optimize_video(self, video_file):

        video_file = Path(video_file).resolve()

        output_file = (
            video_file.parent
            / "instagram_optimized.mp4"
        )

        command = [
            "ffmpeg",
            "-y",
            "-i", str(video_file),

            "-map", "0:v:0",
            "-map", "0:a:0",

            "-vf",
            (
                "scale=1080:1920:"
                "force_original_aspect_ratio=increase,"
                "crop=1080:1920,"
                "setsar=1"
            ),

            "-c:v", "libx264",
            "-preset", "medium",
            "-profile:v", "high",
            "-level:v", "4.1",

            "-pix_fmt", "yuv420p",
            "-r", "30",

            "-b:v", "4M",
            "-maxrate", "6M",
            "-bufsize", "8M",

            "-g", "60",

            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "48000",
            "-ac", "2",

            "-movflags", "+faststart",

            str(output_file)
        ]

        print("\nOptimizing video for Instagram...")

        try:
            subprocess.run(command, check=True, timeout=600)
        except subprocess.SubprocessError as error:
            raise IndividualMediaError(f"Instagram encoding failed: {error}") from None
        self.validate_video(output_file)

        original_size = (
            video_file.stat().st_size / (1024 * 1024)
        )

        optimized_size = (
            output_file.stat().st_size / (1024 * 1024)
        )

        print(f"Original size: {original_size:.2f} MB")

        print(f"Optimized size: {optimized_size:.2f} MB")

        return output_file


    def _parse_response(self, response, operation='unknown'):

        try:
            data = response.json()

        except ValueError:
            raise RuntimeError(
                f"Instagram {operation}: Invalid Meta API response. "
                f"HTTP Status: {response.status_code}"
            ) from None

        if (
            not response.ok
            or "error" in data
            or data.get("success") is False
        ):

            raw_response = json.dumps(
                data,
                indent=4,
                ensure_ascii=False
            )

            # Prevent access token exposure
            raw_response = raw_response.replace(
                self.access_token,
                "[REDACTED]"
            )

            print("\n===== META API ERROR =====")

            print(
                f"HTTP Status: {response.status_code}"
            )

            print(
                f"Response Body:\n{raw_response}"
            )

            print("==========================")

            debug = data.get("debug_info") or {}
            error_type = debug.get("type")
            error_class = IndividualMediaError if (
                operation == "upload_video_file"
                and response.status_code == 400
                and error_type == "ProcessingFailedError"
                and debug.get("retriable") is False
                and not data.get("error")
            ) else RuntimeError
            error = data.get("error") or {}
            if (operation == f"POST {self.user_id}/media_publish"
                    and response.status_code == 400
                    and error.get("code") == -1
                    and error.get("error_subcode") == 2207032
                    and error.get("is_transient") is False):
                error_class = MediaCreationRejected
            raise error_class(
                f"Instagram {operation} failed. "
                f"HTTP {response.status_code}: {raw_response}"
            )

        return data


    # ==========================================
    # COMMON API REQUEST
    # ==========================================

    def _request(self, method, endpoint, **kwargs):

        response = self.session.request(
            method=method,
            url=f"{self.base_url}/{endpoint}",
            timeout=(15, 60),
            **kwargs
        )

        return self._parse_response(response, f'{method} {endpoint}')

    # ==========================================
    # VERIFY INSTAGRAM ACCOUNT
    # ==========================================

    def verify_account(self):

        account = self._request(
            "GET",
            self.user_id,
            params={
                "fields": "user_id,username" if self.provider=="instagram" else "id,username"
            }
        )

        print(
            f"Connected Instagram account: "
            f"{account.get('username')}"
        )

        return account

    # ==========================================
    # CHECK PUBLISHING QUOTA
    # ==========================================

    def get_publishing_limit(self):

        return self._request(
            "GET",
            f"{self.user_id}/content_publishing_limit",
            params={
                "fields": "quota_usage,config"
            }
        )

    # ==========================================
    # CREATE REEL CONTAINER
    # ==========================================

    def create_container(self, caption):

        print("Creating Instagram Reel container...")

        data = self._request(
            "POST",
            f"{self.user_id}/media",
            data={
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": caption[:2200],
                "share_to_feed": str(
                    self.share_to_feed
                ).lower()
            }
        )

        container_id = data["id"]

        upload_url = data.get("uri")

        if not upload_url:
            raise RuntimeError(
                "Meta did not return an upload URI"
            )

        parsed = urlparse(upload_url)

        if (
            parsed.scheme != "https"
            or parsed.hostname != "rupload.facebook.com"
        ):
            raise RuntimeError(
                "Unexpected Meta upload URL"
            )

        print(f"Container ID: {container_id}")

        return container_id, upload_url

    # ==========================================
    # UPLOAD LOCAL MP4 FILE
    # ==========================================

    def upload_video_file(
        self,
        upload_url,
        video_file
    ):

        video_file = Path(video_file)

        if not video_file.is_file():
            raise FileNotFoundError(video_file)

        file_size = video_file.stat().st_size

        if file_size == 0:
            raise ValueError("Video file is empty")

        headers = {
            "Authorization":
                f"OAuth {self.access_token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type":
                "application/octet-stream"
        }

        print(
            f"Uploading video: {video_file.name}"
        )

        print(
            f"File size: "
            f"{file_size / (1024 * 1024):.2f} MB"
        )

        with video_file.open("rb") as file:

            response = requests.post(
                upload_url,
                headers=headers,
                data=file,
                timeout=(30, 600),
                allow_redirects=False
            )

        data = self._parse_response(response, 'upload_video_file')

        if data.get("success") is not True:
            raise RuntimeError(
                "Instagram video upload failed"
            )

        print("Video upload successful")

        return data

    # ==========================================
    # GET CONTAINER STATUS
    # ==========================================

    def get_container_status(self, container_id):

        return self._request(
            "GET",
            container_id,
            params={
                "fields": "status_code,status"
            }
        )

    # ==========================================
    # WAIT FOR VIDEO PROCESSING
    # ==========================================

    def wait_until_ready(self, container_id):

        deadline = (
            time.monotonic()
            + self.processing_timeout
        )

        while time.monotonic() < deadline:

            data = self.get_container_status(
                container_id
            )

            status = data.get(
                "status_code",
                "UNKNOWN"
            )

            print(
                f"Instagram processing: {status}"
            )

            if status == "FINISHED":

                print("Reel is ready to publish")

                return

            if status in ("ERROR", "EXPIRED"):

                raise IndividualMediaError(
                    f"Instagram container {container_id} processing failed: "
                    f"{data.get('status', status)}"
                )

            if status == "PUBLISHED":

                raise RuntimeError(
                    "Container already published. "
                    "Verify before retrying."
                )

            remaining = deadline - time.monotonic()

            if remaining > 0:
                time.sleep(min(60, remaining))

        raise TimeoutError(
            f"Instagram processing timed out. "
            f"Container ID: {container_id}"
        )

    # ==========================================
    # PUBLISH INSTAGRAM REEL
    # ==========================================

    def publish_container(self, container_id):

        print("Publishing Instagram Reel...")

        data = self._request(
            "POST",
            f"{self.user_id}/media_publish",
            data={
                "creation_id": container_id
            }
        )

        media_id = data["id"]

        print("Instagram Reel published successfully")

        print(f"Media ID: {media_id}")

        return media_id

    # ==========================================
    # GET PUBLISHED REEL DETAILS
    # ==========================================

    def get_media_details(self, media_id):

        return self._request(
            "GET",
            media_id,
            params={
                "fields": (
                    "id,permalink,media_type,"
                    "media_product_type,timestamp"
                )
            }
        )

    # ==========================================
    # COMPLETE UPLOAD WORKFLOW
    # ==========================================


    @guarded("instagram")
    def upload(
        self,
        video_file,
        caption,
        on_container_created=None
    ):

        video_file = Path(video_file)

        if not video_file.is_file():
            raise FileNotFoundError(video_file)

        if video_file.stat().st_size == 0:
            raise ValueError("Video file is empty")

        self.verify_account()

        # Step 1: Optimize video
        optimized_video = self.optimize_video(
            video_file
        )

        # At most one recreation, only after Meta confirms a terminal
        # unpublished container. Never retry an ambiguous publish result.
        for attempt in range(2):
            container_id, upload_url = self.create_container(caption)
            if on_container_created:
                on_container_created(container_id)
            self.upload_video_file(upload_url, optimized_video)
            self.wait_until_ready(container_id)
            try:
                media_id = self.publish_container(container_id)
                break
            except MediaCreationRejected as error:
                status = self.get_container_status(container_id).get("status_code")
                print(f"Instagram rejected media creation; container {container_id}: {status}", flush=True)
                if status not in ("ERROR", "EXPIRED"):
                    raise RuntimeError(
                        f"Instagram publication requires verification: container {container_id}, status {status}"
                    ) from error
                if attempt == 1:
                    raise IndividualMediaError(
                        f"Instagram media recreation rejected; container {container_id}: {status}"
                    ) from error
                quota = self.get_publishing_limit()["data"][0]
                if int(quota["quota_usage"]) >= int(quota["config"]["quota_total"]):
                    raise IndividualMediaError(
                        f"Container {container_id} rejected; official quota exhausted before recreation. Review this video."
                    ) from error
                print("Confirmed terminal unpublished container; recreating once after 60 seconds.", flush=True)
                time.sleep(60)

        # Step 6: Retrieve published Reel URL
        try:

            details = self.get_media_details(
                media_id
            )

            print(
                f"Instagram Reel URL: "
                f"{details.get('permalink')}"
            )

        except Exception:

            print(
                "Reel published, but permalink "
                "could not be retrieved."
            )

        return media_id


    # ==========================================
    # CLOSE SESSION
    # ==========================================

    def close(self):

        self.session.close()
