"""The level ladder and the board month. One place, used by build.py and submit.py."""
import calendar
import datetime as dt

# The board shows this one month. Entries for earlier months are refused.
BOARD_MONTH = "2026-12"
BOARD_LABEL = "December 2026"

# (minimum total tokens in one calendar month, level name), highest first.
# Each level is a way of working; the token floor is only a rough sign of it.
# One coding agent kept busy all working hours uses about 1 to 2B tokens a month.
LEVELS = [
    (100_000_000_000, "Swarm Rider"),
    (10_000_000_000, "Squad Rider"),
    (0, "Tadpole Rider"),
]
MEANING = {
    "Swarm Rider": "a swarm: 60+ agents busy all month",
    "Squad Rider": "a squad: 5 or more busy agents",
    "Tadpole Rider": "one agent, or a few",
}


def level(total_tokens):
    for floor, name in LEVELS:
        if total_tokens >= floor:
            return name
    return LEVELS[-1][1]


def pace(entry):
    """Tokens for the whole month at this rider's pace so far. A finished month is its real total.

    Pace = tokens so far / days so far x days in the month. "Days so far" counts the day of the
    last update ("updated" in the entry) as a full day, so the pace is never overstated by it.
    """
    total = entry["total_tokens"]
    try:
        upd = dt.date.fromisoformat(entry.get("updated", ""))
    except ValueError:
        return total
    if upd.strftime("%Y-%m") != entry["month"]:
        return total
    return total * calendar.monthrange(upd.year, upd.month)[1] // upd.day


def human(n):
    for size, unit in ((10**12, "T"), (10**9, "B"), (10**6, "M"), (10**3, "K")):
        if n >= size:
            return f"{n / size:.1f}".removesuffix(".0") + unit
    return str(n)
