from __future__ import annotations

import unittest

from src.rps_game import FaceRockPaperScissors, RpsGameConfig


class RpsGameTests(unittest.TestCase):
  def test_default_config_runs_four_rounds(self) -> None:
    game = FaceRockPaperScissors()
    self.assertEqual(game.config.rounds, 4)

  def test_announcement_random_reveal_and_three_rounds(self) -> None:
    game = FaceRockPaperScissors(
      RpsGameConfig(
        rounds=3,
        announcement_duration_s=1.0,
        result_hold_s=2.0,
      ),
      seed=7,
    )
    start = game.start(0.0)
    self.assertEqual(start.events[0].kind, "announce")
    self.assertEqual(start.events[0].face_key, "announcement")
    self.assertEqual(start.events[0].audio_key, "shi_tou_jian_dao_bu")

    reveal = game.tick(1.0)
    self.assertEqual(reveal.state, "reveal")
    self.assertIn(reveal.outcome, ("rock", "scissors", "paper"))
    self.assertEqual(reveal.events[0].loop_count, 0)

    round_two = game.tick(3.0)
    self.assertEqual(round_two.state, "announcement")
    self.assertEqual(round_two.round_index, 2)
    self.assertEqual(round_two.events[0].kind, "announce")

    game.tick(4.0)
    game.tick(6.0)
    game.tick(7.0)
    final = game.tick(9.0)
    self.assertEqual(final.state, "finished")
    self.assertEqual(final.round_index, 3)

  def test_forced_outcomes_support_demo(self) -> None:
    game = FaceRockPaperScissors(
      RpsGameConfig(
        rounds=3,
        announcement_duration_s=1.0,
        result_hold_s=2.0,
      ),
      forced_outcomes=("rock", "scissors", "paper"),
    )
    game.start(0.0)
    self.assertEqual(game.tick(1.0).outcome, "rock")
    game.tick(3.0)
    self.assertEqual(game.tick(4.0).outcome, "scissors")
    game.tick(6.0)
    self.assertEqual(game.tick(7.0).outcome, "paper")

  def test_rejects_non_monotonic_time(self) -> None:
    game = FaceRockPaperScissors()
    game.start(10.0)
    game.tick(11.0)
    with self.assertRaises(ValueError):
      game.tick(10.9)


if __name__ == "__main__":
  unittest.main()
