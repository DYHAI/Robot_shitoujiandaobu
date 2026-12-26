"""Render a face-only rock-paper-scissors demo with voice."""

from __future__ import annotations

import argparse
import json
import math
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
  sys.path.insert(0, str(ROOT))

from src.rps_game import FaceRockPaperScissors, RpsGameConfig


FFMPEG = (
  "/home/ding/.local/bin/ffmpeg"
  if Path("/home/ding/.local/bin/ffmpeg").exists()
  else "ffmpeg"
)


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(
    description="Render the Q1 face-only rock-paper-scissors demo."
  )
  parser.add_argument("--width", type=int, default=1280)
  parser.add_argument("--height", type=int, default=720)
  parser.add_argument("--fps", type=int, default=25)
  parser.add_argument(
    "--rounds",
    type=int,
    default=None,
    help="Number of demo rounds; defaults to the RPK configuration.",
  )
  parser.add_argument(
    "--seed",
    type=int,
    default=None,
    help=(
      "Optional random seed for reproducing a render; otherwise a fresh "
      "seed is generated and recorded in the manifest."
    ),
  )
  parser.add_argument(
    "--output",
    type=Path,
    default=ROOT / "media" / "videos" / "q1_face_rps_demo.mp4",
  )
  parser.add_argument(
    "--preview",
    type=Path,
    default=ROOT / "docs" / "images" / "q1_face_rps_preview.jpg",
  )
  return parser.parse_args()


def load_frames(path: Path) -> list[np.ndarray]:
  reader = imageio.get_reader(path)
  try:
    return [np.asarray(frame) for frame in reader]
  finally:
    reader.close()


def stage_background(width: int, height: int) -> Image.Image:
  y, x = np.mgrid[0:height, 0:width].astype(np.float32)
  x /= max(width - 1, 1)
  y /= max(height - 1, 1)
  array = np.zeros((height, width, 3), dtype=np.float32)
  array[:] = (4.0, 8.0, 16.0)
  glow = np.exp(-(((x - 0.5) / 0.42) ** 2 + ((y - 0.5) / 0.48) ** 2))
  array += glow[..., None] * np.asarray([16.0, 42.0, 74.0], dtype=np.float32)
  return Image.fromarray(array.astype(np.uint8), mode="RGB").convert("RGBA")


def compose_stage(
  face: np.ndarray,
  background: Image.Image,
) -> np.ndarray:
  width, height = background.size
  screen_w = int(width * 0.66)
  screen_h = int(screen_w * 3.0 / 5.0)
  x = (width - screen_w) // 2
  y = (height - screen_h) // 2
  canvas = background.copy()
  shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
  ImageDraw.Draw(shadow).rounded_rectangle(
    (x - 14, y + 10, x + screen_w + 18, y + screen_h + 30),
    radius=34,
    fill=(0, 0, 0, 210),
  )
  shadow = shadow.filter(ImageFilter.GaussianBlur(24))
  canvas = Image.alpha_composite(canvas, shadow)
  screen = Image.fromarray(face).resize(
    (screen_w, screen_h),
    Image.Resampling.LANCZOS,
  ).convert("RGBA")
  mask = Image.new("L", (screen_w, screen_h), 0)
  ImageDraw.Draw(mask).rounded_rectangle(
    (0, 0, screen_w - 1, screen_h - 1),
    radius=24,
    fill=255,
  )
  screen.putalpha(mask)
  canvas.alpha_composite(screen, (x, y))
  draw = ImageDraw.Draw(canvas)
  draw.rounded_rectangle(
    (x - 4, y - 4, x + screen_w + 3, y + screen_h + 3),
    radius=28,
    outline=(105, 180, 235, 205),
    width=5,
  )
  return np.asarray(canvas.convert("RGB"), dtype=np.uint8)


def mix_audio(
  silent: Path,
  output: Path,
  tracks: list[tuple[Path, float, float]],
  duration_s: float,
) -> None:
  inputs = ["-i", str(silent)]
  chains = []
  for index, (audio, start_s, volume) in enumerate(tracks, start=1):
    inputs.extend(["-i", str(audio)])
    delay_ms = int(round(start_s * 1000.0))
    chains.append(
      f"[{index}:a]adelay={delay_ms}|{delay_ms},"
      f"volume={volume:.3f}[a{index}]"
    )
  mix = "".join(f"[a{index}]" for index in range(1, len(tracks) + 1))
  chains.append(
    f"{mix}amix=inputs={len(tracks)}:duration=longest:normalize=0,"
    f"alimiter=limit=0.95,apad=whole_dur={duration_s:.6f},"
    f"atrim=0:{duration_s:.6f}[aout]"
  )
  subprocess.run(
    [
      FFMPEG,
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      *inputs,
      "-filter_complex",
      ";".join(chains),
      "-map",
      "0:v:0",
      "-map",
      "[aout]",
      "-c:v",
      "copy",
      "-c:a",
      "aac",
      "-b:a",
      "192k",
      "-movflags",
      "+faststart",
      str(output),
    ],
    check=True,
  )


