"""Generate tray icons without external asset files."""

from __future__ import annotations

from PIL import Image, ImageDraw


def _draw_padlock(draw: ImageDraw.ImageDraw, size: int, body_color: tuple[int, int, int, int]) -> None:
    cx = size // 2
    shackle_w = size // 3
    shackle_h = size // 4
    body_w = size // 2
    body_h = size // 3
    shackle_top = size // 5
    body_top = shackle_top + shackle_h - 2

    draw.arc(
        (cx - shackle_w // 2, shackle_top, cx + shackle_w // 2, shackle_top + shackle_h * 2),
        start=180,
        end=0,
        fill=body_color,
        width=max(2, size // 16),
    )
    draw.rounded_rectangle(
        (cx - body_w // 2, body_top, cx + body_w // 2, body_top + body_h),
        radius=max(2, size // 20),
        fill=body_color,
    )
    keyhole = max(2, size // 20)
    draw.ellipse(
        (cx - keyhole, body_top + body_h // 3, cx + keyhole, body_top + body_h // 3 + keyhole * 2),
        fill=(255, 255, 255, 200),
    )


def make_tray_icon(*, locked: bool, size: int = 64) -> Image.Image:
    """Return a PIL image for the system tray."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if locked:
        fill = (220, 75, 55, 255)
    else:
        fill = (55, 170, 95, 255)

    _draw_padlock(draw, size, fill)
    return img
