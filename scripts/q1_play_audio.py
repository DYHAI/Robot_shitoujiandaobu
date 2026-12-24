#!/usr/bin/env python3
"""Play the bundled '石头，剪刀，布！' WAV through a real Q1 audio service."""

from __future__ import annotations

import argparse


def main() -> int:
  parser = argparse.ArgumentParser(
    description="Call /aimdk_5Fmsgs/srv/PlayAudioFile on a Qyro Q1."
  )
  parser.add_argument(
    "--robot-dir",
    default="/robot/software/aimrt_agent/bin/cfg/q1/audio",
  )
  parser.add_argument(
    "--file-name",
    default="shi_tou_jian_dao_bu.wav",
  )
  parser.add_argument("--timeout-seconds", type=float, default=4.0)
  args = parser.parse_args()

  try:
    import rclpy
    from rclpy.node import Node
    from aimdk_msgs.msg import CommonRequest
    from aimdk_msgs.srv import PlayAudioFile
  except ImportError as error:
    print(
      "ROS 2 and the official Qyro Q1 SDK Python messages are required "
      f"to run this helper: {error}"
    )
    return 1

  rclpy.init()
  node = Node("q1_rps_audio_client")
  try:
    client = node.create_client(
      PlayAudioFile,
      "/aimdk_5Fmsgs/srv/PlayAudioFile",
    )
    if not client.wait_for_service(timeout_sec=args.timeout_seconds):
      node.get_logger().error("PlayAudioFile service unavailable")
      return 2

    request = PlayAudioFile.Request()
    request.request = CommonRequest()
    request.request.header.stamp = node.get_clock().now().to_msg()
    request.file.pkg_name = "robot_skill_shitoujiandaobu"
    request.file.file_name = args.file_name
    request.file.file_path = args.robot_dir
    request.file.info.channels = 1
    request.file.info.sample_rate = 24000
    request.file.info.size = 0
    request.file.info.sample_format = "S16_LE"
    request.file.info.coding_format = "wave"
    request.file.priority = 60
    request.file.priority_weight = 0
    request.file.media_role = "Communication"

    future = client.call_async(request)
    rclpy.spin_until_future_complete(
      node,
      future,
      timeout_sec=args.timeout_seconds,
    )
    if not future.done() or future.result() is None:
      node.get_logger().error("PlayAudioFile request timed out")
      return 3
    response = future.result()
    code = response.response.header.code
    status = response.response.status.value
    if code != 0 and status != 1:
      node.get_logger().error(
        f"PlayAudioFile rejected: code={code}, status={status}, "
        f"message={response.response.message}"
      )
      return 4
    node.get_logger().info(f"Playing {args.file_name}")
    return 0
  finally:
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
  raise SystemExit(main())
