from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user
from datetime import date
import re
from database import get_db, init_db

app = Flask(__name__)
app.secret_key = "trekking-secret-key"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


class AppUser(UserMixin):
    def __init__(self, row):
        self.id = str(row["user_id"])
        self.name = row["name"]
        self.role = row["role"]


@login_manager.user_loader
def load_user(user_id):
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    db.close()
    if row:
        return AppUser(row)
    return None


def login_required(role=None):
    def wrapper(func):
        def inner(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("login"))
            if role and current_user.role != role:
                return redirect(url_for("login"))
            return func(*args, **kwargs)
        inner.__name__ = func.__name__
        return inner
    return wrapper


def is_valid_email(email):
    return re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email)


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        contact = request.form["contact"].strip()

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("register"))

        if not is_valid_email(email):
            flash("Please enter a valid email address.")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.")
            return redirect(url_for("register"))

        if contact and not contact.isdigit():
            flash("Contact number should contain digits only.")
            return redirect(url_for("register"))

        db = get_db()
        existing = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email already registered.")
            db.close()
            return redirect(url_for("register"))

        db.execute(
            "INSERT INTO users (name, email, password, role, contact, approved) VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, generate_password_hash(password), "user", contact, 1)
        )
        db.commit()
        db.close()
        flash("Registration successful. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/register/staff", methods=["GET", "POST"])
