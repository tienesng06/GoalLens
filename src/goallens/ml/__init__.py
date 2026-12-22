"""The xG model: features, training, evaluation, registry and batch scoring (SPEC §10, §11).

Needs the "ml" dependency group (scikit-learn, pandas). The CLI imports these modules only for the
commands that use them, so extract and load run without it.
"""


class ModelError(RuntimeError):
    """A model command refused to go on; the message says what to do."""
