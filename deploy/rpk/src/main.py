#!/usr/bin/env python3
"""Q1 face-only rock-paper-scissors RPK runtime."""

from __future__ import annotations

import json
from pathlib import Path
import time

from rps_game import (
  FaceRockPaperScissors,
  RpsEvent,
  RpsGameConfig,
)


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PACKAGE_ROOT / "config" / "game.json"


def load_config() -> dict:
  return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def show_face(path: Path, *, loop_count: int) -> None:
  """Display an MP4 on the Q1 face using the runtime's injected robot object."""
  absolute = str(path.resolve())
  errors: list[str] = []

  attempts = (
    lambda: robot.play_emotion(
      type="file",
      emotion_ids=[],
      file_paths=[absolute],
      priority=20,
      loop_count=loop_count,
    ),
    lambda: robot.play_emotion(
      emotion_ids=[],
      file_paths=[absolute],
      type="file",
      priority=20,
      loop_count=loop_count,
    ),
  )
  for call in attempts:
    try:
      result = call()
    except (AttributeError, TypeError) as error:
      errors.append(str(error))
      continue
    if result is False:
      errors.append("robot.play_emotion returned False")
      continue
    return

  if hasattr(robot, "play_video"):
    try:
      if robot.play_video(absolute, loop_count=loop_count) is not False:
        return
    except TypeError:
      try:
        if robot.play_video(absolute) is not False:
          return
      except Exception as error:  # noqa: BLE001
        errors.append(str(error))
    except Exception as error:  # noqa: BLE001
      errors.append(str(error))

  raise RuntimeError(
    "Q1 RPK runtime cannot play a custom face video with the available "
    f"robot APIs for {absolute}: {errors}"
  )


def play_audio(path: Path) -> None:
  absolute = str(path.resolve())
  result = robot.play_audio_file(absolute)
  if result is False:
    raise RuntimeError(f"robot.play_audio_file rejected {absolute}")


def handle_event(
  event: RpsEvent,
  config: dict,
) -> None:
  face_path = PACKAGE_ROOT / config["face_video_files"][event.face_key]
  show_face(
    face_path,
    loop_count=int(config["face_loop_counts"][event.face_key]),
  )
  if event.kind == "announce" and event.audio_key is not None:
    audio_path = PACKAGE_ROOT / config["audio_files"][event.audio_key]
    play_audio(audio_path)
  elif event.kind == "reveal":
    print(
      f"RPS_REVEAL round={event.round_index} "
      f"outcome={event.outcome} freeze_face=loop_forever",
      flush=True,
    )


def main() -> int:
  raw = load_config()
  config = RpsGameConfig(
    rounds=int(raw["rounds"]),
    announcement_duration_s=float(raw["announcement_duration_s"]),
    result_hold_s=float(raw["result_hold_s"]),
    outcomes=tuple(raw["outcomes"]),
  )
  game = FaceRockPaperScissors(config)
  control_period_s = 1.0 / float(raw.get("control_hz", 50))
  start_time = time.monotonic()
  tick = game.start(0.0)
  for event in tick.events:
    handle_event(event, raw)

  print("RPS_STARTED face_only=true", flush=True)
  while tick.state != "finished":
    time.sleep(control_period_s)
    now_s = time.monotonic() - start_time
    tick = game.tick(now_s)
    for event in tick.events:
      handle_event(event, raw)
  print("RPS_DONE final_face_remains_visible=true", flush=True)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
