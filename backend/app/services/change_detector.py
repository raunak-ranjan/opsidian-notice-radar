from __future__ import annotations

from difflib import SequenceMatcher
import re


SCHEDULE_CUE_RE = re.compile(
    r"\b(slot|session|morning|afternoon|room|hall|venue|auditorium|timetable|schedule|\d{1,2}:\d{2}\s*(?:am|pm)?)\b",
    re.IGNORECASE,
)

INSTRUCTION_CUE_RE = re.compile(
    r"\b(must|required|submit|register|report|upload|bring|carry|complete|apply|verify|ensure|attend|collect|mandatory|allowed)\b",
    re.IGNORECASE,
)


def _normalize_lines(text: str) -> list[str]:
    lines = []
    for raw in (text or "").splitlines():
        cleaned = re.sub(r"\s+", " ", raw).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def _classify_line_change(line: str) -> tuple[str, str]:
    if SCHEDULE_CUE_RE.search(line):
        return "schedule", "Examination / Schedule"
    if INSTRUCTION_CUE_RE.search(line):
        return "instruction", "Student Instruction"
    return "detail", "Notice Detail"


def _format_deadline_display(iso_str: str | None) -> str:
    if not iso_str:
        return "Not specified / uncertain"
    return iso_str.split("T")[0]


def detect_notice_changes(
    prev_version: dict,
    new_version: dict,
) -> tuple[list[dict], str]:
    """Compare two notice versions and return structured changes + summary.

    Never fabricates changes; marks ambiguous date shifts as 'uncertain'.
    """
    changes: list[dict] = []

    # 1. Compare Deadlines & Important Dates
    old_deadline = prev_version.get("deadline")
    new_deadline = new_version.get("deadline")
    old_dl_status = prev_version.get("deadlineStatus")
    new_dl_status = new_version.get("deadlineStatus")

    if old_deadline != new_deadline:
        confidence = (
            "uncertain"
            if old_dl_status == "missing_or_uncertain" or new_dl_status == "missing_or_uncertain"
            else "high"
        )
        changes.append(
            {
                "changeType": "deadline",
                "field": "Deadline",
                "previous": _format_deadline_display(old_deadline),
                "updated": _format_deadline_display(new_deadline),
                "confidence": confidence,
            }
        )
    else:
        # Check if secondary important dates changed even when primary deadline stayed same
        old_dates = {d["iso_date"] for d in prev_version.get("importantDates", [])}
        new_dates = {d["iso_date"] for d in new_version.get("importantDates", [])}
        if old_dates != new_dates:
            changes.append(
                {
                    "changeType": "deadline",
                    "field": "Mentioned Dates",
                    "previous": ", ".join(sorted(old_dates)) or "None",
                    "updated": ", ".join(sorted(new_dates)) or "None",
                    "confidence": "uncertain",
                }
            )

    # 2. Compare Department
    old_dept = (prev_version.get("department") or "").strip()
    new_dept = (new_version.get("department") or "").strip()
    if old_dept != new_dept:
        confidence = (
            "uncertain"
            if "Unidentified" in old_dept or "Unidentified" in new_dept
            else "high"
        )
        changes.append(
            {
                "changeType": "department",
                "field": "Department",
                "previous": old_dept or "Unidentified",
                "updated": new_dept or "Unidentified",
                "confidence": confidence,
            }
        )

    # 3. Compare Title / Category if modified
    if prev_version.get("title") != new_version.get("title"):
        changes.append(
            {
                "changeType": "detail",
                "field": "Notice Title",
                "previous": prev_version.get("title", ""),
                "updated": new_version.get("title", ""),
                "confidence": "high",
            }
        )

    if prev_version.get("category") != new_version.get("category"):
        changes.append(
            {
                "changeType": "detail",
                "field": "Category",
                "previous": prev_version.get("category", ""),
                "updated": new_version.get("category", ""),
                "confidence": "uncertain",
            }
        )

    # 4. Line-level diff for Schedules, Student Instructions & Other Details
    old_lines = _normalize_lines(prev_version.get("extractedText", ""))
    new_lines = _normalize_lines(new_version.get("extractedText", ""))

    matcher = SequenceMatcher(None, old_lines, new_lines)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue

        if tag == "replace":
            old_chunk = old_lines[i1:i2]
            new_chunk = new_lines[j1:j2]
            paired = min(len(old_chunk), len(new_chunk))
            for idx in range(paired):
                o_line = old_chunk[idx]
                n_line = new_chunk[idx]
                c_type, field_label = _classify_line_change(f"{o_line} {n_line}")
                changes.append(
                    {
                        "changeType": c_type,
                        "field": f"Modified {field_label}",
                        "previous": o_line[:240],
                        "updated": n_line[:240],
                        "confidence": "high",
                    }
                )
            for o_line in old_chunk[paired:]:
                c_type, field_label = _classify_line_change(o_line)
                changes.append(
                    {
                        "changeType": c_type,
                        "field": f"Removed {field_label}",
                        "previous": o_line[:240],
                        "updated": "— (Removed in revised version)",
                        "confidence": "high",
                    }
                )
            for n_line in new_chunk[paired:]:
                c_type, field_label = _classify_line_change(n_line)
                changes.append(
                    {
                        "changeType": c_type,
                        "field": f"Added {field_label}",
                        "previous": "— (Not in previous version)",
                        "updated": n_line[:240],
                        "confidence": "high",
                    }
                )

        elif tag == "delete":
            for o_line in old_lines[i1:i2]:
                c_type, field_label = _classify_line_change(o_line)
                changes.append(
                    {
                        "changeType": c_type,
                        "field": f"Removed {field_label}",
                        "previous": o_line[:240],
                        "updated": "— (Removed in revised version)",
                        "confidence": "high",
                    }
                )

        elif tag == "insert":
            for n_line in new_lines[j1:j2]:
                c_type, field_label = _classify_line_change(n_line)
                changes.append(
                    {
                        "changeType": c_type,
                        "field": f"Added {field_label}",
                        "previous": "— (Not in previous version)",
                        "updated": n_line[:240],
                        "confidence": "high",
                    }
                )

    # Deduplicate identical change entries while preserving order
    seen: set[tuple[str, str, str]] = set()
    unique_changes: list[dict] = []
    for ch in changes:
        key = (ch["field"], ch["previous"], ch["updated"])
        if key not in seen:
            seen.add(key)
            unique_changes.append(ch)

    if not unique_changes:
        return [], "No textual or metadata changes detected compared to the previous version."

    summary_parts: list[str] = []
    types_present = {ch["changeType"] for ch in unique_changes}
    if "deadline" in types_present:
        summary_parts.append("deadline/date updated")
    if "schedule" in types_present:
        summary_parts.append("schedule modified")
    if "instruction" in types_present:
        summary_parts.append("student instructions updated")
    if "department" in types_present:
        summary_parts.append("department updated")
    if "detail" in types_present and not summary_parts:
        summary_parts.append("notice details updated")

    change_summary = (
        f"Detected {len(unique_changes)} change(s): "
        + ", ".join(summary_parts).capitalize()
        + "."
    )
    return unique_changes, change_summary
