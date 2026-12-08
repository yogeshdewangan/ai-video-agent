import os

from pathlib import Path
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs

load_dotenv()


class VoiceGenerator:

    def __init__(self):

        self.client = ElevenLabs(
            api_key=os.environ["ELEVENLABS_API_KEY"]
        )

        self.voice_id = os.environ["ELEVENLABS_VOICE_ID"]

    def generate(self, text, output_file):

        audio = self.client.text_to_speech.convert(

            text=text,

            voice_id=self.voice_id,

            model_id="eleven_multilingual_v2",

            output_format="mp3_44100_128"
        )

        output = Path(output_file)

        output.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with output.open("wb") as file:

            for chunk in audio:

                if chunk:
                    file.write(chunk)

        return str(output)


if __name__ == "__main__":

    generator = VoiceGenerator()

    audio_file = generator.generate(

        text=(
            "नमस्कार। आज हम जानेंगे घर के मुख्य "
            "द्वार से जुड़े तीन महत्वपूर्ण वास्तु नियम।"
        ),

        output_file="output/voiceover.mp3"
    )

    print(f"Audio generated: {audio_file}")