def register_staff():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        contact = request.form["contact"].strip()

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("register_staff"))

        if not is_valid_email(email):
            flash("Please enter a valid email address.")
            return redirect(url_for("register_staff"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.")
            return redirect(url_for("register_staff"))

        if contact and not contact.isdigit():
            flash("Contact number should contain digits only.")
            return redirect(url_for("register_staff"))

        db = get_db()
        existing = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email already registered.")
            db.close()
            return redirect(url_for("register_staff"))

        db.execute(
            "INSERT INTO users (name, email, password, role, contact, approved) VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, generate_password_hash(password), "staff", contact, 0)
        )
        db.commit()
        db.close()
        flash("Registration successful. Your account needs admin approval before you can log in.")
        return redirect(url_for("login"))

    return render_template("register_staff.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            if user["blacklisted"]:
                flash("Your account has been blacklisted.")
                return redirect(url_for("login"))

            if user["role"] == "staff" and not user["approved"]:
                flash("Your staff account is pending admin approval.")
                return redirect(url_for("login"))

            login_user(AppUser(user))
            session["user_id"] = user["user_id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            elif user["role"] == "staff":
                return redirect(url_for("staff_dashboard"))
            else:
                return redirect(url_for("user_dashboard"))

        flash("Invalid email or password.")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("login"))


# ---------------- ADMIN ----------------

@app.route("/admin/dashboard")
@login_required("admin")
def admin_dashboard():
    db = get_db()
    trek_count = db.execute("SELECT COUNT(*) FROM treks").fetchone()[0]
    user_count = db.execute("SELECT COUNT(*) FROM users WHERE role = 'user'").fetchone()[0]
    staff_count = db.execute("SELECT COUNT(*) FROM users WHERE role = 'staff'").fetchone()[0]
    booking_count = db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]

    popular_treks = db.execute("""
        SELECT treks.name, COUNT(bookings.booking_id) AS total
        FROM treks LEFT JOIN bookings ON treks.trek_id = bookings.trek_id
        GROUP BY treks.trek_id
        ORDER BY total DESC
        LIMIT 5
    """).fetchall()

    status_breakdown = db.execute("""
        SELECT status, COUNT(*) AS total FROM bookings GROUP BY status
    """).fetchall()

    db.close()

    trek_labels = [row["name"] for row in popular_treks]
    trek_totals = [row["total"] for row in popular_treks]
    status_labels = [row["status"] for row in status_breakdown]
    status_totals = [row["total"] for row in status_breakdown]

    return render_template("admin_dashboard.html", trek_count=trek_count, user_count=user_count,
                            staff_count=staff_count, booking_count=booking_count,
                            trek_labels=trek_labels, trek_totals=trek_totals,
                            status_labels=status_labels, status_totals=status_totals)


@app.route("/admin/treks")
@login_required("admin")
def admin_treks():
    db = get_db()
    treks = db.execute("""
        SELECT treks.*, users.name AS staff_name FROM treks
        LEFT JOIN users ON treks.staff_id = users.user_id
    """).fetchall()
    db.close()
    return render_template("admin_treks.html", treks=treks)


@app.route("/admin/treks/add", methods=["GET", "POST"])
@login_required("admin")
def add_trek():
    if request.method == "POST":
        name = request.form["name"].strip()
        location = request.form["location"].strip()
        difficulty = request.form["difficulty"]
        duration = request.form["duration"]
        slots = request.form["slots"]
        start_date = request.form["start_date"]
        end_date = request.form["end_date"]

        if not name or not location:
            flash("Name and location are required.")
            return redirect(url_for("add_trek"))

        if not duration.isdigit() or int(duration) <= 0:
            flash("Duration must be a positive number of days.")
            return redirect(url_for("add_trek"))

        if not slots.isdigit() or int(slots) < 0:
            flash("Slots must be zero or a positive number.")
            return redirect(url_for("add_trek"))

        if start_date >= end_date:
            flash("Start date must be before the end date.")
            return redirect(url_for("add_trek"))

        db = get_db()
        db.execute(
            "INSERT INTO treks (name, location, difficulty, duration, slots, start_date, end_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, location, difficulty, duration, slots, start_date, end_date)
        )
        db.commit()
        db.close()
        return redirect(url_for("admin_treks"))

    return render_template("add_trek.html")


@app.route("/admin/treks/edit/<int:trek_id>", methods=["GET", "POST"])
@login_required("admin")
def edit_trek(trek_id):
    db = get_db()
    if request.method == "POST":
        name = request.form["name"].strip()
        location = request.form["location"].strip()
        difficulty = request.form["difficulty"]
        duration = request.form["duration"]
        slots = request.form["slots"]
        status = request.form["status"]
        start_date = request.form["start_date"]
        end_date = request.form["end_date"]

        if not name or not location:
            flash("Name and location are required.")
            db.close()
            return redirect(url_for("edit_trek", trek_id=trek_id))

        if not duration.isdigit() or int(duration) <= 0:
            flash("Duration must be a positive number of days.")
            db.close()
            return redirect(url_for("edit_trek", trek_id=trek_id))

        if not slots.isdigit() or int(slots) < 0:
            flash("Slots must be zero or a positive number.")
            db.close()
            return redirect(url_for("edit_trek", trek_id=trek_id))

        if start_date >= end_date:
            flash("Start date must be before the end date.")
            db.close()
            return redirect(url_for("edit_trek", trek_id=trek_id))

        db.execute(
            "UPDATE treks SET name=?, location=?, difficulty=?, duration=?, slots=?, status=?, "
            "start_date=?, end_date=? WHERE trek_id=?",
            (name, location, difficulty, duration, slots, status, start_date, end_date, trek_id)
        )
        db.commit()
        db.close()
        return redirect(url_for("admin_treks"))

    trek = db.execute("SELECT * FROM treks WHERE trek_id = ?", (trek_id,)).fetchone()
    db.close()
    return render_template("edit_trek.html", trek=trek)


@app.route("/admin/treks/delete/<int:trek_id>")
@login_required("admin")
def delete_trek(trek_id):
    db = get_db()
    db.execute("DELETE FROM treks WHERE trek_id = ?", (trek_id,))
    db.commit()
    db.close()
    return redirect(url_for("admin_treks"))


@app.route("/admin/treks/assign/<int:trek_id>", methods=["GET", "POST"])
@login_required("admin")
def assign_staff(trek_id):
    db = get_db()
    if request.method == "POST":
        staff_id = request.form["staff_id"]
        db.execute("UPDATE treks SET staff_id = ? WHERE trek_id = ?", (staff_id, trek_id))
        db.commit()
        db.close()
        return redirect(url_for("admin_treks"))

    staff_list = db.execute("SELECT * FROM users WHERE role = 'staff' AND approved = 1 AND blacklisted = 0").fetchall()
    trek = db.execute("SELECT * FROM treks WHERE trek_id = ?", (trek_id,)).fetchone()
    db.close()
    return render_template("assign_staff.html", staff_list=staff_list, trek=trek)


@app.route("/admin/staff")
@login_required("admin")
def admin_staff():
    db = get_db()
    staff_list = db.execute("SELECT * FROM users WHERE role = 'staff'").fetchall()
    db.close()
    return render_template("admin_staff.html", staff_list=staff_list)


@app.route("/admin/staff/add", methods=["GET", "POST"])
@login_required("admin")
def add_staff():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]
        contact = request.form["contact"].strip()

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("add_staff"))

        if not is_valid_email(email):
            flash("Please enter a valid email address.")
            return redirect(url_for("add_staff"))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.")
            return redirect(url_for("add_staff"))

        db = get_db()
        existing = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email already in use.")
            db.close()
            return redirect(url_for("add_staff"))

        db.execute(
            "INSERT INTO users (name, email, password, role, contact, approved) VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, generate_password_hash(password), "staff", contact, 1)
        )
        db.commit()
        db.close()
        return redirect(url_for("admin_staff"))

    return render_template("add_staff.html")


