"""What the test results of a model say, in sentences made from its registry entry."""

LOSSES = {"log_loss": "Log loss", "brier": "Brier"}
OTHERS = {"baseline": "guessing the average goal rate", "statsbomb": "StatsBomb's xG"}
SENTENCES = {
    "Better": "Better than {}",
    "Worse": "Worse than {}",
    "No clear difference": "No clear difference from {}",
}


def reading(low: float, high: float) -> str:
    """What the interval of (model − other) for a loss allows to say."""
    if high < 0:
        return "Better"
    return "Worse" if low > 0 else "No clear difference"


def conclusions(test: dict, seasons: list[str]) -> list[str]:
    """Three sentences: against each other prediction, and how little was measured. `seasons`: the
    ones the test matches come from."""
    lines = []
    for other, name in OTHERS.items():
        found = {
            label: reading(*test["model_minus"][other][loss]["interval"])
            for loss, label in LOSSES.items()
        }
        if len(set(found.values())) == 1:
            verdict = SENTENCES[found["Brier"]].format(name)
        else:
            each = ", ".join(f"{how.lower()} on {label}" for label, how in found.items())
            verdict = f"Mixed against {name}: {each}"
        numbers = ", ".join(
            f"{label} {test['metrics']['model'][loss]:.4f} against "
            f"{test['metrics'][other][loss]:.4f}"
            for loss, label in LOSSES.items()
        )
        lines.append(f"**{verdict}.** {numbers}.")
    matches = test["partition"]["matches"]
    lines.append(
        f"**Measured on {matches} {'match' if matches == 1 else 'matches'} only,** the last of "
        f"{', '.join(seasons)}. How good it is in other leagues and seasons is not known."
    )
    return lines
