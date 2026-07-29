"""Omarion's Client App — Workout plans, diet logging, progress tracking."""
import os
from datetime import date, datetime
from flask import (
    Flask, render_template, redirect, url_for, request,
    flash, jsonify, send_from_directory
)
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import Integer, String, Float, Boolean, Date, DateTime, Text, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# ── App Setup ────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "om-client-app-change-in-prod")

# Database: use DATABASE_PATH env var for Fly.io persistent volume, else local
db_dir = os.environ.get("DATABASE_DIR", os.path.join(os.path.dirname(__file__), "instance"))
os.makedirs(db_dir, exist_ok=True)
db_path = os.path.join(db_dir, "clients.db")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# ── Models ───────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    # For client users, who their trainer is
    trainer_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    trainer: Mapped["User | None"] = relationship(
        "User", remote_side="User.id", backref="clients"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class WorkoutPlan(db.Model):
    __tablename__ = "workout_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    client: Mapped["User"] = relationship("User", foreign_keys=[client_id])
    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    exercises: Mapped[list["Exercise"]] = relationship(
        "Exercise", backref="plan", cascade="all, delete-orphan",
        order_by="Exercise.day, Exercise.sort_order"
    )


class Exercise(db.Model):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("workout_plans.id"), nullable=False)
    day: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "Monday", "Push A"
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    sets: Mapped[int] = mapped_column(Integer, default=3)
    reps: Mapped[str] = mapped_column(String(50), default="8-12")  # could be "8-12" or "AMRAP"
    weight: Mapped[str] = mapped_column(String(50), default="")    # e.g. "185 lbs" or "BW"
    notes: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class MealLog(db.Model):
    __tablename__ = "meal_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    meal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    calories: Mapped[int] = mapped_column(Integer, default=0)
    protein: Mapped[float] = mapped_column(Float, default=0)  # grams
    carbs: Mapped[float] = mapped_column(Float, default=0)
    fat: Mapped[float] = mapped_column(Float, default=0)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    client: Mapped["User"] = relationship("User", backref="meal_logs")


class ProgressLog(db.Model):
    __tablename__ = "progress_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)  # lbs
    body_fat: Mapped[float | None] = mapped_column(Float, nullable=True)  # %
    chest: Mapped[float | None] = mapped_column(Float, nullable=True)  # inches
    waist: Mapped[float | None] = mapped_column(Float, nullable=True)
    arms: Mapped[float | None] = mapped_column(Float, nullable=True)
    thighs: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    client: Mapped["User"] = relationship("User", backref="progress_logs")


# ── Auth ─────────────────────────────────────────────────────────────────────

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"]).first()
        if user and user.check_password(request.form["password"]):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid username or password", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today().isoformat()
    if current_user.is_admin:
        return render_template("admin/dashboard.html", today=today)
    else:
        return render_template("client/dashboard.html", today=today)


# ── Admin: Client Management ─────────────────────────────────────────────────

@app.route("/admin/clients")
@login_required
def admin_clients():
    if not current_user.is_admin:
        flash("Access denied", "error")
        return redirect(url_for("dashboard"))
    clients = User.query.filter_by(trainer_id=current_user.id).all()
    return render_template("admin/clients.html", clients=clients)


@app.route("/admin/clients/add", methods=["POST"])
@login_required
def add_client():
    if not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403
    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "changeme123")

    if not name or not username:
        flash("Name and username are required", "error")
        return redirect(url_for("admin_clients"))

    if User.query.filter_by(username=username).first():
        flash("Username already taken", "error")
        return redirect(url_for("admin_clients"))

    client = User(
        username=username,
        name=name,
        is_admin=False,
        trainer_id=current_user.id,
    )
    client.set_password(password)
    db.session.add(client)
    db.session.commit()
    flash(f"Client '{name}' added! Default password: {password}", "success")
    return redirect(url_for("admin_clients"))


@app.route("/admin/clients/<int:client_id>/delete", methods=["POST"])
@login_required
def delete_client(client_id):
    if not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403
    client = db.session.get(User, client_id)
    if client and client.trainer_id == current_user.id:
        db.session.delete(client)
        db.session.commit()
        flash(f"Client '{client.name}' deleted", "success")
    return redirect(url_for("admin_clients"))


