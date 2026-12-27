# CampusDesk — VINIX Task 04

Original AI-assisted, responsive full-stack student management demo. Blue, white and yellow dashboard, 12 fictional student records, persistent attendance and grades.

## Run
Python 3.10+ only, no third-party dependencies.
```bash
python server.py
```
Open http://127.0.0.1:8000. Windows users can use `py server.py`. First run creates the SQLite database and seeds fictional records.

## Features
- Dashboard with live enrollment, attendance, grade averages, and course distribution.
- Add, edit, delete, search and filter students by program/status.
- Record daily attendance (Present / Absent / Late), update an existing date, bulk mark present.
- Record subject marks from 0 to 100, calculate averages.
- Export student, attendance and grade reports as CSV (formula-prefix protection).
- Responsive layouts and keyboard-accessible forms. Synthetic data only.

## Architecture
HTML and CSS frontend, vanilla JavaScript using JSON HTTP APIs, Python standard-library backend, SQLite database with unique rolls, foreign keys, cascading deletion and transactional updates.

| Method | Endpoint | Function |
|---|---|---|
| GET | /api/data | Read student, attendance and grade records |
| POST | /api/students | Create or update record (id for update) |
| POST | /api/students/delete | Delete student and associated records |
| POST | /api/attendance | Upsert date and attendance records atomically |
| POST | /api/grades | Upsert subject score |

Attendance rate counts Present and Late as attended; average score is the arithmetic mean of recorded marks only. Deleting a student also deletes linked attendance and grades. The database is excluded from Git.

## Tests
```bash
python -m unittest -v
node --check app.js
```
Tests cover seeded catalog, static assets, validation, duplicate roll numbers, persistence, attendance upserts and rollback, grades, and cascading deletion.

## Scope
Local learning demonstration, not a production student information system. No authentication, role controls, audit trail, or real student information. Before deployment, implement authorization, privacy protection, backups, HTTPS, audit logging and a production server. Do not enter real personal data.
