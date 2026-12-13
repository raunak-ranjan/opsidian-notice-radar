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

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite |
| Styling | Tailwind CSS |
| Backend | Python |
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
