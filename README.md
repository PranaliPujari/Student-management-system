# Student Information Management System (SIMS) v1.0

A web-based Student Information Management System built with **Python (Flask)**, **SQLAlchemy**, **MySQL** (with local SQLite fallback), **Flask-Login**, **Bootstrap 5**, and **Chart.js**.

## Features Implemented
- **Role-Based Authentication & Security**: Login/logout, password hashing via Werkzeug, password reset flow, CSRF protection, session management, user account management, and administrative activity logging.
- **Separate Role Dashboards**:
  - **Admin Dashboard**: KPI cards, department distribution & fee collection charts, recent registrations, and activity logs.
  - **Faculty Dashboard**: Assigned subjects, enrolled counts, teaching schedule, upcoming exams, and quick attendance/marks entry.
  - **Student Dashboard**: Personal profile summary, subject-wise attendance percentage with `<75%` alert banner, published results, class timetable, fee status, and announcements.
- **Student & Faculty Management**: Unique registration IDs (`SIS-YYYY-XXXX`) and employee IDs (`FAC-YYYY-XXX`), photo & document uploads, search/filters, account activation/deactivation.
- **Academics & Timetable**: Departments, courses, subjects, faculty assignments, student enrollments, and semester-wise weekly timetable.
- **Attendance, Exams & Results**: Daily Present/Absent/On Leave register, automatic attendance percentage calculations, examination schedules, marks entry with auto-grading, and publish/unpublish controls.
- **Fee Management & Reports**: Course-wise fee structures, payment recording with printable official receipts (`RCP-YYYY-XXXX`), analytics reports, CSV exports, and JSON database backup.

## Quick Start (Local Development)
1. Install dependencies (if not already installed):
   ```bash
   pip install -r requirements.txt
   ```
2. Run the Flask server:
   ```bash
   python run.py
   ```
3. Open `http://127.0.0.1:5000` in your browser.

### Demo Accounts (Seeded Automatically)
| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `Admin@123` |
| Faculty | `elena.vance` | `Faculty@123` |
| Student | `aarav.sharma` | `Student@123` |

## MySQL Setup
1. Run `database/schema.sql` on your MySQL server to create `sis_db` and all tables.
2. Copy `.env.example` to `.env` and set `DATABASE_URL`:
   ```env
   DATABASE_URL=mysql+mysqlconnector://sis_user:sis_password@localhost:3306/sis_db
   SECRET_KEY=your-production-secret
   ```
3. Start the application with `python run.py`.

## Running Tests
```bash
python -m unittest discover -s tests -v
```
