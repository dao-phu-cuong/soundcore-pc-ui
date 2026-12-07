"""Generates custom high-DPI icons (.ico and tray .png) for Soundcore PC."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def render_soundcore_icon(size: int = 256) -> Image.Image:
    """Draw a sleek midnight squircle with cyan Soundcore acoustic wave glyph."""
    scale = 2
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(s * 0.06)
    radius = int(s * 0.24)
    # Base dark squircle
    draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad],
        radius=radius,
        fill=(13, 20, 33, 255),
        outline=(28, 210, 224, 150),
        width=max(2, int(s * 0.018)),
    )

    # Subtle cyan radial glow behind waveform
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = s // 2, s // 2
    gr = int(s * 0.34)
    gdraw.ellipse([cx - gr, cy - gr, cx + gr, cy + gr], fill=(0, 184, 240, 115))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=int(s * 0.10)))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    # 5 symmetric acoustic bars with cyan-to-teal gradient look
    bar_heights = [0.24, 0.44, 0.58, 0.44, 0.24]
    bar_colors = [
        (0, 168, 232, 255),
        (12, 198, 234, 255),
        (40, 230, 222, 255),
        (12, 198, 234, 255),
        (0, 168, 232, 255),
    ]
    bar_w = int(s * 0.075)
    gap = int(s * 0.055)
    total_w = len(bar_heights) * bar_w + (len(bar_heights) - 1) * gap
    start_x = (s - total_w) // 2

    for idx, (h_frac, col) in enumerate(zip(bar_heights, bar_colors)):
        bh = int(s * h_frac)
        x0 = start_x + idx * (bar_w + gap)
        y0 = cy - bh // 2
        draw.rounded_rectangle(
            [x0, y0, x0 + bar_w, y0 + bh],
            radius=bar_w // 2,
            fill=col,
        )

    # Tiny subtle accent dot above center bar
    dot_r = max(2, int(s * 0.025))
    dot_y = int(cy - s * 0.34)
    draw.ellipse([cx - dot_r, dot_y - dot_r, cx + dot_r, dot_y + dot_r], fill=(150, 245, 255, 230))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def ensure_icons(assets_dir: Path) -> tuple[Path, Path]:
    assets_dir.mkdir(parents=True, exist_ok=True)
    ico_path = assets_dir / "soundcore_pc.ico"
    png_path = assets_dir / "tray_icon.png"

    base_256 = render_soundcore_icon(256)
    base_256.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    tray_64 = render_soundcore_icon(64)
    tray_64.save(png_path, format="PNG")
    return ico_path, png_path


if __name__ == "__main__":
    out = Path(__file__).parent / "assets"
    ico, png = ensure_icons(out)
    print(f"Generated: {ico} and {png}")
