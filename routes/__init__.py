from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


def role_required(*roles):
    """Decorator to enforce role-based access control and teacher approval."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if not current_user.is_active:
                flash("Your account has been deactivated. Contact the administrator.", "danger")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            if current_user.role == "teacher" and not current_user.is_approved:
                flash(
                    "Your teacher account is awaiting administrator approval.",
                    "warning",
                )
                return redirect(url_for("main.index"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def dashboard_url_for_user(user) -> str:
    """Return the role-appropriate dashboard URL."""
    if user.role == "student":
        return url_for("student.dashboard")
    if user.role == "teacher":
        return url_for("teacher.dashboard")
    if user.role == "admin":
        return url_for("admin.dashboard")
    return url_for("main.index")
