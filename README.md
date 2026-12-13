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

## Current Frontend Scope (Local Demo Mode)

The current repository implements the responsive dark SaaS frontend dashboard:
- **Dashboard:** Demonstration KPI cards, upcoming deadlines tracker, revision alerts, and recent notices feed.
- **All Notices:** Searchable and filterable notice directory (by category, deadline urgency, and change-detection status) with a detail modal for extracted metadata and version diffs.
- **Upload Notice:** Client-side file validation (PDF, PNG, JPG, TXT up to 5 MB) that adds notices to shared React state in browser memory for immediate preview.

> **Note:** Sample notices and statistics are clearly labeled as demonstration data. Local Demo Mode does not make AWS API calls or store credentials.

## Local Setup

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
| Backend | Python 3.12 (planned) |
| Cloud Platform | Amazon Web Services |
| API | Amazon API Gateway |
| Compute | AWS Lambda |
| Database | Amazon DynamoDB |
| Document Storage | Amazon S3 |
| Document Processing | Amazon Textract (planned) |

## Architecture

React Frontend → API Gateway → AWS Lambda → DynamoDB / Amazon S3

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
