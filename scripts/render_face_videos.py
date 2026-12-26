"""Render all 800x480 MP4 face assets for the rock-paper-scissors skill."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import imageio.v2 as imageio
import numpy as np

from render_icon_only_preview import (
  OUTCOMES,
  render_announcement,
  render_final,
)


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(
    description="Render Q1 face videos for rock-paper-scissors."
  )
  parser.add_argument(
    "--output-dir",
    type=Path,
    default=ROOT / "assets" / "faces" / "videos",
  )
  parser.add_argument("--fps", type=int, default=25)
  return parser.parse_args()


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

  config = json.loads(
    (
      ROOT / "deploy" / "rpk" / "config" / "game.json"
    ).read_text(encoding="utf-8")
  )
  intro_duration_s = float((config.get("intro") or {}).get("duration_s", 0))
  if intro_duration_s > 0:
    intro_count = int(round(intro_duration_s * args.fps))
    intro_frame = np.zeros((480, 800, 3), dtype=np.uint8)
    intro_path = output_dir / "intro.mp4"
    write_video(intro_path, [intro_frame] * intro_count, args.fps)
    print(f"[OK] {intro_path} ({intro_count} frames)")

  announcement_count = int(
    round(float(config["announcement_duration_s"]) * args.fps)
  )
  announcement_frames: list[np.ndarray] = []
  for index in range(announcement_count):
    progress = index / max(announcement_count - 1, 1)
    active_index = min(2, int(progress * 3.0))
    image = render_announcement(OUTCOMES[active_index])
    announcement_frames.append(np.asarray(image, dtype=np.uint8))

  announcement_path = output_dir / "announcement.mp4"
  write_video(announcement_path, announcement_frames, args.fps)
  print(f"[OK] {announcement_path} ({len(announcement_frames)} frames)")

  result_count = int(round(2.0 * args.fps))
  for outcome in OUTCOMES:
    frame = np.asarray(render_final(outcome), dtype=np.uint8)
    output = output_dir / f"{outcome}.mp4"
    write_video(output, [frame] * result_count, args.fps)
    print(f"[OK] {output} ({result_count} frames)")


if __name__ == "__main__":
  main()
