#!/usr/bin/env python3
"""Q1 face-only rock-paper-scissors RPK runtime."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time
from urllib import error
from urllib import request

_ENTRY_DIR = Path(__file__).resolve().parent
if str(_ENTRY_DIR) not in sys.path:
  sys.path.insert(0, str(_ENTRY_DIR))

from rps_game import (
  FaceRockPaperScissors,
  RpsEvent,
  RpsGameConfig,
)


PACKAGE_ROOT = _ENTRY_DIR.parent if _ENTRY_DIR.name == "src" else _ENTRY_DIR
CONFIG_PATH = PACKAGE_ROOT / "config" / "game.json"
BRIDGE_URL = os.environ.get(
  "Q1_FACE_AUDIO_BRIDGE_URL",
  "http://127.0.0.1:58122",
)


def load_config() -> dict:
  return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def bridge_post(path: str, payload: dict) -> dict:
  data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
  req = request.Request(
    BRIDGE_URL + path,
    data=data,
    headers={"Content-Type": "application/json"},
    method="POST",
  )
  try:
    with request.urlopen(req, timeout=8.0) as response:
      result = json.loads(response.read().decode("utf-8"))
  except (error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
    raise RuntimeError(f"ROS2 bridge unavailable at {BRIDGE_URL}: {exc}") from exc
  if not isinstance(result, dict) or not result.get("ok"):
    raise RuntimeError(f"ROS2 bridge rejected request: {result!r}")
  return result


def show_face(path: Path, *, loop_count: int) -> None:
  """Display an MP4 on the Q1 face using the runtime's injected robot object."""
  absolute = str(path.resolve())
  errors: list[str] = []

  attempts = (
    lambda: robot.play_emotion(
      emotion_ids=[],
      file_paths=[absolute],
      priority=20,
      loop_count=loop_count,
      play_type="file",
    ),
    lambda: robot.play_emotion(
      emotion_ids=[],
      file_paths=[absolute],
      priority=20,
      loop_count=loop_count,
      type="file",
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

  try:
    bridge_post(
      "/v1/face",
      {
        "path": absolute,
        "loop_count": loop_count,
        "priority": 20,
      },
    )
    return
  except RuntimeError as bridge_error:
    errors.append(str(bridge_error))

  raise RuntimeError(
    "Q1 RPK runtime cannot play a custom face video and the ROS2 fallback "
    f"bridge failed for {absolute}: {errors}"
  )


def play_audio(path: Path) -> None:
  absolute = str(path.resolve())
  errors: list[str] = []
  try:
    result = robot.play_audio_file(absolute)
    if result is not False:
      return
    errors.append("robot.play_audio_file returned False")
  except (AttributeError, TypeError) as exc:
    errors.append(str(exc))
  try:
    bridge_post(
      "/v1/audio",
      {"path": absolute, "priority": 60},
    )
  except RuntimeError as bridge_error:
    errors.append(str(bridge_error))
    raise RuntimeError(
      f"Unable to play audio {absolute}: {errors}"
    ) from bridge_error


def handle_event(
  event: RpsEvent,
  config: dict,
) -> None:
  if event.kind == "announce":
    # Keep the previous outcome (or the black intro on round one) on screen.
    if event.audio_key is None:
      raise RuntimeError("Announcement event is missing its audio key")
    audio_path = PACKAGE_ROOT / config["audio_files"][event.audio_key]
    play_audio(audio_path)
    print(
      f"RPS_ANNOUNCE round={event.round_index} "
      "keep_previous_face=true",
      flush=True,
    )
  elif event.kind == "reveal":
    face_path = PACKAGE_ROOT / config["face_video_files"][event.face_key]
    show_face(
      face_path,
      loop_count=int(config["face_loop_counts"][event.face_key]),
    )
    print(
      f"RPS_REVEAL round={event.round_index} "
      f"outcome={event.outcome} freeze_face=loop_forever",
      flush=True,
    )


def play_intro(config: dict) -> None:
  intro = config.get("intro")
  if not intro:
    return
  show_face(
    PACKAGE_ROOT / intro["video"],
    loop_count=0,
  )
  play_audio(PACKAGE_ROOT / intro["audio"])
  time.sleep(float(intro["duration_s"]))
  print("RPS_INTRO_DONE", flush=True)


def main() -> int:
  raw = load_config()
  config = RpsGameConfig(
    rounds=int(raw["rounds"]),
    announcement_duration_s=float(raw["announcement_duration_s"]),
    result_hold_s=float(raw["result_hold_s"]),
    outcomes=tuple(raw["outcomes"]),
  )
  play_intro(raw)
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
  main()
