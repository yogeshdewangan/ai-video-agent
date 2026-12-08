
from pathlib import Path

from services.media_service import MediaService
from services.voice_service import VoiceService
from services.video_service import VideoService


def main():

    output_dir = Path("output/test_video")

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    media_service = MediaService()
    voice_service = VoiceService()
    video_service = VideoService()

    print("Searching Pixabay...")

    assets = media_service.search_photos(
        "wooden house entrance"
    )

    if not assets:
        assets = media_service.search_photos(
            "wooden door"
        )

    if not assets:
        raise RuntimeError("No images found")

    media_file = media_service.download(
        assets[0],
        output_dir
    )

    print("Generating Hindi voice...")

    audio_file = voice_service.generate(

        text=(
            "वास्तु शास्त्र के अनुसार घर का मुख्य "
            "द्वार हमेशा साफ और व्यवस्थित रखना चाहिए।"
        ),

        output_file=output_dir / "voice.mp3"
    )

    print("Generating Hindi subtitles...")

    caption_file = video_service.create_caption(

        text="मुख्य द्वार साफ और व्यवस्थित रखें",

        output_file=output_dir / "caption.srt"
    )

    print("Rendering video...")

    video_file = video_service.render_scene(

        media_file=media_file,

        media_type="photo",

        audio_file=audio_file,

        caption_file=caption_file,

        output_file=output_dir / "test_video.mp4"
    )

    print("\nVideo generated successfully:")
    print(video_file)


if __name__ == "__main__":
    main()
