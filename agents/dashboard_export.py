"""A Looker Studio-ready table from a cleaned session.

The institute's Looker Studio report reads a Google Sheet ("FV Dashboard
Data") whose tabs use plain column names, YYYY-MM-DD dates, month and year
columns, and status words staff recognise (Studying, Completed, Not coming,
Do not take back). This module turns the pipeline's cleaned, joined frame into
one table in that shape, so the report can show what only the pipeline knows:
the Timestamp joins across sheets, the fee and certificate status of each
enrolment, the lifecycle label, and the stop-reason group.

Privacy is by construction, not by filtering afterwards:

- Only whitelisted roles are exported. Names, phones, email, address, date of
  birth, photos, free-text notes and descriptions are never on the list.
- The stop-reason note becomes its reason group and two flags. The note text
  itself is never exported.
- Before returning, the table is checked for anything shaped like a 10-digit
  mobile number or an email address, and refuses if one is found.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Tuple

import pandas as pd

from . import canonical_maps as cm
from . import stop_reasons as sr

# role -> exported column name. Order is the column order of the export.
EXPORT_ROLES: Tuple[Tuple[str, str], ...] = (
    ("student_id", "student_id"),
    ("submission_key", "form_timestamp"),
    ("admission_date", "admission_date"),
    ("joining_date", "join_date"),
    ("branch", "branch"),
    ("course", "course"),
    ("course_category_derived", "course_group"),
    ("faculty", "faculty"),
    ("batch_time", "batch_time"),
    ("mode", "mode"),
    ("source", "source"),
    ("education", "education_level"),
    ("occupation", "occupation"),
    ("amount", "total_fee"),
    ("paid", "paid"),
    ("pending", "pending"),
    ("issue_date", "certificate_issue_date"),
    ("course_duration", "duration_days"),
    ("days_remaining", "days_remaining"),
)

DATE_EXPORTS = ("admission_date", "join_date", "certificate_issue_date")

# The dashboard's words for the pipeline's lifecycle labels.
STATUS_LABELS = {
    "active": "Studying",
    "completed": "Completed",
    "not_coming": "Not coming",
    "not_to_entertain": "Do not take back",
    "churned": "Not coming",
}

# Roles that must never leave this module, whatever a session's role map says.
NEVER_EXPORT = frozenset({
    "name", "student_mobile", "parent_mobile", "parent_mobile_2", "email",
    "address", "dob", "photo", "notes", "description", "status_reason",
    "residential_area", "pincode", "education_details",
})

_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.IGNORECASE)


class ExportRefused(Exception):
    """The export would have carried personal data; nothing is written."""


def _column_for(frame: pd.DataFrame, header: Optional[str]) -> Optional[str]:
    """The frame column holding `header`, bare or join-prefixed."""
    if not header:
        return None
    if header in frame.columns:
        return header
    prefixed = [c for c in frame.columns if str(c).endswith(f"__{header}")]
    return prefixed[0] if prefixed else None


def _coalesce(frame: pd.DataFrame, header: str) -> Optional[pd.Series]:
    """First non-null value across the bare column and every prefixed copy."""
    cols = [c for c in frame.columns
            if c == header or str(c).endswith(f"__{header}")]
    if not cols:
        return None
    out = frame[cols[0]]
    for col in cols[1:]:
        out = out.where(out.notna(), frame[col])
    return out


def resolve_roles(frame: pd.DataFrame, roles: Mapping[str, str],
                  detect=None) -> Dict[str, str]:
    """Role -> header for every exportable role, filling gaps by header.

    A joined session's role map describes its master sheet; columns joined in
    from fees or certificates arrive as `<source>__<header>`. `detect` (the
    cleaner's own header matcher) is run over the de-prefixed headers so those
    are found too.
    """
    resolved = {r: c for r, c in roles.items() if r not in NEVER_EXPORT}
    if detect is not None:
        bare = {}
        for col in frame.columns:
            stripped = str(col).split("__", 1)[-1]
            bare.setdefault(stripped, col)
        found = detect(pd.DataFrame(columns=list(bare)))
        for role, header in found.items():
            if role not in resolved and role not in NEVER_EXPORT:
                resolved[role] = header
    return resolved


def _iso(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce")
    return parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), None)


def build_export(frame: pd.DataFrame, roles: Mapping[str, str],
                 detect=None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """The dashboard table and a short report of what went into it."""
    roles = resolve_roles(frame, roles, detect)
    out = pd.DataFrame(index=frame.index)
    used: List[str] = []
    for role, name in EXPORT_ROLES:
        if role in NEVER_EXPORT:
            continue
        values = _coalesce(frame, roles[role]) if roles.get(role) else None
        if values is None and role in frame.columns:
            values = frame[role]
        if values is None or values.isna().all():
            continue
        out[name] = values
        used.append(name)

    _apply_plugin_groups(frame, roles, out, used)

    for name in DATE_EXPORTS:
        if name in out.columns:
            out[name] = _iso(out[name])

    anchor = next((c for c in ("join_date", "admission_date") if c in out.columns), None)
    if anchor:
        when = pd.to_datetime(out[anchor], errors="coerce")
        out["month"] = when.dt.strftime("%Y-%m").where(when.notna(), None)
        out["year"] = when.dt.year.astype("Int64").astype("string").where(when.notna(), None)
        out["quarter"] = (when.dt.year.astype("Int64").astype("string") + "-Q"
                          + when.dt.quarter.astype("Int64").astype("string")).where(when.notna(), None)

    status = _coalesce(frame, "completion_status")
    if status is not None and status.notna().any():
        out["status"] = status.map(lambda v: STATUS_LABELS.get(str(v), None)
                                   if pd.notna(v) else None)

    note_header = roles.get("status_reason") or sr.find_note_column(
        [str(c).split("__", 1)[-1] for c in frame.columns])
    notes = _coalesce(frame, note_header) if note_header else None
    if notes is not None and notes.notna().any():
        results = notes.map(sr.classify)
        stopped = out["status"].isin(["Not coming", "Do not take back"]) \
            if "status" in out.columns else notes.notna()
        out["stop_reason_group"] = [
            sr.REASON_LABELS[r["primary"]] if s else None
            for r, s in zip(results, stopped)]
        out["near_finish"] = [bool(r["near_finish"]) if s else None
                              for r, s in zip(results, stopped)]
        out["will_return"] = [bool(r["will_return"]) if s else None
                              for r, s in zip(results, stopped)]

    if "certificate_issue_date" in out.columns or roles.get("certificate_number"):
        issued = out["certificate_issue_date"].notna() \
            if "certificate_issue_date" in out.columns else pd.Series(False, index=out.index)
        out["certificate_status"] = issued.map({True: "Issued", False: "Not issued"})

    if "pending" in out.columns:
        pending = pd.to_numeric(out["pending"], errors="coerce")
        out["fee_state"] = pending.map(
            lambda v: None if pd.isna(v) else ("Pending" if v > 0
                                              else "Overpaid" if v < 0 else "Full paid"))

    check_no_personal_data(out)
    report = {
        "rows": int(len(out)),
        "columns": list(out.columns),
        "from_roles": used,
        "left_out": sorted(n for r, n in EXPORT_ROLES if n not in used),
    }
    return out.reset_index(drop=True), report


def _apply_plugin_groups(frame: pd.DataFrame, roles: Mapping[str, str],
                         out: pd.DataFrame, used: List[str]) -> None:
    """Course and source in the plugin's groups, and only those.

    Decided Dec 22, 2026: the dashboard and the plugin both report on the
    plugin's 8 course categories and 3 lead sources. The cleaner already
    writes them; this derives them from the raw values when a session did not
    (an older session, or a column the cleaner left alone), so the export never
    carries a sheet's own course or source wording in their place.
    """
    if "course_group" not in out.columns and roles.get("course"):
        courses = _coalesce(frame, roles["course"])
        if courses is not None and courses.notna().any():
            out["course_group"] = courses.map(cm.canonicalize_course_category)
            used.append("course_group")
    if "source" in out.columns:
        buckets = set(cm.LEAD_SOURCE_BUCKETS)
        out["source"] = out["source"].map(
            lambda v: v if v in buckets else cm.canonicalize_lead_source(
                v if isinstance(v, str) else None))


def check_no_personal_data(table: pd.DataFrame) -> None:
    """Refuse a table that carries a mobile number or an email address."""
    for col in table.columns:
        text = table[col].dropna().astype(str)
        if text.str.contains(_PHONE_RE).any():
            raise ExportRefused(
                f"column '{col}' holds something shaped like a mobile number")
        if text.str.contains(_EMAIL_RE).any():
            raise ExportRefused(f"column '{col}' holds an email address")
