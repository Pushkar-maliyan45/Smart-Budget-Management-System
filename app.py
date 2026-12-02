
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
import sqlite3
import csv
import io
import os
from datetime import date
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "budget.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SMART_BUDGET_SECRET", "change-this-secret-key")

CATEGORIES = [
    "Food", "Transport", "Shopping", "Bills",
    "Entertainment", "Health", "Education", "Other"
]


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db_connection()

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS income (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        source TEXT NOT NULL,
        date TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        description TEXT,
        date TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS budget (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        month TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        UNIQUE(user_id, month)
    );

    CREATE TABLE IF NOT EXISTS category_budgets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        month TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        UNIQUE(user_id, category, month)
    );
    """)

    conn.commit()
    conn.close()


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for("register"))

        conn = get_db_connection()
        try:
            conn.execute(
                "INSERT INTO users(username,email,password) VALUES(?,?,?)",
                (username, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful. Please login.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email=?", (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("login"))


@app.route("/profile")
@login_required
def profile():
    conn = get_db_connection()
    user = conn.execute(
        "SELECT id,username,email FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()
    conn.close()
    return render_template("profile.html", user=user)


@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    month = date.today().strftime("%Y-%m")
    conn = get_db_connection()

    total_income = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM income WHERE user_id=?",
        (uid,)
    ).fetchone()[0]

    total_expenses = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE user_id=?",
        (uid,)
    ).fetchone()[0]

    monthly_income = conn.execute(
        """SELECT COALESCE(SUM(amount),0) FROM income
           WHERE user_id=? AND substr(date,1,7)=?""",
        (uid, month)
    ).fetchone()[0]

    monthly_expenses = conn.execute(
        """SELECT COALESCE(SUM(amount),0) FROM expenses
           WHERE user_id=? AND substr(date,1,7)=?""",
        (uid, month)
    ).fetchone()[0]

    budget_row = conn.execute(
        "SELECT amount FROM budget WHERE user_id=? AND month=?",
        (uid, month)
    ).fetchone()

    budget_amount = budget_row["amount"] if budget_row else 0
    remaining_budget = budget_amount - monthly_expenses
    budget_percentage = (
        monthly_expenses / budget_amount * 100
        if budget_amount > 0 else 0
    )

    recent_income = conn.execute(
        "SELECT * FROM income WHERE user_id=? ORDER BY date DESC,id DESC LIMIT 5",
        (uid,)
    ).fetchall()

    recent_expenses = conn.execute(
        "SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC,id DESC LIMIT 5",
        (uid,)
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total_income=total_income,
        total_expenses=total_expenses,
        balance=total_income-total_expenses,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        budget=budget_amount,
        remaining_budget=remaining_budget,
        budget_percentage=budget_percentage,
        recent_income=recent_income,
        recent_expenses=recent_expenses
    )


@app.route("/income", methods=["GET", "POST"])
@login_required
def income():
    uid = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        try:
            amount = float(request.form.get("amount", 0))
        except (ValueError, TypeError):
            amount = 0

        source = request.form.get("source", "").strip()
        income_date = request.form.get("date") or date.today().isoformat()

        if amount <= 0 or not source:
            flash("Enter a valid amount and source.")
        else:
            conn.execute(
                "INSERT INTO income(user_id,amount,source,date) VALUES(?,?,?,?)",
                (uid, amount, source, income_date)
            )
            conn.commit()
            flash("Income added successfully.")

        conn.close()
        return redirect(url_for("income"))

    records = conn.execute(
        "SELECT * FROM income WHERE user_id=? ORDER BY date DESC,id DESC",
        (uid,)
    ).fetchall()
    conn.close()
    return render_template("income.html", records=records)


@app.route("/expense", methods=["GET", "POST"])
@login_required
def expense():
    uid = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        try:
            amount = float(request.form.get("amount", 0))
        except (ValueError, TypeError):
            amount = 0

        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        expense_date = request.form.get("date") or date.today().isoformat()

        if amount <= 0 or not category:
            flash("Enter a valid amount and category.")
        else:
            conn.execute(
                """INSERT INTO expenses
                   (user_id,amount,category,description,date)
                   VALUES(?,?,?,?,?)""",
                (uid, amount, category, description, expense_date)
            )
            conn.commit()
            flash("Expense added successfully.")

        conn.close()
        return redirect(url_for("expense"))

    records = conn.execute(
        "SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC,id DESC",
        (uid,)
    ).fetchall()
    conn.close()
    return render_template(
        "expense.html",
        records=records,
        categories=CATEGORIES
    )


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    uid = session["user_id"]
    conn = get_db_connection()

    if request.method == "POST":
        month = (
            request.form.get("month")
            or request.form.get("budget_month")
            or date.today().strftime("%Y-%m")
        ).strip()

        kind = (
            request.form.get("budget_type")
            or request.form.get("type")
            or "monthly"
        ).strip().lower()

        category = (
            request.form.get("category")
            or request.form.get("budget_category")
            or ""
        ).strip()

        try:
            amount = float(
                request.form.get("amount")
                or request.form.get("budget_amount")
                or 0
            )
        except (ValueError, TypeError):
            amount = 0

        valid_month = (
            len(month) == 7
            and month[4] == "-"
            and month[:4].isdigit()
            and month[5:7].isdigit()
            and 1 <= int(month[5:7]) <= 12
        )

        if amount <= 0 or not valid_month:
            flash("Please enter a valid amount and month.")

        elif kind in ("category", "category_budget"):
            if category not in CATEGORIES:
                flash("Please select a valid category.")
            else:
                conn.execute(
                    """INSERT INTO category_budgets
                       (user_id,category,amount,month)
                       VALUES(?,?,?,?)
                       ON CONFLICT(user_id,category,month)
                       DO UPDATE SET amount=excluded.amount""",
                    (uid, category, amount, month)
                )
                conn.commit()
                flash("Category budget saved successfully!")

        else:
            conn.execute(
                """INSERT INTO budget(user_id,amount,month)
                   VALUES(?,?,?)
                   ON CONFLICT(user_id,month)
                   DO UPDATE SET amount=excluded.amount""",
                (uid, amount, month)
            )
            conn.commit()
            flash("Monthly budget saved successfully!")

        conn.close()
        return redirect(url_for("budget"))

    monthly = conn.execute(
        """SELECT * FROM budget
           WHERE user_id=?
           ORDER BY month DESC""",
        (uid,)
    ).fetchall()

    categories = conn.execute(
        """SELECT cb.*,
           COALESCE((
               SELECT SUM(e.amount)
               FROM expenses e
               WHERE e.user_id=cb.user_id
               AND e.category=cb.category
               AND substr(e.date,1,7)=cb.month
           ),0) AS spent
           FROM category_budgets cb
           WHERE cb.user_id=?
           ORDER BY cb.month DESC,cb.category""",
        (uid,)
    ).fetchall()

    conn.close()

    return render_template(
        "budget.html",
        monthly=monthly,
        category_budgets=categories,
        categories=CATEGORIES,
        current_month=date.today().strftime("%Y-%m")
    )


@app.route("/export")
@login_required
def export():
    uid = session["user_id"]
    conn = get_db_connection()

    incomes = conn.execute(
        "SELECT date,source,amount FROM income WHERE user_id=?",
        (uid,)
    ).fetchall()

    expenses = conn.execute(
        "SELECT date,category,description,amount FROM expenses WHERE user_id=?",
        (uid,)
    ).fetchall()

    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Type", "Date", "Category/Source", "Description", "Amount"])

    for row in incomes:
        writer.writerow(["Income", row["date"], row["source"], "", row["amount"]])

    for row in expenses:
        writer.writerow([
            "Expense", row["date"], row["category"],
            row["description"], row["amount"]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=smart_budget.csv"}
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