@app.route("/admin/staff/approve/<int:staff_id>")
@login_required("admin")
def approve_staff(staff_id):
    db = get_db()
    db.execute("UPDATE users SET approved = 1 WHERE user_id = ?", (staff_id,))
    db.commit()
    db.close()
    return redirect(url_for("admin_staff"))


@app.route("/admin/staff/remove/<int:staff_id>")
@login_required("admin")
def remove_staff(staff_id):
    db = get_db()
    db.execute("DELETE FROM users WHERE user_id = ?", (staff_id,))
    db.execute("UPDATE treks SET staff_id = NULL WHERE staff_id = ?", (staff_id,))
    db.commit()
    db.close()
    return redirect(url_for("admin_staff"))


@app.route("/admin/users")
@login_required("admin")
def admin_users():
    db = get_db()
    users = db.execute("SELECT * FROM users WHERE role = 'user'").fetchall()
    db.close()
    return render_template("admin_users.html", users=users)


@app.route("/admin/blacklist/<int:user_id>")
@login_required("admin")
def blacklist_user(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    new_status = 0 if user["blacklisted"] else 1
    db.execute("UPDATE users SET blacklisted = ? WHERE user_id = ?", (new_status, user_id))
    db.commit()
    db.close()
    return redirect(request.referrer or url_for("admin_users"))


@app.route("/admin/bookings")
@login_required("admin")
def admin_bookings():
    db = get_db()
    bookings = db.execute("""
        SELECT bookings.*, users.name AS user_name, treks.name AS trek_name
        FROM bookings
        JOIN users ON bookings.user_id = users.user_id
        JOIN treks ON bookings.trek_id = treks.trek_id
    """).fetchall()
    db.close()
    return render_template("admin_bookings.html", bookings=bookings)


@app.route("/admin/search")
@login_required("admin")
def admin_search():
    query = request.args.get("query", "").strip()
    db = get_db()

    if query:
        like = f"%{query}%"
        treks = db.execute(
            "SELECT * FROM treks WHERE name LIKE ? OR location LIKE ? OR CAST(trek_id AS TEXT) = ?",
            (like, like, query)
        ).fetchall()
        users = db.execute(
            "SELECT * FROM users WHERE role = 'user' AND (name LIKE ? OR email LIKE ? OR CAST(user_id AS TEXT) = ?)",
            (like, like, query)
        ).fetchall()
        staff = db.execute(
            "SELECT * FROM users WHERE role = 'staff' AND (name LIKE ? OR email LIKE ? OR CAST(user_id AS TEXT) = ?)",
            (like, like, query)
        ).fetchall()
    else:
        treks = db.execute("SELECT * FROM treks").fetchall()
        users = db.execute("SELECT * FROM users WHERE role = 'user'").fetchall()
        staff = db.execute("SELECT * FROM users WHERE role = 'staff'").fetchall()

    db.close()
    return render_template("admin_search.html", treks=treks, users=users, staff=staff, query=query)


# ---------------- STAFF ----------------

@app.route("/staff/dashboard")
@login_required("staff")
def staff_dashboard():
    db = get_db()
    treks = db.execute("SELECT * FROM treks WHERE staff_id = ?", (session["user_id"],)).fetchall()
    counts = {}
    for trek in treks:
        count = db.execute("SELECT COUNT(*) FROM bookings WHERE trek_id = ? AND status = 'Booked'",
                            (trek["trek_id"],)).fetchone()[0]
        counts[trek["trek_id"]] = count
    db.close()
    return render_template("staff_dashboard.html", treks=treks, counts=counts)


@app.route("/staff/trek/<int:trek_id>", methods=["GET", "POST"])
@login_required("staff")
def update_trek(trek_id):
    db = get_db()
    trek = db.execute("SELECT * FROM treks WHERE trek_id = ? AND staff_id = ?",
                       (trek_id, session["user_id"])).fetchone()
    if not trek:
        db.close()
        return redirect(url_for("staff_dashboard"))

    if request.method == "POST":
        slots = request.form["slots"]
        status = request.form["status"]

        if not slots.isdigit() or int(slots) < 0:
            flash("Slots must be zero or a positive number.")
            db.close()
            return redirect(url_for("update_trek", trek_id=trek_id))

        db.execute("UPDATE treks SET slots = ?, status = ? WHERE trek_id = ?", (slots, status, trek_id))
        db.commit()
        db.close()
        return redirect(url_for("staff_dashboard"))

    db.close()
    return render_template("update_trek.html", trek=trek)


@app.route("/staff/participants/<int:trek_id>")
@login_required("staff")
def trek_participants(trek_id):
    db = get_db()
    trek = db.execute("SELECT * FROM treks WHERE trek_id = ? AND staff_id = ?",
                       (trek_id, session["user_id"])).fetchone()
    if not trek:
        db.close()
        return redirect(url_for("staff_dashboard"))

    participants = db.execute("""
        SELECT users.name, users.contact, bookings.status FROM bookings
        JOIN users ON bookings.user_id = users.user_id
        WHERE bookings.trek_id = ?
    """, (trek_id,)).fetchall()
    db.close()
    return render_template("trek_participants.html", trek=trek, participants=participants)


#  USER 

@app.route("/user/dashboard")
@login_required("user")
def user_dashboard():
    db = get_db()
    available_treks = db.execute("SELECT COUNT(*) FROM treks WHERE status = 'Open'").fetchone()[0]
    booked_treks = db.execute("SELECT COUNT(*) FROM bookings WHERE user_id = ? AND status = 'Booked'",
                               (session["user_id"],)).fetchone()[0]
    db.close()
    return render_template("user_dashboard.html", available_treks=available_treks, booked_treks=booked_treks)


@app.route("/user/treks")
@login_required("user")
def browse_treks():
    difficulty = request.args.get("difficulty", "")
    location = request.args.get("location", "")
    keyword = request.args.get("keyword", "")

    query = "SELECT * FROM treks WHERE status = 'Open'"
    params = []
    if difficulty:
        query += " AND difficulty = ?"
        params.append(difficulty)
    if location:
        query += " AND location LIKE ?"
        params.append(f"%{location}%")
    if keyword:
        query += " AND name LIKE ?"
        params.append(f"%{keyword}%")

    db = get_db()
    treks = db.execute(query, params).fetchall()
    booked_rows = db.execute("SELECT trek_id, booking_id FROM bookings WHERE user_id = ? AND status = 'Booked'",
                              (session["user_id"],)).fetchall()
    booked_ids = {row["trek_id"]: row["booking_id"] for row in booked_rows}
    db.close()
    return render_template("browse_treks.html", treks=treks, difficulty=difficulty, location=location,
                            keyword=keyword, booked_ids=booked_ids)


@app.route("/user/book/<int:trek_id>")
@login_required("user")
def book_trek(trek_id):
    db = get_db()
    trek = db.execute("SELECT * FROM treks WHERE trek_id = ?", (trek_id,)).fetchone()

    if not trek or trek["status"] != "Open" or trek["slots"] <= 0:
        flash("This trek cannot be booked right now.")
        db.close()
        return redirect(url_for("browse_treks"))

    existing = db.execute("SELECT * FROM bookings WHERE user_id = ? AND trek_id = ? AND status = 'Booked'",
                           (session["user_id"], trek_id)).fetchone()
    if existing:
        flash("You have already booked this trek.")
        db.close()
        return redirect(url_for("browse_treks"))

    db.execute("INSERT INTO bookings (user_id, trek_id, booking_date, status) VALUES (?, ?, ?, ?)",
               (session["user_id"], trek_id, str(date.today()), "Booked"))
    db.execute("UPDATE treks SET slots = slots - 1 WHERE trek_id = ?", (trek_id,))
    db.commit()
    db.close()
    flash("Trek booked successfully.")
    return redirect(url_for("my_bookings"))


@app.route("/user/bookings")
@login_required("user")
def my_bookings():
    db = get_db()
    bookings = db.execute("""
        SELECT bookings.*, treks.name AS trek_name, treks.location, treks.start_date, treks.end_date
        FROM bookings JOIN treks ON bookings.trek_id = treks.trek_id
        WHERE bookings.user_id = ? AND bookings.status = 'Booked'
    """, (session["user_id"],)).fetchall()
    db.close()
    return render_template("my_bookings.html", bookings=bookings)


@app.route("/user/bookings/cancel/<int:booking_id>")
@login_required("user")
def cancel_booking(booking_id):
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE booking_id = ? AND user_id = ?",
                          (booking_id, session["user_id"])).fetchone()
    if booking and booking["status"] == "Booked":
        db.execute("UPDATE bookings SET status = 'Cancelled' WHERE booking_id = ?", (booking_id,))
        db.execute("UPDATE treks SET slots = slots + 1 WHERE trek_id = ?", (booking["trek_id"],))
        db.commit()
    db.close()
    return redirect(url_for("my_bookings"))