@app.route("/admin/clients/<int:client_id>")
@login_required
def client_detail(client_id):
    if not current_user.is_admin:
        flash("Access denied", "error")
        return redirect(url_for("dashboard"))
    client = db.session.get(User, client_id)
    if not client or client.trainer_id != current_user.id:
        flash("Client not found", "error")
        return redirect(url_for("admin_clients"))
    plans = WorkoutPlan.query.filter_by(client_id=client_id).order_by(WorkoutPlan.created_at.desc()).all()
    today = date.today().isoformat()
    return render_template("admin/client_detail.html", client=client, plans=plans, today=today)


# ── Workout Plans ────────────────────────────────────────────────────────────

@app.route("/admin/workouts/new/<int:client_id>", methods=["GET", "POST"])
@login_required
def new_workout(client_id):
    if not current_user.is_admin:
        flash("Access denied", "error")
        return redirect(url_for("dashboard"))
    client = db.session.get(User, client_id)
    if not client or client.trainer_id != current_user.id:
        flash("Client not found", "error")
        return redirect(url_for("admin_clients"))
    if request.method == "POST":
        plan = WorkoutPlan(
            title=request.form["title"],
            description=request.form.get("description", ""),
            client_id=client_id,
            created_by=current_user.id,
        )
        db.session.add(plan)
        db.session.commit()
        flash(f"Workout plan '{plan.title}' created! Add exercises now.", "success")
        return redirect(url_for("edit_workout", plan_id=plan.id))
    return render_template("admin/new_workout.html", client=client)


@app.route("/admin/workouts/<int:plan_id>/edit", methods=["GET", "POST"])
@login_required
def edit_workout(plan_id):
    if not current_user.is_admin:
        flash("Access denied", "error")
        return redirect(url_for("dashboard"))
    plan = db.session.get(WorkoutPlan, plan_id)
    if not plan:
        flash("Plan not found", "error")
        return redirect(url_for("admin_clients"))
    if request.method == "POST":
        plan.title = request.form["title"]
        plan.description = request.form.get("description", "")
        db.session.commit()
        flash("Workout plan updated!", "success")
        return redirect(url_for("edit_workout", plan_id=plan_id))
    return render_template("admin/edit_workout.html", plan=plan)


@app.route("/admin/workouts/<int:plan_id>/add-exercise", methods=["POST"])
@login_required
def add_exercise(plan_id):
    if not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403
    plan = db.session.get(WorkoutPlan, plan_id)
    if not plan:
        return jsonify({"error": "Plan not found"}), 404
    max_order = db.session.query(db.func.max(Exercise.sort_order)).filter_by(plan_id=plan_id).scalar() or 0
    ex = Exercise(
        plan_id=plan_id,
        day=request.form.get("day", "Push"),
        name=request.form["name"],
        sets=int(request.form.get("sets", 3)),
        reps=request.form.get("reps", "8-12"),
        weight=request.form.get("weight", ""),
        notes=request.form.get("notes", ""),
        sort_order=max_order + 1,
    )
    db.session.add(ex)
    db.session.commit()
    return redirect(url_for("edit_workout", plan_id=plan_id))


@app.route("/admin/exercises/<int:ex_id>/delete", methods=["POST"])
@login_required
def delete_exercise(ex_id):
    if not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403
    ex = db.session.get(Exercise, ex_id)
    if not ex:
        flash("Exercise not found", "error")
        return redirect(url_for("admin_clients"))
    plan_id = ex.plan_id
    db.session.delete(ex)
    db.session.commit()
    flash("Exercise deleted", "success")
    return redirect(url_for("edit_workout", plan_id=plan_id))


@app.route("/admin/workouts/<int:plan_id>/toggle", methods=["POST"])
@login_required
def toggle_plan(plan_id):
    if not current_user.is_admin:
        return jsonify({"error": "Access denied"}), 403
    plan = db.session.get(WorkoutPlan, plan_id)
    if plan:
        plan.is_active = not plan.is_active
        db.session.commit()
    return redirect(url_for("client_detail", client_id=plan.client_id))


# ── Diet Logging (Client) ────────────────────────────────────────────────────

