from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import (
    DEFAULT_DB_PATH,
    delete_notice,
    get_notice_by_id,
    init_db,
    insert_notice,
    list_notices,
)
from app.models.schemas import (
    CategoryType,
    DeleteResponse,
    NoticeListResponse,
    NoticeResponse,
)
from app.services.notice_analyzer import analyze_notice_text
from app.services.pdf_extractor import (
    MAX_PDF_SIZE_BYTES,
    PDFValidationError,
    extract_text_from_pdf,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(app.state.db_path)
    yield


def create_app(db_path=DEFAULT_DB_PATH) -> FastAPI:
    app = FastAPI(
        title="OPSIDIAN Notice Radar API",
        version="0.2.0",
        description="Local PDF Intelligence Engine for Notice Radar (Milestone 2)",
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
        return {"status": "ok", "service": "notice-radar-backend"}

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

    @app.post("/api/notices/upload", response_model=NoticeResponse, status_code=201)
    async def upload_pdf_notice(
        file: UploadFile = File(...),
        title: Optional[str] = Form(default=None),
        department: Optional[str] = Form(default=None),
        category: Optional[CategoryType] = Form(default=None),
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
        )
        insert_notice(analyzed, app.state.db_path)
        return analyzed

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
