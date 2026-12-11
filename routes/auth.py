import uuid
from urllib.parse import urlparse
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import generate_password_hash
from forms import LoginForm, RegisterForm, ResetPasswordForm
from models import ClassGroup, Student, Teacher, User, db
from routes import dashboard_url_for_user

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(dashboard_url_for_user(current_user))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(form.password.data):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", form=form)

        if not user.is_active:
            flash("This account has been deactivated by an administrator.", "danger")
            return render_template("login.html", form=form)

        if user.role == "teacher" and not user.is_approved:
            flash(
                "Your teacher account is pending administrator approval. "
                "Please check back once approved.",
                "warning",
            )
            return render_template("login.html", form=form)

        login_user(user, remember=form.remember.data)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and _is_safe_redirect(next_page):
            return redirect(next_page)
        return redirect(dashboard_url_for_user(user))

    return render_template("login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(dashboard_url_for_user(current_user))

    form = RegisterForm()
    classes = ClassGroup.query.order_by(ClassGroup.name.asc()).all()
    form.class_id.choices = [(0, "Select your class (optional)")] + [
        (c.id, f"{c.name} ({c.department})") for c in classes
    ]

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with this email already exists. Please sign in.", "danger")
            return render_template("register.html", form=form)

        role = form.role.data
        if role not in ("student", "teacher"):
            flash("Invalid role selected.", "danger")
            return render_template("register.html", form=form)

        if role == "student":
            roll = (form.roll_number.data or "").strip().upper()
            if not roll:
                roll = f"STU-{uuid.uuid4().hex[:6].upper()}"
            elif Student.query.filter_by(roll_number=roll).first():
                flash("That roll number is already registered.", "danger")
                return render_template("register.html", form=form)

            user = User(
                full_name=form.full_name.data.strip(),
                email=email,
                role="student",
                is_approved=True,
                is_active=True,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()

            selected_class_id = form.class_id.data if form.class_id.data and form.class_id.data > 0 else None
            if selected_class_id is None and classes:
                selected_class_id = classes[0].id

            student = Student(
                user_id=user.id,
                class_id=selected_class_id,
                roll_number=roll,
                semester=(form.semester.data or "Semester 4").strip(),
            )
            db.session.add(student)
            db.session.commit()

            login_user(user)
            flash(
                "Registration successful! Your EduRescue student workspace is ready.",
                "success",
            )
            return redirect(url_for("student.dashboard"))

        else:
            emp_id = (form.employee_id.data or "").strip().upper()
            if not emp_id:
                emp_id = f"FAC-{uuid.uuid4().hex[:6].upper()}"
            elif Teacher.query.filter_by(employee_id=emp_id).first():
                flash("That employee ID is already registered.", "danger")
                return render_template("register.html", form=form)

            user = User(
                full_name=form.full_name.data.strip(),
                email=email,
                role="teacher",
                is_approved=False,
                is_active=True,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()

            teacher = Teacher(
                user_id=user.id,
                employee_id=emp_id,
                department=(form.department.data or "Computer Science").strip(),
                specialization=(form.specialization.data or "Core Academics").strip(),
            )
            db.session.add(teacher)
            db.session.commit()

            flash(
                "Teacher account created! An administrator must approve and assign your classes before you can sign in.",
                "info",
            )
            return redirect(url_for("auth.login"))

    return render_template("register.html", form=form)


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))

@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if current_user.is_authenticated:
        return redirect(dashboard_url_for_user(current_user))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        if not user:
            flash("No account found with that email address.", "danger")
            return render_template("reset_password.html", form=form)

        user.password_hash = generate_password_hash(form.new_password.data)
        db.session.commit()

        flash("Your password has been updated! Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", form=form)