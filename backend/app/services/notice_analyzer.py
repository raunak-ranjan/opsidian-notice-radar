from __future__ import annotations

from datetime import date, datetime, timezone
import re
from typing import Optional

from app.models.schemas import (
    CategoryType,
    DeadlineStatusType,
    DetectedDateItem,
    FieldProvenance,
)

CATEGORY_KEYWORDS: dict[CategoryType, list[str]] = {
    "Examinations": [
        "exam",
        "examination",
        "end-semester",
        "mid-semester",
        "admit card",
        "hall ticket",
        "revaluation",
        "backlog",
        "timetable",
        "viva",
        "practical",
        "invigilation",
    ],
    "Placements": [
        "placement",
        "internship",
        "hiring",
        "recruitment",
        "campus drive",
        "cgpa",
        "resume",
        "ctc",
        "package",
        "shortlist",
        "t&p",
        "training & placement",
    ],
    "Scholarships": [
        "scholarship",
        "financial aid",
        "merit-cum-means",
        "fee waiver",
        "stipend",
        "income certificate",
        "freeship",
        "fellowship",
    ],
    "Events": [
        "hackathon",
        "workshop",
        "seminar",
        "symposium",
        "fest",
        "conference",
        "webinar",
        "demo day",
        "competition",
        "auditorium",
    ],
    "Academics": [
        "elective",
        "syllabus",
        "curriculum",
        "course registration",
        "pre-registration",
        "attendance",
        "credit",
        "academic calendar",
        "classes commence",
        "semester",
    ],
    "Administration": [
        "hostel",
        "mess",
        "warden",
        "maintenance",
        "id card",
        "transport",
        "library",
        "circular",
        "holiday",
        "office order",
        "security",
    ],
}

DEPARTMENT_PATTERNS = [
    r"(Controller of Examinations)",
    r"(Training\s*(?:&|and)\s*Placement Cell)",
    r"(Dean of Academic Affairs)",
    r"(Student Welfare(?:\s*(?:&|and)\s*Financial Aid)?)",
    r"(Chief Warden Office)",
    r"(Office of the (?:Registrar|Dean|Principal|Director|Controller)[^\n,]*)",
    r"(Department of [A-Z][A-Za-z &\-,]{3,60})",
    r"(School of [A-Z][A-Za-z &\-,]{3,60})",
]

DEADLINE_CUE_RE = re.compile(
    r"(deadline|last\s+date|due\s+date|on\s+or\s+before|closing\s+date|latest\s+by|cutoff|(?:submit|apply|register|upload|complete)\b.{0,30}\bby\b)",
    re.IGNORECASE,
)

