# School Management System (Flask + SQLite)

A simple, beginner-friendly web app with:
- User Registration & Login (passwords hashed)
- Contact & Feedback forms (saved to DB)
- CRUD for Students, Teachers, Courses (Create + List + Delete)

## Quick Start

1) Create & activate a virtual environment (recommended)

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

2) Install dependencies
```bash
pip install -r requirements.txt
```

3) Run the app
```bash
export FLASK_APP=app.py  # Windows PowerShell: $env:FLASK_APP="app.py"
flask run
```
App runs at http://127.0.0.1:5000

A SQLite database file `app.db` will be created automatically on first run.

## Default Roles
- role can be: "student", "teacher", or "admin" (choose during registration).

## Project Structure
```
school_mgmt_flask/
├── app.py
├── models.py
├── config.py
├── requirements.txt
├── README.md
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── register.html
│   ├── login.html
│   ├── dashboard.html
│   ├── students.html
│   ├── teachers.html
│   ├── courses.html
│   ├── contact.html
│   └── feedback.html
└── static/
    └── style.css
```
