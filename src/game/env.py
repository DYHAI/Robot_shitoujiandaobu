"""Two-robot Q1 rock-paper-scissors physical simulation environment."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import mujoco
import numpy as np
import torch
from tensordict import TensorDict

from mjlab.actuator import BuiltinPositionActuatorCfg, DelayedActuatorCfg
from mjlab.entity import EntityArticulationInfoCfg
from mjlab.envs import ManagerBasedRlEnv, ManagerBasedRlEnvCfg
from mjlab.envs.mdp.actions import JointPositionActionCfg
from mjlab.managers.observation_manager import (
  ObservationGroupCfg,
  ObservationTermCfg,
)
from mjlab.scene import SceneCfg
from mjlab.sim import MujocoCfg, SimulationCfg
from mjlab.terrains import TerrainEntityCfg
from mjlab.viewer import ViewerConfig
from rsl_rl.env import VecEnv

from src.assets.robots.q1_v3.q1_v3_constants import (
  ARMATURE_ROB_S,
  Q1_XML,
  get_q1_robot_cfg,
)
from src.game.faces import make_face_image
from src.game.poses import HOME_POSE, pose_array
from src.game.rules import GESTURES, OUTCOMES


ROOT = Path(__file__).resolve().parents[2]
FACE_QUAD = ROOT / "assets" / "faces" / "quad.obj"

ACTION_SCALE = 0.5
CONTROL_HZ = 50.0
CONTROL_DT = 1.0 / CONTROL_HZ
PHYSICS_DT = 0.001
DECIMATION = 20

PLATFORM_RADIUS = 1.55
PLATFORM_TOP = 0.025
PLATFORM_THICKNESS = 0.050
ROBOT_Y = 0.37
ROBOT_X = 0.0

SIM_FACE_KEYS: tuple[str, ...] = (
  "ready",
  "thinking",
  *GESTURES,
  *OUTCOMES,
  *(f"{gesture}_{outcome}" for gesture in GESTURES for outcome in OUTCOMES),
)


def _solve_home_stand_height() -> float:
  """Place the HOME foot contact spheres one millimeter above the floor."""
  model = mujoco.MjModel.from_xml_path(str(Q1_XML))
  data = mujoco.MjData(model)
  data.qpos[:] = 0.0
  data.qpos[3] = 1.0
  for name, value in HOME_POSE.items():
    joint_id = mujoco.mj_name2id(
      model,
      mujoco.mjtObj.mjOBJ_JOINT,
      name,
    )
    data.qpos[model.jnt_qposadr[joint_id]] = value
  mujoco.mj_forward(model, data)
  foot_ids = [
    geom_id
    for geom_id in range(model.ngeom)
    if (name := mujoco.mj_id2name(
      model,
      mujoco.mjtObj.mjOBJ_GEOM,
      geom_id,
    ))
    and name.endswith("_collision")
    and "foot" in name
  ]
  lowest = min(
    float(data.geom_xpos[geom_id, 2] - model.geom_size[geom_id, 0])
    for geom_id in foot_ids
  )
  return -lowest + 0.001


STAND_ROOT_Z = _solve_home_stand_height()
ROBOT_START_Z = PLATFORM_TOP + STAND_ROOT_Z


def get_walk_gain_robot_cfg():
  """Q1 articulation with the validated walking/freeze PD gains."""
  actuators = (
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=[
          ".*_hip_pitch_joint",
          ".*_hip_roll_joint",
          ".*_hip_yaw_joint",
          ".*_knee_joint",
        ],
        stiffness=40.0,
        damping=1.0,
        effort_limit=33.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=[
          ".*_ankle_pitch_joint",
          ".*_ankle_roll_joint",
        ],
        stiffness=20.0,
        damping=1.0,
        effort_limit=22.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=["waist_roll_joint"],
        stiffness=80.0,
        damping=2.0,
        effort_limit=33.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=["waist_yaw_joint"],
        stiffness=30.0,
        damping=1.5,
        effort_limit=33.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=[
          ".*_shoulder_pitch_joint",
          ".*_shoulder_yaw_joint",
          ".*_elbow_joint",
        ],
        stiffness=20.0,
        damping=1.5,
        effort_limit=22.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
    DelayedActuatorCfg(
      base_cfg=BuiltinPositionActuatorCfg(
        target_names_expr=[".*_shoulder_roll_joint"],
        stiffness=20.0,
        damping=1.5,
        effort_limit=14.0,
        armature=ARMATURE_ROB_S,
      ),
      delay_min_lag=0,
      delay_max_lag=0,
    ),
  )
  base_cfg = get_q1_robot_cfg()
  return replace(
    base_cfg,
    articulation=EntityArticulationInfoCfg(
      actuators=actuators,
      soft_joint_pos_limit_factor=0.9,
    ),
  )


def _face_images() -> dict[str, object]:
  images: dict[str, object] = {
    "ready": make_face_image("ready", width=320, height=192),
    "thinking": make_face_image("thinking", width=320, height=192),
  }
  for gesture in GESTURES:
    images[gesture] = make_face_image(gesture, width=320, height=192)
    for outcome in OUTCOMES:
      images[f"{gesture}_{outcome}"] = make_face_image(
        outcome,
        gesture=gesture,
        width=320,
        height=192,
      )
  for outcome in OUTCOMES:
    images[outcome] = make_face_image(outcome, width=320, height=192)
  return images


def _get_white_q1_cfg(
  *,
  prefix: str,
  x: float,
  y: float,
  yaw: float,
  face_images: dict[str, object],
):
  base_cfg = get_walk_gain_robot_cfg()
  base_spec_fn = base_cfg.spec_fn
  yaw_quat = (
    math.cos(yaw / 2.0),
    0.0,
    0.0,
    math.sin(yaw / 2.0),
  )
  init_state = replace(
    base_cfg.init_state,
    pos=(x, y, ROBOT_START_Z),
    rot=yaw_quat,
    joint_pos=dict(HOME_POSE),
  )

  def spec_fn() -> mujoco.MjSpec:
    spec = base_spec_fn()
    pelvis = spec.body("pelvis")
    pelvis.pos = [x, y, ROBOT_START_Z]
    pelvis.quat = list(yaw_quat)
    for geom in spec.geoms:
      is_visual_mesh = geom.group == 1
      is_wrist_box = geom.type == mujoco.mjtGeom.mjGEOM_BOX
      if is_visual_mesh or is_wrist_box:
        geom.rgba = [0.84, 0.87, 0.92, 1.0]
      else:
        geom.rgba = [0.96, 0.96, 0.96, 0.0]

    quad = spec.add_mesh(
      name=f"{prefix}_face_quad",
      file=str(FACE_QUAD),
      inertia=mujoco.mjtMeshInertia.mjMESH_INERTIA_SHELL,
    )
    head = spec.body("head_link")
    for index, key in enumerate(SIM_FACE_KEYS):
      image = face_images[key]
      assert hasattr(image, "width") and hasattr(image, "height")
      texture = spec.add_texture(
        name=f"{prefix}_{key}_tex",
        type=mujoco.mjtTexture.mjTEXTURE_2D,
        width=image.width,
        height=image.height,
        nchannel=3,
      )
      texture.data = image.tobytes()
      material = spec.add_material(
        name=f"{prefix}_{key}_mat",
        emission=0.72,
        specular=0.0,
        shininess=0.0,
        roughness=1.0,
        texrepeat=[1.0, 1.0],
      )
      material.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = texture.name
      active = key == "ready"
      head.add_geom(
        name=f"{prefix}_face_{key}",
        type=mujoco.mjtGeom.mjGEOM_MESH,
        meshname=quad.name,
        pos=[0.070, 0.0, -0.008] if active else [0.0, 0.0, 100.0 + index],
        material=material.name,
        contype=0,
        conaffinity=0,
        group=1,
      )
    return spec

  return replace(base_cfg, init_state=init_state, spec_fn=spec_fn)


def _add_circle_stage(spec: mujoco.MjSpec) -> None:
  world = spec.worldbody
  world.add_geom(
    name="circle_platform",
    type=mujoco.mjtGeom.mjGEOM_CYLINDER,
    size=[PLATFORM_RADIUS, PLATFORM_THICKNESS / 2.0, 0.0],
    pos=[0.0, 0.0, PLATFORM_TOP - PLATFORM_THICKNESS / 2.0],
    rgba=[0.045, 0.070, 0.115, 1.0],
    contype=1,
    conaffinity=1,
    priority=1,
    friction=[0.85, 0.005, 0.0001],
  )
  segments = 72
  half_length = math.pi * PLATFORM_RADIUS / segments
  for index in range(segments):
    angle = 2.0 * math.pi * index / segments
    tangent = angle + math.pi / 2.0
    quat = [
      math.cos(tangent / 2.0),
      0.0,
      0.0,
      math.sin(tangent / 2.0),
    ]
    world.add_geom(
      name=f"platform_rim_{index:02d}",
      type=mujoco.mjtGeom.mjGEOM_BOX,
      size=[half_length, 0.012, 0.0015],
      pos=[
        PLATFORM_RADIUS * math.cos(angle),
        PLATFORM_RADIUS * math.sin(angle),
        PLATFORM_TOP + 0.002,
      ],
      quat=quat,
      rgba=[0.20, 0.63, 0.95, 0.95],
      contype=0,
      conaffinity=0,
      group=1,
    )
  world.add_light(
    name="key_light",
    pos=[2.2, -1.6, 3.2],
    dir=[-0.55, 0.35, -0.75],
    diffuse=[0.62, 0.58, 0.53],
    specular=[0.22, 0.22, 0.22],
    type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
  )
  world.add_light(
    name="rim_light",
    pos=[-1.8, 1.8, 2.4],
    dir=[0.55, -0.55, -0.65],
    diffuse=[0.16, 0.31, 0.56],
    specular=[0.12, 0.18, 0.28],
    type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
  )


def _dummy_observation(env: ManagerBasedRlEnv) -> torch.Tensor:
  return env.scene["robot_a"].data.root_link_pos_w[:, 2:3]


def make_rps_env_cfg(
  *,
  width: int = 1280,
  height: int = 720,
) -> ManagerBasedRlEnvCfg:
  face_images = _face_images()
  scene = SceneCfg(
    num_envs=1,
    env_spacing=8.0,
    terrain=TerrainEntityCfg(
      terrain_type="plane",
      textures=(),
      materials=(),
    ),
    entities={
      "robot_a": _get_white_q1_cfg(
        prefix="a",
        x=ROBOT_X,
        y=-ROBOT_Y,
        yaw=0.0,
        face_images=face_images,
      ),
      "robot_b": _get_white_q1_cfg(
        prefix="b",
        x=ROBOT_X,
        y=ROBOT_Y,
        yaw=0.0,
        face_images=face_images,
      ),
    },
    spec_fn=_add_circle_stage,
  )
  return ManagerBasedRlEnvCfg(
    decimation=DECIMATION,
    episode_length_s=1.0e9,
    auto_reset=False,
    scene=scene,
    observations={
      "state": ObservationGroupCfg(
        terms={
          "dummy": ObservationTermCfg(func=_dummy_observation),
        },
        concatenate_terms=True,
        enable_corruption=False,
      )
    },
    actions={
      "joint_pos_a": JointPositionActionCfg(
        entity_name="robot_a",
        actuator_names=(".*",),
        scale=ACTION_SCALE,
        use_default_offset=True,
      ),
      "joint_pos_b": JointPositionActionCfg(
        entity_name="robot_b",
        actuator_names=(".*",),
        scale=ACTION_SCALE,
        use_default_offset=True,
      ),
    },
    commands={},
    events={},
    rewards={},
    terminations={},
    sim=SimulationCfg(
      nconmax=128,
      njmax=400,
      mujoco=MujocoCfg(
        timestep=PHYSICS_DT,
        iterations=20,
        ls_iterations=30,
        ccd_iterations=100,
      ),
    ),
    viewer=ViewerConfig(
      origin_type=ViewerConfig.OriginType.WORLD,
      lookat=(0.0, 0.0, 0.55),
      distance=2.25,
      fovy=38.0,
      elevation=-4.0,
      azimuth=180.0,
      width=width,
      height=height,
      max_extra_envs=0,
    ),
  )


class OfflineFaceDisplay:
  """Switch visual-only face geoms in the offline renderer's MuJoCo model."""

  def __init__(self, offline_model: mujoco.MjModel) -> None:
    self.model = offline_model
    self._geom_ids: dict[tuple[str, str], int] = {}
    for prefix in ("a", "b"):
      entity_name = "robot_a" if prefix == "a" else "robot_b"
      for key in SIM_FACE_KEYS:
        name = f"{entity_name}/{prefix}_face_{key}"
        geom_id = mujoco.mj_name2id(
          self.model,
          mujoco.mjtObj.mjOBJ_GEOM,
          name,
        )
        if geom_id < 0:
          raise KeyError(f"Missing face geom: {name}")
        self._geom_ids[(prefix, key)] = geom_id

  def set(
    self,
    prefix: str,
    state: str,
    *,
    gesture: str | None = None,
  ) -> None:
    if state == "ready":
      active_key = "ready"
    elif state == "thinking":
      active_key = "thinking"
    elif state in GESTURES:
      active_key = state
    elif state in OUTCOMES:
      active_key = (
        f"{gesture}_{state}"
        if gesture in GESTURES
        else state
      )
    else:
      raise ValueError(f"Unknown face state: {state}")

    for index, key in enumerate(SIM_FACE_KEYS):
      geom_id = self._geom_ids[(prefix, key)]
      if key == active_key:
        self.model.geom_pos[geom_id] = [0.070, 0.0, -0.008]
      else:
        self.model.geom_pos[geom_id] = [0.0, 0.0, 100.0 + index]


