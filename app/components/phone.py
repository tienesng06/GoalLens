"""Tables on a phone: columns as wide as their text, and two lines in a cell when that is enough."""

PHONE = 356  # pixels a table has on a screen of 390
PADDING = 16  # of a cell, both sides
TWO_LINES = 66  # a row must be higher than 64 pixels before Streamlit wraps its text


def text_width(text: str) -> float:
    """Pixels the text takes in a table. Compared in Chrome with the 2,076 names of players and
    teams: at most 2 too few, which the padding holds, and 15 too many."""
    narrow, middle, wide = " ijlI.,'\u2019", "frtsz-()", "mwMWHNOQU%"
    return sum(
        3.9 if c in narrow else 5.4 if c in middle else 10.5 if c in wide else 7.5 for c in text
    )


def fit_columns(texts: dict[str, list[str]]) -> tuple[dict[str, int], bool] | None:
    """The width of each column, from all it shows, and whether its text needs two lines. None when
    the table does not fit on a phone even so: it then scrolls sideways."""
    widths = {
        name: round(max(map(text_width, [name, *shown])) + PADDING) for name, shown in texts.items()
    }
    over = sum(widths.values()) - PHONE
    if over <= 0:
        return widths, False
    longest = max(widths, key=widths.__getitem__)
    if over > 0.35 * widths[longest]:  # two lines hold less than twice the width: words stay whole
        return None
    return widths | {longest: widths[longest] - over}, True
