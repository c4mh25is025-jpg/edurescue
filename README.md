# EduRescue — Early Academic Difficulty Detection & Student Support Platform

EduRescue is a full-stack Python/Flask and SQLite web application designed to detect silent academic difficulties early, identify topic-level knowledge gaps, protect student privacy with anonymous doubts, connect learners with peer tutors, and deliver personalized revision schedules.

---

## Core Capabilities

- **Role-Based Authentication & Security**: Student, Teacher (administrator-approved), and Administrator roles with Werkzeug password hashing, Flask-Login sessions, Flask-WTF CSRF protection, and strict route-level access control.
- **Academic Performance Tracker**: Full CRUD tracking for quiz, assignment, lab, and unit test scores plus session attendance, with mark bounds validation, weekly progress line charts, and improvement/decline deltas.
- **Topic-Wise Knowledge Gap Detection**: Aggregates multiple assessments per topic and classifies mastery:
  - `80–100%`: Strong understanding
  - `60–79%`: Good understanding
  - `40–59%`: Needs revision
  - `Below 40%`: Requires academic support
- **Early Academic Warning System**: Automated detection of repeated low scores, declining trajectories, and low attendance, surfacing supportive indicators (`Normal`, `Needs Attention`, `High Priority`) on the Teacher Dashboard with review/addressed workflows.
- **Anonymous Doubt Submission**: Students submit subject/topic questions with optional identity protection (`Anonymous Student`), while teachers post answers and mark threads resolved.
- **Peer Tutor Matching**: High-performing students register as peer tutors; learners search by subject, see weak-subject recommendations, send requests, and track acceptance status.
- **Personalized Revision Recommendations**: Python recommendation engine generating priority study guidance, a weekly schedule, and an interactive revision checklist.
- **Teacher & Administrator Dashboards**: Scoped class/subject monitoring for faculty, and system-wide user governance, teacher approvals, and class/subject management for administrators.

---

## Project Structure

```text
EduRescue/
├── app.py
├── config.py
├── models.py
├── forms.py
├── seed.py
├── requirements.txt
├── README.md
├── routes/
│   ├── __init__.py
│   ├── main.py
│   ├── auth.py
│   ├── student.py
│   ├── teacher.py
│   ├── admin.py
│   ├── doubts.py
│   └── tutors.py
├── services/
│   ├── __init__.py
│   └── analytics.py
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── errors/
│   ├── student/
│   ├── teacher/
│   └── admin/
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   ├── js/charts.js
│   └── images/logo.svg
└── instance/
    └── edurescue.db (created on initialization/seeding)
```

---

## Installation & Setup

### 1. Navigate to the project folder

```bash
cd EduRescue
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Initialize and seed the SQLite database

```bash
python seed.py
```

*(To reset and re-seed the database cleanly at any time, run `python seed.py --reset`.)*

### 5. Run the application

```bash
python app.py
```

Open your browser and visit `http://127.0.0.1:5000`.

---

## Demo Login Credentials

| Role | Email | Password | Notes |
| --- | --- | --- | --- |
| **Student** | `aarav.sharma@edurescue.edu` | `Student@123` | Sample student with High Priority Math alert, weak topics, anonymous doubts & accepted tutor request |
| **Student (Peer Tutor)** | `priya.nair@edurescue.edu` | `Student@123` | Strong academic record & registered Peer Tutor |
| **Teacher** | `prof.meera@edurescue.edu` | `Teacher@123` | Approved teacher assigned to CSE & ECE classes |
| **Teacher** | `prof.rajesh@edurescue.edu` | `Teacher@123` | Approved teacher assigned to CSE class |
| **Teacher (Pending)** | `pending.teacher@edurescue.edu` | `Teacher@123` | Unapproved account for testing Admin approval workflow |
| **Administrator** | `admin@edurescue.edu` | `Admin@123` | Full system governance & teacher approvals |

---

## Configuration Notes

- Set `EDURESCUE_SECRET_KEY` (or `SECRET_KEY`) and `DATABASE_URL` in environment variables for production deployments.
- SQLite database file is stored in `instance/edurescue.db`, which is created automatically when running `app.py` or `seed.py`.
