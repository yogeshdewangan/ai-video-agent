
import os
import json
import argparse
import subprocess
import traceback

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv(override=True)

from config import Config
from flows.video_flow import VideoGenerationFlow
from publishers.youtube import YouTubePublisher
from publishers.instagram import InstagramPublisher


class EndToEndTest:

    def __init__(
        self,
        topic,
        duration=30,
        platform="both"
    ):

        self.topic = topic
        self.duration = duration
        self.platform = platform

        self.video_path = None
        self.report_file = None
        self.plan = {}

        self.report = {
            "topic": topic,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "video_path": None,
            "generation": {
                "status": "PENDING"
            },
            "validation": {
                "status": "PENDING"
            },
            "youtube": {
                "status": "PENDING",
                "video_id": None,
                "url": None,
                "error": None
            },
            "instagram": {
                "status": "PENDING",
                "media_id": None,
                "container_id": None,
                "url": None,
                "error": None
            }
        }

        self.configure_video()


    # ==========================================
    # CONFIGURE VIDEO
    # ==========================================

    def configure_video(self):

        Config.VIDEO_WIDTH = 1080
        Config.VIDEO_HEIGHT = 1920
        Config.VIDEO_FPS = 30

        Config.VIDEO_DURATION = self.duration
        Config.VIDEO_STYLE = "educational"

        Config.OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        Config.CACHE_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        print("\n===== VIDEO CONFIGURATION =====")

        print(f"Topic: {self.topic}")
        print(f"Duration: {self.duration}")
        print("Resolution: 1080x1920")
        print("Aspect ratio: 9:16")
        print(f"Platform: {self.platform}")


    # ==========================================
    # GENERATE VIDEO
    # ==========================================

    def generate_video(self):

        print("\n===== GENERATING VIDEO =====")

        flow = VideoGenerationFlow()

        flow.kickoff(
            inputs={
                "topic": self.topic,
                "duration": self.duration,
                "publish": False
            }
        )

        if not flow.state.quality_passed:

            raise RuntimeError(
                "Video quality validation failed"
            )

        video_path = Path(
            flow.state.final_video
        ).resolve()

        if not video_path.is_file():

            raise FileNotFoundError(video_path)

        self.initialize_video(video_path)

        self.report["generation"]["status"] = (
            "COMPLETED"
        )

        self.save_report()

        print("\nVideo generated successfully")

        print(f"Video: {self.video_path}")


    # ==========================================
    # INITIALIZE GENERATED OR EXISTING VIDEO
    # ==========================================

    def initialize_video(self, video_path):

        self.video_path = Path(
            video_path
        ).resolve()

        if not self.video_path.is_file():

            raise FileNotFoundError(
                self.video_path
            )

        self.report_file = (
            self.video_path.parent
            / "publishing_test_report.json"
        )

        if self.report_file.exists():

            previous_report = json.loads(
                self.report_file.read_text(
                    encoding="utf-8"
                )
            )

            previous_video = Path(
                previous_report["video_path"]
            ).resolve()

            if previous_video != self.video_path:

                raise RuntimeError(
                    "Existing report belongs "
                    "to another video"
                )

            self.report = previous_report

            print(
                "Existing publishing report loaded"
            )

        self.report["video_path"] = str(
            self.video_path
        )

        self.load_video_plan()

        self.save_report()


    # ==========================================
    # USE EXISTING VIDEO
    # ==========================================

    def use_existing_video(self, video_path):

        print("\n===== USING EXISTING VIDEO =====")

        self.initialize_video(video_path)

        self.report["generation"]["status"] = (
            "REUSED"
        )

        self.save_report()


    # ==========================================
    # LOAD VIDEO METADATA
    # ==========================================

    def load_video_plan(self):

        plan_file = (
            self.video_path.parent
            / "video_plan.json"
        )

        if plan_file.exists():

            self.plan = json.loads(
                plan_file.read_text(
                    encoding="utf-8"
                )
            )

            print("Video plan loaded")

        else:

            self.plan = {
                "title": self.topic,
                "description": self.topic,
                "hashtags": [
                    "#Vastu",
                    "#GrihVastu",
                    "#VastuTips",
                    "#Hindi"
                ]
            }


    # ==========================================
    # VALIDATE VIDEO
    # ==========================================

    def validate_video(self):

        print("\n===== VALIDATING VIDEO =====")

        command = [
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries",
            (
                "stream=width,height,codec_name,"
                "sample_aspect_ratio:"
                "format=duration"
            ),
            "-of", "json",
            str(self.video_path)
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True
        )

        metadata = json.loads(result.stdout)

        stream = metadata["streams"][0]

        width = int(stream["width"])
        height = int(stream["height"])

        duration = float(
            metadata["format"]["duration"]
        )

        codec = stream.get("codec_name")

        sar = stream.get(
            "sample_aspect_ratio"
        )

        print(f"Width: {width}")
        print(f"Height: {height}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Codec: {codec}")

        if width != 1080 or height != 1920:

            raise ValueError(
                f"Invalid resolution: "
                f"{width}x{height}"
            )

        if not 3 <= duration <= 180:

            raise ValueError(
                "Video duration must be "
                "between 3 and 180 seconds"
            )

        if codec != "h264":

            raise ValueError(
                f"Unexpected video codec: {codec}"
            )

        if sar not in ("1:1", "N/A", None):

            raise ValueError(
                f"Invalid pixel aspect ratio: {sar}"
            )

        self.report["validation"] = {
            "status": "PASSED",
            "width": width,
            "height": height,
            "duration": duration,
            "codec": codec
        }

        self.save_report()

        print("Video validation PASSED")


    # ==========================================
    # GENERATE PUBLISHING METADATA
    # ==========================================

    def get_metadata(self):

        title = (
            self.plan.get("title")
            or self.topic
        )

        description = (
            self.plan.get("description")
            or self.topic
        )

        hashtags = list(dict.fromkeys(
            self.plan.get("hashtags", []) + [
                "#Vastu",
                "#GrihVastu",
                "#VastuTips",
                "#Hindi"
            ]
        ))

        return title, description, hashtags


    # ==========================================
    # CHECK PREVIOUS PUBLISHING STATUS
    # ==========================================

    def can_publish(self, platform):

        status = self.report[platform]["status"]

        if status == "COMPLETED":

            print(
                f"{platform}: already published. "
                "Skipping duplicate upload."
            )

            return False

        if status in (
            "UPLOADING",
            "UPLOAD_REVIEW"
        ):

            print(
                f"{platform}: previous upload "
                "requires manual verification."
            )

            return False

        return True


    # ==========================================
    # PUBLISH TO YOUTUBE
    # ==========================================

    def publish_youtube(self):

        print("\n===== YOUTUBE SHORTS =====")

        if not self.can_publish("youtube"):

            return

        title, description, hashtags = (
            self.get_metadata()
        )

        if "#shorts" not in title.lower():

            title = title[:92] + " #Shorts"

        description += (
            "\n\nयह वीडियो AI की सहायता से "
            "तैयार किया गया है।\n\n"
            + " ".join(hashtags)
            + " #Shorts"
        )

        tags = [
            tag.lstrip("#")
            for tag in hashtags
        ]

        try:

            publisher = YouTubePublisher()

        except Exception as error:

            self.report["youtube"].update({
                "status": "FAILED",
                "error": str(error)
            })

            self.save_report()

            return

        self.report["youtube"]["status"] = (
            "UPLOADING"
        )

        self.save_report()

        try:

            video_id = publisher.upload(
                video_file=str(self.video_path),
                title=title,
                description=description,
                tags=tags
            )

            self.report["youtube"].update({
                "status": "COMPLETED",
                "video_id": video_id,
                "url": (
                    "https://www.youtube.com/"
                    f"shorts/{video_id}"
                ),
                "error": None
            })

            print("YouTube upload successful")

        except Exception as error:

            self.report["youtube"].update({
                "status": "UPLOAD_REVIEW",
                "error": str(error)
            })

            traceback.print_exc()

        finally:

            self.save_report()


    # ==========================================
    # SAVE INSTAGRAM CONTAINER ID
    # ==========================================

    def save_instagram_container(
        self,
        container_id
    ):

        self.report["instagram"][
            "container_id"
        ] = container_id

        self.save_report()


    # ==========================================
    # PUBLISH TO INSTAGRAM
    # ==========================================

    def publish_instagram(self):

        print("\n===== INSTAGRAM REELS =====")

        if not self.can_publish("instagram"):

            return

        title, description, hashtags = (
            self.get_metadata()
        )

        hashtags = hashtags[:5]

        suffix = (
            "\n\nयह वीडियो AI की सहायता से "
            "तैयार किया गया है।\n\n"
            + " ".join(hashtags)
        )

        caption = (
            f"{title}\n\n{description}"
        )[:max(0, 2200 - len(suffix))] + suffix

        publisher = None

        try:

            publisher = InstagramPublisher()

            publisher.verify_account()

        except Exception as error:

            self.report["instagram"].update({
                "status": "FAILED",
                "error": str(error)
            })

            self.save_report()

            if publisher:
                publisher.close()

            return

        self.report["instagram"]["status"] = (
            "UPLOADING"
        )

        self.save_report()

        try:

            media_id = publisher.upload(
                video_file=str(self.video_path),
                caption=caption,
                on_container_created=(
                    self.save_instagram_container
                )
            )

            self.report["instagram"].update({
                "status": "COMPLETED",
                "media_id": media_id,
                "error": None
            })

            self.save_report()

            try:

                details = publisher.get_media_details(
                    media_id
                )

                self.report["instagram"]["url"] = (
                    details.get("permalink")
                )

            except Exception:

                print(
                    "Reel published, but permalink "
                    "could not be retrieved"
                )

            print("Instagram upload successful")

        except Exception as error:

            self.report["instagram"].update({
                "status": "UPLOAD_REVIEW",
                "error": str(error)
            })

            traceback.print_exc()

        finally:

            self.save_report()

            publisher.close()


    # ==========================================
    # SAVE REPORT
    # ==========================================

    def save_report(self):

        if self.report_file is None:

            return

        self.report["updated_at"] = (
            datetime.now(
                timezone.utc
            ).isoformat()
        )

        temporary_file = (
            self.report_file.with_suffix(".tmp")
        )

        temporary_file.write_text(
            json.dumps(
                self.report,
                indent=4,
                ensure_ascii=False
            ),
            encoding="utf-8"
        )

        temporary_file.replace(
            self.report_file
        )


    # ==========================================
    # PRINT FINAL SUMMARY
    # ==========================================

    def print_summary(self):

        print("\n" + "=" * 60)
        print("END-TO-END TEST REPORT")
        print("=" * 60)

        print(
            json.dumps(
                self.report,
                indent=4,
                ensure_ascii=False
            )
        )

        print(
            f"\nReport saved: {self.report_file}"
        )


    # ==========================================
    # EXECUTE TEST
    # ==========================================

    def run(
        self,
        existing_video=None,
        generate_only=False
    ):

        if existing_video:

            self.use_existing_video(
                existing_video
            )

        else:

            self.generate_video()

        self.validate_video()

        if generate_only:

            self.print_summary()

            return True

        print(f"\nVideo ready: {self.video_path}")

        print(
            f"Publishing platform: {self.platform}"
        )

        print(
            "YouTube privacy:",
            os.getenv(
                "YOUTUBE_PRIVACY",
                "private"
            )
        )

        print(
            "Instagram publishing creates "
            "a real Reel."
        )

        confirmation = input(
            "\nContinue publishing? (yes/no): "
        )

        if confirmation.strip().lower() != "yes":

            print("Publishing cancelled")

            return False

        if self.platform in (
            "youtube",
            "both"
        ):

            self.publish_youtube()

        if self.platform in (
            "instagram",
            "both"
        ):

            self.publish_instagram()

        self.print_summary()

        platforms = (
            ["youtube", "instagram"]
            if self.platform == "both"
            else [self.platform]
        )

        return all(
            self.report[p]["status"] == "COMPLETED"
            for p in platforms
        )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "End-to-end AI video generation "
            "and publishing test"
        )
    )

    parser.add_argument(
        "--topic",
        default="घर के मुख्य द्वार के वास्तु नियम"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=30
    )

    parser.add_argument(
        "--platform",
        choices=[
            "youtube",
            "instagram",
            "both"
        ],
        default="both"
    )

    parser.add_argument(
        "--video",
        default=None
    )

    parser.add_argument(
        "--generate-only",
        action="store_true"
    )

    args = parser.parse_args()

    if not 10 <= args.duration <= 180:

        parser.error(
            "Duration must be between "
            "10 and 180 seconds"
        )

    test = EndToEndTest(
        topic=args.topic,
        duration=args.duration,
        platform=args.platform
    )

    try:

        success = test.run(
            existing_video=args.video,
            generate_only=args.generate_only
        )

        if not success:

            raise SystemExit(1)

    except KeyboardInterrupt:

        print("\nTest interrupted")

        raise SystemExit(130)

    except Exception:

        traceback.print_exc()

        raise SystemExit(1)


if __name__ == "__main__":

    main()
