# Agentic LMS

A full-stack learning management system built with React, TypeScript, FastAPI, SQLite, and Alembic.

## Features

- Student and admin registration/login, role-based pages, JWT authentication, profile editing, password changes, and local password-reset links.
- Responsive landing page and student/admin navigation, with persistent dark mode.
- PDF/TXT uploads with text extraction and private file ownership; students can organize files into private learning groups.
- Admin course search and management, course syllabi, and student enrollment.
- Gemini-powered quizzes, saved attempts, scoring, mistake explanations, and flashcards.
- Saved study-chat conversations with citations to owned files and enrolled-course syllabi.
- Quiz-result-based learning analysis, roadmap, checked resource recommendations, study timetable, exam dates, and revision reminders.
- Student dashboard metrics sourced from owned study materials and submitted quizzes, plus progress charts, study streaks, earned badges, recent agent activity, and downloadable PDF reports.
- Aggregate-only admin analytics.

Students can access only their own files, groups, conversations, learning plans, and progress. Admin analytics return aggregate counts and scores, not student-specific records or file contents.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Student | `student@demo.com` | `Student123!` |
| Admin | `admin@demo.com` | `Admin123!` |

These are local demonstration credentials; change or remove them before exposing the app outside your development machine.

## Windows setup

Run commands from the project root unless noted otherwise.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` to set a long random `SECRET_KEY`. To enable AI features, set `GEMINI_API_KEY` and `GEMINI_MODEL` there. Keep the API key in the backend environment only; never put it in frontend code. Gemini requests have a configured timeout and limited retries. Without a key, AI actions report that setup is required, while non-AI LMS features remain available.

From the project root, apply additive migrations and start the backend:

```powershell
.\backend\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
cd backend
.\.venv\Scripts\python.exe -m app.demo_seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger documentation: http://127.0.0.1:8000/docs

### Frontend

In a second terminal, from the project root:

```powershell
npm install
npm run dev
```

Open the URL printed by Vite, normally http://localhost:5173.

Password-reset links are printed to the backend console for local development and expire after 15 minutes. Email delivery is not configured.
The demo seeding command adds a clearly labelled sample cell-biology course,
syllabus, student group, and notes file. It is additive and safe to rerun; it
does not overwrite existing profiles or create fabricated quiz scores, chat
answers, or progress activity.

## Tests

From the project root:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
cd ..
npm test
npm run lint
npm run build
npm run test:e2e
```

The Playwright suite starts the backend and frontend as needed and exercises student and admin workflows in Chromium.

## Notes and limitations

- Live Gemini generation requires a valid backend API key and was not verified as part of the automated tests; tests mock model responses.
- Resource recommendations use a checked allowlist rather than dynamically generated links.
- PDF syllabus content is presented as extracted text with page markers, not as an embedded PDF viewer.
