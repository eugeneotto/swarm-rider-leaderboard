"""The level ladder and the board month. One place, used by build.py and submit.py."""

# The board shows this one month. Entries for earlier months are refused.
BOARD_MONTH = "2026-12"
BOARD_LABEL = "December 2026"

# (minimum total tokens in one calendar month, level name), highest first.
LEVELS = [
    (10_000_000_000, "Swarm Rider"),
    (1_000_000_000, "Squad Rider"),
    (100_000_000, "Rider"),
    (0, "Tadpole Rider"),
]


def level(total_tokens):
    for floor, name in LEVELS:
        if total_tokens >= floor:
            return name
    return LEVELS[-1][1]


def human(n):
    for size, unit in ((10**12, "T"), (10**9, "B"), (10**6, "M"), (10**3, "K")):
        if n >= size:
            return f"{n / size:.1f}".removesuffix(".0") + unit
    return str(n)
