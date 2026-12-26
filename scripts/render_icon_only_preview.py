"""Render text-free rock-paper-scissors face preview images."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
WIDTH = 800
HEIGHT = 480
OUTPUT_DIR = ROOT / "docs" / "images" / "icon_only"
SHEET_PATH = ROOT / "docs" / "images" / "q1_icon_only_preview.jpg"

OUTCOMES = ("rock", "scissors", "paper")
ACCENTS = {
  "rock": (74, 205, 255),
  "scissors": (255, 184, 72),
  "paper": (92, 229, 150),
}


def background(accent: tuple[int, int, int]) -> Image.Image:
  del accent
  return Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))


def draw_round_line(
  draw: ImageDraw.ImageDraw,
  points: tuple[tuple[float, float], tuple[float, float]],
  width: float,
  fill: tuple[int, int, int, int],
) -> None:
  draw.line(points, fill=fill, width=round(width), joint="curve")
  radius = width / 2.0
  for x, y in points:
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)


def render_icon(
  kind: str,
  size: int,
  alpha: int = 255,
) -> Image.Image:
  scale = 3
  canvas_size = size * scale
  image = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
  draw = ImageDraw.Draw(image)
  color = (*ACCENTS[kind], alpha)
  dark = (2, 7, 16, alpha)

  def point(x: float, y: float) -> tuple[float, float]:
    return (
      (0.5 + x * 0.86) * canvas_size,
      (0.5 + y * 0.86) * canvas_size,
    )

  def box(x0: float, y0: float, x1: float, y1: float) -> tuple[float, ...]:
    return (*point(x0, y0), *point(x1, y1))

  def width(value: float) -> int:
    return round(value * canvas_size)

  if kind == "rock":
    draw.rounded_rectangle(
      box(-0.22, -0.04, 0.06, 0.31),
      radius=width(0.10),
      fill=color,
    )
    draw.rounded_rectangle(
      box(-0.39, -0.34, 0.39, 0.35),
      radius=width(0.19),
      fill=color,
    )
    for x in (-0.19, 0.0, 0.19):
      draw_round_line(
        draw,
        (point(x, -0.24), point(x, -0.11)),
        width(0.036),
        dark,
      )
    smile = box(-0.24, 0.00, 0.24, 0.27)
    draw.arc(smile, start=18, end=162, fill=dark, width=width(0.032))

  elif kind == "scissors":
    stroke = width(0.062)
    draw_round_line(
      draw,
      (point(-0.19, -0.37), point(0.18, 0.17)),
      stroke,
      color,
    )
    draw_round_line(
      draw,
      (point(0.19, -0.37), point(-0.18, 0.17)),
      stroke,
      color,
    )
    radius = width(0.115)
    ring_width = width(0.052)
    for center_x in (-0.21, 0.21):
      cx, cy = point(center_x, 0.27)
      draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        outline=color,
        width=ring_width,
      )

  elif kind == "paper":
    finger_specs = (
      (-0.22, -0.27, 0.105),
      (-0.075, -0.38, 0.105),
      (0.075, -0.34, 0.105),
      (0.22, -0.24, 0.105),
    )
    for x, top, thickness in finger_specs:
      draw_round_line(
        draw,
        (point(x, top + 0.07), point(x, 0.13)),
        width(thickness),
        color,
      )
    draw_round_line(
      draw,
      (point(-0.24, 0.27), point(-0.37, 0.07)),
      width(0.11),
      color,
    )
    draw.rounded_rectangle(
      box(-0.26, -0.08, 0.27, 0.38),
      radius=width(0.11),
      fill=color,
    )

  else:
    raise ValueError(f"unknown icon: {kind}")

  return image.resize((size, size), Image.Resampling.LANCZOS)


def paste_icon(
  canvas: Image.Image,
  kind: str,
  center: tuple[int, int],
  size: int,
  *,
  alpha: int = 255,
  glow: bool = False,
) -> None:
  icon = render_icon(kind, size, alpha)
  x = center[0] - size // 2
  y = center[1] - size // 2
  if glow:
    glow_mask = icon.getchannel("A").filter(ImageFilter.GaussianBlur(15))
    glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    glow_color = Image.new("RGBA", icon.size, (*ACCENTS[kind], 150))
    glow_color.putalpha(
      glow_mask.point(lambda value: round(value * 0.65))
    )
    glow_layer.alpha_composite(glow_color, (x, y))
    canvas.alpha_composite(glow_layer)
  canvas.alpha_composite(icon, (x, y))


def render_final(kind: str) -> Image.Image:
  # Scale each icon independently to the largest size that fits the Q1 face
  # without distortion or clipping. Keep a small 12 px safe margin.
  source = render_icon(kind, 1000)
  bbox = source.getchannel("A").getbbox()
  if bbox is None:
    raise RuntimeError(f"icon {kind!r} rendered empty")
  cropped = source.crop(bbox)
  max_width = WIDTH - 24
  max_height = HEIGHT - 24
  scale = min(max_width / cropped.width, max_height / cropped.height)
  fitted = cropped.resize(
    (
      max(1, round(cropped.width * scale)),
      max(1, round(cropped.height * scale)),
    ),
    Image.Resampling.LANCZOS,
  )
  canvas = background(ACCENTS[kind])
  canvas.alpha_composite(
    fitted,
    (
      (WIDTH - fitted.width) // 2,
      (HEIGHT - fitted.height) // 2,
    ),
  )
  return canvas.convert("RGB")


def save_preview(frames: list[Image.Image]) -> None:
  tile_w, tile_h = 400, 240
  gap = 6
  sheet = Image.new(
    "RGB",
    (tile_w * 3 + gap * 2, tile_h),
    (20, 20, 20),
  )
  for index, frame in enumerate(frames):
    tile = frame.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
    x = (index % 3) * (tile_w + gap)
    sheet.paste(tile, (x, 0))
  SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
  sheet.save(SHEET_PATH, quality=95, subsampling=0)


def main() -> None:
  OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
  final_frames = []
  for outcome in OUTCOMES:
    final = render_final(outcome)
    final_path = OUTPUT_DIR / f"final_{outcome}.png"
    final.save(final_path)
    final_frames.append(final)

  save_preview(final_frames)
  print(f"[OK] Preview sheet: {SHEET_PATH}")
  print(f"[OK] Full-size frames: {OUTPUT_DIR}")


if __name__ == "__main__":
  main()
