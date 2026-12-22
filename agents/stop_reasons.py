"""Why students stopped, read from the Not_Coming "Status & reason" notes.

The timetable's `reason for not coming` column is empty on the real sheet; the
reasons live in the free-text `Status & reason` note instead ("hospitalised,
word and excel done", "school till 1 and tuition after, last class pending").
This module sorts each note into a reason group and two flags, with keyword
rules only, so every count can be traced to the words that produced it.

Nothing here invents a reason. A note that matches no rule is counted as
`unclear`, and the report says how many there were, so a thin rulebook shows
up as a large unclear share rather than as a confident wrong answer.

Notes can mention health or family matters about the student or their family.
Only counts leave this module; the note text is never returned or printed.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

# Reason groups in priority order: when a note matches several, the first one
# is its primary reason. Health and family events come first because they are
# the cause when they appear ("hospitalised, after that joined a job").
REASON_RULES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("health", "Health or medical", (
        r"hospital", r"surg", r"fract|francture", r"typh|thyp", r"medical",
        r"\bsick", r"\bill\b", r"fever", r"injur", r"cancer", r"health",
        r"\bknee", r"operation", r"dengue", r"covid",
    )),
    ("family_event", "Family event or emergency", (
        r"marriage", r"wedding", r"funeral", r"death", r"passed away",
        r"off ho gay", r"family (function|problem|issue|emergency)",
    )),
    ("job_timing", "Job or work hours", (
        r"\bjob\b", r"office", r"work timing", r"joined (a )?(job|company)",
        r"internship", r"field ?work|filed work",
    )),
    ("school_exam", "School, college or exams", (
        r"school", r"college", r"exam", r"tution|tuition", r"board",
        r"semester", r"\bstudy\b|\bstudies\b",
    )),
    ("out_of_town", "Out of town or moved", (
        r"out of town", r"gone to\b", r"went to\b", r"relocat", r"shift(ed)? to",
        r"moved", r"abroad", r"native", r"vacation", r"\btrip\b", r"travel",
        r"not possible to come",
    )),
    ("timing_clash", "Batch timing does not suit", (
        r"timing", r"time (issue|problem|not)", r"batch time", r"schedule",
    )),
    ("fees", "Fees", (
        r"\bfee", r"payment", r"\bpaid\b", r"money",
    )),
    ("no_response", "No response or lost interest", (
        r"not (picking|responding|receiving|answering)", r"no response",
        r"not interested", r"not wish", r"doesn'?t want", r"don'?t want",
        r"always says", r"switched off", r"not reachable",
    )),
)

# The student had most of the course behind them when they stopped.
NEAR_FINISH_RULES: Tuple[str, ...] = (
    # "only last class pending", "only gen ai and pivot table left" — but not
    # "only 4-5 classes completed", which is the opposite.
    r"only .{0,40}\b(pending|left|remaining)\b",
    r"last (1-2 |one |few )?class(es)? pending",
    r"rest (all )?(is |are )?completed",
    r"almost (done|complete)",
    r"\b(8|9)\d ?%",
)

# The note says the student means to come back.
WILL_RETURN_RULES: Tuple[str, ...] = (
    r"will (come|start|join|continue|resume|try)",
    r"(after|at|in) (diwali|exam|exams|marriage|vacation|holidays?)",
    r"after \d+ (day|days|week|weeks|month|months)",
    r"next (week|month|class)",
    r"(come|join) (back|again)",
)

# No reason written, but the note records how far the student got. Counted
# apart from `unclear`, because it says something about how notes are taken.
PROGRESS_ONLY = re.compile(
    r"complet|pending|started|remaining|\bleft\b|\bbook\b|\bdone\b|module|chapter",
    re.IGNORECASE)

_COMPILED = [(key, label, [re.compile(p, re.IGNORECASE) for p in pats])
             for key, label, pats in REASON_RULES]
_NEAR = [re.compile(p, re.IGNORECASE) for p in NEAR_FINISH_RULES]
_RETURN = [re.compile(p, re.IGNORECASE) for p in WILL_RETURN_RULES]

REASON_LABELS: Dict[str, str] = {key: label for key, label, _ in REASON_RULES}
REASON_LABELS["progress_only"] = "Only progress written, no reason"
REASON_LABELS["unclear"] = "No note, or reason not recognised"

# Column names, canonical first then the raw headers the cleaner may keep.
NOTE_COLUMNS = ("churn_status_reason", "status_reason", "Status & reason",
                "reason for not coming")
MIN_GROUP_ROWS = 5   # breakdown cells smaller than this are shown as "fewer than 5"


def classify(note: Any) -> Dict[str, Any]:
    """Reason groups and flags for one note. Never returns the note itself."""
    text = note if isinstance(note, str) else ""
    text = " ".join(text.split())
    reasons = [key for key, _, pats in _COMPILED if any(p.search(text) for p in pats)]
    if reasons:
        primary = reasons[0]
    elif text and PROGRESS_ONLY.search(text):
        primary = "progress_only"
    else:
        primary = "unclear"
    return {
        "has_note": bool(text),
        "primary": primary,
        "reasons": reasons,
        "near_finish": any(p.search(text) for p in _NEAR),
        "will_return": any(p.search(text) for p in _RETURN),
    }


def find_note_column(columns: Iterable[str]) -> Optional[str]:
    cols = list(columns)
    for name in NOTE_COLUMNS:
        if name in cols:
            return name
    lowered = {c.lower(): c for c in cols}
    for name in NOTE_COLUMNS:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def _share(n: int, total: int) -> float:
    return round(n / total, 4) if total else 0.0


def summarize(rows: List[Mapping[str, Any]], note_col: str,
              by: Optional[str] = None) -> Dict[str, Any]:
    """Counts of primary reason, any-mention reason and the two flags.

    `rows` are the stopped students only. `by` names an optional dimension
    (branch, course, faculty_name) for a breakdown of primary reasons.
    """
    results = [classify(r.get(note_col)) for r in rows]
    total = len(results)
    with_note = sum(1 for r in results if r["has_note"])
    keys = [k for k, _, _ in REASON_RULES] + ["progress_only", "unclear"]

    primary = {k: sum(1 for r in results if r["primary"] == k) for k in keys}
    mentioned = {k: sum(1 for r in results if k in r["reasons"]) for k in keys[:-2]}
    near = sum(1 for r in results if r["near_finish"])
    back = sum(1 for r in results if r["will_return"])
    near_and_back = sum(1 for r in results if r["near_finish"] and r["will_return"])

    summary: Dict[str, Any] = {
        "stopped_students": total,
        "with_note": with_note,
        "primary_reason": [
            {"reason": k, "label": REASON_LABELS[k], "n": primary[k],
             "share": _share(primary[k], total)}
            for k in sorted(keys, key=lambda k: (-primary[k], keys.index(k)))
            if primary[k]
        ],
        "mentioned": [
            {"reason": k, "label": REASON_LABELS[k], "n": mentioned[k],
             "share": _share(mentioned[k], total)}
            for k in sorted(mentioned, key=lambda k: -mentioned[k]) if mentioned[k]
        ],
        "near_finish": near,
        "will_return": back,
        "near_finish_and_will_return": near_and_back,
        "no_reason_share": _share(primary["unclear"] + primary["progress_only"], total),
    }

    if by:
        groups: Dict[str, Dict[str, int]] = {}
        for row, res in zip(rows, results):
            value = row.get(by)
            label = str(value).strip() if value is not None and str(value).strip() else "(blank)"
            groups.setdefault(label, {}).setdefault(res["primary"], 0)
            groups[label][res["primary"]] += 1
        breakdown = []
        for label, counts in sorted(groups.items(), key=lambda kv: -sum(kv[1].values())):
            n = sum(counts.values())
            top = max(counts, key=counts.get)
            breakdown.append({
                by: label, "n": n,
                "top_reason": REASON_LABELS[top] if n >= MIN_GROUP_ROWS else None,
                "top_reason_n": counts[top] if n >= MIN_GROUP_ROWS else None,
                "low_confidence": n < MIN_GROUP_ROWS,
            })
        summary["by"] = by
        summary["breakdown"] = breakdown
    return summary
