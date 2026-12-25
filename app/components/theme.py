"""Light and dark: the chart colours of each theme. And what only the browser knows: the theme on
screen, and whether the screen is a phone."""

from dataclasses import dataclass
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parents[1] / "assets"


@dataclass(frozen=True)
class Palette:
    blue: str
    orange: str
    green: str  # goals
    green_text: str  # names that open a page
    ink: str  # text and strong marks
    grey: str  # secondary text, reference lines
    grid: str  # pitch lines, faint on purpose
    blue_text: str  # above xG
    orange_text: str  # below xG
    win: str  # also a positive goal or xG difference
    draw: str
    loss: str  # also a negative one
    surface: str  # the page behind a chart: Streamlit's default background


PALETTES = {
    "light": Palette(
        blue="#257de0",
        orange="#c2570c",
        green="#1f8a3b",
        green_text="#1c7f36",
        ink="#191919",
        grey="#59615d",
        grid="#c2c2c2",
        blue_text="#1d5fbf",
        orange_text="#c2570c",
        win="#15803d",
        draw="#5f6762",
        loss="#b42318",
        surface="#ffffff",
    ),
    "dark": Palette(
        blue="#338ced",
        orange="#e76624",
        green="#2fa04f",
        green_text="#5fd38d",
        ink="#efefef",
        grey="#b5b1ab",
        grid="#454440",
        blue_text="#85b8f8",
        orange_text="#f2a070",
        win="#5fd38d",
        draw="#b5b1ab",
        loss="#ff8f85",
        surface="#171614",
    ),
}

# The band at the top of the football pages, the same in both themes: a gradient from the first
# colour to the second, white text, and behind each large number a white box of this opacity.
BAND = ("#0f2038", "#1b4a45")
BAND_TEXT, BAND_NOTE = "#ffffff", "#cfdce8"
BAND_BOX = 0.12

# Up to this width a page has one column, in Streamlit's layout and in page_style.
PHONE_QUERY = "(max-width: 640px)"

# Streamlit does not rerun the script when the theme changes, st.context.theme may be wrong on the
# first run, and Python is never told the width of the screen. This compares the page's real
# background and width with what Python used, and asks for one rerun per mismatch. If Python is
# still wrong after it, it stops: a loop would be worse.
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
    const phone = matchMedia(data.query).matches;
    const seen = shown + phone;
    if (shown === data.used && phone === data.phone) {
      asked = null;
    } else if (seen !== asked) {
      asked = seen;
      setTriggerValue('changed', { phone });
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


def is_phone() -> bool:
    """Whether the screen is as narrow as a phone's, False until the browser has told."""
    return st.session_state.get("_phone", False)


def colours() -> Palette:
    return PALETTES[current_theme()]


def logo_path(theme: str) -> Path:
    """The GoalLens logo for this theme: dark ink on light, white ink on dark."""
    return ASSETS / f"goallens_logo_{theme}.png"


def page_style() -> str:
    """What the theme options do not cover: captions at full strength, less space at the top, chosen
    buttons that can be read, and the HTML of components/header.py. On a phone also: metrics side by
    side in a container whose key begins with "numbers", and no buttons over tables and charts,
    where they hide the heading above."""
    palette = colours()
    return f"""<style>
[data-testid='stCaptionContainer'] {{color: {palette.grey}; opacity: 1}}
.stMainBlockContainer {{padding-top: 3.25rem}}
button[data-variant='segmented_control'][data-selected='true']
{{background: {palette.green_text} !important; color: {palette.surface} !important}}
[role='tab'][aria-selected='true'] p {{color: {palette.green_text}}}
.band {{background: linear-gradient(100deg, {BAND[0]}, {BAND[1]}); color: {BAND_TEXT};
  border-radius: 12px; padding: 1.1rem 1.25rem}}
.band h2 {{color: {BAND_TEXT}; font-size: 1.75rem; line-height: 1.2; margin: 0; padding: 0}}
.band p, .band small {{color: {BAND_NOTE}; font-size: 0.875rem; margin: 0}}
.band .numbers {{display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 0.6rem;
  margin-top: 0.9rem}}
.band .numbers div {{background: rgba(255, 255, 255, {BAND_BOX}); border-radius: 8px;
  padding: 0.6rem 0.8rem; display: flex; flex-direction: column}}
.band .numbers span {{font-size: 0.875rem}}
.band .numbers b {{font-size: 1.75rem; line-height: 1.3}}
.band .match {{display: grid; grid-template-columns: 1fr auto 1fr; gap: 1.25rem;
  margin-top: 0.6rem}}
.band .match h2 {{font-size: 1.25rem}}
.band .match > :first-child {{text-align: right}}
.band .match b {{font-size: 2.75rem; line-height: 1; white-space: nowrap}}
.band.centre > p {{text-align: center}}
.versus {{display: grid; grid-template-columns: auto 1fr auto 1fr auto; gap: 0.6rem 0.75rem;
  align-items: center; max-width: 46rem; margin: 0 auto}}
.versus span {{text-align: center}}
.versus b:nth-child(5n) {{text-align: right}}
.versus i {{height: 0.7rem; border-radius: 6px}}
.versus i:nth-child(5n + 2) {{justify-self: end}}
@media {PHONE_QUERY} {{
  [data-testid='stElementToolbar'] {{display: none}}
  .stHorizontalBlock[class*='st-key-numbers'], [class*='st-key-numbers'] .stHorizontalBlock
  {{display: grid; grid-template-columns: repeat(auto-fit, minmax(6rem, 1fr)); gap: 0.75rem}}
  [class*='st-key-numbers'] .stColumn {{min-width: 0; width: auto}}
  [class*='st-key-numbers'] [data-testid='stMetricValue'] {{font-size: 1.25rem}}
  [class*='st-key-numbers'] .stMarkdownEllipsis, [class*='st-key-numbers'] .stMarkdownEllipsis p
  {{white-space: normal}}
  .band .numbers {{grid-auto-flow: row; grid-template-columns: repeat(auto-fit, minmax(6rem, 1fr))}}
  .band .numbers:has(> :nth-child(4)) {{grid-template-columns: 1fr 1fr}}
  .band .numbers div {{padding: 0.5rem}}
  .band .numbers b {{font-size: 1.25rem}}
  .band .match {{gap: 0.6rem}}
  .band .match h2 {{font-size: 1rem}}
  .band .match b {{font-size: 2rem}}
}}
</style>"""


def _remember_screen() -> None:
    st.session_state["_phone"] = st.session_state["follow_browser"].changed["phone"]


def follow_browser() -> None:
    """Rerun the page when its theme or its width is not what the script used."""
    watch = st.components.v2.component("follow_browser", js=_FOLLOW_JS)
    used = {"used": current_theme(), "phone": is_phone(), "query": PHONE_QUERY}
    watch(key="follow_browser", data=used, on_changed_change=_remember_screen)
