from services.voice_service import VoiceService


service = VoiceService()

audio_file = service.generate(

    text=(
        "क्या आप जानते हैं कि वास्तु शास्त्र में "
        "घर के मुख्य द्वार का विशेष महत्व बताया "
        "गया है? आइए जानते हैं तीन महत्वपूर्ण "
        "वास्तु सुझाव।"
    ),

    output_file="output/test_voice.mp3"
)

print(audio_file)