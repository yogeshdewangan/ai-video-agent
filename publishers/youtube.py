from services.publishing_safety import guarded

import os

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from google_auth_oauthlib.flow import InstalledAppFlow

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


class YouTubePublisher:

    SCOPES = [
        "https://www.googleapis.com/auth/youtube.upload"
    ]


    def __init__(self):

        self.youtube = self.authenticate()


    def authenticate(self):

        credentials = None

        token_file = Path(os.getenv("YOUTUBE_TOKEN_FILE") or "token.json")
        if not token_file.exists() and token_file.name == "youtube_token.json" and token_file.with_name("token.json").is_file():
            token_file = token_file.with_name("token.json")
        client_file = Path(os.getenv("YOUTUBE_CLIENT_SECRET_FILE") or "client_secret.json")

        if token_file.exists():

            credentials = (
                Credentials.from_authorized_user_file(
                    str(token_file),
                    self.SCOPES
                )
            )

        if not credentials or not credentials.valid:

            if (
                credentials
                and credentials.expired
                and credentials.refresh_token
            ):

                credentials.refresh(Request())

            else:

                if not client_file.is_file():
                    raise FileNotFoundError(f"YouTube OAuth client file missing: {client_file.name}. Import it in Authentication.")
                flow = (
                    InstalledAppFlow
                    .from_client_secrets_file(
                        str(client_file),
                        self.SCOPES
                    )
                )

                credentials = flow.run_local_server(
                    port=0, timeout_seconds=180
                )

            token_file.write_text(
                credentials.to_json(),
                encoding="utf-8"
            )

        return build(
            "youtube",
            "v3",
            credentials=credentials
        )


    @guarded("youtube")
    def upload(
        self,
        video_file,
        title,
        description,
        tags=None
    ):

        privacy = os.getenv(
            "YOUTUBE_PRIVACY",
            "private"
        )

        body = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags or [],
                "categoryId": os.getenv(
                    "YOUTUBE_CATEGORY_ID",
                    "27"
                ),
                "defaultLanguage": "hi",
                "defaultAudioLanguage": "hi"
            },
            "status": {
                "privacyStatus": privacy,
                "containsSyntheticMedia": True
            }
        }

        media = MediaFileUpload(
            str(video_file),
            mimetype="video/mp4",
            chunksize=5 * 1024 * 1024,
            resumable=True
        )

        request = self.youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        response = None

        while response is None:

            progress, response = request.next_chunk()

            if progress:

                percentage = int(
                    progress.progress() * 100
                )

                print(
                    f"YouTube upload: {percentage}%"
                )

        video_id = response["id"]

        print("Upload completed")

        print(
            f"https://www.youtube.com/watch?v={video_id}"
        )

        return video_id
