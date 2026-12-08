
from services.video_service import VideoService

service = VideoService()

required_attributes = [
    "width",
    "height",
    "fps",
    "caption_font_size",
    "caption_bottom_margin",
    "caption_side_margin",
    "caption_background_opacity",
    "logo_enabled",
    "logo_path",
    "logo_size",
    "logo_opacity",
    "logo_margin_top",
    "logo_margin_right"
]

required_methods = [
    "get_duration",
    "create_caption",
    "get_caption_style",
    "render_scene",
    "combine_scenes",
    "add_background_music"
]

errors = []

print("\n===== ATTRIBUTE VALIDATION =====")

for name in required_attributes:

    if hasattr(service, name):
        print(f"PASS: {name}")
    else:
        print(f"FAIL: {name}")
        errors.append(name)

print("\n===== METHOD VALIDATION =====")

for name in required_methods:

    if callable(getattr(service, name, None)):
        print(f"PASS: {name}")
    else:
        print(f"FAIL: {name}")
        errors.append(name)

if errors:
    raise RuntimeError(
        f"Missing attributes or methods: {errors}"
    )

print("\nALL VIDEO SERVICE CHECKS PASSED")
