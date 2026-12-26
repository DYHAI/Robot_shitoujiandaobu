"""Package the standalone Q1 face-only rock-paper-scissors RPK."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
  digest = hashlib.sha256()
  with path.open("rb") as handle:
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
      digest.update(chunk)
  return digest.hexdigest()


def add_file(
  archive: zipfile.ZipFile,
  source: Path,
  arcname: str,
) -> None:
  info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
  info.compress_type = zipfile.ZIP_DEFLATED
  info.external_attr = 0o644 << 16
  archive.writestr(info, source.read_bytes())


def main() -> None:
  package_source = ROOT / "deploy" / "rpk"
  bridge_source = ROOT / "deploy" / "robot"
  logic_source = ROOT / "src" / "rps_game.py"
  face_source = ROOT / "assets" / "faces" / "videos"
  audio_source = ROOT / "assets" / "audio" / "shi_tou_jian_dao_bu.wav"
  intro_audio_source = (
    ROOT / "assets" / "audio" / "xiaopengyou_lai_wan_youxi_ba.wav"
  )
  dist = ROOT / "dist"
  dist.mkdir(parents=True, exist_ok=True)
  rpk_path = dist / "Robot_skill_FaceShitoujiandaobu.rpk"

  required_faces = (
    "intro.mp4",
    "announcement.mp4",
    "rock.mp4",
    "scissors.mp4",
    "paper.mp4",
  )
  for name in required_faces:
    if not (face_source / name).exists():
      raise FileNotFoundError(
        f"Missing face video {face_source / name}; run render_face_videos.py"
      )

  with zipfile.ZipFile(rpk_path, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(package_source.rglob("*")):
      if path.is_file() and "__pycache__" not in path.parts:
        add_file(
          archive,
          path,
          path.relative_to(package_source).as_posix(),
        )
    # Lumina discovers and runs main.py from the package root. Keep the
    # src/ copies as compatibility aliases for tools that inspect that layout.
    add_file(archive, package_source / "src" / "main.py", "main.py")
    add_file(archive, logic_source, "rps_game.py")
    add_file(archive, logic_source, "src/rps_game.py")
    add_file(
      archive,
      audio_source,
      "media/audio/shi_tou_jian_dao_bu.wav",
    )
    add_file(
      archive,
      intro_audio_source,
      "media/audio/xiaopengyou_lai_wan_youxi_ba.wav",
    )
    for name in required_faces:
      add_file(
        archive,
        face_source / name,
        f"media/faces/{name}",
      )
    for path in sorted(bridge_source.glob("*")):
      if path.is_file():
        add_file(
          archive,
          path,
          f"media/robot/{path.name}",
        )

  with zipfile.ZipFile(rpk_path) as archive:
    names = set(archive.namelist())
    required = {
      "cfg/pkg.yaml",
      "config/game.json",
      "main.py",
      "rps_game.py",
      "src/main.py",
      "src/rps_game.py",
      "readme.md",
      "media/audio/xiaopengyou_lai_wan_youxi_ba.wav",
      "media/audio/shi_tou_jian_dao_bu.wav",
      *{f"media/faces/{name}" for name in required_faces},
      "media/robot/face_audio_bridge.py",
      "media/robot/README.md",
      "media/robot/q1-face-audio-bridge.service",
    }
    missing = sorted(required - names)
    if missing:
      raise RuntimeError(f"RPK missing required files: {missing}")
    bad = archive.testzip()
    if bad is not None:
      raise RuntimeError(f"Corrupt RPK member: {bad}")
    manifest = {
      "package": "Robot_skill_FaceShitoujiandaobu",
      "rpk": str(rpk_path),
      "size_bytes": rpk_path.stat().st_size,
      "sha256": sha256(rpk_path),
      "files": sorted(names),
    }
  manifest_path = dist / "manifest.json"
  manifest_path.write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False),
    encoding="utf-8",
  )
  print(f"[OK] RPK: {rpk_path} ({rpk_path.stat().st_size} bytes)")
  print(f"[OK] SHA256: {manifest['sha256']}")
  print(f"[OK] Manifest: {manifest_path}")


if __name__ == "__main__":
  main()
