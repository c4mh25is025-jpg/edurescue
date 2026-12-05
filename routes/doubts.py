from datetime import datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from forms import DoubtAnswerForm, DoubtForm
from models import AnonymousDoubt, DoubtAnswer, Subject, db
from routes import role_required

doubts_bp = Blueprint("doubts", __name__)


def _teacher_allowed_subject_ids(teacher) -> set[int]:
    subj_ids = {s.id for s in teacher.assigned_subjects}
    class_ids = {c.id for c in teacher.assigned_classes}
    if class_ids:
        for subj in Subject.query.filter(Subject.class_id.in_(class_ids)).all():
            subj_ids.add(subj.id)
    return subj_ids


@doubts_bp.route("/student/doubts", methods=["GET", "POST"])
@login_required
@role_required("student")
def student_doubts():
    student = current_user.student_profile
    if student.class_id:
        subjects = Subject.query.filter(
            (Subject.class_id == student.class_id) | (Subject.class_id.is_(None))
        ).order_by(Subject.name.asc()).all()
    else:
        subjects = Subject.query.order_by(Subject.name.asc()).all()

    form = DoubtForm()
    form.subject_id.choices = [(s.id, f"{s.name} ({s.code})") for s in subjects] or [
        (0, "No subjects available")
    ]

    if form.validate_on_submit():
        if form.subject_id.data <= 0:
            flash("Please select a valid subject.", "danger")
            return redirect(url_for("doubts.student_doubts"))
        doubt = AnonymousDoubt(
            student_id=student.id,
            subject_id=form.subject_id.data,
            topic_name=form.topic_name.data.strip(),
            question=form.question.data.strip(),
            is_anonymous=bool(form.is_anonymous.data),
            status="Pending",
        )
        db.session.add(doubt)
        db.session.commit()
        flash(
            "Your doubt has been submitted"
            + (" anonymously." if doubt.is_anonymous else "."),
            "success",
        )
        return redirect(url_for("doubts.student_doubts"))

    filter_subject_id = request.args.get("subject_id", type=int)
    filter_status = request.args.get("status", "").strip()

    my_query = AnonymousDoubt.query.filter_by(student_id=student.id)
    if filter_subject_id:
        my_query = my_query.filter_by(subject_id=filter_subject_id)
    if filter_status:
        my_query = my_query.filter_by(status=filter_status)
    my_doubts = my_query.order_by(AnonymousDoubt.created_at.desc()).all()

    # Answered/resolved peer Q&A from same subjects (identity stripped for anonymous doubts)
    allowed_subj_ids = [s.id for s in subjects]
    community_query = AnonymousDoubt.query.filter(
        AnonymousDoubt.student_id != student.id,
        AnonymousDoubt.status.in_(["Answered", "Resolved"]),
    )
    if allowed_subj_ids:
        community_query = community_query.filter(
            AnonymousDoubt.subject_id.in_(allowed_subj_ids)
        )
    if filter_subject_id:
        community_query = community_query.filter_by(subject_id=filter_subject_id)
    community_doubts = (
        community_query.order_by(AnonymousDoubt.updated_at.desc()).limit(15).all()
    )

    return render_template(
        "student/doubts.html",
        student=student,
        form=form,
        subjects=subjects,
        my_doubts=my_doubts,
        community_doubts=community_doubts,
        filter_subject_id=filter_subject_id,
        filter_status=filter_status,
    )


@doubts_bp.route("/teacher/doubts", methods=["GET", "POST"])
@login_required
@role_required("teacher")
def teacher_doubts():
    teacher = current_user.teacher_profile
    allowed_subject_ids = _teacher_allowed_subject_ids(teacher)
    subjects = (
        Subject.query.filter(Subject.id.in_(allowed_subject_ids))
        .order_by(Subject.name.asc())
        .all()
        if allowed_subject_ids
        else []
    )

    filter_subject_id = request.args.get("subject_id", type=int)
    filter_status = request.args.get("status", "").strip()

    if not allowed_subject_ids:
        doubts = []
    else:
        query = AnonymousDoubt.query.filter(
            AnonymousDoubt.subject_id.in_(allowed_subject_ids)
        )
        if filter_subject_id:
            if filter_subject_id not in allowed_subject_ids:
                abort(403)
            query = query.filter_by(subject_id=filter_subject_id)
        if filter_status:
            query = query.filter_by(status=filter_status)
        doubts = query.order_by(
            db.case((AnonymousDoubt.status == "Pending", 0), else_=1),
            AnonymousDoubt.created_at.desc(),
        ).all()

    answer_form = DoubtAnswerForm()

    return render_template(
        "teacher/doubts.html",
        teacher=teacher,
        subjects=subjects,
        doubts=doubts,
        answer_form=answer_form,
        filter_subject_id=filter_subject_id,
        filter_status=filter_status,
    )


@doubts_bp.route("/teacher/doubts/<int:doubt_id>/answer", methods=["POST"])
@login_required
@role_required("teacher")
def answer_doubt(doubt_id):
    teacher = current_user.teacher_profile
    allowed_subject_ids = _teacher_allowed_subject_ids(teacher)
    doubt = db.session.get(AnonymousDoubt, doubt_id)
    if not doubt:
        abort(404)
    if doubt.subject_id not in allowed_subject_ids:
        abort(403)

    form = DoubtAnswerForm()
    if form.validate_on_submit():
        ans = DoubtAnswer(
            doubt_id=doubt.id,
            answered_by_user_id=current_user.id,
            answer_text=form.answer_text.data.strip(),
        )
        db.session.add(ans)
        doubt.status = "Resolved" if form.mark_resolved.data else "Answered"
        doubt.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Your answer has been posted to the student.", "success")
    else:
        for errs in form.errors.values():
            for err in errs:
                flash(err, "danger")

    return redirect(url_for("doubts.teacher_doubts"))


@doubts_bp.route("/teacher/doubts/<int:doubt_id>/resolve", methods=["POST"])
@login_required
@role_required("teacher")
def resolve_doubt(doubt_id):
    teacher = current_user.teacher_profile
    allowed_subject_ids = _teacher_allowed_subject_ids(teacher)
    doubt = db.session.get(AnonymousDoubt, doubt_id)
    if not doubt:
        abort(404)
    if doubt.subject_id not in allowed_subject_ids:
        abort(403)

    doubt.status = "Resolved"
    doubt.updated_at = datetime.utcnow()
    db.session.commit()
    flash("Doubt marked as Resolved.", "success")
    return redirect(url_for("doubts.teacher_doubts"))