class Q1RpsEnv(VecEnv):
  """Step two physically simulated Q1 robots with absolute joint targets."""

  def __init__(self, raw_env: ManagerBasedRlEnv) -> None:
    if raw_env.num_envs != 1:
      raise ValueError("Q1RpsEnv requires num_envs=1")
    self.env = raw_env
    self.num_envs = 1
    self.num_actions = 44
    self.device = torch.device(raw_env.device)
    self.max_episode_length = 10**9
    self.robot_a = raw_env.scene["robot_a"]
    self.robot_b = raw_env.scene["robot_b"]
    self._default_a = (
      self.robot_a.data.default_joint_pos[0].detach().cpu().numpy().copy()
    )
    self._default_b = (
      self.robot_b.data.default_joint_pos[0].detach().cpu().numpy().copy()
    )
    self._obs = TensorDict(
      {"state": torch.zeros(1, 1, device=self.device)},
      batch_size=[1],
      device=self.device,
    )
    self.episode_steps = 0
    self.fallen = False
    self.reset()

  @property
  def unwrapped(self) -> ManagerBasedRlEnv:
    return self.env.unwrapped

  @property
  def cfg(self) -> ManagerBasedRlEnvCfg:
    return self.unwrapped.cfg

  @property
  def render_mode(self):
    return self.env.render_mode

  def render(self):
    return self.env.render()

  def close(self) -> None:
    self.env.close()

  def seed(self, seed: int = -1) -> int:
    self.unwrapped.seed(seed)
    return seed

  def get_observations(self) -> TensorDict:
    return self._obs

  def reset(self) -> tuple[TensorDict, dict]:
    ids = torch.tensor([0], dtype=torch.long, device=self.device)
    self.unwrapped.sim.reset(ids)
    self.unwrapped.scene.reset(ids)
    self.unwrapped.action_manager.reset(ids)
    self.unwrapped.episode_length_buf[ids] = 0
    self.unwrapped._manual_reset_pending[ids] = False
    self.unwrapped.sim.forward()
    self._default_a = (
      self.robot_a.data.default_joint_pos[0].detach().cpu().numpy().copy()
    )
    self._default_b = (
      self.robot_b.data.default_joint_pos[0].detach().cpu().numpy().copy()
    )
    self.episode_steps = 0
    self.fallen = False
    return self._obs, {}

  def step(
    self,
    target_a: np.ndarray | None = None,
    target_b: np.ndarray | None = None,
  ) -> tuple[TensorDict, torch.Tensor, torch.Tensor, dict]:
    if target_a is None:
      target_a = pose_array(HOME_POSE)
    if target_b is None:
      target_b = pose_array(HOME_POSE)
    raw_a = (np.asarray(target_a, dtype=np.float32) - self._default_a) / ACTION_SCALE
    raw_b = (np.asarray(target_b, dtype=np.float32) - self._default_b) / ACTION_SCALE
    raw = np.concatenate([raw_a, raw_b], axis=0).astype(np.float32)
    action = torch.from_numpy(raw).to(self.device).unsqueeze(0)
    self.unwrapped.step(action)
    self.episode_steps += 1

    height_a = float(self.robot_a.data.root_link_pos_w[0, 2].item())
    height_b = float(self.robot_b.data.root_link_pos_w[0, 2].item())
    upright_a = float(
      torch.clamp(
        -self.robot_a.data.projected_gravity_b[0, 2],
        0.0,
        1.0,
      ).item()
    )
    upright_b = float(
      torch.clamp(
        -self.robot_b.data.projected_gravity_b[0, 2],
        0.0,
        1.0,
      ).item()
    )
    fall_a = height_a < PLATFORM_TOP + 0.25 or upright_a < 0.40
    fall_b = height_b < PLATFORM_TOP + 0.25 or upright_b < 0.40
    self.fallen = fall_a or fall_b
    log = {
      "rps/height_a": height_a,
      "rps/height_b": height_b,
      "rps/upright_a": upright_a,
      "rps/upright_b": upright_b,
      "rps/fall": float(self.fallen),
    }
    done = torch.tensor([self.fallen], dtype=torch.bool, device=self.device)
    return self._obs, torch.zeros(1, device=self.device), done.long(), {"log": log}