ACTION_CUE_RE = re.compile(
    r"\b(must|required\s+to|submit|register|report|upload|bring|complete|apply|verify|ensure|attend|collect)\b",
    re.IGNORECASE,
)

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DATE_PATTERNS = [
    # YYYY-MM-DD
    (re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b"), "ymd"),
    # DD/MM/YYYY or DD-MM-YYYY
    (re.compile(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d{2})\b"), "dmy"),
    # Month DD, YYYY (e.g., December 21, 2026 or Dec 21 2026)
    (
        re.compile(
            r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b",
            re.IGNORECASE,
        ),
        "mdy_word",
    ),
    # DD Month YYYY (e.g., 21 December 2026)
    (
        re.compile(
            r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?),?\s+(20\d{2})\b",
            re.IGNORECASE,
        ),
        "dmy_word",
    ),
]


def _parse_date_match(match: re.Match, kind: str) -> Optional[date]:
    try:
        if kind == "ymd":
            y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
        elif kind == "dmy":
            d, m, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
        elif kind == "mdy_word":
            m = MONTH_MAP[match.group(1).lower()]
            d = int(match.group(2))
            y = int(match.group(3))
        elif kind == "dmy_word":
            d = int(match.group(1))
            m = MONTH_MAP[match.group(2).lower()]
            y = int(match.group(3))
        else:
            return None
        return date(y, m, d)
    except (ValueError, KeyError):
        return None


def extract_title(text: str, filename: str) -> tuple[str, str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # Prefer explicit Subject / Title line if present
    for line in lines[:10]:
        subj_match = re.match(r"^(?:subject|title|notice)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if subj_match and len(subj_match.group(1).strip()) >= 5:
            return subj_match.group(1).strip()[:140], "extracted"

    # Otherwise take the first meaningful line that isn't just a date or reference number
    for line in lines[:8]:
        if len(line) < 6:
            continue
        if re.match(r"^(ref|date|no\.?|circular\s*no)\b", line, re.IGNORECASE):
            continue
        return line[:140], "extracted"

    cleaned_name = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    cleaned_name = re.sub(r"[_-]+", " ", cleaned_name).strip()
    return (cleaned_name or "Untitled PDF Notice"), "inferred"


def extract_department(text: str) -> tuple[str, str]:
    for pattern in DEPARTMENT_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            dept = re.sub(r"\s+", " ", match.group(1)).strip(" .:-")
            if len(dept) >= 4:
                return dept, "extracted"
    return "Unidentified Department", "not_found"


def infer_category(text: str) -> CategoryType:
    lowered = text.lower()
    scores: dict[CategoryType, int] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(lowered.count(kw) for kw in keywords)
        if score > 0:
            scores[category] = score

    if not scores:
        return "Administration"
    return max(scores, key=scores.get)


def extract_dates_and_deadline(
    text: str,
    reference_date: Optional[date] = None,
) -> tuple[list[DetectedDateItem], Optional[str], DeadlineStatusType, Optional[int], str]:
    ref_today = reference_date or datetime.now(timezone.utc).date()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    found_dates: list[DetectedDateItem] = []
    seen_pairs: set[tuple[str, str]] = set()

    for line in lines:
        is_deadline_line = bool(DEADLINE_CUE_RE.search(line))
        for regex, kind in DATE_PATTERNS:
            for match in regex.finditer(line):
                parsed = _parse_date_match(match, kind)
                if not parsed:
                    continue
                iso_str = parsed.isoformat()
                raw = match.group(0)
                key = (iso_str, line[:80])
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                found_dates.append(
                    DetectedDateItem(
                        raw_text=raw,
                        iso_date=iso_str,
                        context=line[:180],
                        is_deadline_candidate=is_deadline_line,
                    )
                )

    if not found_dates:
        return [], None, "missing_or_uncertain", None, "not_found"

    deadline_candidates = [d for d in found_dates if d.is_deadline_candidate]
    chosen: Optional[DetectedDateItem] = None
    provenance = "not_found"

    if deadline_candidates:
        # Prefer earliest upcoming deadline candidate, otherwise latest candidate
        upcoming_cands = [
            d for d in deadline_candidates
            if date.fromisoformat(d.iso_date) >= ref_today
        ]
        if upcoming_cands:
            chosen = min(upcoming_cands, key=lambda d: d.iso_date)
        else:
            chosen = max(deadline_candidates, key=lambda d: d.iso_date)
        provenance = "extracted"
    elif len(found_dates) == 1:
        # Single date mentioned without explicit deadline keyword -> mark inferred
        chosen = found_dates[0]
        provenance = "inferred"
    else:
        # Multiple dates with no explicit deadline cue -> uncertain, do not invent
        return found_dates, None, "missing_or_uncertain", None, "not_found"

    chosen_date = date.fromisoformat(chosen.iso_date)
    days_left = (chosen_date - ref_today).days

    if days_left < 0:
        status: DeadlineStatusType = "expired"
    elif days_left <= 7:
        status = "urgent"
    else:
        status = "upcoming"

    deadline_iso = f"{chosen.iso_date}T17:00:00Z"
    return found_dates, deadline_iso, status, days_left, provenance


def extract_actions_and_summary(text: str) -> tuple[str, list[str]]:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
    actions: list[str] = []

    for line in lines:
        cleaned = line.lstrip("•-*0123456789.) ").strip()
        if len(cleaned) < 15:
            continue
        if ACTION_CUE_RE.search(cleaned) and cleaned not in actions:
            actions.append(cleaned[:220])
        if len(actions) >= 5:
            break

    # Build a concise summary from body lines
    body_lines = [ln for ln in lines if len(ln) >= 25]
    summary_source = " ".join(body_lines[:3]) if body_lines else " ".join(lines[:3])
    summary = summary_source[:320].strip()
    if len(summary_source) > 320:
        summary = summary.rstrip() + "..."
    if not summary:
        summary = "Extracted PDF notice text available in full detail view."

    return summary, actions


def analyze_notice_text(
    text: str,
    filename: str,
    page_count: int,
    notice_id: str,
    title_override: Optional[str] = None,
    department_override: Optional[str] = None,
    category_override: Optional[CategoryType] = None,
    reference_date: Optional[date] = None,
    extraction_method: str = "pdf_text",
    ocr_confidence: Optional[float] = None,
    low_confidence_warning: bool = False,
) -> dict:
    def _tag_extracted_source(base_source: str) -> str:
        if extraction_method == "ocr" and base_source == "extracted":
            return "ocr_low_confidence" if low_confidence_warning else "ocr_extracted"
        return base_source

    extracted_title, title_prov = extract_title(text, filename)
    if title_override and title_override.strip():
        final_title = title_override.strip()
        title_prov = "user_override"
    else:
        final_title = extracted_title
        title_prov = _tag_extracted_source(title_prov)

    extracted_dept, dept_prov = extract_department(text)
    if department_override and department_override.strip():
        final_dept = department_override.strip()
        dept_prov = "user_override"
    else:
        final_dept = extracted_dept
        dept_prov = _tag_extracted_source(dept_prov)

    if category_override:
        final_category: CategoryType = category_override
        cat_prov = "user_override"
    else:
        final_category = infer_category(text)
        cat_prov = "inferred"

    important_dates, deadline_iso, deadline_status, days_left, deadline_prov = (
        extract_dates_and_deadline(text, reference_date=reference_date)
    )
    deadline_prov = _tag_extracted_source(deadline_prov)

    summary, key_points = extract_actions_and_summary(text)

    if deadline_status in ("urgent", "expired"):
        urgency = "high"
    elif deadline_status == "upcoming":
        urgency = "medium"
    else:
        urgency = "low"

    return {
        "id": notice_id,
        "title": final_title,
        "category": final_category,
        "department": final_dept,
        "publishedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "deadline": deadline_iso,
        "deadlineStatus": deadline_status,
        "daysUntilDeadline": days_left,
        "urgency": urgency,
        "version": 1,
        "changeDetected": False,
        "changeSummary": None,
        "changes": [],
        "summary": summary,
        "keyPoints": key_points,
        "importantDates": [d.model_dump() for d in important_dates],
        "extractedText": text,
        "sourceFile": filename,
        "pageCount": page_count,
        "extractionMethod": extraction_method,
        "ocrConfidence": ocr_confidence,
        "lowConfidenceWarning": low_confidence_warning,
        "provenance": FieldProvenance(
            title=title_prov,
            department=dept_prov,
            category=cat_prov,
            deadline=deadline_prov,
        ).model_dump(),
        "isDemo": False,
    }
