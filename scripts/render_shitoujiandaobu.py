"""Render two Q1 robots playing a face-screen rock-paper-scissors game."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import tempfile
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "egl")
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

import imageio.v2 as imageio
import mujoco
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont

from mjlab.envs import ManagerBasedRlEnv
from mjlab.utils.torch import configure_torch_backends

from src.game.env import (
  Q1RpsEnv,
  OfflineFaceDisplay,
  make_rps_env_cfg,
)
from src.game.faces import save_physical_face_assets
from src.game.rules import (
  GESTURE_LABELS,
  random_rounds,
  resolve_outcome,
)


ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = ROOT / "assets" / "fonts" / "NotoSansSC-Bold.otf"
VOICE_PATH = ROOT / "assets" / "audio" / "shi_tou_jian_dao_bu.wav"
FACE_ASSET_DIR = ROOT / "assets" / "faces"

INTRO_DURATION = 0.80
ROUND_DURATION = 5.35
FINAL_DURATION = 2.20

VOICE_OFFSET = 0.20
CALL_ROCK = 0.20
CALL_SCISSORS = 0.95
CALL_PAPER = 1.72
THINKING_START = 2.06
REVEAL_START = 2.56
OUTCOME_START = 3.16
RESET_START = 4.95


@dataclass(frozen=True)
class RoundInfo:
  index: int
  gesture_a: str
  gesture_b: str
  winner: str
  outcome_a: str
  outcome_b: str


def parse_args() -> argparse.Namespace:
  parser = argparse.ArgumentParser(
    description=(
      "Render two Q1 robots playing face-screen rock-paper-scissors."
    )
  )
  parser.add_argument(
    "--output",
    type=Path,
    default=ROOT
    / "media"
    / "videos"
    / "q1_shitoujiandaobu_demo.mp4",
  )
  parser.add_argument(
    "--preview-output",
    type=Path,
    default=ROOT / "docs" / "images" / "q1_shitoujiandaobu_preview.jpg",
  )
  parser.add_argument(
    "--manifest",
    type=Path,
    default=ROOT / "media" / "videos" / "manifest.json",
  )
  parser.add_argument("--rounds", type=int, default=3)
  parser.add_argument(
    "--seed",
    type=int,
    default=2000,
    help="Seed for the reproducible random gesture order.",
  )
  parser.add_argument("--fps", type=int, default=50)
  parser.add_argument("--width", type=int, default=1280)
  parser.add_argument("--height", type=int, default=720)
  parser.add_argument("--camera-distance", type=float, default=1.68)
  parser.add_argument("--camera-elevation", type=float, default=-3.0)
  parser.add_argument("--camera-azimuth", type=float, default=180.0)
  parser.add_argument("--camera-fov", type=float, default=34.0)
  return parser.parse_args()


def _font(size: int) -> ImageFont.FreeTypeFont:
  return ImageFont.truetype(str(FONT_PATH), max(int(size), 8))


def _make_background(width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
  y, x = np.mgrid[0:height, 0:width].astype(np.float32)
  x /= max(width - 1, 1)
  y /= max(height - 1, 1)
  top = np.asarray([0.018, 0.040, 0.085], dtype=np.float32)
  bottom = np.asarray([0.004, 0.009, 0.020], dtype=np.float32)
  bg = top * (1.0 - y[..., None]) + bottom * y[..., None]
  for cx, cy, sx, sy, color in (
    (0.50, 0.38, 0.34, 0.28, [0.020, 0.090, 0.170]),
    (0.12, 0.72, 0.27, 0.25, [0.085, 0.025, 0.010]),
    (0.88, 0.40, 0.27, 0.24, [0.018, 0.030, 0.085]),
  ):
    glow = np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))
    bg += glow[..., None] * np.asarray(color, dtype=np.float32)
  bg = np.clip(bg, 0.0, 1.0)
  radius = ((x - 0.5) / 0.72) ** 2 + ((y - 0.5) / 0.72) ** 2
  vignette = np.clip(1.0 - 0.38 * radius, 0.50, 1.0)
  return bg, vignette[..., None].astype(np.float32)


def _style_frame(
  frame: np.ndarray,
  background: np.ndarray,
  vignette: np.ndarray,
) -> np.ndarray:
  frame_f = frame.astype(np.float32) / 255.0
  out = 1.0 - (1.0 - frame_f) * (1.0 - background)
  out *= vignette
  return (np.clip(out, 0.0, 1.0) * 255.0).astype(np.uint8)


def _prepare_offline_renderer(
  offline,
  args: argparse.Namespace,
) -> None:
  model = offline._model
  for geom_id in range(model.ngeom):
    if model.geom_type[geom_id] == mujoco.mjtGeom.mjGEOM_PLANE:
      model.geom_matid[geom_id] = -1
      model.geom_rgba[geom_id] = (0.006, 0.010, 0.020, 1.0)
  model.vis.rgba.haze[:] = (0.0, 0.0, 0.0, 1.0)
  model.vis.global_.fovy = args.camera_fov
  model.vis.global_.offwidth = args.width
  model.vis.global_.offheight = args.height
  offline._cam.lookat[:] = (0.0, 0.0, 0.55)
  offline._cam.distance = args.camera_distance
  offline._cam.elevation = args.camera_elevation
  offline._cam.azimuth = args.camera_azimuth


class FaceSwitcher:
  """Update only the visible face geometry when the game state changes."""

  def __init__(self, display: OfflineFaceDisplay) -> None:
    self.display = display
    self._active: dict[str, tuple[str, str | None]] = {}

  def set(
    self,
    prefix: str,
    state: str,
    *,
    gesture: str | None = None,
  ) -> None:
    key = (state, gesture)
    if self._active.get(prefix) == key:
      return
    self.display.set(prefix, state, gesture=gesture)
    self._active[prefix] = key


def _scores_for_rounds(
  rounds: list[RoundInfo],
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
  before: list[tuple[int, int]] = []
  after: list[tuple[int, int]] = []
  score_a = 0
  score_b = 0
  for info in rounds:
    before.append((score_a, score_b))
    if info.winner == "a":
      score_a += 1
    elif info.winner == "b":
      score_b += 1
    after.append((score_a, score_b))
  return before, after


def _overall_faces(score_a: int, score_b: int) -> tuple[str, str]:
  if score_a > score_b:
    return "win", "lose"
  if score_b > score_a:
    return "lose", "win"
  return "draw", "draw"


def _phase_state(
  local_t: float,
  info: RoundInfo,
  *,
  reveal: bool = True,
) -> tuple[str, str, str | None, str | None]:
  """Return face states and optional gesture evidence for each robot."""
  if local_t < CALL_ROCK:
    return "ready", "ready", None, None
  if local_t < CALL_SCISSORS:
    return "rock", "rock", None, None
  if local_t < CALL_PAPER:
    return "scissors", "scissors", None, None
  if local_t < THINKING_START:
    return "paper", "paper", None, None
  if local_t < REVEAL_START:
    return "thinking", "thinking", None, None
  if local_t < OUTCOME_START or not reveal:
    return info.gesture_a, info.gesture_b, None, None
  if local_t < RESET_START:
    return (
      info.outcome_a,
      info.outcome_b,
      info.gesture_a,
      info.gesture_b,
    )
  return "ready", "ready", None, None


def _status_for_time(
  t: float,
  *,
  rounds: list[RoundInfo],
  score_before: list[tuple[int, int]],
  score_after: list[tuple[int, int]],
) -> dict[str, object]:
  intro_end = INTRO_DURATION
  game_end = intro_end + len(rounds) * ROUND_DURATION
  if t < intro_end:
    return {
      "type": "intro",
      "state_a": "ready",
      "state_b": "ready",
      "gesture_a": None,
      "gesture_b": None,
      "title": "准备开始",
      "detail": "两台 Q1 将通过脸部显示屏随机出招",
      "score": (0, 0),
      "round_index": None,
    }
  if t >= game_end:
    score_a, score_b = score_after[-1]
    state_a, state_b = _overall_faces(score_a, score_b)
    if score_a > score_b:
      title = "最终冠军：Q1-A"
    elif score_b > score_a:
      title = "最终冠军：Q1-B"
    else:
      title = "双方平局"
    return {
      "type": "final",
      "state_a": state_a,
      "state_b": state_b,
      "gesture_a": None,
      "gesture_b": None,
      "title": title,
      "detail": f"最终比分  Q1-A {score_a} : {score_b} Q1-B",
      "score": (score_a, score_b),
      "round_index": None,
    }

  round_index = int((t - intro_end) // ROUND_DURATION)
  local_t = (t - intro_end) - round_index * ROUND_DURATION
  info = rounds[round_index]
  state_a, state_b, gesture_a, gesture_b = _phase_state(local_t, info)
  label_a = GESTURE_LABELS[info.gesture_a]
  label_b = GESTURE_LABELS[info.gesture_b]
  if local_t < CALL_ROCK:
    title = "准备"
    detail = "听语音口令，看脸部显示屏"
    score = score_before[round_index]
  elif local_t < CALL_SCISSORS:
    title = "石头"
    detail = "语音口令：石头"
    score = score_before[round_index]
  elif local_t < CALL_PAPER:
    title = "剪刀"
    detail = "语音口令：剪刀"
    score = score_before[round_index]
  elif local_t < THINKING_START:
    title = "布"
    detail = "语音口令：布"
    score = score_before[round_index]
  elif local_t < REVEAL_START:
    title = "随机出招"
    detail = "双方表情屏正在随机选择..."
    score = score_before[round_index]
  elif local_t < OUTCOME_START:
    title = "结果揭晓"
    detail = f"Q1-A：{label_a}    VS    Q1-B：{label_b}"
    score = score_before[round_index]
  elif local_t < RESET_START:
    if info.winner == "a":
      title = "Q1-A 获胜"
    elif info.winner == "b":
      title = "Q1-B 获胜"
    else:
      title = "本局平局"
    detail = f"Q1-A：{label_a}    VS    Q1-B：{label_b}"
    score = score_after[round_index]
  else:
    title = "准备下一局" if round_index + 1 < len(rounds) else "本局结束"
    detail = ""
    score = score_after[round_index]
  return {
    "type": "round",
    "state_a": state_a,
    "state_b": state_b,
    "gesture_a": gesture_a,
    "gesture_b": gesture_b,
    "title": title,
    "detail": detail,
    "score": score,
    "round_index": round_index,
  }


def _draw_ui(
  frame: np.ndarray,
  status: dict[str, object],
  *,
  rounds_count: int,
) -> np.ndarray:
  height, width = frame.shape[:2]
  image = Image.fromarray(frame).convert("RGBA")
  overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  scale = width / 1280.0
  title_font = _font(28 * scale)
  small_font = _font(16 * scale)
  round_font = _font(20 * scale)
  result_font = _font(30 * scale)
  detail_font = _font(19 * scale)

  # Title badge.
  badge = (28 * scale, 24 * scale, 388 * scale, 88 * scale)
  draw.rounded_rectangle(
    badge,
    radius=int(18 * scale),
    fill=(5, 13, 29, 205),
    outline=(67, 185, 245, 185),
    width=max(int(2 * scale), 1),
  )
  draw.text(
    (48 * scale, 31 * scale),
    "Q1 · 石头剪刀布",
    font=_font(26 * scale),
    fill=(238, 248, 255, 255),
  )
  draw.text(
    (50 * scale, 67 * scale),
    "FACE DISPLAY GAME",
    font=small_font,
    fill=(89, 202, 248, 230),
  )

  # Round badge.
  if status["round_index"] is not None:
    round_text = f"ROUND {int(status['round_index']) + 1} / {rounds_count}"
  else:
    round_text = "FINAL" if status["type"] == "final" else "READY"
  box = draw.textbbox((0, 0), round_text, font=round_font)
  text_w = box[2] - box[0]
  rx = width - 32 * scale - text_w - 34 * scale
  draw.rounded_rectangle(
    (rx, 26 * scale, width - 28 * scale, 72 * scale),
    radius=int(16 * scale),
    fill=(5, 13, 29, 205),
    outline=(98, 116, 158, 170),
    width=max(int(2 * scale), 1),
  )
  draw.text(
    (rx + 17 * scale, 35 * scale),
    round_text,
    font=round_font,
    fill=(224, 238, 250, 255),
  )

  # Bottom result panel.
  panel_w = 720 * scale
  panel_h = 98 * scale
  px = (width - panel_w) / 2.0
  py = height - panel_h - 24 * scale
  draw.rounded_rectangle(
    (px, py, px + panel_w, py + panel_h),
    radius=int(22 * scale),
    fill=(4, 11, 25, 220),
    outline=(79, 190, 245, 175),
    width=max(int(2 * scale), 1),
  )
  title = str(status["title"])
  detail = str(status["detail"])
  box = draw.textbbox((0, 0), title, font=result_font)
  draw.text(
    (width / 2.0 - (box[2] - box[0]) / 2.0, py + 12 * scale),
    title,
    font=result_font,
    fill=(242, 250, 255, 255),
  )
  if detail:
    box = draw.textbbox((0, 0), detail, font=detail_font)
    draw.text(
      (width / 2.0 - (box[2] - box[0]) / 2.0, py + 55 * scale),
      detail,
      font=detail_font,
      fill=(132, 208, 242, 240),
    )

  score_a, score_b = status["score"]
  score_rect = (
    width / 2.0 - 95 * scale,
    92 * scale,
    width / 2.0 + 95 * scale,
    142 * scale,
  )
  draw.rounded_rectangle(
    score_rect,
    radius=int(16 * scale),
    fill=(5, 13, 29, 195),
    outline=(116, 135, 176, 135),
    width=max(int(2 * scale), 1),
  )
  score_text = f"A  {score_a} : {score_b}  B"
  box = draw.textbbox((0, 0), score_text, font=round_font)
  draw.text(
    (width / 2.0 - (box[2] - box[0]) / 2.0, 104 * scale),
    score_text,
    font=round_font,
    fill=(235, 244, 252, 255),
  )

  merged = Image.alpha_composite(image, overlay).convert("RGB")
  return np.asarray(merged)


def _save_preview(frames: list[np.ndarray], output: Path) -> None:
  if len(frames) < 4:
    raise RuntimeError(f"Expected four preview frames, got {len(frames)}")
  tile_w, tile_h = 640, 360
  sheet = Image.new("RGB", (tile_w * 2, tile_h * 2), (3, 6, 11))
  for index, frame in enumerate(frames[:4]):
    image = Image.fromarray(frame).resize(
      (tile_w, tile_h),
      Image.Resampling.LANCZOS,
    )
    sheet.paste(image, ((index % 2) * tile_w, (index // 2) * tile_h))
  output.parent.mkdir(parents=True, exist_ok=True)
  sheet.save(output, quality=94)


def _read_wav(path: Path) -> tuple[int, np.ndarray]:
  with wave.open(str(path), "rb") as handle:
    if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
      raise ValueError(f"Expected mono 16-bit WAV: {path}")
    sample_rate = handle.getframerate()
    samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16)
  return sample_rate, samples.copy()


def _write_audio_track(
  path: Path,
  voice_path: Path,
  offsets: list[float],
  duration: float,
) -> None:
  sample_rate, voice = _read_wav(voice_path)
  total_samples = int(math.ceil(duration * sample_rate))
  track = np.zeros(total_samples, dtype=np.float32)
  for offset in offsets:
    start = int(round(offset * sample_rate))
    end = min(start + len(voice), total_samples)
    if end > start:
      track[start:end] += voice[: end - start].astype(np.float32)
  track = np.clip(track, -32768.0, 32767.0).astype(np.int16)
  with wave.open(str(path), "wb") as handle:
    handle.setnchannels(1)
    handle.setsampwidth(2)
    handle.setframerate(sample_rate)
    handle.writeframes(track.tobytes())


def _mux_audio(
  silent_video: Path,
  audio_path: Path,
  output: Path,
) -> None:
  try:
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
  except Exception:
    ffmpeg = "ffmpeg"
  command = [
    ffmpeg,
    "-y",
    "-hide_banner",
    "-loglevel",
    "error",
    "-i",
    str(silent_video),
    "-i",
    str(audio_path),
    "-c:v",
    "copy",
    "-c:a",
    "aac",
    "-b:a",
    "192k",
    "-shortest",
    str(output),
  ]
  result = subprocess.run(
    command,
    check=False,
    capture_output=True,
    text=True,
  )
  if result.returncode != 0:
    raise RuntimeError(
      f"ffmpeg audio mux failed:\n{result.stderr}"
    )


def _portable_path(path: Path) -> str:
  try:
    return str(path.relative_to(ROOT))
  except ValueError:
    return str(path)


def main() -> None:
  args = parse_args()
  if abs(args.fps - 50.0) > 1e-6:
    raise ValueError("--fps must be 50")
  if args.rounds <= 0:
    raise ValueError("--rounds must be positive")
  configure_torch_backends()
  torch.manual_seed(args.seed)
  if torch.cuda.is_available():
    torch.cuda.manual_seed_all(args.seed)

  output = args.output.expanduser().resolve()
  preview_output = args.preview_output.expanduser().resolve()
  manifest_path = args.manifest.expanduser().resolve()
  output.parent.mkdir(parents=True, exist_ok=True)
  manifest_path.parent.mkdir(parents=True, exist_ok=True)
  save_physical_face_assets(FACE_ASSET_DIR)

  selections = random_rounds(args.rounds, args.seed)
  rounds: list[RoundInfo] = []
  for index, (gesture_a, gesture_b) in enumerate(selections):
    winner, outcome_a, outcome_b = resolve_outcome(gesture_a, gesture_b)
    rounds.append(
      RoundInfo(
        index=index,
        gesture_a=gesture_a,
        gesture_b=gesture_b,
        winner=winner,
        outcome_a=outcome_a,
        outcome_b=outcome_b,
      )
    )
  score_before, score_after = _scores_for_rounds(rounds)

  total_duration = (
    INTRO_DURATION
    + args.rounds * ROUND_DURATION
    + FINAL_DURATION
  )
  total_frames = int(round(total_duration * args.fps))

  env_cfg = make_rps_env_cfg(width=args.width, height=args.height)
  env_cfg.viewer.distance = args.camera_distance
  env_cfg.viewer.elevation = args.camera_elevation
  env_cfg.viewer.azimuth = args.camera_azimuth
  env_cfg.viewer.fovy = args.camera_fov
  raw_env = ManagerBasedRlEnv(
    cfg=env_cfg,
    device="cuda:0",
    render_mode="rgb_array",
  )
  env = Q1RpsEnv(raw_env)
  offline = raw_env._offline_renderer
  assert offline is not None
  _prepare_offline_renderer(offline, args)
  face_display = OfflineFaceDisplay(offline._model)
  face_switcher = FaceSwitcher(face_display)
  background, vignette = _make_background(args.width, args.height)
  # This skill intentionally animates only the face displays. Keep the Q1
  # standing pose fixed at HOME so the body stays perfectly still.
  env.reset()

  def render_frame() -> np.ndarray:
    offline.update(raw_env.sim.data, debug_vis_callback=None)
    offline._renderer.scene.flags[
      mujoco.mjtRndFlag.mjRND_SKYBOX
    ] = 0
    offline._renderer.scene.flags[
      mujoco.mjtRndFlag.mjRND_FOG
    ] = 0
    raw = offline.render()
    return _style_frame(raw, background, vignette)

  voice_offsets = [
    INTRO_DURATION + index * ROUND_DURATION + VOICE_OFFSET
    for index in range(args.rounds)
  ]
  preview_times = [
    INTRO_DURATION + 1.10,
    INTRO_DURATION + 2.78,
    INTRO_DURATION + ROUND_DURATION + 3.42,
    INTRO_DURATION + args.rounds * ROUND_DURATION + 0.85,
  ]
  preview_frames_by_index = {
    min(total_frames - 1, max(0, int(round(time * args.fps)))): time
    for time in preview_times
  }
  preview_frames: list[np.ndarray] = []
  rendered = 0

  with tempfile.TemporaryDirectory(prefix="q1_rps_") as tmp_dir:
    tmp = Path(tmp_dir)
    silent_video = tmp / "silent.mp4"
    audio_track = tmp / "voice_track.wav"
    _write_audio_track(
      audio_track,
      VOICE_PATH,
      voice_offsets,
      total_duration,
    )
    writer = imageio.get_writer(
      silent_video,
      fps=args.fps,
      codec="libx264",
      quality=8,
      macro_block_size=1,
    )
    try:
      for frame_index in range(total_frames):
        t = frame_index / args.fps
        status = _status_for_time(
          t,
          rounds=rounds,
          score_before=score_before,
          score_after=score_after,
        )
        face_switcher.set(
          "a",
          str(status["state_a"]),
          gesture=status["gesture_a"],
        )
        face_switcher.set(
          "b",
          str(status["state_b"]),
          gesture=status["gesture_b"],
        )
        frame = render_frame()
        frame = _draw_ui(
          frame,
          status,
          rounds_count=args.rounds,
        )
        writer.append_data(frame)
        rendered += 1
        if frame_index in preview_frames_by_index:
          preview_frames.append(frame.copy())
    finally:
      writer.close()
      env.close()

    _mux_audio(silent_video, audio_track, output)

  _save_preview(preview_frames, preview_output)
  manifest = {
    "skill": "q1-face-rock-paper-scissors",
    "description": (
      "Two Q1 robots stand stably while random rock-paper-scissors choices "
      "are presented only on their face displays."
    ),
    "seed": args.seed,
    "rounds": [asdict(info) for info in rounds],
    "score": {
      "q1_a": score_after[-1][0],
      "q1_b": score_after[-1][1],
    },
    "voice": str(VOICE_PATH.relative_to(ROOT)),
    "voice_offsets_s": voice_offsets,
    "face_assets": [
      "ready.png",
      "rock.png",
      "scissors.png",
      "paper.png",
      "thinking.png",
      "win.png",
      "lose.png",
      "draw.png",
    ],
    "video": {
      "path": _portable_path(output),
      "duration_s": total_duration,
      "frames": rendered,
      "fps": args.fps,
      "width": args.width,
      "height": args.height,
      "audio": "Chinese Xiaoxiao voice; no background music",
    },
    "robot_body": {
      "control": "fixed 22-DoF HOME standing pose",
      "reason": "This skill intentionally uses only the face displays.",
    },
  }
  manifest_path.write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
  )
  print(f"[INFO] Video: {output}", flush=True)
  print(f"[INFO] Preview: {preview_output}", flush=True)
  print(f"[INFO] Manifest: {manifest_path}", flush=True)
  print(
    f"[INFO] Rendered {rendered} frames ({total_duration:.2f}s), "
    f"final_score="
    f"{score_after[-1][0]}:{score_after[-1][1]}",
    flush=True,
  )


if __name__ == "__main__":
  main()
