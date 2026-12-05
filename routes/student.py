import uuid
from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from forms import AttendanceForm, PerformanceForm, RevisionTaskForm
from models import (
    AnonymousDoubt,
    Assessment,
    AttendanceRecord,
    PerformanceRecord,
    RevisionTask,
    Subject,
    Topic,
    db,
)
from routes import role_required
from services.analytics import (
    compute_student_analytics,
    evaluate_student_alerts,
    generate_revision_recommendations,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


def _get_student_subjects(student):
    """Return subjects relevant to the student's class or all available subjects."""
    if student.class_id:
        class_subjects = Subject.query.filter(
            (Subject.class_id == student.class_id) | (Subject.class_id.is_(None))
        ).order_by(Subject.name.asc()).all()
        if class_subjects:
            return class_subjects
    return Subject.query.order_by(Subject.name.asc()).all()


def _resolve_subject(subject_id, new_subject_name, student):
    if new_subject_name and new_subject_name.strip():
        clean_name = new_subject_name.strip()
        existing = Subject.query.filter(
            db.func.lower(Subject.name) == clean_name.lower()
        ).first()
        if existing:
            return existing
        code_prefix = "".join(ch for ch in clean_name.upper() if ch.isalpha())[:4] or "SUBJ"
        code = f"{code_prefix}-{uuid.uuid4().hex[:4].upper()}"
        subj = Subject(
            name=clean_name,
            code=code,
            class_id=student.class_id,
            description="Added via student performance tracker",
        )
        db.session.add(subj)
        db.session.flush()
        return subj
    if subject_id and subject_id > 0:
        return db.session.get(Subject, subject_id)
    return None


def _get_or_create_topic(subject_id: int, topic_name: str) -> Topic:
    clean_topic = topic_name.strip()
    topic = Topic.query.filter(
        Topic.subject_id == subject_id,
        db.func.lower(Topic.name) == clean_topic.lower(),
    ).first()
    if not topic:
        topic = Topic(subject_id=subject_id, name=clean_topic)
        db.session.add(topic)
        db.session.flush()
    return topic


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    student = current_user.student_profile
    analytics = compute_student_analytics(student)
    rec_bundle = generate_revision_recommendations(student, persist_tasks=False)

    pending_doubts = (
        AnonymousDoubt.query.filter_by(student_id=student.id)
        .filter(AnonymousDoubt.status == "Pending")
        .order_by(AnonymousDoubt.created_at.desc())
        .all()
    )
    recent_records = (
        PerformanceRecord.query.filter_by(student_id=student.id)
        .order_by(PerformanceRecord.test_date.desc(), PerformanceRecord.id.desc())
        .limit(6)
        .all()
    )
    pending_tasks = (
        RevisionTask.query.filter_by(student_id=student.id, is_completed=False)
        .order_by(RevisionTask.created_at.desc())
        .limit(5)
        .all()
    )

    chart_payload = {
        "weekly_labels": [w["label"] for w in analytics["weekly_progress"]],
        "weekly_scores": [w["average"] for w in analytics["weekly_progress"]],
        "subject_labels": [s["subject_name"] for s in analytics["subject_summaries"]],
        "subject_scores": [s["average"] for s in analytics["subject_summaries"]],
        "subject_colors": [
            s["classification"]["color"] for s in analytics["subject_summaries"]
        ],
    }

    return render_template(
        "student/dashboard.html",
        student=student,
        analytics=analytics,
        recommendations=rec_bundle["recommendations"],
        pending_doubts=pending_doubts,
        recent_records=recent_records,
        pending_tasks=pending_tasks,
        chart_payload=chart_payload,
    )


@student_bp.route("/performance", methods=["GET", "POST"])
@login_required
@role_required("student")
def performance():
    student = current_user.student_profile
    subjects = _get_student_subjects(student)

    perf_form = PerformanceForm(prefix="perf")
    perf_form.subject_id.choices = [(0, "-- Select Existing Subject --")] + [
        (s.id, f"{s.name} ({s.code})") for s in subjects
    ]

    att_form = AttendanceForm(prefix="att")
    att_form.subject_id.choices = [
        (s.id, f"{s.name} ({s.code})") for s in subjects
    ] or [(0, "No subjects available")]

    if perf_form.submit.data and perf_form.validate_on_submit():
        subject = _resolve_subject(
            perf_form.subject_id.data, perf_form.new_subject_name.data, student
        )
        if not subject:
            flash("Please select a subject or enter a new subject name.", "danger")
            return redirect(url_for("student.performance"))

        topic = _get_or_create_topic(subject.id, perf_form.topic_name.data)
        max_m = float(perf_form.max_marks.data)
        obt_m = float(perf_form.marks_obtained.data)
        pct = round((obt_m / max_m) * 100.0, 2)

        assessment = Assessment(
            subject_id=subject.id,
            topic_id=topic.id,
            title=perf_form.test_name.data.strip(),
            assessment_type=perf_form.assessment_type.data,
            max_marks=max_m,
            assessment_date=perf_form.test_date.data,
            created_by_user_id=current_user.id,
        )
        db.session.add(assessment)
        db.session.flush()

        record = PerformanceRecord(
            student_id=student.id,
            assessment_id=assessment.id,
            subject_id=subject.id,
            topic_id=topic.id,
            marks_obtained=obt_m,
            max_marks=max_m,
            percentage=pct,
            test_date=perf_form.test_date.data,
            notes=(perf_form.notes.data or "").strip() or None,
        )
        db.session.add(record)
        db.session.commit()

        evaluate_student_alerts(student)
        flash(
            f"Performance record saved ({obt_m}/{max_m} = {pct:.1f}%). Alerts and analytics updated.",
            "success",
        )
        return redirect(url_for("student.performance"))

    if att_form.submit.data and att_form.validate_on_submit():
        if att_form.subject_id.data <= 0:
            flash("Please select a valid subject for attendance.", "danger")
            return redirect(url_for("student.performance"))
        held = att_form.classes_held.data
        attended = att_form.classes_attended.data
        if attended == held:
            status = "Present"
        elif attended == 0:
            status = "Absent"
        else:
            status = "Partial"

        att = AttendanceRecord(
            student_id=student.id,
            subject_id=att_form.subject_id.data,
            attendance_date=att_form.attendance_date.data,
            classes_held=held,
            classes_attended=attended,
            status=status,
        )
        db.session.add(att)
        db.session.commit()
        evaluate_student_alerts(student)
        flash("Attendance record logged successfully.", "success")
        return redirect(url_for("student.performance"))

    # Filter support
    filter_subject_id = request.args.get("subject_id", type=int)
    records_query = PerformanceRecord.query.filter_by(student_id=student.id)
    if filter_subject_id:
        records_query = records_query.filter_by(subject_id=filter_subject_id)
    records = records_query.order_by(
        PerformanceRecord.test_date.desc(), PerformanceRecord.id.desc()
    ).all()

    attendance_records = (
        AttendanceRecord.query.filter_by(student_id=student.id)
        .order_by(AttendanceRecord.attendance_date.desc(), AttendanceRecord.id.desc())
        .all()
    )
    analytics = compute_student_analytics(student)

    chart_payload = {
        "weekly_labels": [w["label"] for w in analytics["weekly_progress"]],
        "weekly_scores": [w["average"] for w in analytics["weekly_progress"]],
        "subject_labels": [s["subject_name"] for s in analytics["subject_summaries"]],
        "subject_scores": [s["average"] for s in analytics["subject_summaries"]],
        "subject_colors": [
            s["classification"]["color"] for s in analytics["subject_summaries"]
        ],
    }

    return render_template(
        "student/performance.html",
        student=student,
        subjects=subjects,
        perf_form=perf_form,
        att_form=att_form,
        records=records,
        attendance_records=attendance_records,
        analytics=analytics,
        filter_subject_id=filter_subject_id,
        chart_payload=chart_payload,
    )


@student_bp.route("/performance/<int:record_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("student")
def edit_performance(record_id):
    student = current_user.student_profile
    record = PerformanceRecord.query.filter_by(
        id=record_id, student_id=student.id
    ).first_or_404()
    subjects = _get_student_subjects(student)

    form = PerformanceForm()
    form.subject_id.choices = [(0, "-- Select Existing Subject --")] + [
        (s.id, f"{s.name} ({s.code})") for s in subjects
    ]

    if request.method == "GET":
        form.subject_id.data = record.subject_id
        form.topic_name.data = record.topic.name if record.topic else ""
        form.test_name.data = record.assessment.title if record.assessment else ""
        form.assessment_type.data = (
            record.assessment.assessment_type if record.assessment else "Unit Test"
        )
        form.max_marks.data = record.max_marks
        form.marks_obtained.data = record.marks_obtained
        form.test_date.data = record.test_date
        form.notes.data = record.notes

    if form.validate_on_submit():
        subject = _resolve_subject(
            form.subject_id.data, form.new_subject_name.data, student
        )
        if not subject:
            flash("Please select a subject or enter a new subject name.", "danger")
            return render_template(
                "student/edit_performance.html", form=form, record=record
            )

        topic = _get_or_create_topic(subject.id, form.topic_name.data)
        max_m = float(form.max_marks.data)
        obt_m = float(form.marks_obtained.data)
        pct = round((obt_m / max_m) * 100.0, 2)

        record.subject_id = subject.id
        record.topic_id = topic.id
        record.max_marks = max_m
        record.marks_obtained = obt_m
        record.percentage = pct
        record.test_date = form.test_date.data
        record.notes = (form.notes.data or "").strip() or None
        record.updated_at = datetime.utcnow()

        if record.assessment:
            record.assessment.subject_id = subject.id
            record.assessment.topic_id = topic.id
            record.assessment.title = form.test_name.data.strip()
            record.assessment.assessment_type = form.assessment_type.data
            record.assessment.max_marks = max_m
            record.assessment.assessment_date = form.test_date.data

        db.session.commit()
        evaluate_student_alerts(student)
        flash("Performance record updated successfully.", "success")
        return redirect(url_for("student.performance"))

    return render_template("student/edit_performance.html", form=form, record=record)


@student_bp.route("/performance/<int:record_id>/delete", methods=["POST"])
@login_required
@role_required("student")
def delete_performance(record_id):
    student = current_user.student_profile
    record = PerformanceRecord.query.filter_by(
        id=record_id, student_id=student.id
    ).first_or_404()
    db.session.delete(record)
    db.session.commit()
    evaluate_student_alerts(student)
    flash("Performance record deleted.", "info")
    return redirect(url_for("student.performance"))


@student_bp.route("/attendance/<int:att_id>/delete", methods=["POST"])
@login_required
@role_required("student")
def delete_attendance(att_id):
    student = current_user.student_profile
    att = AttendanceRecord.query.filter_by(
        id=att_id, student_id=student.id
    ).first_or_404()
    db.session.delete(att)
    db.session.commit()
    evaluate_student_alerts(student)
    flash("Attendance record removed.", "info")
    return redirect(url_for("student.performance"))


@student_bp.route("/weak-topics")
@login_required
@role_required("student")
def weak_topics():
    student = current_user.student_profile
    analytics = compute_student_analytics(student)
    filter_subject_id = request.args.get("subject_id", type=int)

    topics = analytics["topic_summaries"]
    if filter_subject_id:
        topics = [t for t in topics if t["subject_id"] == filter_subject_id]

    subjects = _get_student_subjects(student)
    chart_payload = {
        "topic_labels": [f"{t['topic_name']} ({t['subject_code']})" for t in topics[:12]],
        "topic_scores": [t["average"] for t in topics[:12]],
        "topic_colors": [t["classification"]["color"] for t in topics[:12]],
    }

    return render_template(
        "student/weak_topics.html",
        student=student,
        analytics=analytics,
        topics=topics,
        subjects=subjects,
        filter_subject_id=filter_subject_id,
        chart_payload=chart_payload,
    )


@student_bp.route("/revision", methods=["GET", "POST"])
@login_required
@role_required("student")
def revision():
    student = current_user.student_profile
    subjects = _get_student_subjects(student)

    form = RevisionTaskForm()
    form.subject_id.choices = [(0, "General / Cross-Subject")] + [
        (s.id, f"{s.name} ({s.code})") for s in subjects
    ]

    if form.validate_on_submit():
        subj_id = form.subject_id.data if form.subject_id.data and form.subject_id.data > 0 else None
        task = RevisionTask(
            student_id=student.id,
            subject_id=subj_id,
            title=form.title.data.strip(),
            description=(form.description.data or "").strip() or None,
            priority=form.priority.data,
            recommended_day=form.recommended_day.data,
            due_date=form.due_date.data,
            is_completed=False,
            is_auto_generated=False,
        )
        db.session.add(task)
        db.session.commit()
        flash("Revision task added to your planner.", "success")
        return redirect(url_for("student.revision"))

    rec_bundle = generate_revision_recommendations(student, persist_tasks=False)
    tasks = (
        RevisionTask.query.filter_by(student_id=student.id)
        .order_by(RevisionTask.is_completed.asc(), RevisionTask.created_at.desc())
        .all()
    )
    completed_count = sum(1 for t in tasks if t.is_completed)
    total_count = len(tasks)
    completion_pct = round((completed_count / total_count) * 100) if total_count > 0 else 0

    return render_template(
        "student/revision.html",
        student=student,
        form=form,
        recommendations=rec_bundle["recommendations"],
        weekly_schedule=rec_bundle["weekly_schedule"],
        analytics=rec_bundle["analytics"],
        tasks=tasks,
        completed_count=completed_count,
        total_count=total_count,
        completion_pct=completion_pct,
    )


@student_bp.route("/revision/generate", methods=["POST"])
@login_required
@role_required("student")
def generate_revision_plan():
    student = current_user.student_profile
    generate_revision_recommendations(student, persist_tasks=True)
    flash(
        "Personalized revision tasks generated from your weak subjects and topics!",
        "success",
    )
    return redirect(url_for("student.revision"))


@student_bp.route("/revision/<int:task_id>/toggle", methods=["POST"])
@login_required
@role_required("student")
def toggle_revision_task(task_id):
    student = current_user.student_profile
    task = RevisionTask.query.filter_by(
        id=task_id, student_id=student.id
    ).first_or_404()
    task.is_completed = not task.is_completed
    task.completed_at = datetime.utcnow() if task.is_completed else None
    db.session.commit()
    flash(
        f"Marked '{task.title}' as {'completed' if task.is_completed else 'pending'}.",
        "success",
    )
    return redirect(url_for("student.revision"))


@student_bp.route("/revision/<int:task_id>/delete", methods=["POST"])
@login_required
@role_required("student")
def delete_revision_task(task_id):
    student = current_user.student_profile
    task = RevisionTask.query.filter_by(
        id=task_id, student_id=student.id
    ).first_or_404()
    db.session.delete(task)
    db.session.commit()
    flash("Revision task removed.", "info")
    return redirect(url_for("student.revision"))
