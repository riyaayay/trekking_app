# Trekking Management Application

A Flask web app for managing treks, staff, and trekker bookings.

## Roles
- **Admin**: manages treks, staff, and users.
- **Trek Staff**: manages treks assigned to them.
- **User (Trekker)**: registers, books treks, and views history.

## Setup

```
pip install -r requirements.txt
python app.py
```

The database (`trekking.db`) is created automatically on first run.

Visit `http://127.0.0.1:5000` in your browser.

## Default Admin Login
- Email: `admin@trek.com`
- Password: `admin123`

## Tech Stack
- Flask
- Jinja2 + Bootstrap
- SQLite (via sqlite3)
