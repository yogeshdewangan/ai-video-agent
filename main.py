
import argparse
from pathlib import Path

from config import Config
from flows.video_flow import VideoGenerationFlow


def main():

    parser = argparse.ArgumentParser(
        description="AI Professional Video Generator"
    )

    parser.add_argument(
        "--topic",
        type=str,
        required=True,
        help="Topic of the video"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=30,
        help="Video duration in seconds"
    )

    parser.add_argument(
        "--format",
        choices=["youtube", "reels"],
        default="youtube",
        help="Video output format"
    )

    parser.add_argument(
        "--style",
        choices=[
            "documentary",
            "educational",
            "cinematic",
            "storytelling"
        ],
        default="documentary"
    )

    args = parser.parse_args()

    # Validate duration
    if not 10 <= args.duration <= 1800:
        parser.error(
            "Duration must be between 10 and 1800 seconds"
        )

    # Validate API keys
    required_keys = [
        "ANTHROPIC_API_KEY",
        "PIXABAY_API_KEY",
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID"
    ]

    for key in required_keys:

        if not getattr(Config, key, None):

            raise RuntimeError(
                f"Missing configuration: {key}"
            )

    # Configure video resolution
    if args.format == "youtube":

        Config.VIDEO_WIDTH = 1080
        Config.VIDEO_HEIGHT = 1920

    else:

        Config.VIDEO_WIDTH = 1080
        Config.VIDEO_HEIGHT = 1920

    Config.VIDEO_DURATION = args.duration
    Config.VIDEO_STYLE = args.style

    Path("output").mkdir(exist_ok=True)
    Path("cache").mkdir(exist_ok=True)

    print("=" * 60)
    print("AI PROFESSIONAL VIDEO GENERATOR")
    print("=" * 60)

    print(f"Topic      : {args.topic}")
    print(f"Duration   : {args.duration} seconds")
    print(f"Format     : {args.format}")
    print(f"Style      : {args.style}")
    print(f"Resolution : {Config.VIDEO_WIDTH} x {Config.VIDEO_HEIGHT}")
    print(f"FPS        : {Config.VIDEO_FPS}")
    print(f"LLM        : {Config.CLAUDE_MODEL}")

    print("=" * 60)

    flow = VideoGenerationFlow()

    result = flow.kickoff(
        inputs={
            "topic": args.topic,
            "duration": args.duration,
            "publish": False
        }
    )

    print("\nVideo generation completed")
    print(result)


if __name__ == "__main__":
    main()
