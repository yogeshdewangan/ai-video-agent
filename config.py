
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Config:

    # Claude
    ANTHROPIC_API_KEY = os.getenv(
        "ANTHROPIC_API_KEY"
    )

    CLAUDE_MODEL = os.getenv(
        "CLAUDE_MODEL",
        "anthropic/claude-sonnet-4-6"
    )

    # Pixabay
    PIXABAY_API_KEY = os.getenv(
        "PIXABAY_API_KEY"
    )

    # ElevenLabs
    ELEVENLABS_API_KEY = os.getenv(
        "ELEVENLABS_API_KEY"
    )

    ELEVENLABS_VOICE_ID = os.getenv(
        "ELEVENLABS_VOICE_ID"
    )

    # Optional research API
    SERPER_API_KEY = os.getenv(
        "SERPER_API_KEY"
    )

    # Video configuration
    VIDEO_DURATION = int(
        os.getenv("VIDEO_DURATION", "30")
    )

    VIDEO_WIDTH = int(
        os.getenv("VIDEO_WIDTH", "1080")
    )

    VIDEO_HEIGHT = int(
        os.getenv("VIDEO_HEIGHT", "1920")
    )

    VIDEO_FPS = int(
        os.getenv("VIDEO_FPS", "30")
    )

    VIDEO_LANGUAGE = "Hindi"

    VIDEO_STYLE = "documentary"

    # Directories
    OUTPUT_DIR = Path("output")
    CACHE_DIR = Path("cache")

    FONT_DIR = Path("assets/fonts")
    MUSIC_DIR = Path("assets/music")

    AUTO_PUBLISH = False
