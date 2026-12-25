from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from typing import Literal, Optional, Union
import uuid

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db.database import (
    DEFAULT_DB_PATH,
    append_notice_version,
    count_unread_notifications,
    delete_notice,
    get_notice_by_id,
    get_notice_version_by_number,
    get_notice_versions,
    get_student_preferences,
    init_db,
    insert_notice,
    list_notices,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    pop_pending_upload,
    save_pending_upload,
    upsert_student_preferences,
)
from app.models.schemas import (
    CategoryType,
    ConfirmMatchRequest,
    DeleteResponse,
    MarkAllReadResponse,
    NoticeDiffResponse,
    NoticeListResponse,
    NoticeResponse,
    NoticeVersionsResponse,
    NotificationListResponse,
    NotificationReadResponse,
    StudentPreferencesResponse,
    StudentPreferencesUpdateRequest,
    UploadMatchPendingResponse,
)
from app.services.change_detector import detect_notice_changes
from app.services.notice_analyzer import analyze_notice_text
from app.services.notification_service import create_notifications_for_notice
from app.services.pdf_extractor import (
    MAX_PDF_SIZE_BYTES,
    PDFValidationError,
    extract_text_from_pdf,
)
from app.services.version_matcher import find_matching_notices

logger = logging.getLogger(__name__)


