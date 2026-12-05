from collections import defaultdict
from datetime import datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from models import (
    AcademicAlert,
    AnonymousDoubt,
    AttendanceRecord,
    PerformanceRecord,
    Student,
    Subject,
    User,
    db,
)
from routes import role_required
from services.analytics import classify_percentage, compute_student_analytics

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")


def _get_teacher_scope(teacher):
    """Return assigned class IDs, subject IDs, and student query scoped to this teacher."""
    class_ids = [c.id for c in teacher.assigned_classes]
    subj_ids = {s.id for s in teacher.assigned_subjects}
    if class_ids:
        for subj in Subject.query.filter(Subject.class_id.in_(class_ids)).all():
            subj_ids.add(subj.id)

    if class_ids:
        students = (
            Student.query.join(User)
            .filter(Student.class_id.in_(class_ids), User.is_active.is_(True))
            .order_by(User.full_name.asc())
            .all()
        )
    else:
        students = []

    subjects = (
        Subject.query.filter(Subject.id.in_(subj_ids))
        .order_by(Subject.name.asc())
        .all()
        if subj_ids
        else []
    )
    return class_ids, subj_ids, students, subjects


@teacher_bp.route("/dashboard")
@login_required
@role_required("teacher")
def dashboard():
    teacher = current_user.teacher_profile
    class_ids, subj_ids, students, subjects = _get_teacher_scope(teacher)
    student_ids = [s.id for s in students]

    # Compute per-student analytics
    student_summaries = []
    needing_support_count = 0
    all_records = []
    all_attendance = []

    if student_ids:
        records_q = PerformanceRecord.query.filter(
            PerformanceRecord.student_id.in_(student_ids)
        )
        if subj_ids:
            records_q = records_q.filter(PerformanceRecord.subject_id.in_(subj_ids))
        all_records = records_q.order_by(
            PerformanceRecord.test_date.desc(), PerformanceRecord.id.desc()
        ).all()

        att_q = AttendanceRecord.query.filter(
            AttendanceRecord.student_id.in_(student_ids)
        )
        if subj_ids:
            att_q = att_q.filter(AttendanceRecord.subject_id.in_(subj_ids))
        all_attendance = att_q.all()

    for s in students:
        an = compute_student_analytics(s)
        if an["risk_status"] in ("High Priority", "Needs Attention"):
            needing_support_count += 1
        student_summaries.append({"student": s, "analytics": an})

    class_avg = (
        round(sum(r.percentage for r in all_records) / len(all_records), 1)
        if all_records
        else None
    )

    total_held = sum(a.classes_held for a in all_attendance)
    total_att = sum(a.classes_attended for a in all_attendance)
    attendance_overview = (
        round((total_att / total_held) * 100, 1) if total_held > 0 else None
    )

    # Subject-wise class performance
    by_subject = defaultdict(list)
    for r in all_records:
        by_subject[r.subject_id].append(r.percentage)

    subject_perf = []
    for subj in subjects:
        scores = by_subject.get(subj.id, [])
        if scores:
            avg = round(sum(scores) / len(scores), 1)
            subject_perf.append(
                {
                    "subject": subj,
                    "average": avg,
                    "count": len(scores),
                    "classification": classify_percentage(avg),
                }
            )

    # Class-level learning gaps (topics across assigned students with avg < 65%)
    by_topic = defaultdict(list)
    topic_meta = {}
    for r in all_records:
        by_topic[(r.subject_id, r.topic_id)].append(r.percentage)
        topic_meta[(r.subject_id, r.topic_id)] = (r.subject, r.topic)

    learning_gaps = []
    for key, scores in by_topic.items():
        avg = round(sum(scores) / len(scores), 1)
        if avg < 65.0:
            subj, topic = topic_meta[key]
            learning_gaps.append(
                {
                    "subject_name": subj.name if subj else "Subject",
                    "topic_name": topic.name if topic else "Topic",
                    "average": avg,
                    "count": len(scores),
                    "classification": classify_percentage(avg),
                }
            )
    learning_gaps.sort(key=lambda g: g["average"])

    # Active alerts scoped to teacher's students
    active_alerts = (
        AcademicAlert.query.filter(
            AcademicAlert.student_id.in_(student_ids),
            AcademicAlert.status == "Active",
        )
        .order_by(
            db.case(
                (AcademicAlert.severity == "High Priority", 0),
                (AcademicAlert.severity == "Needs Attention", 1),
                else_=2,
            ),
            AcademicAlert.created_at.desc(),
        )
        .all()
        if student_ids
        else []
    )
    high_priority_count = sum(
        1 for a in active_alerts if a.severity == "High Priority"
    )

    pending_doubts = (
        AnonymousDoubt.query.filter(
            AnonymousDoubt.subject_id.in_(subj_ids),
            AnonymousDoubt.status == "Pending",
        )
        .order_by(AnonymousDoubt.created_at.desc())
        .limit(6)
        .all()
        if subj_ids
        else []
    )

    chart_payload = {
        "subject_labels": [sp["subject"].name for sp in subject_perf],
        "subject_scores": [sp["average"] for sp in subject_perf],
        "subject_colors": [sp["classification"]["color"] for sp in subject_perf],
        "gap_labels": [f"{g['topic_name']} ({g['subject_name'][:8]})" for g in learning_gaps[:8]],
        "gap_scores": [g["average"] for g in learning_gaps[:8]],
    }

    return render_template(
        "teacher/dashboard.html",
        teacher=teacher,
        total_students=len(students),
        class_avg=class_avg,
        needing_support_count=needing_support_count,
        high_priority_count=high_priority_count,
        attendance_overview=attendance_overview,
        subject_perf=subject_perf,
        learning_gaps=learning_gaps[:8],
        recent_results=all_records[:8],
        active_alerts=active_alerts[:6],
        pending_doubts=pending_doubts,
        student_summaries=student_summaries,
        chart_payload=chart_payload,
    )


