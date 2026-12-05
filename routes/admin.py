from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from forms import ClassGroupForm, SubjectForm
from models import (
    AcademicAlert,
    AnonymousDoubt,
    ClassGroup,
    PeerTutorProfile,
    PerformanceRecord,
    Student,
    Subject,
    Teacher,
    User,
    db,
)
from routes import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    total_students = Student.query.count()
    total_teachers = Teacher.query.count()
    total_users = User.query.count()
    pending_teachers = (
        User.query.filter_by(role="teacher", is_approved=False)
        .order_by(User.created_at.desc())
        .all()
    )
    total_classes = ClassGroup.query.count()
    total_subjects = Subject.query.count()
    total_records = PerformanceRecord.query.count()
    active_alerts = AcademicAlert.query.filter_by(status="Active").count()
    total_doubts = AnonymousDoubt.query.count()
    total_tutors = PeerTutorProfile.query.filter_by(is_active=True).count()

    recent_users = User.query.order_by(User.created_at.desc()).limit(8).all()

    chart_payload = {
        "role_labels": ["Students", "Teachers", "Admins"],
        "role_counts": [
            User.query.filter_by(role="student").count(),
            User.query.filter_by(role="teacher").count(),
            User.query.filter_by(role="admin").count(),
        ],
    }

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_teachers=total_teachers,
        total_users=total_users,
        pending_teachers=pending_teachers,
        total_classes=total_classes,
        total_subjects=total_subjects,
        total_records=total_records,
        active_alerts=active_alerts,
        total_doubts=total_doubts,
        total_tutors=total_tutors,
        recent_users=recent_users,
        chart_payload=chart_payload,
    )


