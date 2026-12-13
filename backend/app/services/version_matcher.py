from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import re


REVISION_NOISE_RE = re.compile(
    r"\b(revised|updated|modified|corrigendum|addendum|amendment|v\d+|version\s*\d+)\b",
    re.IGNORECASE,
)

NOTICE_REF_RE = re.compile(r"\bNR-(?:PDF-)?[A-Z0-9]{4,10}\b", re.IGNORECASE)


def _normalize_title(title: str) -> str:
    cleaned = REVISION_NOISE_RE.sub("", title or "")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    stopwords = {"the", "and", "for", "with", "that", "this", "from", "are", "was", "have"}
    return {w for w in words if w not in stopwords}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass
class MatchAssessment:
    decision: str  # "none" | "confirm" | "auto_merge"
    best_notice_id: str | None
    candidates: list[dict]


def find_matching_notices(
    new_notice: dict,
    existing_notices: list[dict],
) -> MatchAssessment:
    """Conservatively check if a newly uploaded notice revises an existing one.

    Thresholds:
    - score >= 0.80: high-confidence match ('auto_merge')
    - 0.42 <= score < 0.80: uncertain match ('confirm' — ask user before merging)
    - score < 0.42: no match ('none')
    """
    if not existing_notices:
        return MatchAssessment(decision="none", best_notice_id=None, candidates=[])

    new_norm_title = _normalize_title(new_notice.get("title", ""))
    new_title_tokens = _tokenize(new_norm_title)
    new_text_tokens = _tokenize(new_notice.get("extractedText", ""))
    new_dept = (new_notice.get("department") or "").strip().lower()
    new_refs = {
        m.group(0).upper()
        for m in NOTICE_REF_RE.finditer(
            f"{new_notice.get('title', '')}\n{new_notice.get('extractedText', '')}"
        )
    }

    scored: list[dict] = []

    for existing in existing_notices:
        if existing.get("isDemo"):
            continue

        reasons: list[str] = []
        score = 0.0

        ex_id = existing["id"].upper()
        ex_norm_title = _normalize_title(existing.get("title", ""))
        ex_title_tokens = _tokenize(ex_norm_title)
        ex_text_tokens = _tokenize(existing.get("extractedText", ""))
        ex_dept = (existing.get("department") or "").strip().lower()

        # 1. Explicit notice ID reference inside the new PDF
        if ex_id in new_refs:
            score += 0.55
            reasons.append(f"References existing ID {existing['id']}")

        # 2. Title similarity
        title_seq = SequenceMatcher(None, new_norm_title, ex_norm_title).ratio()
        title_jac = _jaccard(new_title_tokens, ex_title_tokens)
        title_sim = max(title_seq, title_jac)

        if new_norm_title and new_norm_title == ex_norm_title:
            score += 0.55
            reasons.append("Exact normalized title match")
        elif title_sim >= 0.72:
            score += 0.42 * title_sim
            reasons.append(f"High title similarity ({int(title_sim * 100)}%)")
        elif title_sim >= 0.45:
            score += 0.30 * title_sim
            reasons.append(f"Partial title overlap ({int(title_sim * 100)}%)")
        elif title_sim >= 0.15 and new_dept and new_dept == ex_dept:
            score += 0.18
            reasons.append(f"Shared topic keywords ({int(title_sim * 100)}%)")

        # 3. Department match
        if (
            new_dept
            and ex_dept
            and new_dept != "unidentified department"
            and ex_dept != "unidentified department"
            and new_dept == ex_dept
        ):
            score += 0.15
            reasons.append(f"Same department ({existing['department']})")

        # 4. Extracted text similarity
        text_jac = _jaccard(new_text_tokens, ex_text_tokens)
        if text_jac >= 0.45:
            score += 0.32 * text_jac
            reasons.append(f"Document content overlap ({int(text_jac * 100)}%)")
        elif text_jac >= 0.15:
            score += 0.25 * text_jac + 0.10
            reasons.append(f"Moderate content overlap ({int(text_jac * 100)}%)")

        score = round(min(score, 1.0), 2)
        if score >= 0.42:
            scored.append(
                {
                    "noticeId": existing["id"],
                    "title": existing["title"],
                    "department": existing["department"],
                    "version": existing.get("version", 1),
                    "score": score,
                    "reasons": reasons or ["Partial metadata similarity"],
                }
            )

    scored.sort(key=lambda item: item["score"], reverse=True)
    top_candidates = scored[:3]

    if not top_candidates:
        return MatchAssessment(decision="none", best_notice_id=None, candidates=[])

    best = top_candidates[0]
    if best["score"] >= 0.80:
        return MatchAssessment(
            decision="auto_merge",
            best_notice_id=best["noticeId"],
            candidates=top_candidates,
        )

    return MatchAssessment(
        decision="confirm",
        best_notice_id=best["noticeId"],
        candidates=top_candidates,
    )
