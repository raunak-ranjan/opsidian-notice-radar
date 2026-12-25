# Notice Radar — Local Python Backend

Real PDF intelligence engine for **OPSIDIAN Notice Radar** (Milestone 2).  
Built with Python 3.11.9, FastAPI, Uvicorn, PyMuPDF, SQLite, and Pydantic.

## Features

- **PDF Validation:** Accepts PDF files up to 5 MB, rejects empty/corrupt/non-PDF files, and detects scanned/image-only PDFs (reporting that OCR is not supported yet).
- **Text Extraction:** Real text extraction using PyMuPDF (`fitz`).
- **Notice Analysis:** Extracts or infers title, department (when identifiable), category (`Academics`, `Examinations`, `Placements`, `Events`, `Scholarships`, `Administration`), important dates/deadlines (`upcoming`, `urgent`, `expired`, `missing_or_uncertain`), required student actions, and full original text with provenance (`extracted` vs `inferred`).
- **SQLite Persistence:** Stores processed notices locally in `backend/notice_radar.db`.
- **OCR Resource Limits:** Caps scanned PDF OCR at 15 pages, 40 MP total rendered pixels, 15s per-page Tesseract timeout, and 45s overall document deadline. The 2-job OCR concurrency limit (`threading.BoundedSemaphore`) is process-local per Uvicorn worker; running `--workers N` allows up to `2 * N` concurrent OCR jobs across workers.

## Local Setup

From the `backend/` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run the API Server

```powershell
uvicorn app.main:app --reload --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

## Run Backend Tests

```powershell
pytest
```

## Endpoints

- `GET /api/health` — Health check
- `GET /api/notices` — List all stored notices
- `GET /api/notices/{notice_id}` — Get a single notice by ID
- `POST /api/notices/upload` — Upload and analyze a PDF notice (`multipart/form-data`)
- `DELETE /api/notices/{notice_id}` — Delete a stored notice
