"""The three conclusions of the xG model page follow the numbers of the registry entry."""

import pytest

from components.verdicts import conclusions


def entry(model, baseline, statsbomb, intervals, matches=57):
    """`model` and the others: (log loss, Brier). `intervals`: of model − other, by other."""
    losses = ("log_loss", "brier")
    of_each = {"model": model, "baseline": baseline, "statsbomb": statsbomb}
    return {
        "partition": {"matches": matches},
        "metrics": {name: dict(zip(losses, v, strict=True)) for name, v in of_each.items()},
        "model_minus": {
            other: {loss: {"interval": i} for loss, i in zip(losses, both, strict=True)}
            for other, both in intervals.items()
        },
    }


BELOW, ABOVE, AROUND = [-0.05, -0.01], [0.01, 0.02], [-0.01, 0.02]


def test_a_model_between_the_baseline_and_statsbomb():
    test = entry(
        (0.2807, 0.0802),
        (0.3271, 0.0906),
        (0.2688, 0.0757),
        {"baseline": [BELOW, BELOW], "statsbomb": [ABOVE, ABOVE]},
    )
    assert conclusions(test, ["Premier League 2015/2016"]) == [
        "**Better than guessing the average goal rate.** "
        "Log loss 0.2807 against 0.3271, Brier 0.0802 against 0.0906.",
        "**Worse than StatsBomb's xG.** "
        "Log loss 0.2807 against 0.2688, Brier 0.0802 against 0.0757.",
        "**Measured on 57 matches only,** the last of Premier League 2015/2016. "
        "How good it is in other leagues and seasons is not known.",
    ]


def test_a_model_worse_than_the_baseline_says_so():
    test = entry(
        (0.4112, 0.1203),
        (0.3344, 0.0951),
        (0.4555, 0.1404),
        {"baseline": [ABOVE, ABOVE], "statsbomb": [BELOW, BELOW]},
        matches=1,
    )
    assert conclusions(test, ["Serie A 2015/2016", "La Liga 2015/2016"]) == [
        "**Worse than guessing the average goal rate.** "
        "Log loss 0.4112 against 0.3344, Brier 0.1203 against 0.0951.",
        "**Better than StatsBomb's xG.** "
        "Log loss 0.4112 against 0.4555, Brier 0.1203 against 0.1404.",
        "**Measured on 1 match only,** the last of Serie A 2015/2016, La Liga 2015/2016. "
        "How good it is in other leagues and seasons is not known.",
    ]


@pytest.mark.parametrize(
    ("intervals", "verdict"),
    [
        ([AROUND, AROUND], "No clear difference from StatsBomb's xG"),
        # Lower on average is not enough: the interval holds zero.
        ([[-0.03, 0.001], [-0.02, 0.0]], "No clear difference from StatsBomb's xG"),
        ([[0.0, 0.03], [-0.001, 0.02]], "No clear difference from StatsBomb's xG"),
        (
            [BELOW, AROUND],
            "Mixed against StatsBomb's xG: better on Log loss, no clear difference on Brier",
        ),
        ([BELOW, ABOVE], "Mixed against StatsBomb's xG: better on Log loss, worse on Brier"),
    ],
)
def test_the_interval_decides_not_the_difference(intervals, verdict):
    test = entry(
        (0.27, 0.08),
        (0.33, 0.09),
        (0.28, 0.09),
        {"baseline": [BELOW, BELOW], "statsbomb": intervals},
    )
    assert conclusions(test, ["A"])[1].startswith(f"**{verdict}.** ")
