from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import re
import sqlite3
from typing import Literal, Optional, Union
import uuid

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db.database import (
    DEFAULT_DB_PATH,
    append_notice_version,
    count_unread_notifications,
    create_student,
    delete_notice,
    get_notice_by_id,
    get_notice_version_by_number,
    get_notice_versions,
    get_student_by_email,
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
    AuthLoginRequest,
    AuthLogoutResponse,
    AuthRegisterRequest,
    AuthUserResponse,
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
from app.services.notification_service import create_notifications_for_all_active_students
from app.services.password_service import (
    PasswordPolicyError,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.services.pdf_extractor import (
    MAX_PDF_SIZE_BYTES,
    PDFValidationError,
    extract_text_from_pdf,
)
from app.services.security_config import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    LoginRateLimiter,
    SESSION_COOKIE_NAME,
    generate_csrf_token,
    get_security_settings,
    validate_request_origin,
    verify_csrf_token,
)
from app.services.session_service import (
    create_session,
    revoke_session,
    validate_session,
)
from app.services.version_matcher import find_matching_notices

logger = logging.getLogger(__name__)
EMAIL_FORMAT_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _safe_generate_notifications(notice: dict, db_path) -> None:
    """Trigger notifications safely after notice persistence without failing ingestion."""
    try:
        create_notifications_for_all_active_students(
            notice,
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


def _set_auth_cookies(response: Response, raw_token: str, security_settings: dict) -> None:
    session_cfg = security_settings["sessionCookie"]
    csrf_cfg = security_settings["csrfCookie"]
    csrf_token = generate_csrf_token()

    response.set_cookie(
        key=session_cfg["key"],
        value=raw_token,
        httponly=session_cfg["httponly"],
        samesite=session_cfg["samesite"],
        secure=session_cfg["secure"],
        path=session_cfg["path"],
        max_age=session_cfg["max_age"],
    )
    response.set_cookie(
        key=csrf_cfg["key"],
        value=csrf_token,
        httponly=csrf_cfg["httponly"],
        samesite=csrf_cfg["samesite"],
        secure=csrf_cfg["secure"],
        path=csrf_cfg["path"],
        max_age=csrf_cfg["max_age"],
    )


def _clear_auth_cookies(response: Response, security_settings: dict) -> None:
    session_cfg = security_settings["sessionCookie"]
    csrf_cfg = security_settings["csrfCookie"]

    response.delete_cookie(
        key=session_cfg["key"],
        path=session_cfg["path"],
        httponly=session_cfg["httponly"],
        samesite=session_cfg["samesite"],
        secure=session_cfg["secure"],
    )
    response.delete_cookie(
        key=csrf_cfg["key"],
        path=csrf_cfg["path"],
        httponly=csrf_cfg["httponly"],
        samesite=csrf_cfg["samesite"],
        secure=csrf_cfg["secure"],
    )


def _enforce_trusted_origin(request: Request, security_settings: dict) -> None:
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if not validate_request_origin(
        origin,
        referer=referer,
        allowed_origins=security_settings["corsOrigins"],
    ):
        raise HTTPException(
            status_code=403,
            detail="Origin validation failed.",
        )


def _enforce_csrf_and_origin(request: Request, security_settings: dict) -> None:
    _enforce_trusted_origin(request, security_settings)

    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME)
    header_csrf = request.headers.get(CSRF_HEADER_NAME)
    if not verify_csrf_token(cookie_csrf, header_csrf):
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing CSRF token.",
        )


def _to_auth_user(student: dict) -> dict:
    return {
        "id": student["id"],
        "email": student["email"],
        "full_name": student["fullName"],
        "role": student["role"],
    }


def get_current_user(request: Request) -> dict:
    """Validate nr_session cookie and return the safe authenticated user record."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    validated = validate_session(raw_token, db_path=request.app.state.db_path)
    if not validated:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return validated["student"]


def require_student(current_user: dict = Depends(get_current_user)) -> dict:
    """Require an authenticated user with role 'student'."""
    if current_user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Student access required.")
    return current_user


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Require an authenticated user with role 'admin'."""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return current_user


