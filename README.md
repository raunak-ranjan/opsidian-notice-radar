# NOTICE RADAR

### An intelligent campus notice management platform by OPSIDIAN

**Turn campus announcements into intelligent student actions.**

Notice Radar helps college students stay informed by bringing scattered campus announcements into one central platform. It extracts important information, tracks deadlines, categorises notices and identifies changes in previously published announcements.

## The Problem

Important college announcements are often scattered across WhatsApp groups, college websites, emails and PDF documents. Students can miss registrations, examination updates and other important deadlines.

## Our Solution

Notice Radar aims to simplify campus communication through:

- **Smart Notice Extraction:** Extract important information from uploaded notices.
- **Deadline Intelligence:** Identify important dates and upcoming deadlines.
- **Notice Categorisation:** Organise announcements by category and relevance.
- **Personalised Dashboard:** Display relevant announcements to students.
- **Change Detection:** Identify changes in previously published notices.

## Current Implementation (Milestone 3: Notice Change Intelligence)

- **Frontend (React + Vite + Tailwind CSS):**
  - **Dashboard:** KPI cards, upcoming deadlines tracker, revision alerts, and recent notices feed.
  - **All Notices:** Searchable and filterable notice directory (by category, deadline urgency, and change-detection status) with a detail modal showing field provenance (`Extracted` vs `Inferred` vs `User Override`), **Version History** (`v1`, `v2`, ...), and confidence-badged **Detected Changes** (`Previous` vs `Updated`).
  - **Upload Notice:** Uploads text-based PDFs (max 5 MB) to the local FastAPI backend with revision matching mode (`Auto-detect`, `New standalone`, or target a specific notice), inline confirmation UI for uncertain matches, and immediate Dashboard/All Notices updates.
- **Local Python Backend (`backend/` — FastAPI + PyMuPDF + SQLite):**
  - **PDF Extraction & Analysis:** Validates PDFs (max 5 MB, rejects empty/corrupt/non-PDFs and scanned PDFs without selectable text), extracts text via PyMuPDF, and extracts/infers title, department, category, deadlines (`upcoming`, `urgent`, `expired`, `missing_or_uncertain`), and required student actions.
  - **Conservative Notice Matching (`version_matcher.py`):** Scores new uploads against existing notices using notice ID references, normalized title similarity, department match, and content overlap (`score >= 0.80` auto-merges as `v+1`; `0.42 <= score < 0.80` returns HTTP `202` for user confirmation; `< 0.42` creates a new notice).
  - **Change Detection (`change_detector.py`):** Compares versions across deadlines/dates, department, title/category, schedules, student instructions, and notice details without overwriting previous versions (`notice_versions` and `notice_changes` SQLite tables).
  - **API Endpoints:**
    - `POST /api/notices/upload` (returns `201` or `202 confirmation_required`)
    - `POST /api/notices/confirm-match` (merge pending upload or save as new notice)
    - `GET /api/notices`, `GET /api/notices/{notice_id}`, `DELETE /api/notices/{notice_id}`
    - `GET /api/notices/{notice_id}/versions` (full version history & changes)
    - `GET /api/notices/{notice_id}/diff?from_version=1&to_version=2`
    - `GET /api/health`
- **Current Limitations:**
  - Scanned/image-only PDFs are not supported yet (no OCR).
  - Matching, categorization, and change detection use deterministic rules/heuristics rather than an LLM; heavily reworded revisions with low lexical overlap may require selecting the target notice manually.
  - Preloaded sample notices remain clearly labeled as demonstration data, and AWS services are paused.

## Local Setup

### 1. Backend (FastAPI + SQLite)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```powershell
pytest
```

### 2. Frontend (React + Vite)

```bash
npm install
npm run dev
```

To create a production build:

```bash
npm run build
```

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, Lucide Icons |
| Styling | Tailwind CSS |
| Local Backend | Python 3.11.9, FastAPI, Uvicorn, Pydantic |
| PDF Extraction | PyMuPDF (`fitz`) |
| Local Database | SQLite |
| Planned Cloud Architecture | AWS S3, AWS Lambda, API Gateway, DynamoDB, Textract |

## Architecture

- **Current Local Engine:** React Frontend (Vite `/api` proxy) → FastAPI + PyMuPDF → SQLite
- **Planned Cloud Architecture:** React Frontend → API Gateway → AWS Lambda → DynamoDB / Amazon S3

## Team

**OPSIDIAN**

- Raunak Ranjan
- Aditya Pathak
- Srijan Shrivastava

## Project Status

Currently under development as part of AWS CodeQuest.

## Security

- No credentials or secret keys are stored in this repository.
- Environment files are excluded through `.gitignore`.
- AWS permissions will follow the principle of least privilege.

## License

MIT License
