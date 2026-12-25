"""Pure-Python round scheduler for the Q1 face-only rock-paper-scissors game."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal


Outcome = Literal["rock", "scissors", "paper"]


@dataclass(frozen=True)
class RpsGameConfig:
  rounds: int = 4
  announcement_duration_s: float = 1.88
  result_hold_s: float = 2.20
  outcomes: tuple[Outcome, ...] = ("rock", "scissors", "paper")

  def validate(self) -> None:
    if self.rounds <= 0:
      raise ValueError("rounds must be positive")
    if self.announcement_duration_s <= 0.0:
      raise ValueError("announcement_duration_s must be positive")
    if self.result_hold_s <= 0.0:
      raise ValueError("result_hold_s must be positive")
    if not self.outcomes:
      raise ValueError("outcomes must not be empty")
    if len(set(self.outcomes)) != len(self.outcomes):
      raise ValueError("outcomes must not contain duplicates")


@dataclass(frozen=True)
class RpsEvent:
  kind: Literal["announce", "reveal"]
  face_key: Literal["announcement", "rock", "scissors", "paper"]
  audio_key: str | None
  loop_count: int
  round_index: int
  outcome: Outcome | None
  time_s: float


@dataclass(frozen=True)
class RpsTick:
  now_s: float
  state: Literal["announcement", "reveal", "finished"]
  round_index: int
  outcome: Outcome | None
  events: tuple[RpsEvent, ...]
  next_transition_s: float | None


class FaceRockPaperScissors:
  """Play the announcement, reveal a random result, and repeat."""

  def __init__(
    self,
    config: RpsGameConfig | None = None,
    *,
    seed: int | None = None,
    rng: random.Random | None = None,
    forced_outcomes: tuple[Outcome, ...] | None = None,
  ) -> None:
    self.config = config or RpsGameConfig()
    self.config.validate()
    self.rng = rng if rng is not None else random.Random(seed)
    self.forced_outcomes = forced_outcomes
    if forced_outcomes is not None and any(
      outcome not in self.config.outcomes for outcome in forced_outcomes
    ):
      raise ValueError("forced outcome is not in configured outcomes")
    self._started = False
    self._last_now_s = 0.0
    self._state: Literal[
      "announcement",
      "reveal",
      "finished",
    ] = "announcement"
    self._round_index = 0
    self._outcome: Outcome | None = None
    self._next_transition_s: float | None = None
    self._forced_index = 0

  @property
  def state(self) -> Literal["announcement", "reveal", "finished"]:
    return self._state

  @property
  def round_index(self) -> int:
    return self._round_index

  def _next_outcome(self) -> Outcome:
    if self.forced_outcomes is not None:
      outcome = self.forced_outcomes[
        self._forced_index % len(self.forced_outcomes)
      ]
      self._forced_index += 1
      return outcome
    return self.config.outcomes[
      self.rng.randrange(len(self.config.outcomes))
    ]

  @staticmethod
  def _announcement_event(
    round_index: int,
    time_s: float,
  ) -> RpsEvent:
    return RpsEvent(
      kind="announce",
      face_key="announcement",
      audio_key="shi_tou_jian_dao_bu",
      loop_count=1,
      round_index=round_index,
      outcome=None,
      time_s=time_s,
    )

  def start(self, now_s: float = 0.0) -> RpsTick:
    now_s = float(now_s)
    self._started = True
    self._last_now_s = now_s
    self._round_index = 1
    self._outcome = None
    self._state = "announcement"
    self._next_transition_s = (
      now_s + self.config.announcement_duration_s
    )
    return RpsTick(
      now_s=now_s,
      state=self._state,
      round_index=self._round_index,
      outcome=None,
      events=(self._announcement_event(1, now_s),),
      next_transition_s=self._next_transition_s,
    )

  def tick(self, now_s: float) -> RpsTick:
    if not self._started:
      raise RuntimeError("Call start() before tick()")
    now_s = float(now_s)
    if now_s + 1e-12 < self._last_now_s:
      raise ValueError(
        f"Time must be monotonic: {now_s:.6f} < {self._last_now_s:.6f}"
      )
    self._last_now_s = now_s
    events: list[RpsEvent] = []

    while (
      self._state != "finished"
      and self._next_transition_s is not None
      and now_s + 1e-12 >= self._next_transition_s
    ):
      transition_time = self._next_transition_s
      if self._state == "announcement":
        self._outcome = self._next_outcome()
        self._state = "reveal"
        self._next_transition_s = (
          transition_time + self.config.result_hold_s
        )
        events.append(
          RpsEvent(
            kind="reveal",
            face_key=self._outcome,
            audio_key=None,
            loop_count=0,
            round_index=self._round_index,
            outcome=self._outcome,
            time_s=transition_time,
          )
        )
      elif self._state == "reveal":
        if self._round_index >= self.config.rounds:
          self._state = "finished"
          self._next_transition_s = None
          self._outcome = None
          break
        self._round_index += 1
        self._outcome = None
        self._state = "announcement"
        self._next_transition_s = (
          transition_time + self.config.announcement_duration_s
        )
        events.append(
          self._announcement_event(
            self._round_index,
            transition_time,
          )
        )

    return RpsTick(
      now_s=now_s,
      state=self._state,
      round_index=self._round_index,
      outcome=self._outcome,
      events=tuple(events),
      next_transition_s=self._next_transition_s,
    )
