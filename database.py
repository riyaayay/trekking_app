import sqlite3
from werkzeug.security import generate_password_hash

DB_NAME = "trekking.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            contact TEXT,
            blacklisted INTEGER DEFAULT 0,
            approved INTEGER DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS treks (
            trek_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            duration INTEGER NOT NULL,
            slots INTEGER NOT NULL,
            staff_id INTEGER,
            status TEXT DEFAULT 'Pending',
            start_date TEXT,
            end_date TEXT,
            FOREIGN KEY (staff_id) REFERENCES users (user_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            trek_id INTEGER NOT NULL,
            booking_date TEXT NOT NULL,
            status TEXT DEFAULT 'Booked',
            FOREIGN KEY (user_id) REFERENCES users (user_id),
            FOREIGN KEY (trek_id) REFERENCES treks (trek_id)
        )
    """)

    cur.execute("PRAGMA table_info(users)")
    columns = [row[1] for row in cur.fetchall()]
    if "approved" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN approved INTEGER DEFAULT 1")

    cur.execute("SELECT * FROM users WHERE role = 'admin'")
    admin = cur.fetchone()
    if not admin:
        cur.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            ("Admin", "admin@trek.com", generate_password_hash("admin123"), "admin")
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database created.")
