"""Regenerate the 800x480 PNG faces used by the real Q1 display."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.game.faces import save_physical_face_assets


def main() -> None:
  root = Path(__file__).resolve().parents[1]
  parser = argparse.ArgumentParser(
    description="Generate Q1 800x480 face-display PNG assets."
  )
  parser.add_argument(
    "--output",
    type=Path,
    default=root / "assets" / "faces",
  )
  args = parser.parse_args()
  paths = save_physical_face_assets(args.output.expanduser().resolve())
  for path in paths:
    print(path)


if __name__ == "__main__":
  main()