def _safe_generate_notifications(notice: dict, db_path) -> None:
    """Trigger notifications safely after notice persistence without failing ingestion."""
    try:
        create_notifications_for_notice(
            notice,
            student_id="default-student",
            db_path=db_path,
        )
    except Exception:
        logger.exception(
            "Notification generation failed after persisting notice_id=%s version=%s",
            notice.get("id"),
            notice.get("version"),
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(app.state.db_path)
    yield


def _merge_as_revision(target_id: str, analyzed: dict, db_path) -> dict:
    existing = get_notice_by_id(target_id, db_path)
    if not existing:
        raise HTTPException(
            status_code=404,
            detail=f"Target notice '{target_id}' not found.",
        )

    prev_version_num = int(existing.get("version", 1))
    prev_version = (
        get_notice_version_by_number(target_id, prev_version_num, db_path)
        or existing
    )

    changes, change_summary = detect_notice_changes(prev_version, analyzed)
    return append_notice_version(
        notice_id=target_id,
        new_version_data=analyzed,
        changes=changes,
        change_summary=change_summary,
        db_path=db_path,
    )


def create_app(db_path=DEFAULT_DB_PATH) -> FastAPI:
    app = FastAPI(
        title="OPSIDIAN Notice Radar API",
        version="0.3.0",
        description="Local PDF Intelligence & Change Detection Engine (Milestone 3)",
        lifespan=lifespan,
    )
    app.state.db_path = db_path

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health_check():
        return {"status": "ok", "service": "notice-radar-backend", "version": "0.3.0"}

    @app.get("/api/notices", response_model=NoticeListResponse)
    def get_all_notices():
        notices = list_notices(app.state.db_path)
        return {"notices": notices, "count": len(notices)}

    @app.get("/api/notices/{notice_id}", response_model=NoticeResponse)
    def get_single_notice(notice_id: str):
        notice = get_notice_by_id(notice_id, app.state.db_path)
        if not notice:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )
        return notice

    @app.get("/api/notices/{notice_id}/versions", response_model=NoticeVersionsResponse)
    def get_versions_for_notice(notice_id: str):
        notice = get_notice_by_id(notice_id, app.state.db_path)
        if not notice:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )
        versions, changes = get_notice_versions(notice_id, app.state.db_path)
        return {
            "noticeId": notice_id,
            "currentVersion": notice["version"],
            "versions": versions,
            "changes": changes,
        }

    @app.get("/api/notices/{notice_id}/diff", response_model=NoticeDiffResponse)
    def get_notice_version_diff(
        notice_id: str,
        from_version: Optional[int] = Query(default=None, ge=1),
        to_version: Optional[int] = Query(default=None, ge=1),
    ):
        notice = get_notice_by_id(notice_id, app.state.db_path)
        if not notice:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )

        current_ver = int(notice["version"])
        target_to = to_version or current_ver
        target_from = from_version or max(1, target_to - 1)

        if target_from >= target_to:
            raise HTTPException(
                status_code=400,
                detail="'from_version' must be less than 'to_version'.",
            )

        v_from = get_notice_version_by_number(notice_id, target_from, app.state.db_path)
        v_to = get_notice_version_by_number(notice_id, target_to, app.state.db_path)
        if not v_from or not v_to:
            raise HTTPException(
                status_code=404,
                detail=f"Requested version(s) {target_from} or {target_to} not found for '{notice_id}'.",
            )

        changes, summary = detect_notice_changes(v_from, v_to)
        enriched = [
            {**ch, "fromVersion": target_from, "toVersion": target_to}
            for ch in changes
        ]
        return {
            "noticeId": notice_id,
            "fromVersion": target_from,
            "toVersion": target_to,
            "changeSummary": summary,
            "changes": enriched,
        }

    @app.post(
        "/api/notices/upload",
        response_model=Union[NoticeResponse, UploadMatchPendingResponse],
        status_code=201,
    )
    async def upload_pdf_notice(
        file: UploadFile = File(...),
        title: Optional[str] = Form(default=None),
        department: Optional[str] = Form(default=None),
        category: Optional[CategoryType] = Form(default=None),
        target_notice_id: Optional[str] = Form(default=None),
        match_action: Literal["auto", "new"] = Form(default="auto"),
    ):
        file_bytes = await file.read(MAX_PDF_SIZE_BYTES + 1)
        try:
            extracted = extract_text_from_pdf(
                file_bytes=file_bytes,
                filename=file.filename or "",
                content_type=file.content_type,
            )
        except PDFValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        notice_id = f"NR-PDF-{uuid.uuid4().hex[:6].upper()}"
        analyzed = analyze_notice_text(
            text=extracted.text,
            filename=extracted.filename,
            page_count=extracted.page_count,
            notice_id=notice_id,
            title_override=title,
            department_override=department,
            category_override=category,
            extraction_method=extracted.extraction_method,
            ocr_confidence=extracted.ocr_confidence,
            low_confidence_warning=extracted.low_confidence_warning,
        )

        # Case 1: User explicitly chose a target notice to revise
        if target_notice_id and target_notice_id.strip():
            updated = _merge_as_revision(
                target_notice_id.strip(), analyzed, app.state.db_path
            )
            _safe_generate_notifications(updated, app.state.db_path)
            return updated

        # Case 2: Auto-match check against existing notices (unless user forced 'new')
        if match_action == "auto":
            existing_notices = list_notices(app.state.db_path)
            assessment = find_matching_notices(analyzed, existing_notices)

            if assessment.decision == "auto_merge" and assessment.best_notice_id:
                updated = _merge_as_revision(
                    assessment.best_notice_id, analyzed, app.state.db_path
                )
                _safe_generate_notifications(updated, app.state.db_path)
                return updated

            if assessment.decision == "confirm" and assessment.candidates:
                pending_id = f"PEND-{uuid.uuid4().hex[:8].upper()}"
                save_pending_upload(
                    pending_id=pending_id,
                    notice_data=analyzed,
                    candidates=assessment.candidates,
                    db_path=app.state.db_path,
                )
                pending_payload = UploadMatchPendingResponse(
                    pendingId=pending_id,
                    message=(
                        "This PDF may be a revised version of an existing notice. "
                        "Please confirm whether to merge it as a new version or save it as a separate notice."
                    ),
                    extractedNotice=NoticeResponse(**analyzed),
                    candidates=assessment.candidates,
                )
                return JSONResponse(
                    status_code=202,
                    content=pending_payload.model_dump(),
                )

        # Case 3: No match or user requested 'new'
        insert_notice(analyzed, app.state.db_path)
        _safe_generate_notifications(analyzed, app.state.db_path)
        return analyzed

    @app.post("/api/notices/confirm-match", response_model=NoticeResponse, status_code=201)
    def confirm_pending_match(body: ConfirmMatchRequest):
        pending = pop_pending_upload(body.pendingId, app.state.db_path)
        if not pending:
            raise HTTPException(
                status_code=404,
                detail=f"Pending upload '{body.pendingId}' not found or already resolved.",
            )

        analyzed, candidates = pending
        if body.action == "create_new":
            insert_notice(analyzed, app.state.db_path)
            _safe_generate_notifications(analyzed, app.state.db_path)
            return analyzed

        target_id = body.targetNoticeId or (
            candidates[0]["noticeId"] if candidates else None
        )
        if not target_id:
            raise HTTPException(
                status_code=400,
                detail="No targetNoticeId provided for merge.",
            )

        updated = _merge_as_revision(target_id, analyzed, app.state.db_path)
        _safe_generate_notifications(updated, app.state.db_path)
        return updated

    @app.get("/api/notifications", response_model=NotificationListResponse)
    def get_notifications(
        unread_only: bool = Query(default=False),
        limit: int = Query(default=50, ge=1, le=200),
    ):
        items = list_notifications(
            student_id="default-student",
            unread_only=unread_only,
            limit=limit,
            db_path=app.state.db_path,
        )
        unread_count = count_unread_notifications(
            student_id="default-student",
            db_path=app.state.db_path,
        )
        return {
            "notifications": items,
            "count": len(items),
            "unreadCount": unread_count,
        }

    @app.patch(
        "/api/notifications/{notification_id}/read",
        response_model=NotificationReadResponse,
    )
    def read_single_notification(notification_id: str):
        updated = mark_notification_read(
            notification_id=notification_id,
            student_id="default-student",
            db_path=app.state.db_path,
        )
        if not updated:
            raise HTTPException(
                status_code=404,
                detail=f"Notification '{notification_id}' not found.",
            )
        return {"id": notification_id, "isRead": True}

    @app.post("/api/notifications/mark-all-read", response_model=MarkAllReadResponse)
    def read_all_notifications():
        marked = mark_all_notifications_read(
            student_id="default-student",
            db_path=app.state.db_path,
        )
        return {"markedCount": marked}

    @app.get("/api/preferences", response_model=StudentPreferencesResponse)
    def read_preferences():
        return get_student_preferences(
            student_id="default-student",
            db_path=app.state.db_path,
        )

    @app.put("/api/preferences", response_model=StudentPreferencesResponse)
    def update_preferences(body: StudentPreferencesUpdateRequest):
        cleaned = {
            "categories": body.categories,
            "departments": [d.strip() for d in body.departments if d.strip()],
            "courseKeywords": [k.strip() for k in body.courseKeywords if k.strip()],
            "semesterKeywords": [s.strip() for s in body.semesterKeywords if s.strip()],
            "importantOnly": body.importantOnly,
            "inAppEnabled": body.inAppEnabled,
        }
        return upsert_student_preferences(
            cleaned,
            student_id="default-student",
            db_path=app.state.db_path,
        )

    @app.delete("/api/notices/{notice_id}", response_model=DeleteResponse)
    def remove_notice(notice_id: str):
        deleted = delete_notice(notice_id, app.state.db_path)
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )
        return {"deleted": True, "id": notice_id}

    return app


app = create_app()