@admin_bp.route("/users")
@login_required
@role_required("admin")
def users():
    role_filter = request.args.get("role", "").strip()
    search_q = request.args.get("q", "").strip()

    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
    if search_q:
        pat = f"%{search_q}%"
        query = query.filter(
            db.or_(User.full_name.ilike(pat), User.email.ilike(pat))
        )

    user_list = query.order_by(User.created_at.desc()).all()
    classes = ClassGroup.query.order_by(ClassGroup.name.asc()).all()
    return render_template(
        "admin/users.html",
        users=user_list,
        classes=classes,
        role_filter=role_filter,
        search_q=search_q,
    )


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user_active(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id:
        flash("You cannot deactivate your own admin account.", "warning")
        return redirect(url_for("admin.users"))

    user.is_active = not user.is_active
    db.session.commit()
    flash(
        f"{user.full_name}'s account is now {'active' if user.is_active else 'deactivated'}.",
        "success",
    )
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/assign-class", methods=["POST"])
@login_required
@role_required("admin")
def assign_student_class(user_id):
    user = db.session.get(User, user_id)
    if not user or not user.student_profile:
        flash("Student record not found.", "danger")
        return redirect(url_for("admin.users"))
    class_id = request.form.get("class_id", type=int)
    user.student_profile.class_id = class_id if class_id and class_id > 0 else None
    db.session.commit()
    flash(f"Updated class assignment for {user.full_name}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id:
        flash("You cannot delete your own account.", "warning")
        return redirect(url_for("admin.users"))
    name = user.full_name
    db.session.delete(user)
    db.session.commit()
    flash(f"Deleted user {name}.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/teachers")
@login_required
@role_required("admin")
def teachers():
    teacher_list = Teacher.query.join(User).order_by(
        User.is_approved.asc(), User.full_name.asc()
    ).all()
    classes = ClassGroup.query.order_by(ClassGroup.name.asc()).all()
    subjects = Subject.query.order_by(Subject.name.asc()).all()
    return render_template(
        "admin/teachers.html",
        teachers=teacher_list,
        classes=classes,
        subjects=subjects,
    )


@admin_bp.route("/teachers/<int:teacher_id>/approve", methods=["POST"])
@login_required
@role_required("admin")
def approve_teacher(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("admin.teachers"))
    teacher.user.is_approved = True
    db.session.commit()
    flash(f"Approved teacher account for {teacher.user.full_name}.", "success")
    return redirect(url_for("admin.teachers"))


@admin_bp.route("/teachers/<int:teacher_id>/revoke", methods=["POST"])
@login_required
@role_required("admin")
def revoke_teacher(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("admin.teachers"))
    teacher.user.is_approved = False
    db.session.commit()
    flash(f"Set {teacher.user.full_name} to pending approval.", "info")
    return redirect(url_for("admin.teachers"))


@admin_bp.route("/teachers/<int:teacher_id>/assign", methods=["POST"])
@login_required
@role_required("admin")
def assign_teacher(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("admin.teachers"))

    selected_class_ids = request.form.getlist("class_ids", type=int)
    selected_subject_ids = request.form.getlist("subject_ids", type=int)

    teacher.assigned_classes = (
        ClassGroup.query.filter(ClassGroup.id.in_(selected_class_ids)).all()
        if selected_class_ids
        else []
    )
    teacher.assigned_subjects = (
        Subject.query.filter(Subject.id.in_(selected_subject_ids)).all()
        if selected_subject_ids
        else []
    )
    db.session.commit()
    flash(f"Updated class & subject assignments for {teacher.user.full_name}.", "success")
    return redirect(url_for("admin.teachers"))


@admin_bp.route("/academics", methods=["GET", "POST"])
@login_required
@role_required("admin")
def academics():
    class_form = ClassGroupForm(prefix="cls")
    subject_form = SubjectForm(prefix="subj")

    classes = ClassGroup.query.order_by(ClassGroup.name.asc()).all()
    subject_form.class_id.choices = [(0, "All / Unassigned Class")] + [
        (c.id, c.name) for c in classes
    ]

    if class_form.submit.data and class_form.validate_on_submit():
        name = class_form.name.data.strip()
        if ClassGroup.query.filter(db.func.lower(ClassGroup.name) == name.lower()).first():
            flash("A class with that name already exists.", "danger")
        else:
            cls = ClassGroup(
                name=name,
                department=class_form.department.data.strip(),
                academic_year=class_form.academic_year.data.strip(),
            )
            db.session.add(cls)
            db.session.commit()
            flash(f"Created class '{cls.name}'.", "success")
        return redirect(url_for("admin.academics"))

    if subject_form.submit.data and subject_form.validate_on_submit():
        code = subject_form.code.data.strip().upper()
        if Subject.query.filter_by(code=code).first():
            flash("A subject with that code already exists.", "danger")
        else:
            cls_id = (
                subject_form.class_id.data
                if subject_form.class_id.data and subject_form.class_id.data > 0
                else None
            )
            subj = Subject(
                name=subject_form.name.data.strip(),
                code=code,
                class_id=cls_id,
                description=(subject_form.description.data or "").strip() or None,
            )
            db.session.add(subj)
            db.session.commit()
            flash(f"Created subject '{subj.name} ({subj.code})'.", "success")
        return redirect(url_for("admin.academics"))

    subjects = Subject.query.order_by(Subject.name.asc()).all()
    return render_template(
        "admin/academics.html",
        classes=classes,
        subjects=subjects,
        class_form=class_form,
        subject_form=subject_form,
    )


@admin_bp.route("/classes/<int:class_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_class(class_id):
    cls = db.session.get(ClassGroup, class_id)
    if not cls:
        flash("Class not found.", "danger")
    else:
        db.session.delete(cls)
        db.session.commit()
        flash(f"Deleted class '{cls.name}'.", "info")
    return redirect(url_for("admin.academics"))


@admin_bp.route("/subjects/<int:subject_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_subject(subject_id):
    subj = db.session.get(Subject, subject_id)
    if not subj:
        flash("Subject not found.", "danger")
    else:
        db.session.delete(subj)
        db.session.commit()
        flash(f"Deleted subject '{subj.name}'.", "info")
    return redirect(url_for("admin.academics"))
