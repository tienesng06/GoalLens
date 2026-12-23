"""Light and dark: the chart colours of each theme, and keeping them in step with the browser."""

from dataclasses import dataclass
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parents[1] / "assets"


@dataclass(frozen=True)
class Palette:
    blue: str
    orange: str
    ink: str  # text and strong marks
    grey: str  # secondary text, reference lines
    grid: str  # pitch lines, faint on purpose
    surface: str  # the page behind a chart: Streamlit's default background


PALETTES = {
    "light": Palette("#257de0", "#c2570c", "#191919", "#666666", "#c2c2c2", "#ffffff"),
    "dark": Palette("#338ced", "#e76624", "#efefef", "#9c9c9c", "#454440", "#171614"),
}

# Streamlit does not rerun the script when the theme changes, and st.context.theme may be wrong on
# the first run. This compares the page's real background with the theme Python used, and asks for
# one rerun per mismatch. If Python is still wrong after it, it stops: a loop would be worse.
_FOLLOW_JS = """
// Outside the function: Streamlit calls it again after a rerun, without cleaning up the last call.
let asked = null;
let timer = null;
export default function ({ data, setTriggerValue }) {
  const check = () => {
    const app = document.querySelector('.stApp');
    const rgb = app && getComputedStyle(app).backgroundColor.match(/\\d+/g);
    if (!rgb) return;
    const shown = rgb.slice(0, 3).reduce((sum, c) => sum + Number(c), 0) < 384 ? 'dark' : 'light';
    if (shown === data.used) {
      asked = null;
    } else if (shown !== asked) {
      asked = shown;
      setTriggerValue('changed', true);
    }
  };
  clearInterval(timer);  // an old timer would compare with the old theme and ask forever
  const mine = setInterval(check, 200);
  timer = mine;
  return () => clearInterval(mine);
}
"""


def current_theme() -> str:
    """The theme on screen, "light" until the browser has told."""
    return st.context.theme.type or "light"


def colours() -> Palette:
    return PALETTES[current_theme()]


def logo_path(theme: str) -> Path:
    """The GoalLens logo for this theme: dark ink on light, white ink on dark."""
    return ASSETS / f"goallens_logo_{theme}.png"


def follow_theme() -> None:
    """Rerun the page when its theme is not the one the script used."""
    watch = st.components.v2.component("follow_theme", js=_FOLLOW_JS)
    watch(key="follow_theme", data={"used": current_theme()}, on_changed_change=lambda: None)
