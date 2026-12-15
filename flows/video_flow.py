
import json
import uuid

from pathlib import Path

from crewai.flow.flow import Flow, start, listen

from config import Config
from models import VideoState, VideoPlan
import os
import json
import math
import subprocess

from pathlib import Path
from crewai.flow.flow import listen
from config import Config
from services.video_service import VideoService
import time

from pydantic import ValidationError

from crews.content_crew import create_content_crew

from services.media_service import MediaService
from services.voice_service import VoiceService
from services.video_service import VideoService


class VideoGenerationFlow(Flow[VideoState]):

    @start()
    def generate_content(self):

        print("\nSTEP 1: Generating video content")

        job_id = uuid.uuid4().hex[:12]

        job_dir = Path("output") / job_id

        job_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.state.job_dir = str(job_dir)

        max_attempts = 3

        last_error = None

        for attempt in range(1, max_attempts + 1):

            try:

                print(
                    f"Content generation attempt "
                    f"{attempt}/{max_attempts}"
                )

                # Create a fresh crew for each attempt

                crew = create_content_crew()

                result = crew.kickoff(
                    inputs={
                        "topic": self.state.topic,
                        "language": getattr(Config, "VIDEO_LANGUAGE", "Hindi"),
                        "duration": self.state.duration,
                        "style": getattr(
                            Config,
                            "VIDEO_STYLE",
                            "educational"
                        )
                    }
                )

                if result.pydantic is not None:

                    plan = VideoPlan.model_validate(
                        result.pydantic.model_dump()
                    )

                else:

                    plan = VideoPlan.model_validate_json(
                        result.raw
                    )

                if not plan.scenes:

                    raise ValueError(
                        "VideoPlan contains no scenes"
                    )

                self.state.video_plan = plan

                plan_file = job_dir / "video_plan.json"

                plan_file.write_text(
                    plan.model_dump_json(indent=4),
                    encoding="utf-8"
                )

                print(f"Title: {plan.title}")

                print(
                    f"Scenes generated: {len(plan.scenes)}"
                )

                return plan

            except Exception as error:

                last_error = error

                print(
                    f"Content generation failed: {error}"
                )

                error_file = (
                    job_dir / f"attempt_{attempt}_error.txt"
                )

                error_file.write_text(
                    str(error),
                    encoding="utf-8"
                )

                error_message = str(error).lower()

                retryable = (
                    isinstance(error, ValidationError)
                    or "validation error" in error_message
                    or "field required" in error_message
                    or "no scenes" in error_message
                    or "json" in error_message
                    or "timeout" in error_message
                    or "429" in error_message
                )

                if not retryable:

                    raise

                if attempt < max_attempts:

                    delay = 15 * (2 ** (attempt - 1))

                    print(
                        f"Retrying after {delay} seconds..."
                    )

                    time.sleep(delay)

        raise RuntimeError(
            f"Content generation failed after "
            f"{max_attempts} attempts"
        ) from last_error

    @listen(generate_content)
    def produce_video(self):

        print("\nSTEP 2: Producing video scenes")

        media_service = MediaService()
        voice_service = VoiceService()
        video_service = VideoService()

        job_dir = Path(self.state.job_dir)

        plan = self.state.video_plan

        scene_files = []
        media_manifest = []

        total_scenes = len(plan.scenes)

        for index, scene in enumerate(
            plan.scenes,
            start=1
        ):

            print("\n" + "=" * 60)

            print(
                f"Processing scene "
                f"{index}/{total_scenes}"
            )

            print(f"Narration: {scene.narration}")
            print(f"English narration: {scene.narration_english}")
            print(f"Visual keywords: {scene.visual_keywords}")
            print(f"Search: {scene.search_query}")

            scene_dir = job_dir / f"scene_{index:03d}"

            scene_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            # 1. Search and download real media

            print("Searching Pixabay...")

            asset = media_service.select_media(scene)

            media_file = media_service.download(
                asset,
                scene_dir
            )

            media_manifest.append({
                "scene_id": scene.scene_id,
                "narration_english": scene.narration_english,
                "visual_keywords": scene.visual_keywords,
                "search_query": scene.search_query,
                "asset": asset.model_dump(),
                "local_file": str(media_file)
            })

            # 2. Generate Hindi narration

            print("Generating Hindi voice...")

            audio_file = voice_service.generate(
                text=scene.narration,
                output_file=scene_dir / "voice.mp3"
            )

            # 3. Generate Hindi subtitles

            print("Generating Hindi subtitles...")

            caption_file = video_service.create_caption(
                text=scene.caption,
                output_file=scene_dir / "caption.srt"
            )

            # 4. Render individual scene

            print("Rendering scene...")

            scene_video = video_service.render_scene(
                media_file=media_file,
                media_type=asset.media_type,
                audio_file=audio_file,
                caption_file=caption_file,
                output_file=scene_dir / "scene.mp4"
            )

            scene_files.append(scene_video)

            print(f"Scene completed: {scene_video}")

        manifest_file = job_dir / "media_manifest.json"

        manifest_file.write_text(
            json.dumps(
                media_manifest,
                indent=4,
                ensure_ascii=False
            ),
            encoding="utf-8"
        )

        # 5. Combine all scenes

        print("\nSTEP 3: Combining video scenes")

        final_video = video_service.combine_scenes(
            scene_files=scene_files,
            output_file=job_dir / "final_video.mp4",
            target_duration=self.state.duration
        )

        # 6. Add optional background music

        music_file = Path(
            "assets/music/background.mp3"
        )

        if music_file.exists():

            print("\nSTEP 4: Adding background music")

            final_video = (
                video_service.add_background_music(
                    video_file=final_video,
                    music_file=music_file,
                    output_file=(
                        job_dir / "final_video_music.mp4"
                    )
                )
            )

        self.state.final_video = str(final_video)

        return final_video



    @listen(produce_video)
    def validate_video(self):

        print("\nSTEP 5: Validating final video")

        self.state.quality_passed = False

        video_file = Path(self.state.final_video)

        expected_duration = float(
            self.state.duration
        )

        # ======================================
        # QUALITY CONFIGURATION
        # ======================================

        tolerance_percent = float(
            os.getenv(
                "VIDEO_DURATION_TOLERANCE_PERCENT",
                "15"
            )
        )

        min_tolerance = float(
            os.getenv(
                "VIDEO_DURATION_MIN_TOLERANCE",
                "2.0"
            )
        )

        duration_tolerance = max(
            min_tolerance,
            expected_duration * tolerance_percent / 100
        )

        short_target = 20 <= expected_duration <= 25
        if short_target:
            duration_tolerance = 10.0

        validate_resolution = (
            os.getenv(
                "VIDEO_VALIDATE_RESOLUTION",
                "true"
            ).lower() == "true"
        )

        validate_audio = (
            os.getenv(
                "VIDEO_VALIDATE_AUDIO",
                "true"
            ).lower() == "true"
        )

        validate_codec = (
            os.getenv(
                "VIDEO_VALIDATE_CODEC",
                "true"
            ).lower() == "true"
        )

        max_shorts_duration = float(
            os.getenv(
                "VIDEO_MAX_SHORTS_DURATION",
                "180"
            )
        )

        expected_width = int(Config.VIDEO_WIDTH)
        expected_height = int(Config.VIDEO_HEIGHT)

        is_vertical = expected_height > expected_width

        # ======================================
        # INITIALIZE QUALITY REPORT
        # ======================================

        quality_report = {
            "file": str(video_file),

            "expected_duration": expected_duration,
            "actual_duration": 0,
            "duration_difference": 0,
            "duration_tolerance": duration_tolerance,
            "duration_tolerance_percent": tolerance_percent,
            "accepted_duration_range": [15, 35] if short_target else [expected_duration - duration_tolerance, expected_duration + duration_tolerance],

            "expected_width": expected_width,
            "expected_height": expected_height,

            "actual_width": 0,
            "actual_height": 0,

            "video_codec": None,
            "audio_codec": None,
            "pixel_format": None,

            "file_size_mb": 0,

            "file_exists": False,
            "file_size_valid": False,
            "duration_valid": False,
            "resolution_valid": False,
            "codec_valid": False,
            "audio_valid": False,
            "shorts_duration_valid": False,

            "passed": False,
            "errors": []
        }

        try:

            # ==================================
            # 1. VALIDATE CONFIGURATION
            # ==================================

            if (
                not math.isfinite(expected_duration)
                or expected_duration <= 0
            ):
                raise ValueError(
                    "Invalid expected video duration"
                )

            if (
                not math.isfinite(tolerance_percent)
                or not 0 <= tolerance_percent <= 100
            ):
                raise ValueError(
                    "Invalid duration tolerance percentage"
                )

            if (
                not math.isfinite(min_tolerance)
                or min_tolerance < 0
            ):
                raise ValueError(
                    "Invalid minimum duration tolerance"
                )

            # ==================================
            # 2. VALIDATE FILE EXISTENCE
            # ==================================

            if not video_file.is_file():

                raise FileNotFoundError(
                    f"Final video not found: {video_file}"
                )

            quality_report["file_exists"] = True

            # ==================================
            # 3. VALIDATE FILE SIZE
            # ==================================

            file_size = video_file.stat().st_size

            quality_report["file_size_mb"] = round(
                file_size / (1024 * 1024),
                2
            )

            quality_report["file_size_valid"] = (
                file_size > 0
            )

            if file_size <= 0:

                raise RuntimeError(
                    "Generated video file is empty"
                )

            # ==================================
            # 4. EXTRACT VIDEO METADATA
            # ==================================

            command = [
                "ffprobe",
                "-v", "error",
                "-show_streams",
                "-show_format",
                "-of", "json",
                str(video_file.resolve())
            ]

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                timeout=60
            )

            metadata = json.loads(result.stdout)

            streams = metadata.get("streams", [])

            video_stream = next(
                (
                    stream
                    for stream in streams
                    if stream.get("codec_type") == "video"
                    and not stream.get(
                        "disposition", {}
                    ).get("attached_pic", 0)
                ),
                None
            )

            audio_stream = next(
                (
                    stream
                    for stream in streams
                    if stream.get("codec_type") == "audio"
                ),
                None
            )

            if video_stream is None:

                raise RuntimeError(
                    "No video stream found"
                )

            # ==================================
            # 5. VALIDATE VIDEO DURATION
            # ==================================

            actual_duration = float(
                metadata.get(
                    "format", {}
                ).get("duration", 0)
            )

            if (
                not math.isfinite(actual_duration)
                or actual_duration <= 0
            ):
                raise RuntimeError(
                    "Invalid actual video duration"
                )

            duration_difference = abs(
                actual_duration - expected_duration
            )

            quality_report["actual_duration"] = round(
                actual_duration, 2
            )

            quality_report["duration_difference"] = round(
                duration_difference, 2
            )

            quality_report["duration_valid"] = (
                15 <= actual_duration <= 35 if short_target
                else duration_difference <= duration_tolerance
            )

            if not quality_report["duration_valid"]:

                quality_report["errors"].append(
                    f"Duration mismatch: "
                    f"Expected {expected_duration:.2f}s, "
                    f"Actual {actual_duration:.2f}s, "
                    f"Difference {duration_difference:.2f}s, " +
                    ("Allowed range 15–35s" if short_target else f"Allowed {duration_tolerance:.2f}s")
                )

            # ==================================
            # 6. VALIDATE VIDEO RESOLUTION
            # ==================================

            actual_width = int(
                video_stream.get("width", 0)
            )

            actual_height = int(
                video_stream.get("height", 0)
            )

            quality_report["actual_width"] = actual_width

            quality_report["actual_height"] = actual_height

            quality_report["resolution_valid"] = (
                actual_width == expected_width
                and actual_height == expected_height
            )

            if (
                validate_resolution
                and not quality_report["resolution_valid"]
            ):

                quality_report["errors"].append(
                    f"Resolution mismatch: "
                    f"Expected "
                    f"{expected_width}x{expected_height}, "
                    f"Actual "
                    f"{actual_width}x{actual_height}"
                )

            # ==================================
            # 7. VALIDATE VIDEO CODEC
            # ==================================

            video_codec = video_stream.get(
                "codec_name"
            )

            pixel_format = video_stream.get(
                "pix_fmt"
            )

            quality_report["video_codec"] = video_codec

            quality_report["pixel_format"] = pixel_format

            quality_report["codec_valid"] = (
                video_codec == "h264"
                and pixel_format == "yuv420p"
            )

            if (
                validate_codec
                and not quality_report["codec_valid"]
            ):

                quality_report["errors"].append(
                    f"Unsupported video encoding: "
                    f"Codec={video_codec}, "
                    f"Pixel format={pixel_format}. "
                    f"Expected H.264 and yuv420p"
                )

            # ==================================
            # 8. VALIDATE AUDIO STREAM
            # ==================================

            if audio_stream:

                audio_codec = audio_stream.get(
                    "codec_name"
                )

                quality_report["audio_codec"] = (
                    audio_codec
                )

                quality_report["audio_valid"] = (
                    audio_codec == "aac"
                )

            if (
                validate_audio
                and not quality_report["audio_valid"]
            ):

                quality_report["errors"].append(
                    "Audio validation failed. "
                    "Expected an AAC audio stream."
                )

            # ==================================
            # 9. VALIDATE SHORT-FORM DURATION
            # ==================================

            quality_report["shorts_duration_valid"] = (
                not is_vertical
                or 3 <= actual_duration <= max_shorts_duration
            )

            if not quality_report["shorts_duration_valid"]:

                quality_report["errors"].append(
                    f"Vertical video duration is outside "
                    f"the configured range of 3 to "
                    f"{max_shorts_duration}s: "
                    f"{actual_duration:.2f}s"
                )

            # ==================================
            # 10. FINAL QUALITY STATUS
            # ==================================

            self.state.quality_passed = all([

                quality_report["file_exists"],

                quality_report["file_size_valid"],

                quality_report["duration_valid"],

                (
                    not validate_resolution
                    or quality_report["resolution_valid"]
                ),

                (
                    not validate_codec
                    or quality_report["codec_valid"]
                ),

                (
                    not validate_audio
                    or quality_report["audio_valid"]
                ),

                quality_report["shorts_duration_valid"]

            ])

        except subprocess.CalledProcessError as error:

            quality_report["errors"].append(
                f"FFprobe failed: {error.stderr}"
            )

            self.state.quality_passed = False

        except Exception as error:

            quality_report["errors"].append(
                str(error)
            )

            self.state.quality_passed = False

        finally:

            # ==================================
            # 11. SAVE QUALITY REPORT
            # ==================================

            quality_report["passed"] = (
                self.state.quality_passed
            )

            report_file = (
                Path(self.state.job_dir)
                / "quality_report.json"
            )

            report_file.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            report_file.write_text(
                json.dumps(
                    quality_report,
                    indent=4,
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )

            # ==================================
            # 12. PRINT QUALITY SUMMARY
            # ==================================

            print("\n" + "=" * 60)
            print("VIDEO QUALITY REPORT")
            print("=" * 60)

            print(
                f"Expected duration : "
                f"{expected_duration:.2f} seconds"
            )

            print(
                f"Actual duration   : "
                f"{quality_report['actual_duration']} seconds"
            )

            print(
                f"Difference        : "
                f"{quality_report['duration_difference']} seconds"
            )

            print(
                f"Allowed tolerance : " +
                ("15–35 seconds accepted" if short_target else f"{duration_tolerance:.2f} seconds")
            )

            print(
                f"Expected resolution: "
                f"{expected_width}x{expected_height}"
            )

            print(
                f"Actual resolution  : "
                f"{quality_report['actual_width']}x"
                f"{quality_report['actual_height']}"
            )

            print(
                f"Video codec        : "
                f"{quality_report['video_codec']}"
            )

            print(
                f"Audio codec        : "
                f"{quality_report['audio_codec']}"
            )

            print(
                f"Pixel format       : "
                f"{quality_report['pixel_format']}"
            )

            print(
                f"File size          : "
                f"{quality_report['file_size_mb']} MB"
            )

            print(
                f"Validation status  : "
                f"{'PASSED' if self.state.quality_passed else 'FAILED'}"
            )

            if quality_report["errors"]:

                print("\nVALIDATION ERRORS:")

                for error in quality_report["errors"]:

                    print(f" - {error}")

            print(f"\nReport saved: {report_file}")

            print("=" * 60)

        # ======================================
        # 13. STOP FLOW IF VALIDATION FAILS
        # ======================================

        if not self.state.quality_passed:

            raise RuntimeError(
                "Video quality validation failed: "
                + "; ".join(quality_report["errors"])
            )

        print("\nVideo quality validation passed")

        return quality_report


    @listen(validate_video)
    def finish(self):

        print("\n" + "=" * 60)

        print("VIDEO GENERATION COMPLETED")

        print("=" * 60)

        print(f"Topic: {self.state.topic}")
        print(f"Duration: {self.state.duration} seconds")
        print(f"Video: {self.state.final_video}")
        print(f"Quality passed: {self.state.quality_passed}")

        return self.state.final_video
