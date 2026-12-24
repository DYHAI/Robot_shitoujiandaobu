"""Stable standing pose for the 22-DoF Q1 robot."""

from __future__ import annotations

import numpy as np


JOINT_NAMES: tuple[str, ...] = (
  "left_hip_pitch_joint",
  "left_hip_roll_joint",
  "left_hip_yaw_joint",
  "left_knee_joint",
  "left_ankle_pitch_joint",
  "left_ankle_roll_joint",
  "right_hip_pitch_joint",
  "right_hip_roll_joint",
  "right_hip_yaw_joint",
  "right_knee_joint",
  "right_ankle_pitch_joint",
  "right_ankle_roll_joint",
  "waist_roll_joint",
  "waist_yaw_joint",
  "left_shoulder_pitch_joint",
  "left_shoulder_roll_joint",
  "left_shoulder_yaw_joint",
  "left_elbow_joint",
  "right_shoulder_pitch_joint",
  "right_shoulder_roll_joint",
  "right_shoulder_yaw_joint",
  "right_elbow_joint",
)

HOME_POSE = {
  "left_hip_pitch_joint": -0.09,
  "left_hip_roll_joint": -0.02,
  "left_hip_yaw_joint": -0.02,
  "left_knee_joint": 0.22,
  "left_ankle_pitch_joint": -0.13,
  "left_ankle_roll_joint": 0.0,
  "right_hip_pitch_joint": -0.09,
  "right_hip_roll_joint": 0.02,
  "right_hip_yaw_joint": 0.02,
  "right_knee_joint": 0.22,
  "right_ankle_pitch_joint": -0.13,
  "right_ankle_roll_joint": 0.0,
  "waist_roll_joint": 0.0,
  "waist_yaw_joint": 0.0,
  "left_shoulder_pitch_joint": 0.0,
  "left_shoulder_roll_joint": 0.18,
  "left_shoulder_yaw_joint": 0.0,
  "left_elbow_joint": 1.4,
  "right_shoulder_pitch_joint": 0.0,
  "right_shoulder_roll_joint": -0.18,
  "right_shoulder_yaw_joint": 0.0,
  "right_elbow_joint": 1.4,
}


def pose_array(pose: dict[str, float] | np.ndarray) -> np.ndarray:
  if isinstance(pose, np.ndarray):
    if pose.shape != (len(JOINT_NAMES),):
      raise ValueError(
        f"Expected pose shape {(len(JOINT_NAMES),)}, got {pose.shape}"
      )
    return pose.astype(np.float32, copy=True)
  return np.asarray(
    [float(pose[name]) for name in JOINT_NAMES],
    dtype=np.float32,
  )
