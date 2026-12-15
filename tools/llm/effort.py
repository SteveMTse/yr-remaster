"""Which reasoning effort a request asks for, on a model that lists its own options.

LM Studio's API takes OpenAI's values (none, minimal, low, medium, high, xhigh) and maps them onto the options
of the model's template, falling back to its default, without a word, for a value the model lacks. These pick
the value that gets the option meant, and say which option will be in effect.
"""

from __future__ import annotations

# The options "max" stands for, best first.
EFFORT_ORDER = ("xhigh", "high", "on", "medium", "low")
# The graded efforts, highest first, for mapping one a model lacks to the nearest it has.
GRADED_EFFORTS = ("xhigh", "high", "medium", "low")
# A request's reasoning_effort takes OpenAI's values, which LM Studio maps onto the model's own options:
# "none" turns reasoning off, and on a model with only off and on, any other value turns it on.
API_EFFORT = {"off": "none", "on": "high"}


def choose_effort(
    requested: str, options: tuple[str, ...], default: str | None
) -> tuple[str | None, str | None]:
    """(the reasoning_effort to send, or None for the default; the model's option that will be in effect).

    "max" is the highest option the model lists. A value it doesn't list maps to the nearest one it does, the
    higher of two as near, where LM Studio would silently fall back to its default.
    """
    if not options:
        if requested == "max":
            return None, default
        return API_EFFORT.get(requested, requested), requested
    best = next((o for o in EFFORT_ORDER if o in options), default)
    if requested == "max":
        chosen = best
    elif requested in options:
        chosen = requested
    elif requested in ("none", "off"):
        chosen = "off" if "off" in options else default
    else:
        chosen = _nearest_effort(requested, options) or ("on" if "on" in options else best)
    if chosen is None or chosen == default:
        return None, chosen
    return API_EFFORT.get(chosen, chosen), chosen


def _nearest_effort(requested: str, options: tuple[str, ...]) -> str | None:
    """The graded option nearest `requested`, the higher of two as near; None if either isn't graded."""
    graded = [option for option in GRADED_EFFORTS if option in options]
    if requested not in GRADED_EFFORTS or not graded:
        return None
    rank = GRADED_EFFORTS.index(requested)
    # Sorted highest first, so min keeps the higher of two options as near.
    return min(graded, key=lambda option: abs(GRADED_EFFORTS.index(option) - rank))
