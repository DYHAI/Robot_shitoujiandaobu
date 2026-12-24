#!/usr/bin/env python3
"""Display one bundled face PNG on a real Q1 using the official SDK."""

from __future__ import annotations

import argparse
import time
from pathlib import Path


def parse_args() -> argparse.Namespace:
  root = Path(__file__).resolve().parents[1]
  parser = argparse.ArgumentParser(
    description="Call /aimdk_5Fmsgs/srv/PlayEmotion with a custom Q1 face."
  )
  parser.add_argument(
    "--state",
    choices=(
      "ready",
      "thinking",
      "rock",
      "scissors",
      "paper",
      "win",
      "lose",
      "draw",
    ),
    default="rock",
  )
  parser.add_argument(
    "--robot-dir",
    default="/robot/software/aimrt_agent/bin/cfg/q1/faces",
    help="Directory containing the PNG files on the robot.",
  )
  parser.add_argument(
    "--robot-path",
    default="",
    help="Optional complete PNG path on the robot; overrides --robot-dir.",
  )
  parser.add_argument("--priority", type=int, default=10)
  parser.add_argument("--timeout-seconds", type=float, default=4.0)
  parser.add_argument("--service-name", default="/aimdk_5Fmsgs/srv/PlayEmotion")
  parser.set_defaults(
    fallback_asset=str(root / "assets" / "faces" / "rock.png")
  )
  args = parser.parse_args()
  if not args.robot_path:
    args.robot_path = f"{args.robot_dir.rstrip('/')}/{args.state}.png"
  return args


def main() -> int:
  args = parse_args()
  try:
    import rclpy
    from rclpy.node import Node
    from aimdk_msgs.msg import CommonRequest
    from aimdk_msgs.srv import PlayEmotion
  except ImportError as error:
    print(
      "ROS 2 and the official Qyro Q1 SDK Python messages are required "
      f"to run this helper: {error}"
    )
    return 1

  rclpy.init()
  node = Node("q1_face_display_client")
  try:
    client = node.create_client(PlayEmotion, args.service_name)
    if not client.wait_for_service(timeout_sec=args.timeout_seconds):
      node.get_logger().error(f"Service unavailable: {args.service_name}")
      return 2

    request = PlayEmotion.Request()
    request.header = CommonRequest()
    request.header.header.stamp = node.get_clock().now().to_msg()
    request.type = "image"
    request.emotion_ids = []
    request.file_paths = [args.robot_path]
    request.priority = args.priority
    request.loop_count = 1

    future = client.call_async(request)
    rclpy.spin_until_future_complete(
      node,
      future,
      timeout_sec=args.timeout_seconds,
    )
    if not future.done() or future.result() is None:
      node.get_logger().error("PlayEmotion request timed out")
      return 3
    response = future.result()
    code = response.header.header.code
    status = response.header.status.value
    if code != 0 and status != 1:
      node.get_logger().error(
        f"PlayEmotion rejected: code={code}, status={status}, "
        f"message={response.header.message}"
      )
      return 4
    node.get_logger().info(f"Displayed {args.robot_path}")
    time.sleep(0.05)
    return 0
  finally:
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
  raise SystemExit(main())