@app.route("/user/cancel_by_trek/<int:trek_id>")
@login_required("user")
def cancel_by_trek(trek_id):
    db = get_db()
    booking = db.execute("SELECT * FROM bookings WHERE trek_id = ? AND user_id = ? AND status = 'Booked'",
                          (trek_id, session["user_id"])).fetchone()
    if booking:
        db.execute("UPDATE bookings SET status = 'Cancelled' WHERE booking_id = ?", (booking["booking_id"],))
        db.execute("UPDATE treks SET slots = slots + 1 WHERE trek_id = ?", (trek_id,))
        db.commit()
    db.close()
    return redirect(url_for("browse_treks"))


@app.route("/user/profile", methods=["GET", "POST"])
@login_required("user")
def profile():
    db = get_db()
    if request.method == "POST":
        name = request.form["name"].strip()
        contact = request.form["contact"].strip()

        if not name:
            flash("Name cannot be empty.")
        elif contact and not contact.isdigit():
            flash("Contact number should contain digits only.")
        else:
            db.execute("UPDATE users SET name = ?, contact = ? WHERE user_id = ?",
                       (name, contact, session["user_id"]))
            db.commit()
            session["name"] = name

    user = db.execute("SELECT * FROM users WHERE user_id = ?", (session["user_id"],)).fetchone()
    history = db.execute("""
        SELECT bookings.*, treks.name AS trek_name, treks.location, treks.start_date, treks.end_date
        FROM bookings JOIN treks ON bookings.trek_id = treks.trek_id
        WHERE bookings.user_id = ? AND bookings.status != 'Booked'
        ORDER BY bookings.booking_date DESC
    """, (session["user_id"],)).fetchall()
    db.close()
    return render_template("profile.html", user=user, history=history)


# ---------------- API ----------------

@app.route("/api/treks")
def api_treks():
    db = get_db()
    treks = db.execute("SELECT * FROM treks").fetchall()
    db.close()
    return jsonify([dict(trek) for trek in treks])


@app.route("/api/users")
@login_required("admin")
def api_users():
    db = get_db()
    users = db.execute(
        "SELECT user_id, name, email, role, contact, blacklisted, approved FROM users"
    ).fetchall()
    db.close()
    return jsonify([dict(user) for user in users])


@app.route("/api/bookings")
@login_required("admin")
def api_bookings():
    db = get_db()
    bookings = db.execute("""
        SELECT bookings.*, users.name AS user_name, treks.name AS trek_name
        FROM bookings
        JOIN users ON bookings.user_id = users.user_id
        JOIN treks ON bookings.trek_id = treks.trek_id
    """).fetchall()
    db.close()
    return jsonify([dict(booking) for booking in bookings])


if __name__ == "__main__":
    init_db()
    app.run(debug=True)