@app.route("/diet", methods=["GET", "POST"])
@login_required
def diet():
    today = date.today().isoformat()
    d = request.args.get("date", today)
    meals = MealLog.query.filter_by(client_id=current_user.id, date=d).order_by(MealLog.created_at).all()

    totals = {"calories": 0, "protein": 0, "carbs": 0, "fat": 0}
    for m in meals:
        totals["calories"] += m.calories
        totals["protein"] += m.protein
        totals["carbs"] += m.carbs
        totals["fat"] += m.fat

    if request.method == "POST":
        meal = MealLog(
            client_id=current_user.id,
            date=request.form.get("date", today),
            meal_name=request.form["meal_name"],
            calories=int(request.form.get("calories", 0)),
            protein=float(request.form.get("protein", 0)),
            carbs=float(request.form.get("carbs", 0)),
            fat=float(request.form.get("fat", 0)),
            notes=request.form.get("notes", ""),
        )
        db.session.add(meal)
        db.session.commit()
        flash("Meal logged!", "success")
        return redirect(url_for("diet", date=request.form.get("date", today)))

    return render_template("client/diet.html", meals=meals, totals=totals, selected_date=d, today=today)


@app.route("/diet/<int:meal_id>/delete", methods=["POST"])
@login_required
def delete_meal(meal_id):
    meal = db.session.get(MealLog, meal_id)
    if meal and meal.client_id == current_user.id:
        d = meal.date
        db.session.delete(meal)
        db.session.commit()
    return redirect(url_for("diet", date=request.args.get("date", "")))


# ── Progress Tracking ────────────────────────────────────────────────────────

@app.route("/progress", methods=["GET", "POST"])
@login_required
def progress():
    today = date.today().isoformat()
    logs = ProgressLog.query.filter_by(client_id=current_user.id).order_by(ProgressLog.date.desc()).all()

    if request.method == "POST":
        log = ProgressLog(
            client_id=current_user.id,
            date=request.form.get("date", today),
            weight=request.form.get("weight", type=float) or None,
            body_fat=request.form.get("body_fat", type=float) or None,
            chest=request.form.get("chest", type=float) or None,
            waist=request.form.get("waist", type=float) or None,
            arms=request.form.get("arms", type=float) or None,
            thighs=request.form.get("thighs", type=float) or None,
            notes=request.form.get("notes", ""),
        )
        db.session.add(log)
        db.session.commit()
        flash("Progress logged! 📈", "success")
        return redirect(url_for("progress"))

    return render_template("client/progress.html", logs=logs, today=today)


# ── Client Workout View ──────────────────────────────────────────────────────

@app.route("/my-workout")
@login_required
def my_workout():
    plan = WorkoutPlan.query.filter_by(
        client_id=current_user.id, is_active=True
    ).order_by(WorkoutPlan.created_at.desc()).first()
    return render_template("client/workout.html", plan=plan)


# ── Admin: View Client Progress ──────────────────────────────────────────────

@app.route("/admin/client/<int:client_id>/progress")
@login_required
def admin_client_progress(client_id):
    if not current_user.is_admin:
        flash("Access denied", "error")
        return redirect(url_for("dashboard"))
    client = db.session.get(User, client_id)
    if not client or client.trainer_id != current_user.id:
        flash("Client not found", "error")
        return redirect(url_for("admin_clients"))
    logs = ProgressLog.query.filter_by(client_id=client_id).order_by(ProgressLog.date.desc()).all()
    meals = MealLog.query.filter_by(client_id=client_id).order_by(MealLog.date.desc()).limit(30).all()
    return render_template("admin/client_progress.html", client=client, logs=logs, meals=meals)


# ── Init DB & Seed ───────────────────────────────────────────────────────────

@app.route("/setup")
def setup():
    db.create_all()
    if not User.query.filter_by(username="omarion").first():
        admin = User(username="omarion", name="Omarion", is_admin=True)
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()
        return "✅ Admin user created: omarion / admin123"
    return "✅ Database ready."


# ── PWA ──────────────────────────────────────────────────────────────────────

@app.route("/manifest.json")
def manifest():
    return send_from_directory("static", "manifest.json")


@app.route("/sw.js")
def service_worker():
    return send_from_directory("static", "sw.js")


# ── Run ──────────────────────────────────────────────────────────────────────

# Auto-create tables and seed admin on every startup (for Railway)
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="omarion").first():
        admin = User(username="omarion", name="Omarion", is_admin=True)
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()
        print("✅ Created admin: omarion / admin123")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    debug = os.environ.get("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
