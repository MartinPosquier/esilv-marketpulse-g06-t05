"""Colours shared with the Figma file. The same names exist in ``assets/style.css``."""

PAGE = "#FFFFFF"
GRID = "#E4E9ED"
BAND = "#F3F5F7"
STRONG = "#8593A1"
INK = "#14212E"
MUTED = "#52616F"

# Fixed by role, so instrument A stays blue whatever the market or the ranking.
# Checked for colour-blind readers on PAGE. The index is neutral: it is the reference.
FIRST = "#0B66C3"
SECOND = "#B85905"
INDEX = "#56636F"
SERIES = (FIRST, SECOND, INDEX)

# Reserved for gains and losses, as on an exchange. The sign or position says it too.
UP = "#0B7A43"
DOWN = "#C0262D"

FONT = "IBM Plex Sans, system-ui, sans-serif"
