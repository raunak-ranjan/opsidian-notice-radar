from datetime import date

from app.services.notice_analyzer import (
    analyze_notice_text,
    extract_dates_and_deadline,
)


def test_deadline_urgent_within_7_days():
    ref = date(2026, 12, 13)
    text = "Students must submit the form. Last date: 2026-12-17."
    dates, deadline_iso, status, days_left, prov = extract_dates_and_deadline(
        text, reference_date=ref
    )
    assert len(dates) == 1
    assert deadline_iso == "2026-12-17T17:00:00Z"
    assert status == "urgent"
    assert days_left == 4
    assert prov == "extracted"


def test_deadline_upcoming_over_7_days():
    ref = date(2026, 12, 13)
    text = "Submit by December 28, 2026 at the academic office."
    _, deadline_iso, status, days_left, prov = extract_dates_and_deadline(
        text, reference_date=ref
    )
    assert deadline_iso == "2026-12-28T17:00:00Z"
    assert status == "upcoming"
    assert days_left == 15
    assert prov == "extracted"


def test_deadline_expired():
    ref = date(2026, 12, 13)
    text = "Registration deadline was 05/12/2026."
    _, deadline_iso, status, days_left, prov = extract_dates_and_deadline(
        text, reference_date=ref
    )
    assert deadline_iso == "2026-12-05T17:00:00Z"
    assert status == "expired"
    assert days_left == -8
    assert prov == "extracted"


def test_deadline_missing_or_uncertain():
    ref = date(2026, 12, 13)
    text = "General library maintenance notice. No dates are mentioned here."
    dates, deadline_iso, status, days_left, prov = extract_dates_and_deadline(
        text, reference_date=ref
    )
    assert dates == []
    assert deadline_iso is None
    assert status == "missing_or_uncertain"
    assert days_left is None
    assert prov == "not_found"


def test_analyze_notice_extracts_fields_and_provenance():
    ref = date(2026, 12, 13)
    text = (
        "Training & Placement Cell\n"
        "Subject: Summer 2027 Internship Hiring Drive\n"
        "Eligible students must upload their resume by 2026-12-18.\n"
        "Minimum CGPA 7.5 required to register for the online assessment."
    )
    result = analyze_notice_text(
        text=text,
        filename="tnp_drive.pdf",
        page_count=1,
        notice_id="NR-PDF-TEST01",
        reference_date=ref,
    )
    assert result["title"] == "Summer 2027 Internship Hiring Drive"
    assert result["department"] == "Training & Placement Cell"
    assert result["category"] == "Placements"
    assert result["deadlineStatus"] == "urgent"
    assert result["provenance"]["title"] == "extracted"
    assert result["provenance"]["department"] == "extracted"
    assert result["provenance"]["category"] == "inferred"
    assert result["provenance"]["deadline"] == "extracted"
    assert len(result["keyPoints"]) >= 1
    assert "Summer 2027 Internship Hiring Drive" in result["extractedText"]