def create_app(db_path=DEFAULT_DB_PATH) -> FastAPI:
    security_settings = get_security_settings()

    app = FastAPI(
        title="OPSIDIAN Notice Radar API",
        version="0.3.0",
        description="Local PDF Intelligence & Change Detection Engine (Milestone 3)",
        lifespan=lifespan,
    )
    app.state.db_path = db_path
    app.state.security_settings = security_settings
    app.state.login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60)
    app.state.auth_ip_rate_limiter = LoginRateLimiter(max_attempts=20, window_seconds=60)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=security_settings["corsOrigins"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health_check():
        return {"status": "ok", "service": "notice-radar-backend", "version": "0.3.0"}

    @app.post("/api/auth/register", response_model=AuthUserResponse, status_code=201)
    def register_student(body: AuthRegisterRequest, request: Request, response: Response):
        _enforce_trusted_origin(request, app.state.security_settings)

        client_ip = request.client.host if request.client else "unknown"
        if not app.state.auth_ip_rate_limiter.record_attempt(client_ip, "__all__"):
            raise HTTPException(
                status_code=429,
                detail="Too many authentication attempts. Please try again later.",
            )

        normalized_email = body.email.strip().lower()
        if not EMAIL_FORMAT_RE.match(normalized_email):
            raise HTTPException(status_code=422, detail="Invalid email address format.")

        clean_name = body.full_name.strip()
        if len(clean_name) < 2:
            raise HTTPException(
                status_code=422,
                detail="Full name must be at least 2 characters.",
            )

        try:
            password_hash = hash_password(body.password)
        except PasswordPolicyError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        student_id = f"STU-{uuid.uuid4().hex[:10].upper()}"
        try:
            student = create_student(
                student_id=student_id,
                email=normalized_email,
                full_name=clean_name,
                password_hash=password_hash,
                role="student",
                is_active=True,
                db_path=app.state.db_path,
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists.",
            ) from exc

        session = create_session(student["id"], db_path=app.state.db_path)
        _set_auth_cookies(response, session["rawToken"], app.state.security_settings)
        return _to_auth_user(student)

    @app.post("/api/auth/login", response_model=AuthUserResponse)
    def login_student(body: AuthLoginRequest, request: Request, response: Response):
        _enforce_trusted_origin(request, app.state.security_settings)

        normalized_email = body.email.strip().lower()
        client_ip = request.client.host if request.client else "unknown"

        if not app.state.auth_ip_rate_limiter.record_attempt(client_ip, "__all__"):
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Please try again later.",
            )

        if not app.state.login_rate_limiter.record_attempt(client_ip, normalized_email):
            raise HTTPException(
                status_code=429,
                detail="Too many login attempts. Please try again later.",
            )

        student = get_student_by_email(
            normalized_email,
            include_hash=True,
            db_path=app.state.db_path,
        )
        if not student:
            verify_dummy_password(body.password)
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        if not verify_password(body.password, student.get("passwordHash", "")):
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        if not student.get("isActive"):
            raise HTTPException(status_code=403, detail="Account is inactive.")

        app.state.login_rate_limiter.reset(client_ip, normalized_email)
        session = create_session(student["id"], db_path=app.state.db_path)
        _set_auth_cookies(response, session["rawToken"], app.state.security_settings)
        return _to_auth_user(student)

    @app.post("/api/auth/logout", response_model=AuthLogoutResponse)
    def logout_student(request: Request, response: Response):
        _enforce_csrf_and_origin(request, app.state.security_settings)

        raw_token = request.cookies.get(SESSION_COOKIE_NAME)
        if raw_token:
            validated = validate_session(raw_token, db_path=app.state.db_path)
            if validated:
                revoke_session(validated["session"]["id"], db_path=app.state.db_path)

        _clear_auth_cookies(response, app.state.security_settings)
        return {"logged_out": True}

    @app.get("/api/auth/me", response_model=AuthUserResponse)
    def get_current_auth_user(current_user: dict = Depends(get_current_user)):
        return _to_auth_user(current_user)

    @app.get("/api/notices", response_model=NoticeListResponse)
    def get_all_notices(_user: dict = Depends(get_current_user)):
        notices = list_notices(app.state.db_path)
        return {"notices": notices, "count": len(notices)}

    @app.get("/api/notices/{notice_id}", response_model=NoticeResponse)
    def get_single_notice(notice_id: str, _user: dict = Depends(get_current_user)):
        notice = get_notice_by_id(notice_id, app.state.db_path)
        if not notice:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )
        return notice

    @app.get("/api/notices/{notice_id}/versions", response_model=NoticeVersionsResponse)
    def get_versions_for_notice(notice_id: str, _user: dict = Depends(get_current_user)):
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
        _user: dict = Depends(get_current_user),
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
        request: Request,
        file: UploadFile = File(...),
        title: Optional[str] = Form(default=None),
        department: Optional[str] = Form(default=None),
        category: Optional[CategoryType] = Form(default=None),
        target_notice_id: Optional[str] = Form(default=None),
        match_action: Literal["auto", "new"] = Form(default="auto"),
        _admin: dict = Depends(require_admin),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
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
    def confirm_pending_match(
        body: ConfirmMatchRequest,
        request: Request,
        _admin: dict = Depends(require_admin),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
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
        current_student: dict = Depends(require_student),
    ):
        student_id = current_student["id"]
        items = list_notifications(
            student_id=student_id,
            unread_only=unread_only,
            limit=limit,
            db_path=app.state.db_path,
        )
        unread_count = count_unread_notifications(
            student_id=student_id,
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
    def read_single_notification(
        notification_id: str,
        request: Request,
        current_student: dict = Depends(require_student),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
        updated = mark_notification_read(
            notification_id=notification_id,
            student_id=current_student["id"],
            db_path=app.state.db_path,
        )
        if not updated:
            raise HTTPException(
                status_code=404,
                detail=f"Notification '{notification_id}' not found.",
            )
        return {"id": notification_id, "isRead": True}

    @app.post("/api/notifications/mark-all-read", response_model=MarkAllReadResponse)
    def read_all_notifications(
        request: Request,
        current_student: dict = Depends(require_student),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
        marked = mark_all_notifications_read(
            student_id=current_student["id"],
            db_path=app.state.db_path,
        )
        return {"markedCount": marked}

    @app.get("/api/preferences", response_model=StudentPreferencesResponse)
    def read_preferences(current_student: dict = Depends(require_student)):
        return get_student_preferences(
            student_id=current_student["id"],
            db_path=app.state.db_path,
        )

    @app.put("/api/preferences", response_model=StudentPreferencesResponse)
    def update_preferences(
        body: StudentPreferencesUpdateRequest,
        request: Request,
        current_student: dict = Depends(require_student),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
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
            student_id=current_student["id"],
            db_path=app.state.db_path,
        )

    @app.delete("/api/notices/{notice_id}", response_model=DeleteResponse)
    def remove_notice(
        notice_id: str,
        request: Request,
        _admin: dict = Depends(require_admin),
    ):
        _enforce_csrf_and_origin(request, app.state.security_settings)
        deleted = delete_notice(notice_id, app.state.db_path)
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail=f"Notice '{notice_id}' not found.",
            )
        return {"deleted": True, "id": notice_id}

    return app


app = create_app()
