from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required
from models import Student, Subject, Teacher, AnonymousDoubt
from routes import dashboard_url_for_user

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Public SaaS landing page with live platform summary counts."""
    stats = {
        "students_count": Student.query.count(),
        "teachers_count": Teacher.query.count(),
        "subjects_count": Subject.query.count(),
        "doubts_resolved": AnonymousDoubt.query.filter(
            AnonymousDoubt.status.in_(["Answered", "Resolved"])
        ).count(),
    }
    return render_template("index.html", stats=stats)


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Role-based dashboard redirector."""
    return redirect(dashboard_url_for_user(current_user))
