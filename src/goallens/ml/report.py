"""reports/evaluation.md, written from a registry entry alone."""

import numpy as np

from goallens.ml.metrics import RESAMPLES, ROC_GRID, SMALL_GROUP

# In the order of the tables: an entry read back from jsonb has its keys in another order.
NAMES = {"baseline": "Baseline", "model": "Logistic Regression", "statsbomb": "StatsBomb xG"}
LOSSES = {"log_loss": "Log loss", "brier": "Brier"}


def _table(header: list[str], rows: list[list]) -> list[str]:
    line = "| {} |".format
    return [
        line(" | ".join(header)),
        "|" + "---|" * len(header),
        *(line(" | ".join(str(cell) for cell in row)) for row in rows),
        "",
    ]


def _ordered(by_name: dict) -> list[tuple]:
    return [(name, by_name[name]) for name in NAMES]


def _range(low: float, high: float, digits: int = 4) -> str:
    return f"{low:.{digits}f} to {high:.{digits}f}"


def _at(rates: tuple[float, ...], points: list[list[float]]) -> np.ndarray:
    """True positive rates of a ROC curve at these false positive rates."""
    return np.interp(rates, *np.transpose(points))


def verdict(difference: dict) -> str:
    """What the interval of (model - other) for a loss allows to say."""
    low, high = difference["interval"]
    if high < 0:
        return "better"
    return "worse" if low > 0 else "no difference shown"


def evaluation_report(entry: dict) -> str:
    """evaluation.md, from the registry entry alone."""
    metrics, test = entry["metrics"], entry["metrics"]["test"]
    penalties, evaluations = metrics["penalties"], test["evaluations"]
    parts = metrics["partitions"] | {"test": test["partition"]}
    rate = penalties["goals"] / penalties["shots"]
    lines = [
        "# Model evaluation",
        "",
        f"Written by `goallens model evaluate {entry['model_version']}`. Model: logistic "
        f"regression on {', '.join(f'`{f}`' for f in entry['feature_list'])}. "
        "Non-penalty shots with a valid location only.",
        "",
        "## Test set use",
        "",
        *_table(
            ["Evaluated at (UTC)", "Code commit", "Test matches already used by"],
            [
                [e["at"], f"`{e['commit'][:12]}`", ", ".join(e["test_already_seen_by"]) or "none"]
                for e in evaluations
            ],
        ),
        "## Partitions",
        "",
        *_table(
            ["Partition", "First match", "Last match", "Matches", "Shots", "Goals", "Goal rate"],
            [
                [
                    name,
                    p["first"],
                    p["last"],
                    p["matches"],
                    p["shots"],
                    p["goals"],
                    f"{p['goals'] / p['shots']:.2%}",
                ]
                for name, p in parts.items()
            ],
        ),
        "## Test metrics",
        "",
        f"95% intervals from {RESAMPLES:,} bootstrap resamples of whole matches: shots of one "
        "match are not independent, so resampling single shots would make the intervals too "
        "narrow. Lower log loss and Brier score are better.",
        "",
        *_table(
            [
                "Prediction",
                "Log loss",
                "95% interval",
                "Brier",
                "95% interval",
                "ROC-AUC",
                "Mean xG",
            ],
            [
                [
                    NAMES[name],
                    f"{m['log_loss']:.4f}",
                    _range(*m["log_loss_interval"]),
                    f"{m['brier']:.4f}",
                    _range(*m["brier_interval"]),
                    f"{m['roc_auc']:.3f}",
                    f"{m['mean_xg']:.4f}",
                ]
                for name, m in _ordered(test["metrics"])
            ],
        ),
        "Model minus the other, on the same resamples (negative: the model is better):",
        "",
        *_table(
            ["Compared with", "Metric", "Difference", "95% interval", "The model is"],
            [
                [
                    NAMES[other],
                    LOSSES[loss],
                    f"{d['difference']:+.4f}",
                    _range(*d["interval"]),
                    verdict(d),
                ]
                for other, by_loss in test["model_minus"].items()
                for loss in LOSSES
                for d in [by_loss[loss]]
            ],
        ),
        "Training and validation log loss: "
        + "; ".join(
            f"{part} {metrics[part]['model']['log_loss']:.4f} "
            f"(baseline {metrics[part]['baseline']['log_loss']:.4f})"
            for part in ("train", "validation")
        )
        + ".",
        "",
        "## Reliability",
        "",
        "Bins of equally many shots, by prediction; the interval is Wilson's 95% for the observed "
        "rate. The baseline is one constant, so it has one point and a ROC-AUC of 0.5.",
        "",
        "![Reliability diagram and ROC curve](figures/model_evaluation.png)",
        "",
    ]
    for name, bins in _ordered(test["reliability"]):
        lines += [
            f"### {NAMES[name]}",
            "",
            *_table(
                ["Shots", "Goals", "Mean prediction", "Observed rate", "95% interval"],
                [
                    [
                        b["shots"],
                        b["goals"],
                        f"{b['predicted']:.4f}",
                        f"{b['observed']:.4f}",
                        _range(b["low"], b["high"], 3),
                    ]
                    for b in bins
                ],
            ),
        ]
    lines += [
        "## ROC",
        "",
        "True positive rate at a given false positive rate.",
        "",
        *_table(
            ["Prediction", *(f"FPR {x:g}" for x in ROC_GRID)],
            [
                [
                    NAMES[name],
                    *(f"{y:.3f}" for y in _at(ROC_GRID, points)),
                ]
                for name, points in _ordered(test["roc"])
            ],
        ),
        "## Error analysis",
        "",
        f"Distance in pitch units, angle in radians. Groups under {SMALL_GROUP} shots are marked "
        "small: read nothing into them.",
        "",
        *_table(
            [
                "Dimension",
                "Group",
                "Shots",
                "Goals",
                "Model xG",
                "StatsBomb xG",
                "Log loss",
                "Note",
            ],
            [
                [
                    g["dimension"],
                    g["group"],
                    g["shots"],
                    g["goals"],
                    f"{g['xg']:.1f}",
                    f"{g['statsbomb_xg']:.1f}",
                    f"{g['log_loss']:.4f}",
                    "small" if g["small"] else "",
                ]
                for g in test["groups"]
            ],
        ),
        "## Coefficients",
        "",
        "Numeric features are standardised; categories are one-hot encoded.",
        "",
        *_table(
            ["Term", "Coefficient"],
            [[f"`{k}`", f"{v:+.4f}"] for k, v in sorted(metrics["coefficients"].items())],
        ),
        "## Shots the model does not score",
        "",
        f"Penalties get the training conversion rate, {penalties['goals']} of {penalties['shots']} "
        f"= {rate:.4f} (95% interval {_range(*penalties['interval'], 3)}): a small sample. Shots "
        f"with a location outside the pitch get the training goal rate, "
        f"{entry['baseline_xg']:.4f}.",
        "",
        "## Limits",
        "",
        "- StatsBomb's xG is a reference, not a rival. Whether their model was trained on these "
        "matches is unknown, and it can use information this one lacks, such as where the "
        "goalkeeper and defenders stand.",
        "- One season of one league. The test set is its last weeks, which can differ.",
        "- The dashboard scores every shot with this one model, training shots included. Its "
        "total on the training set equals the goals scored there, up to the solver's tolerance, so "
        "a season total close to the goals scored is no evidence for the model. Only the test "
        "metrics above are.",
    ]
    return "\n".join(lines) + "\n"
