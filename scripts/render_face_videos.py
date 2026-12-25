"""Render all 800x480 MP4 face assets for the rock-paper-scissors skill."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = ROOT / "assets" / "fonts" / "NotoSansSC-Bold.otf"


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(
    description="Render Q1 face videos for rock-paper-scissors."
  )
  parser.add_argument(
    "--output-dir",
    type=Path,
    default=ROOT / "assets" / "faces" / "videos",
  )
  parser.add_argument("--width", type=int, default=800)
  parser.add_argument("--height", type=int, default=480)
  parser.add_argument("--fps", type=int, default=25)
  return parser.parse_args()


def _gradient_background(
  width: int,
  height: int,
  accent: tuple[int, int, int],
  phase: float,
) -> Image.Image:
  y, x = np.mgrid[0:height, 0:width].astype(np.float32)
  x /= max(width - 1, 1)
  y /= max(height - 1, 1)
  color = np.asarray(accent, dtype=np.float32) / 255.0
  array = np.zeros((height, width, 3), dtype=np.float32)
  array[:] = (7.0, 15.0, 31.0)
  array /= 255.0
  glow = np.exp(-(((x - 0.5) / 0.52) ** 2 + ((y - 0.48) / 0.60) ** 2))
  array += glow[..., None] * color[None, None, :] * (0.20 + 0.025 * phase)
  array[:, :, 2] += (1.0 - y) * 0.04
  return Image.fromarray(
    (np.clip(array, 0.0, 1.0) * 255.0).astype(np.uint8),
    mode="RGB",
  ).convert("RGBA")


def render_announcement(
  width: int,
  height: int,
  progress: float,
) -> np.ndarray:
  words = ("石头", "剪刀", "布")
  colors = (
    (74, 205, 255),
    (255, 184, 72),
    (92, 229, 150),
  )
  active = min(2, int(progress * 3.0))
  accent = colors[active]
  image = _gradient_background(width, height, accent, progress)
  draw = ImageDraw.Draw(image)
  font = ImageFont.truetype(str(FONT_PATH), int(height * 0.23))
  glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
  glow_draw = ImageDraw.Draw(glow)

  # Equal visual gaps: 石头 | gap ~40px | 剪刀 | gap ~40px | 布.
  # 剪刀 itself stays exactly on the horizontal center of the screen.
  # Shift the complete three-word composition 32 px to the right.
  centers = (width * 0.2025, width * 0.54, width * 0.80875)
  for index, (word, center_x) in enumerate(zip(words, centers)):
    box = draw.textbbox((0, 0), word, font=font)
    text_w = box[2] - box[0]
    text_h = box[3] - box[1]
    x = center_x - text_w / 2 - box[0]
    y = height * 0.5 - text_h / 2 - box[1] - height * 0.02
    is_active = index == active
    if is_active:
      glow_draw.text(
        (x, y),
        word,
        font=font,
        fill=(*colors[index], 235),
      )
      pulse = 0.5 + 0.5 * math.sin(progress * math.pi)
      draw.rounded_rectangle(
        (
          center_x - text_w * 0.55,
          height * 0.76 - 5,
          center_x + text_w * 0.55,
          height * 0.76 + 5,
        ),
        radius=5,
        fill=(*colors[index], 255),
      )
      color = (244, 252, 255, 255)
    else:
      pulse = 0.0
      color = (97, 120, 145, 150)
    draw.text((x, y), word, font=font, fill=color)

  glow = glow.filter(ImageFilter.GaussianBlur(radius=18))
  glow_arr = np.asarray(glow, dtype=np.float32).copy()
  glow_arr[..., :3] = (
    glow_arr[..., :3] * 0.25
    + np.asarray(accent, dtype=np.float32)[None, None, :] * 0.75
  )
  glow_arr[..., 3] = np.clip(glow_arr[..., 3] * 0.9, 0.0, 255.0)
  image = Image.alpha_composite(
    image,
    Image.fromarray(glow_arr.astype(np.uint8), mode="RGBA"),
  )

  draw = ImageDraw.Draw(image)
  border = max(8, width // 80)
  draw.rounded_rectangle(
    (border, border, width - border - 1, height - border - 1),
    radius=max(22, width // 32),
    outline=(*accent, 235),
    width=border,
  )
  return np.asarray(image.convert("RGB"), dtype=np.uint8)


def render_result(
  source: Image.Image,
  width: int,
  height: int,
  progress: float,
) -> np.ndarray:
  phase = 0.5 - 0.5 * math.cos(progress * 2.0 * math.pi)
  scale = 1.006 + 0.022 * phase
  crop_w = int(round(width / scale))
  crop_h = int(round(height / scale))
  left = (width - crop_w) // 2
  top = (height - crop_h) // 2
  frame = source.crop((left, top, left + crop_w, top + crop_h)).resize(
    (width, height),
    Image.Resampling.BICUBIC,
  )
  array = np.asarray(frame.convert("RGB"), dtype=np.float32)
  array *= 0.985 + 0.025 * phase
  return np.clip(array, 0.0, 255.0).astype(np.uint8)


def write_video(
  path: Path,
  frames: list[np.ndarray],
  fps: int,
) -> None:
  writer = imageio.get_writer(
    path,
    fps=fps,
    codec="libx264",
    quality=8,
    macro_block_size=1,
  )
  try:
    for frame in frames:
      writer.append_data(frame)
  finally:
    writer.close()


def main() -> None:
  args = parse_args()
  output_dir = args.output_dir.expanduser().resolve()
  output_dir.mkdir(parents=True, exist_ok=True)
  announcement_frames = int(round(1.88 * args.fps))
  frames = [
    render_announcement(
      args.width,
      args.height,
      index / max(announcement_frames - 1, 1),
    )
    for index in range(announcement_frames)
  ]
  announcement_path = output_dir / "announcement.mp4"
  write_video(announcement_path, frames, args.fps)
  print(f"[OK] {announcement_path} ({len(frames)} frames)")

  result_frames = int(round(2.0 * args.fps))
  for outcome in ("rock", "scissors", "paper"):
    source_path = ROOT / "assets" / "faces" / f"{outcome}.png"
    if not source_path.exists():
      raise FileNotFoundError(source_path)
    source = Image.open(source_path).convert("RGB")
    if source.size != (args.width, args.height):
      source = source.resize((args.width, args.height))
    frames = [
      render_result(
        source,
        args.width,
        args.height,
        index / max(result_frames - 1, 1),
      )
      for index in range(result_frames)
    ]
    output = output_dir / f"{outcome}.mp4"
    write_video(output, frames, args.fps)
    print(f"[OK] {output} ({len(frames)} frames)")


if __name__ == "__main__":
  main()
