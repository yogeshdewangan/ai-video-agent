
import json
import subprocess
import os
import shutil
import subprocess
import os
import json
import shutil
import subprocess

from pathlib import Path
from dotenv import load_dotenv
from config import Config

load_dotenv()
from pathlib import Path

from config import Config


class VideoService:

    def __init__(self):

        # Video configuration
        self.width = Config.VIDEO_WIDTH
        self.height = Config.VIDEO_HEIGHT
        self.fps = Config.VIDEO_FPS

        # Caption configuration
        self.caption_font_size = int(
            os.getenv("CAPTION_FONT_SIZE", "18")
        )

        self.caption_bottom_margin = int(
            os.getenv("CAPTION_BOTTOM_MARGIN", "25")
        )

        self.caption_side_margin = int(
            os.getenv("CAPTION_SIDE_MARGIN", "25")
        )

        self.caption_background_opacity = float(
            os.getenv("CAPTION_BACKGROUND_OPACITY", "0.30")
        )

        # Logo configuration
        self.logo_enabled = (
            os.getenv("LOGO_ENABLED", "true")
            .strip().lower() == "true"
        )

        self.logo_path = Path(
            os.getenv(
                "LOGO_PATH",
                "assets/branding/logo.png"
            )
        ).resolve()

        self.logo_size = int(
            os.getenv("LOGO_SIZE", "200")
        )

        self.logo_opacity = float(
            os.getenv("LOGO_OPACITY", "0.90")
        )

        self.logo_margin_top = int(
            os.getenv("LOGO_MARGIN_TOP", "140")
        )

        self.logo_margin_right = int(
            os.getenv("LOGO_MARGIN_RIGHT", "45")
        )

        self.banner_text = os.getenv("CONSULTATION_TEXT", "").strip()
        self.banner_enabled = os.getenv("CONSULTATION_ENABLED", "false").lower() == "true"

        # Validate logo
        if self.logo_enabled:

            if not self.logo_path.is_file():
                raise FileNotFoundError(
                    f"Logo file not found: {self.logo_path}"
                )

        # Print configuration
        print("\n===== VIDEO SERVICE INITIALIZED =====")
        print(f"Resolution: {self.width}x{self.height}")
        print(f"FPS: {self.fps}")
        print(f"Caption font size: {self.caption_font_size}")
        print(f"Caption margin: {self.caption_bottom_margin}")
        print(f"Caption opacity: {self.caption_background_opacity}")
        print(f"Logo enabled: {self.logo_enabled}")
        print(f"Logo path: {self.logo_path}")
        print(f"Logo size: {self.logo_size}")
        print(f"Logo opacity: {self.logo_opacity}")
        print("=====================================")


    def get_caption_style(self):

        opacity = max(
            0.0,
            min(
                1.0,
                self.caption_background_opacity
            )
        )

        # ASS alpha:
        # 00 = fully opaque
        # FF = fully transparent

        alpha = round(
            (1.0 - opacity) * 255
        )

        background_color = (
            f"&H{alpha:02X}000000"
        )

        styles = [
            "FontName=Noto Sans Devanagari",
            f"FontSize={self.caption_font_size}",
            "Bold=1",

            # White caption text
            "PrimaryColour=&H00FFFFFF",

            # Semi-transparent black background
            f"OutlineColour={background_color}",
            f"BackColour={background_color}",

            # Opaque-box style with alpha transparency
            "BorderStyle=3",
            "Outline=3",
            "Shadow=0",

            # Bottom centre
            "Alignment=2",

            f"MarginV={self.caption_bottom_margin}",
            f"MarginL={self.caption_side_margin}",
            f"MarginR={self.caption_side_margin}",

            "WrapStyle=0"
        ]

        return ",".join(styles)


    # Execute FFmpeg commands
    def run(self, command, cwd=None):

        subprocess.run(
            command,
            cwd=cwd,
            check=True
        )

    # Get actual media duration
    def get_duration(self, file_path):

        result = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "json",
                str(file_path)
            ],
            capture_output=True,
            text=True,
            check=True
        )

        data = json.loads(result.stdout)

        return float(data["format"]["duration"])

    # Generate Hindi subtitle file
    def create_caption(self, text, output_file):

        output_file = Path(output_file).with_suffix(".srt")

        output_file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        subtitle = (
            "1\n"
            "00:00:00,000 --> 00:10:00,000\n"
            f"{text}\n"
        )

        output_file.write_text(
            subtitle,
            encoding="utf-8"
        )

        return str(output_file)

    # Generate individual video scene

    def render_scene(
        self,
        media_file,
        media_type,
        audio_file,
        caption_file,
        output_file
    ):

        media_file = Path(media_file).resolve()
        audio_file = Path(audio_file).resolve()
        caption_file = Path(caption_file).resolve()
        output_file = Path(output_file).resolve()

        scene_dir = output_file.parent

        scene_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        duration = self.get_duration(audio_file)

        # ======================================
        # PREPARE CAPTION FILE
        # ======================================

        local_caption = (
            scene_dir / "render_caption.srt"
        )

        if caption_file != local_caption:
            shutil.copyfile(
                caption_file,
                local_caption
            )

        # ======================================
        # PREPARE HINDI FONT
        # ======================================

        font_dir = Path(
            "assets/fonts"
        ).resolve()

        fonts = [
            path
            for path in font_dir.rglob("*")
            if path.suffix.lower() in (
                ".ttf",
                ".otf"
            )
        ]

        devanagari_fonts = [
            font
            for font in fonts
            if "devanagari" in font.name.lower()
        ]

        if not devanagari_fonts:
            raise FileNotFoundError(
                "Noto Sans Devanagari font "
                "not found in assets/fonts"
            )

        local_font_dir = scene_dir / "fonts"

        local_font_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        for font in devanagari_fonts:

            shutil.copyfile(
                font,
                local_font_dir / font.name
            )

        # ======================================
        # PREPARE FFMPEG INPUTS
        # ======================================

        command = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel", "error"
        ]

        if media_type == "photo":

            command.extend([
                "-loop", "1",
                "-framerate", str(self.fps),
                "-i", str(media_file)
            ])

        else:

            command.extend([
                "-stream_loop", "-1",
                "-i", str(media_file)
            ])

        # Input 1: Voice-over

        command.extend([
            "-i", str(audio_file)
        ])

        # Input 2: Logo

        if self.logo_enabled:

            command.extend([
                "-i", str(self.logo_path)
            ])

        # ======================================
        # VIDEO FILTER
        # ======================================

        caption_style = self.get_caption_style()

        base_filter = (
            f"[0:v]"
            f"scale={self.width}:{self.height}:"
            f"force_original_aspect_ratio=increase,"
            f"crop={self.width}:{self.height},"
            f"fps={self.fps},"
            f"setsar=1,"
            f"subtitles=render_caption.srt:"
            f"fontsdir=fonts:"
            f"force_style='{caption_style}'"
            f"[captioned]"
        )

        # ======================================
        # ADD LOGO WATERMARK
        # ======================================

        if self.logo_enabled:

            logo_filter = (
                f"[2:v]"
                f"scale={self.logo_size}:"
                f"{self.logo_size}:"
                f"force_original_aspect_ratio=decrease,"
                f"format=rgba,"
                f"colorchannelmixer="
                f"aa={self.logo_opacity}"
                f"[logo]"
            )

            overlay_filter = (
                f"[captioned][logo]"
                f"overlay="
                f"x=W-w-{self.logo_margin_right}:"
                f"y={self.logo_margin_top}:"
                f"eof_action=repeat:"
                f"repeatlast=1,"
                f"format=yuv420p"
                f"[video_out]"
            )

            filter_complex = (
                f"{base_filter};"
                f"{logo_filter};"
                f"{overlay_filter}"
            )

        else:

            filter_complex = (
                f"{base_filter};"
                f"[captioned]"
                f"format=yuv420p"
                f"[video_out]"
            )

        if self.banner_enabled and self.banner_text:
            # Use a text file rather than interpolating user text into FFmpeg syntax.
            (scene_dir / "consultation.txt").write_text(self.banner_text.replace("\n", " "), encoding="utf-8")
            banner_y = max(0, int(os.getenv("CONSULTATION_TOP_MARGIN", "65")))
            banner_size = max(12, int(os.getenv("CONSULTATION_FONT_SIZE", "44")))
            filter_complex = filter_complex.replace("[video_out]", "[branded]") + (
                f";[branded]drawtext=font=Arial:textfile=consultation.txt:expansion=none:"
                f"fontsize={banner_size}:fontcolor=white:box=1:boxcolor=black@0.65:"
                f"boxborderw=12:x=(w-tw)/2:y={banner_y}[video_out]"
            )

        # ======================================
        # OUTPUT CONFIGURATION
        # ======================================

        command.extend([

            "-filter_complex",
            filter_complex,

            "-map", "[video_out]",
            "-map", "1:a:0",

            "-t", str(duration),

            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",

            "-pix_fmt", "yuv420p",

            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "48000",
            "-ac", "2",

            "-movflags", "+faststart",

            str(output_file)
        ])

        print(
            f"Rendering scene: {output_file.name}"
        )

        print("Caption position: Bottom centre")

        print(
            f"Caption background opacity: "
            f"{self.caption_background_opacity}"
        )

        print(
            f"Logo enabled: {self.logo_enabled}"
        )

        subprocess.run(
            command,
            cwd=str(scene_dir),
            check=True
        )

        print(
            f"Scene rendered: {output_file}"
        )

        return str(output_file)

    # Combine all individual scenes

    def combine_scenes(
        self,
        scene_files,
        output_file,
        target_duration
    ):

        if not scene_files:
            raise ValueError("No scenes available")

        target_duration = float(target_duration)

        if target_duration <= 0:
            raise ValueError("Invalid target duration")

        output_file = Path(output_file).resolve()

        output_file.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        min_speed = float(
            os.getenv(
                "VIDEO_MIN_PLAYBACK_SPEED",
                "0.90"
            )
        )

        max_speed = float(
            os.getenv(
                "VIDEO_MAX_PLAYBACK_SPEED",
                "1.25"
            )
        )

        tolerance = float(
            os.getenv(
                "VIDEO_DURATION_TOLERANCE",
                "1.0"
            )
        )

        max_extension = float(
            os.getenv(
                "VIDEO_MAX_EXTENSION_SECONDS",
                "10"
            )
        )

        if not 0.5 <= min_speed <= 1 <= max_speed <= 2:
            raise ValueError("Invalid playback speed settings")

        # ======================================
        # PREPARE CONCATENATION FILE
        # ======================================

        concat_file = (
            output_file.parent / "concat.txt"
        )

        lines = []

        for scene in scene_files:

            scene = Path(scene).resolve()

            if not scene.is_file():
                raise FileNotFoundError(scene)

            scene_path = scene.as_posix()
            scene_path = scene_path.replace(
                "'", "'\\''"
            )

            lines.append(
                f"file '{scene_path}'"
            )

        concat_file.write_text(
            "\n".join(lines) + "\n",
            encoding="utf-8"
        )

        combined_file = (
            output_file.parent
            / "combined_raw.mp4"
        )

        # ======================================
        # COMBINE ALL SCENES
        # ======================================

        command = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel", "error",

            "-f", "concat",
            "-safe", "0",

            "-i", str(concat_file),

            "-c", "copy",

            str(combined_file)
        ]

        subprocess.run(
            command,
            check=True
        )

        # ======================================
        # ANALYZE ACTUAL DURATION
        # ======================================

        actual_duration = self.get_duration(
            combined_file
        )

        if actual_duration <= 0:
            raise RuntimeError(
                "Combined video has invalid duration"
            )

        required_speed = (
            actual_duration / target_duration
        )

        print("\n===== DURATION ANALYSIS =====")

        print(
            f"Target duration: "
            f"{target_duration:.2f} seconds"
        )

        print(
            f"Actual duration: "
            f"{actual_duration:.2f} seconds"
        )

        print(
            f"Required speed: "
            f"{required_speed:.2f}x"
        )

        # ======================================
        # CALCULATE SAFE PLAYBACK SPEED
        # ======================================

        if abs(
            actual_duration - target_duration
        ) <= tolerance:

            speed = 1.0

        else:

            speed = max(
                min_speed,
                min(max_speed, required_speed)
            )

        adjusted_duration = (
            actual_duration / speed
        )

        padding = max(
            0.0,
            target_duration - adjusted_duration
        )

        # Reject excessive silent padding
        if padding > max_extension:

            raise RuntimeError(
                f"Narration is too short. "
                f"Actual: {actual_duration:.2f}s, "
                f"Target: {target_duration:.2f}s. "
                f"Required padding: {padding:.2f}s"
            )

        # Preserve narration instead of cutting it
        final_duration = max(
            target_duration,
            adjusted_duration
        )

        print(f"Applied speed: {speed:.2f}x")

        print(
            f"Additional padding: "
            f"{padding:.2f} seconds"
        )

        print(
            f"Expected output duration: "
            f"{final_duration:.2f} seconds"
        )

        # ======================================
        # VIDEO AND AUDIO FILTERS
        # ======================================

        video_filter = (
            f"setpts=PTS/{speed:.8f},"
            f"fps={self.fps},"
            f"tpad=stop_mode=clone:"
            f"stop_duration={padding + 0.1:.4f}"
        )

        audio_filter = (
            f"atempo={speed:.8f},"
            f"apad"
        )

        # ======================================
        # GENERATE FINAL VIDEO
        # ======================================

        command = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel", "error",

            "-i", str(combined_file),

            "-vf", video_filter,
            "-af", audio_filter,

            "-t", f"{final_duration:.4f}",

            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "22",

            "-pix_fmt", "yuv420p",

            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "48000",
            "-ac", "2",

            "-movflags", "+faststart",

            str(output_file)
        ]

        subprocess.run(
            command,
            check=True
        )

        generated_duration = self.get_duration(
            output_file
        )

        print("\n===== FINAL VIDEO =====")

        print(f"File: {output_file}")

        print(
            f"Duration: "
            f"{generated_duration:.2f} seconds"
        )

        print(
            f"Size: "
            f"{output_file.stat().st_size / (1024 * 1024):.2f} MB"
        )

        return str(output_file)


    # Add optional background music
    def add_background_music(
        self,
        video_file,
        music_file,
        output_file
    ):

        self.run([
            "ffmpeg",
            "-y",

            "-i", str(video_file),

            "-stream_loop", "-1",
            "-i", str(music_file),

            "-filter_complex",

            "[0:a]volume=1.0[voice];"
            "[1:a]volume=0.08[music];"
            "[voice][music]amix="
            "inputs=2:duration=first:"
            "normalize=0,"
            "alimiter=limit=0.95[audio]",

            "-map", "0:v:0",
            "-map", "[audio]",

            "-c:v", "copy",
            "-c:a", "aac",

            "-shortest",

            "-movflags", "+faststart",

            str(output_file)
        ])

        return str(output_file)
