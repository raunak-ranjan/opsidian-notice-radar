from typing import Literal, Optional
from pydantic import BaseModel, Field

CategoryType = Literal[
    "Academics",
    "Examinations",
    "Placements",
    "Events",
    "Scholarships",
    "Administration",
]

DeadlineStatusType = Literal[
    "upcoming",
    "urgent",
    "expired",
    "missing_or_uncertain",
]

ProvenanceSource = Literal[
    "extracted",
    "ocr_extracted",
    "ocr_low_confidence",
    "inferred",
    "user_override",
    "not_found",
]

ExtractionMethodType = Literal["pdf_text", "ocr"]

ChangeType = Literal[
    "deadline",
    "schedule",
    "department",
    "instruction",
    "detail",
]

ChangeConfidence = Literal["high", "uncertain"]


class FieldProvenance(BaseModel):
    title: ProvenanceSource
    department: ProvenanceSource
    category: ProvenanceSource
    deadline: ProvenanceSource


class DetectedDateItem(BaseModel):
    raw_text: str
    iso_date: str
    context: str
    is_deadline_candidate: bool = False


class NoticeChangeItem(BaseModel):
    changeType: ChangeType = "detail"
    field: str
    previous: str
    updated: str
    confidence: ChangeConfidence = "high"
    fromVersion: Optional[int] = None
    toVersion: Optional[int] = None


class NoticeVersionRecord(BaseModel):
    noticeId: str
    version: int
    title: str
    category: CategoryType
    department: str
    publishedAt: str
    deadline: Optional[str] = None
    deadlineStatus: DeadlineStatusType
    daysUntilDeadline: Optional[int] = None
    urgency: Literal["high", "medium", "low"]
    summary: str
    keyPoints: list[str] = Field(default_factory=list)
    importantDates: list[DetectedDateItem] = Field(default_factory=list)
    extractedText: str
    sourceFile: str
    pageCount: int
    extractionMethod: ExtractionMethodType = "pdf_text"
    ocrConfidence: Optional[float] = None
    lowConfidenceWarning: bool = False
    provenance: FieldProvenance


class NoticeResponse(BaseModel):
    id: str
    title: str
    category: CategoryType
    department: str
    publishedAt: str
    deadline: Optional[str] = None
    deadlineStatus: DeadlineStatusType
    daysUntilDeadline: Optional[int] = None
    urgency: Literal["high", "medium", "low"]
    version: int = 1
    changeDetected: bool = False
    changeSummary: Optional[str] = None
    changes: list[dict] = Field(default_factory=list)
    summary: str
    keyPoints: list[str] = Field(default_factory=list)
    importantDates: list[DetectedDateItem] = Field(default_factory=list)
    extractedText: str
    sourceFile: str
    pageCount: int
    extractionMethod: ExtractionMethodType = "pdf_text"
    ocrConfidence: Optional[float] = None
    lowConfidenceWarning: bool = False
    provenance: FieldProvenance
    isDemo: bool = False


class NoticeListResponse(BaseModel):
    notices: list[NoticeResponse]
    count: int


class NoticeVersionsResponse(BaseModel):
    noticeId: str
    currentVersion: int
    versions: list[NoticeVersionRecord]
    changes: list[NoticeChangeItem]


class NoticeDiffResponse(BaseModel):
    noticeId: str
    fromVersion: int
    toVersion: int
    changeSummary: str
    changes: list[NoticeChangeItem]


class MatchCandidate(BaseModel):
    noticeId: str
    title: str
    department: str
    version: int
    score: float
    reasons: list[str]


class UploadMatchPendingResponse(BaseModel):
    status: Literal["confirmation_required"] = "confirmation_required"
    pendingId: str
    message: str
    extractedNotice: NoticeResponse
    candidates: list[MatchCandidate]


class ConfirmMatchRequest(BaseModel):
    pendingId: str
    action: Literal["merge", "create_new"]
    targetNoticeId: Optional[str] = None


class DeleteResponse(BaseModel):
    deleted: bool
    id: str