def save_preview(
  announcement_frame: np.ndarray,
  outcome_frames: list[np.ndarray],
  output: Path,
) -> None:
  frames = [announcement_frame, *outcome_frames]
  tile_w, tile_h = 640, 360
  sheet = Image.new("RGB", (tile_w * 2, tile_h * 2), (3, 7, 13))
  for index, frame in enumerate(frames):
    image = Image.fromarray(frame).resize(
      (tile_w, tile_h),
      Image.Resampling.LANCZOS,
    )
    sheet.paste(image, ((index % 2) * tile_w, (index // 2) * tile_h))
  output.parent.mkdir(parents=True, exist_ok=True)
  sheet.save(output, quality=94)


def main() -> None:
  args = parse_args()
  config_raw = json.loads(
    (
      ROOT / "deploy" / "rpk" / "config" / "game.json"
    ).read_text(encoding="utf-8")
  )
  rounds = (
    args.rounds
    if args.rounds is not None
    else int(config_raw["rounds"])
  )
  if rounds <= 0:
    raise ValueError("--rounds must be positive")
  random_seed = (
    args.seed if args.seed is not None else secrets.randbits(31)
  )
  demo_outcomes: list[str] = []
  video_dir = ROOT / "assets" / "faces" / "videos"
  audio_path = ROOT / "assets" / "audio" / "shi_tou_jian_dao_bu.wav"
  intro = config_raw.get("intro") or {}
  intro_duration_s = float(intro.get("duration_s", 0.0))
  intro_audio_path = (
    ROOT / "assets" / "audio" / Path(intro["audio"]).name
    if intro.get("audio")
    else None
  )
  intro_frames = (
    load_frames(video_dir / Path(intro["video"]).name)
    if intro.get("video")
    else []
  )
  face_videos = {
    key: load_frames(video_dir / f"{key}.mp4")
    for key in ("rock", "scissors", "paper")
  }
  game = FaceRockPaperScissors(
    RpsGameConfig(
      rounds=rounds,
      announcement_duration_s=float(
        config_raw["announcement_duration_s"]
      ),
      result_hold_s=float(config_raw["result_hold_s"]),
      outcomes=tuple(config_raw["outcomes"]),
    ),
    seed=random_seed,
  )
  background = stage_background(args.width, args.height)
  tick = game.start(0.0)
  now_s = 0.0
  total_frames = int(
    round(
      (
        intro_duration_s
        + rounds
        * (
          game.config.announcement_duration_s
          + game.config.result_hold_s
        )
      )
      * args.fps
    )
  )
  audio_tracks: list[tuple[Path, float, float]] = []
  round_audio_starts_s: list[float] = []
  if intro_audio_path is not None:
    audio_tracks.append((intro_audio_path, 0.0, 1.15))
  preview_outcomes: list[np.ndarray] = []
  preview_announcement: np.ndarray | None = None
  current_frames: list[np.ndarray] = intro_frames
  if not current_frames:
    current_frames = [np.zeros((480, 800, 3), dtype=np.uint8)]
  current_start_s = 0.0
  current_key = "intro"

  def activate(event) -> None:
    nonlocal current_frames, current_start_s, current_key
    if event.kind == "announce":
      # Keep the previous outcome (or the black intro on round one).
      start_s = intro_duration_s + event.time_s
      round_audio_starts_s.append(start_s)
      audio_tracks.append((audio_path, start_s, 1.2))
    elif event.kind == "reveal":
      current_key = event.face_key
      current_frames = face_videos[current_key]
      current_start_s = intro_duration_s + event.time_s
      demo_outcomes.append(event.outcome)

  for event in tick.events:
    activate(event)

  output_dir = args.output
  output_dir.parent.mkdir(parents=True, exist_ok=True)
  with tempfile.TemporaryDirectory(prefix="q1_face_rps_") as tmp:
    silent_path = Path(tmp) / "silent.mp4"
    writer = imageio.get_writer(
      silent_path,
      fps=args.fps,
      codec="libx264",
      quality=8,
      macro_block_size=1,
    )
    try:
      for frame_index in range(total_frames):
        now_s = frame_index / args.fps
        if now_s < intro_duration_s:
          local = min(
            int(round(now_s * args.fps)),
            len(intro_frames) - 1,
          )
          raw_face = intro_frames[local]
        else:
          game_now_s = now_s - intro_duration_s
          tick = game.tick(game_now_s)
          for event in tick.events:
            activate(event)
          local = int(round((now_s - current_start_s) * args.fps))
          local = min(max(local, 0), len(current_frames) - 1)
          raw_face = current_frames[local]
        frame = compose_stage(raw_face, background)
        writer.append_data(frame)
        game_now_s = now_s - intro_duration_s
        if (
          preview_announcement is None
          and game_now_s >= game.config.announcement_duration_s * 0.5
          and game_now_s < game.config.announcement_duration_s
        ):
          preview_announcement = raw_face.copy()
        if current_key in ("rock", "scissors", "paper") and local == len(
          current_frames
        ) // 2:
          preview_outcomes.append(raw_face.copy())
    finally:
      writer.close()

    duration_s = total_frames / args.fps
    mix_audio(
      silent_path,
      output_dir,
      audio_tracks,
      duration_s,
    )

  if preview_announcement is None:
    raise RuntimeError("Announcement preview frame was not captured")
  save_preview(preview_announcement, preview_outcomes[:3], args.preview)
  manifest = {
    "task": "q1_face_only_shitoujiandaobu",
    "video": str(output_dir),
    "duration_s": total_frames / args.fps,
    "rounds": rounds,
    "random_seed": random_seed,
    "intro_duration_s": intro_duration_s,
    "intro_audio": str(intro_audio_path) if intro_audio_path else None,
    "audio": str(audio_path),
    "audio_starts_s": [track[1] for track in audio_tracks],
    "round_audio_starts_s": round_audio_starts_s,
    "demo_outcomes": demo_outcomes,
    "face_videos": {
      key: str(video_dir / f"{key}.mp4")
      for key in ("rock", "scissors", "paper")
    },
  }
  output_dir.with_suffix(".json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False),
    encoding="utf-8",
  )
  print(f"[INFO] Demo video: {output_dir}")
  print(f"[INFO] Preview: {args.preview}")


if __name__ == "__main__":
  main()
