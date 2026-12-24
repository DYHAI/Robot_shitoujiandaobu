"""Rock-paper-scissors choices, outcomes, and randomized round generation."""

from __future__ import annotations

import random


GESTURES: tuple[str, ...] = ("rock", "scissors", "paper")
OUTCOMES: tuple[str, ...] = ("win", "lose", "draw")

GESTURE_LABELS: dict[str, str] = {
  "rock": "石头",
  "scissors": "剪刀",
  "paper": "布",
}

WIN_PAIRS: frozenset[tuple[str, str]] = frozenset(
  {
    ("rock", "scissors"),
    ("scissors", "paper"),
    ("paper", "rock"),
  }
)


def resolve_outcome(
  gesture_a: str,
  gesture_b: str,
) -> tuple[str, str, str]:
  """Return ``(winner, face_a, face_b)`` for two valid gestures."""
  if gesture_a not in GESTURES or gesture_b not in GESTURES:
    raise ValueError("Rock-paper-scissors received an unknown gesture")
  if gesture_a == gesture_b:
    return "draw", "draw", "draw"
  if (gesture_a, gesture_b) in WIN_PAIRS:
    return "a", "win", "lose"
  return "b", "lose", "win"


def shuffled_deck(seed: int) -> list[str]:
  """Return a randomized three-round deck containing every gesture once."""
  rng = random.Random(seed)
  deck = list(GESTURES)
  rng.shuffle(deck)
  return deck


def random_rounds(
  rounds: int,
  seed: int,
) -> list[tuple[str, str]]:
  """Create reproducible random independent gestures for two robots."""
  if rounds <= 0:
    raise ValueError("rounds must be positive")
  rng = random.Random(seed)
  decks: list[list[str]] = []
  for _ in range(2):
    full_decks = []
    while sum(len(deck) for deck in full_decks) < rounds:
      deck = list(GESTURES)
      rng.shuffle(deck)
      full_decks.append(deck)
    decks.append(
      [choice for deck in full_decks for choice in deck][:rounds]
    )
  return list(zip(decks[0], decks[1], strict=True))
