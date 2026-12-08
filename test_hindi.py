import subprocess
from pathlib import Path

subtitle = """1
00:00:00,000 --> 00:00:05,000
घर के मुख्य द्वार के वास्तु नियम

2
00:00:05,000 --> 00:00:10,000
मुख्य द्वार हमेशा साफ और सुंदर रखें
"""

Path("test_hindi.srt").write_text(
    subtitle,
    encoding="utf-8"
)

subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-f", "lavfi",
        "-i", "color=c=black:s=1080x1920:r=30:d=10",
        "-vf",
        (
            "subtitles=test_hindi.srt:"
            "fontsdir=assets/fonts:"
            "force_style='"
            "FontName=Noto Sans Devanagari,"
            "FontSize=24,"
            "Bold=1,"
            "Alignment=2,"
            "MarginV=90,"
            "Outline=2'"
        ),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "test_hindi.mp4"
    ],
    check=True
)

print("Hindi subtitle video generated successfully")