@teacher_bp.route("/students")
@login_required
@role_required("teacher")
def students():
    teacher = current_user.teacher_profile
    _, subj_ids, scoped_students, subjects = _get_teacher_scope(teacher)

    search_q = request.args.get("q", "").strip().lower()
    filter_subject_id = request.args.get("subject_id", type=int)
    filter_risk = request.args.get("risk", "").strip()

    rows = []
    for s in scoped_students:
        if search_q:
            haystack = f"{s.user.full_name} {s.user.email} {s.roll_number}".lower()
            if search_q not in haystack:
                continue

        an = compute_student_analytics(s)
        if filter_risk and an["risk_status"] != filter_risk:
            continue

        subject_score = None
        if filter_subject_id:
            match = next(
                (
                    sub
                    for sub in an["subject_summaries"]
                    if sub["subject_id"] == filter_subject_id
                ),
                None,
            )
            if not match:
                continue
            subject_score = match

        rows.append(
            {
                "student": s,
                "analytics": an,
                "subject_score": subject_score,
            }
        )

    return render_template(
        "teacher/students.html",
        teacher=teacher,
        rows=rows,
        subjects=subjects,
        search_q=request.args.get("q", ""),
        filter_subject_id=filter_subject_id,
        filter_risk=filter_risk,
    )


@teacher_bp.route("/student/<int:student_id>")
@login_required
@role_required("teacher")
def student_detail(student_id):
    teacher = current_user.teacher_profile
    class_ids, _, _, _ = _get_teacher_scope(teacher)
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)
    if student.class_id not in class_ids:
        abort(403)

    analytics = compute_student_analytics(student)
    records = (
        PerformanceRecord.query.filter_by(student_id=student.id)
        .order_by(PerformanceRecord.test_date.desc())
        .all()
    )
    alerts = (
        AcademicAlert.query.filter_by(student_id=student.id)
        .order_by(AcademicAlert.created_at.desc())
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
        "teacher/student_detail.html",
        teacher=teacher,
        student=student,
        analytics=analytics,
        records=records,
        alerts=alerts,
        chart_payload=chart_payload,
    )


@teacher_bp.route("/alerts")
@login_required
@role_required("teacher")
def alerts():
    teacher = current_user.teacher_profile
    _, _, scoped_students, subjects = _get_teacher_scope(teacher)
    student_ids = [s.id for s in scoped_students]

    filter_severity = request.args.get("severity", "").strip()
    filter_status = request.args.get("status", "Active").strip()

    if not student_ids:
        alert_list = []
    else:
        query = AcademicAlert.query.filter(AcademicAlert.student_id.in_(student_ids))
        if filter_severity:
            query = query.filter_by(severity=filter_severity)
        if filter_status and filter_status != "All":
            query = query.filter_by(status=filter_status)
        alert_list = query.order_by(
            db.case((AcademicAlert.status == "Active", 0), else_=1),
            db.case(
                (AcademicAlert.severity == "High Priority", 0),
                (AcademicAlert.severity == "Needs Attention", 1),
                else_=2,
            ),
            AcademicAlert.created_at.desc(),
        ).all()

    return render_template(
        "teacher/alerts.html",
        teacher=teacher,
        alerts=alert_list,
        filter_severity=filter_severity,
        filter_status=filter_status,
    )


@teacher_bp.route("/alerts/<int:alert_id>/address", methods=["POST"])
@login_required
@role_required("teacher")
def address_alert(alert_id):
    teacher = current_user.teacher_profile
    class_ids, _, _, _ = _get_teacher_scope(teacher)
    alert = db.session.get(AcademicAlert, alert_id)
    if not alert:
        abort(404)
    if alert.student.class_id not in class_ids:
        abort(403)

    note = request.form.get("teacher_note", "").strip()
    alert.status = "Addressed"
    alert.addressed_by_teacher_id = teacher.id
    alert.teacher_note = note or "Reviewed and supportive follow-up scheduled."
    alert.addressed_at = datetime.utcnow()
    db.session.commit()
    flash("Alert marked as addressed.", "success")
    return redirect(url_for("teacher.alerts"))


@teacher_bp.route("/alerts/<int:alert_id>/reopen", methods=["POST"])
@login_required
@role_required("teacher")
def reopen_alert(alert_id):
    teacher = current_user.teacher_profile
    class_ids, _, _, _ = _get_teacher_scope(teacher)
    alert = db.session.get(AcademicAlert, alert_id)
    if not alert:
        abort(404)
    if alert.student.class_id not in class_ids:
        abort(403)

    alert.status = "Active"
    alert.addressed_at = None
    db.session.commit()
    flash("Alert reopened for ongoing monitoring.", "info")
    return redirect(url_for("teacher.alerts"))
