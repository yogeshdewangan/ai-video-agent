
import os

from pathlib import Path
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings

load_dotenv(override=True)


class VoiceService:

    def __init__(self):

        self.api_key = os.getenv(
            "ELEVENLABS_API_KEY"
        )

        self.voice_id = os.getenv(
            "ELEVENLABS_VOICE_ID"
        )

        self.model_id = os.getenv(
            "ELEVENLABS_MODEL_ID",
            "eleven_multilingual_v2"
        )

        if not self.api_key:
            raise ValueError(
                "ELEVENLABS_API_KEY is missing"
            )

        if not self.voice_id:
            raise ValueError(
                "ELEVENLABS_VOICE_ID is missing"
            )

        # Initialize ElevenLabs client
        self.client = ElevenLabs(
            api_key=self.api_key
        )

        print("ElevenLabs client initialized successfully")


    def generate(self, text, output_file, language=None):

        if not text or not text.strip():
            raise ValueError(
                "Narration text cannot be empty"
            )

        output_file = Path(output_file).resolve()

        output_file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        print(f"Generating {language or os.getenv('VIDEO_LANGUAGE', 'Hindi')} voice-over...")

        audio = self.client.text_to_speech.convert(
            voice_id=self.voice_id,
            text=text,
            model_id=self.model_id,
            output_format="mp3_44100_128",
            voice_settings=VoiceSettings(
                stability=0.50,
                similarity_boost=0.75,
                style=0.15,
                use_speaker_boost=True
            )
        )

        temporary_file = output_file.with_suffix(".mp3.part")

        try:

            with temporary_file.open("wb") as file:

                for chunk in audio:

                    if chunk:
                        file.write(chunk)

            if temporary_file.stat().st_size == 0:
                raise RuntimeError(
                    "Generated audio file is empty"
                )

            temporary_file.replace(output_file)

        finally:

            temporary_file.unlink(missing_ok=True)

        print(
            f"Voice generated successfully: "
            f"{output_file}"
        )

        return str(output_file)
