"""Generate crisp face-screen artwork for simulation and the real Q1 display."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.game.rules import GESTURE_LABELS


ROOT = Path(__file__).resolve().parents[2]
FONT_PATH = ROOT / "assets" / "fonts" / "NotoSansSC-Bold.otf"

STATE_COLORS: dict[str, tuple[int, int, int]] = {
  "ready": (74, 205, 255),
  "rock": (74, 205, 255),
  "scissors": (255, 191, 72),
  "paper": (80, 230, 154),
  "thinking": (174, 146, 255),
  "win": (255, 214, 84),
  "lose": (255, 92, 134),
  "draw": (188, 154, 255),
}

STATE_LABELS: dict[str, str] = {
  "ready": "准备",
  "rock": "石头",
  "scissors": "剪刀",
  "paper": "布",
  "thinking": "随机",
  "win": "胜利",
  "lose": "失败",
  "draw": "平局",
}

OUTCOME_BADGES: dict[str, str] = {
  "win": "胜",
  "lose": "负",
  "draw": "平",
}


def _font(size: int) -> ImageFont.FreeTypeFont:
  return ImageFont.truetype(str(FONT_PATH), max(int(size), 8))


def _background(width: int, height: int, accent: tuple[int, int, int]) -> Image.Image:
  y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
  x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
  base = np.zeros((height, width, 3), dtype=np.float32)
  base[:] = (4.0 / 255.0, 10.0 / 255.0, 22.0 / 255.0)
  accent_array = np.asarray(accent, dtype=np.float32) / 255.0
  glow = np.exp(
    -(
      ((x - 0.5) / 0.56) ** 2
      + ((y - 0.46) / 0.50) ** 2
    )
  )
  base += glow[..., None] * accent_array[None, None, :] * 0.16
  base[:, :, 2] += (1.0 - y) * 0.045
  pixels = np.clip(base * 255.0, 0.0, 255.0).astype(np.uint8)
  return Image.fromarray(pixels, mode="RGB")


def _rounded_line(
  draw: ImageDraw.ImageDraw,
  points: list[tuple[float, float]],
  fill: tuple[int, int, int],
  width: int,
) -> None:
  draw.line(points, fill=fill, width=width, joint="curve")
  radius = max(width // 2, 1)
  for x, y in points:
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)


def _draw_fist(
  draw: ImageDraw.ImageDraw,
  center: tuple[float, float],
  scale: float,
  color: tuple[int, int, int],
) -> None:
  cx, cy = center
  left = cx - 48 * scale
  top = cy - 38 * scale
  right = cx + 48 * scale
  bottom = cy + 46 * scale
  draw.rounded_rectangle(
    (left, top, right, bottom),
    radius=int(22 * scale),
    fill=color,
  )
  for offset in (-20, 0, 20):
    x = cx + offset * scale
    draw.line(
      (x, top + 5 * scale, x, top + 25 * scale),
      fill=(7, 15, 31),
      width=max(int(4 * scale), 2),
    )
  draw.rounded_rectangle(
    (
      cx - 57 * scale,
      cy - 8 * scale,
      cx - 34 * scale,
      cy + 28 * scale,
    ),
    radius=int(11 * scale),
    fill=color,
  )
  draw.arc(
    (
      cx - 27 * scale,
      cy + 6 * scale,
      cx + 34 * scale,
      cy + 39 * scale,
    ),
    start=18,
    end=162,
    fill=(7, 15, 31),
    width=max(int(4 * scale), 2),
  )


def _draw_scissors(
  draw: ImageDraw.ImageDraw,
  center: tuple[float, float],
  scale: float,
  color: tuple[int, int, int],
) -> None:
  cx, cy = center
  blade_width = max(int(10 * scale), 4)
  _rounded_line(
    draw,
    [
      (cx - 12 * scale, cy - 48 * scale),
      (cx + 32 * scale, cy + 14 * scale),
    ],
    color,
    blade_width,
  )
  _rounded_line(
    draw,
    [
      (cx + 12 * scale, cy - 48 * scale),
      (cx - 32 * scale, cy + 14 * scale),
    ],
    color,
    blade_width,
  )
  ring_width = max(int(7 * scale), 3)
  for side in (-1, 1):
    rx = cx + side * 27 * scale
    ry = cy + 32 * scale
    draw.ellipse(
      (
        rx - 18 * scale,
        ry - 18 * scale,
        rx + 18 * scale,
        ry + 18 * scale,
      ),
      outline=color,
      width=ring_width,
    )


def _draw_paper(
  draw: ImageDraw.ImageDraw,
  center: tuple[float, float],
  scale: float,
  color: tuple[int, int, int],
) -> None:
  cx, cy = center
  draw.rounded_rectangle(
    (
      cx - 35 * scale,
      cy - 12 * scale,
      cx + 35 * scale,
      cy + 48 * scale,
    ),
    radius=int(14 * scale),
    fill=color,
  )
  for index, offset in enumerate((-27, -9, 9, 27)):
    height = (66, 78, 74, 60)[index] * scale
    draw.rounded_rectangle(
      (
        cx + offset * scale - 7 * scale,
        cy - height,
        cx + offset * scale + 7 * scale,
        cy + 4 * scale,
      ),
      radius=int(7 * scale),
      fill=color,
    )
  _rounded_line(
    draw,
    [
      (cx - 33 * scale, cy + 4 * scale),
      (cx - 49 * scale, cy + 27 * scale),
    ],
    color,
    max(int(14 * scale), 4),
  )


def _draw_gesture_icon(
  draw: ImageDraw.ImageDraw,
  gesture: str,
  center: tuple[float, float],
  scale: float,
  color: tuple[int, int, int],
) -> None:
  if gesture == "rock":
    _draw_fist(draw, center, scale, color)
  elif gesture == "scissors":
    _draw_scissors(draw, center, scale, color)
  elif gesture == "paper":
    _draw_paper(draw, center, scale, color)
  else:
    raise ValueError(f"Unknown gesture icon: {gesture}")


def _draw_ready_face(
  draw: ImageDraw.ImageDraw,
  width: int,
  height: int,
  color: tuple[int, int, int],
) -> None:
  scale = min(width / 400.0, height / 240.0)
  eye_y = height * 0.36
  eye_dx = 55 * scale
  eye_r = 16 * scale
  for cx in (width / 2 - eye_dx, width / 2 + eye_dx):
    draw.ellipse(
      (cx - eye_r, eye_y - eye_r, cx + eye_r, eye_y + eye_r),
      fill=color,
    )
    glint = max(eye_r * 0.32, 1.0)
    draw.ellipse(
      (cx - glint, eye_y - glint - 2 * scale, cx + glint, eye_y + glint - 2 * scale),
      fill=(235, 251, 255),
    )
  draw.arc(
    (
      width / 2 - 44 * scale,
      height * 0.40,
      width / 2 + 44 * scale,
      height * 0.68,
    ),
    start=18,
    end=162,
    fill=color,
    width=max(int(7 * scale), 2),
  )
  label = STATE_LABELS["ready"]
  font = _font(42 * scale)
  box = draw.textbbox((0, 0), label, font=font)
  text_w = box[2] - box[0]
  draw.text(
    ((width - text_w) / 2, height * 0.73),
    label,
    font=font,
    fill=(235, 247, 255),
  )


def _draw_outcome_face(
  draw: ImageDraw.ImageDraw,
  width: int,
  height: int,
  state: str,
  color: tuple[int, int, int],
) -> None:
  scale = min(width / 400.0, height / 240.0)
  eye_y = height * 0.36
  eye_dx = 55 * scale
  eye_r = 17 * scale
  for side in (-1, 1):
    cx = width / 2 + side * eye_dx
    if state == "win":
      draw.ellipse(
        (cx - eye_r, eye_y - eye_r, cx + eye_r, eye_y + eye_r),
        fill=color,
      )
      draw.ellipse(
        (cx - eye_r * 0.35, eye_y - eye_r * 0.35, cx + eye_r * 0.35, eye_y + eye_r * 0.35),
        fill=(255, 248, 188),
      )
    elif state == "lose":
      arm = eye_r * 0.85
      draw.line(
        (cx - arm, eye_y - arm, cx + arm, eye_y + arm),
        fill=color,
        width=max(int(7 * scale), 2),
      )
      draw.line(
        (cx + arm, eye_y - arm, cx - arm, eye_y + arm),
        fill=color,
        width=max(int(7 * scale), 2),
      )
    else:
      draw.ellipse(
        (cx - eye_r, eye_y - eye_r, cx + eye_r, eye_y + eye_r),
        fill=color,
      )
      draw.ellipse(
        (cx - eye_r * 0.38, eye_y - eye_r * 0.38, cx + eye_r * 0.38, eye_y + eye_r * 0.38),
        fill=(240, 247, 255),
      )
  if state == "win":
    draw.arc(
      (
        width / 2 - 48 * scale,
        height * 0.39,
        width / 2 + 48 * scale,
        height * 0.70,
      ),
      start=18,
      end=162,
      fill=color,
      width=max(int(7 * scale), 2),
    )
  elif state == "lose":
    draw.arc(
      (
        width / 2 - 44 * scale,
        height * 0.56,
        width / 2 + 44 * scale,
        height * 0.78,
      ),
      start=200,
      end=340,
      fill=color,
      width=max(int(7 * scale), 2),
    )
  else:
    draw.line(
      (
        width / 2 - 34 * scale,
        height * 0.62,
        width / 2 + 34 * scale,
        height * 0.62,
      ),
      fill=color,
      width=max(int(7 * scale), 2),
    )
  label = STATE_LABELS[state]
  font = _font(42 * scale)
  box = draw.textbbox((0, 0), label, font=font)
  text_w = box[2] - box[0]
  draw.text(
    ((width - text_w) / 2, height * 0.73),
    label,
    font=font,
    fill=(235, 247, 255),
  )


def _draw_thinking_face(
  draw: ImageDraw.ImageDraw,
  width: int,
  height: int,
  color: tuple[int, int, int],
) -> None:
  scale = min(width / 400.0, height / 240.0)
  font = _font(100 * scale)
  glyph = "?"
  box = draw.textbbox((0, 0), glyph, font=font)
  text_w = box[2] - box[0]
  draw.text(
    (width * 0.50 - text_w / 2, height * 0.13),
    glyph,
    font=font,
    fill=color,
  )
  label = "随机出招"
  font = _font(40 * scale)
  box = draw.textbbox((0, 0), label, font=font)
  text_w = box[2] - box[0]
  draw.text(
    (width * 0.50 - text_w / 2, height * 0.70),
    label,
    font=font,
    fill=(235, 247, 255),
  )


def make_face_image(
  state: str,
  *,
  gesture: str | None = None,
  width: int = 400,
  height: int = 240,
) -> Image.Image:
  """Create one 5:3 face-screen image.

  ``state`` controls the border and outcome badge. During a reveal or result,
  pass the chosen gesture so the screen keeps showing the hand sign.
  """
  if state not in STATE_COLORS:
    raise ValueError(f"Unknown face state: {state}")
  if gesture is not None and gesture not in GESTURE_LABELS:
    raise ValueError(f"Unknown gesture: {gesture}")

  color = STATE_COLORS[state]
  image = _background(width, height, color)
  draw = ImageDraw.Draw(image)
  scale = min(width / 400.0, height / 240.0)
  border_width = max(int(7 * scale), 2)
  draw.rounded_rectangle(
    (
      border_width,
      border_width,
      width - border_width - 1,
      height - border_width - 1,
    ),
    radius=int(25 * scale),
    outline=color,
    width=border_width,
  )

  # Subtle scan lines sell the look of a compact LED face display.
  for y in range(0, height, max(int(6 * scale), 2)):
    draw.line(
      (border_width + 2, y, width - border_width - 2, y),
      fill=(12, 27, 47),
      width=1,
    )

  if state == "ready" and gesture is None:
    _draw_ready_face(draw, width, height, color)
  elif state == "thinking" and gesture is None:
    _draw_thinking_face(draw, width, height, color)
  elif state in OUTCOME_BADGES and gesture is None:
    _draw_outcome_face(draw, width, height, state, color)
  else:
    shown_gesture = gesture or (state if state in GESTURE_LABELS else "rock")
    icon_center = (width * 0.29, height * 0.53)
    _draw_gesture_icon(
      draw,
      shown_gesture,
      icon_center,
      scale * 1.2,
      color,
    )
    label = GESTURE_LABELS[shown_gesture]
    font = _font(78 * scale)
    box = draw.textbbox((0, 0), label, font=font)
    text_w = box[2] - box[0]
    text_h = box[3] - box[1]
    draw.text(
      (width * 0.64 - text_w / 2, height * 0.51 - text_h * 0.63),
      label,
      font=font,
      fill=(241, 249, 255),
    )
    if state in OUTCOME_BADGES:
      badge_font = _font(34 * scale)
      badge = OUTCOME_BADGES[state]
      badge_box = draw.textbbox((0, 0), badge, font=badge_font)
      badge_w = badge_box[2] - badge_box[0] + 24 * scale
      badge_h = badge_box[3] - badge_box[1] + 12 * scale
      bx = width - badge_w - 18 * scale
      by = 15 * scale
      draw.rounded_rectangle(
        (bx, by, bx + badge_w, by + badge_h),
        radius=int(12 * scale),
        fill=color,
      )
      draw.text(
        (
          bx + (badge_w - (badge_box[2] - badge_box[0])) / 2,
          by + (badge_h - (badge_box[3] - badge_box[1])) / 2 - 3 * scale,
        ),
        badge,
        font=badge_font,
        fill=(5, 12, 25),
      )
  return image


def save_physical_face_assets(output_dir: Path) -> list[Path]:
  """Save the 800x480 PNGs used by the Q1 ``PlayEmotion`` image interface."""
  output_dir.mkdir(parents=True, exist_ok=True)
  paths: list[Path] = []
  for state in (
    "ready",
    "thinking",
    "rock",
    "scissors",
    "paper",
    "win",
    "lose",
    "draw",
  ):
    image = make_face_image(state, width=800, height=480)
    path = output_dir / f"{state}.png"
    image.save(path)
    paths.append(path)
  return paths
