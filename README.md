# Notice Radar

An intelligent campus notice management platform built by team **OPSIDIAN** for **AWS CodeQuest**. Notice Radar extracts key information from college circulars, identifies deadlines, categorises announcements, and detects changes across revised notice versions.

## Team — OPSIDIAN

- **Raunak Ranjan**
- **Aditya Pathak**
- **Srijan Shrivastava**

## Tech Stack

- **Frontend:** React, Vite, JavaScript, Tailwind CSS, Lucide Icons
- **Planned Backend / Cloud Architecture (Not Yet Connected):** Python 3.12, AWS S3, AWS Lambda, Amazon API Gateway, Amazon DynamoDB

## Current Scope (Local Demo Mode)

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
