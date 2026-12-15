from pydantic import BaseModel, Field
from typing import Literal



from typing import Literal

from pydantic import BaseModel, Field


class Scene(BaseModel):

    scene_id: int = Field(
        ge=1,
        description="Sequential scene number"
    )

    narration: str = Field(
        min_length=1,
        description="Original voice-over narration in selected language"
    )

    narration_english: str = Field(default="", description="Faithful English translation for visual search only")

    visual_keywords: list[str] = Field(default_factory=list, description="Concrete visual objects, colours, locations, directions and actions")

    caption: str = Field(
        min_length=1,
        description="Short on-screen caption in selected language"
    )

    search_query: str = Field(
        min_length=1,
        max_length=100,
        description="English Pixabay media search query"
    )

    fallback_query: str = Field(
        min_length=1,
        max_length=100,
        description="Alternative English search query"
    )

    media_type: Literal["photo", "video"] = Field(
        description="Type of real stock media required"
    )

    duration: float = Field(
        gt=0,
        description="Estimated scene duration in seconds"
    )


class VideoPlan(BaseModel):

    title: str = Field(
        min_length=1,
        max_length=100,
        description="YouTube Shorts title"
    )

    description: str = Field(
        min_length=1,
        description="YouTube video description"
    )

    hashtags: list[str] = Field(
        description="Relevant YouTube hashtags"
    )

    scenes: list[Scene] = Field(
        min_length=1,
        description=(
            "MANDATORY: Complete list of video scenes. "
            "Every scene must contain narration, caption, "
            "media search queries, media type and duration."
        )
    )



from typing import Literal
from pydantic import BaseModel


class MediaAsset(BaseModel):

    asset_id: str

    media_type: Literal["photo", "video"]

    download_url: str

    source_url: str

    creator: str

    tags: str

    width: int = 0

    height: int = 0


class VideoState(BaseModel):

    topic: str = ""

    duration: int = 30

    job_dir: str = ""

    video_plan: VideoPlan | None = None

    final_video: str = ""

    quality_passed: bool = False

    publish: bool = False