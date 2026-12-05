from collections import defaultdict
from datetime import datetime, timedelta, date
from models import (
    db,
    AcademicAlert,
    AttendanceRecord,
    PerformanceRecord,
    RevisionTask,
    Subject,
)


def classify_percentage(pct: float) -> dict:
    """Classify percentage score using EduRescue's academic thresholds."""
    if pct >= 80.0:
        return {
            "label": "Strong understanding",
            "short_label": "Strong",
            "badge_class": "badge-strong",
            "bootstrap_color": "success",
            "color": "#0D9488",
            "level": "strong",
        }
    if pct >= 60.0:
        return {
            "label": "Good understanding",
            "short_label": "Good",
            "badge_class": "badge-good",
            "bootstrap_color": "primary",
            "color": "#2563EB",
            "level": "good",
        }
    if pct >= 40.0:
        return {
            "label": "Needs revision",
            "short_label": "Needs Revision",
            "badge_class": "badge-revision",
            "bootstrap_color": "warning",
            "color": "#D97706",
            "level": "needs_revision",
        }
    return {
        "label": "Requires academic support",
        "short_label": "Support Needed",
        "badge_class": "badge-support",
        "bootstrap_color": "danger",
        "color": "#DC2626",
        "level": "support",
    }


def _compute_trend(ordered_records: list) -> tuple[float, str]:
    """Compute improvement or decline comparing latest score against prior average."""
    if len(ordered_records) < 2:
        return 0.0, "stable"
    # ordered_records sorted ascending by test_date, id
    latest = ordered_records[-1].percentage
    prior = [r.percentage for r in ordered_records[:-1]]
    prior_avg = sum(prior) / len(prior)
    delta = round(latest - prior_avg, 1)
    if delta >= 3.0:
        return delta, "up"
    if delta <= -3.0:
        return delta, "down"
    return delta, "stable"


def compute_student_analytics(student) -> dict:
    """Compute comprehensive performance, knowledge-gap, attendance, and trend analytics."""
    records = sorted(
        student.performance_records,
        key=lambda r: (r.test_date or date.today(), r.id or 0),
    )
    attendance_records = list(student.attendance_records)

    total_records = len(records)
    overall_avg = (
        round(sum(r.percentage for r in records) / total_records, 1)
        if total_records > 0
        else None
    )
    overall_class = (
        classify_percentage(overall_avg)
        if overall_avg is not None
        else {
            "label": "No records yet",
            "short_label": "No Data",
            "badge_class": "badge-neutral",
            "bootstrap_color": "secondary",
            "color": "#64748B",
            "level": "none",
        }
    )

    overall_delta, overall_trend = _compute_trend(records)

    # Attendance calculation
    total_held = sum(a.classes_held for a in attendance_records)
    total_attended = sum(a.classes_attended for a in attendance_records)
    attendance_pct = (
        round((total_attended / total_held) * 100, 1) if total_held > 0 else None
    )

    att_by_subj = defaultdict(lambda: {"held": 0, "attended": 0})
    for a in attendance_records:
        att_by_subj[a.subject_id]["held"] += a.classes_held
        att_by_subj[a.subject_id]["attended"] += a.classes_attended

    # Group performance by subject
    by_subject = defaultdict(list)
    for r in records:
        by_subject[r.subject_id].append(r)

    subject_summaries = []
    for subj_id, subj_records in by_subject.items():
        subj = subj_records[0].subject
        avg = round(sum(r.percentage for r in subj_records) / len(subj_records), 1)
        delta, direction = _compute_trend(subj_records)
        cls = classify_percentage(avg)
        att_info = att_by_subj.get(subj_id)
        subj_att = (
            round((att_info["attended"] / att_info["held"]) * 100, 1)
            if att_info and att_info["held"] > 0
            else None
        )
        subject_summaries.append(
            {
                "subject_id": subj_id,
                "subject_name": subj.name if subj else "Unknown",
                "subject_code": subj.code if subj else "",
                "average": avg,
                "assessment_count": len(subj_records),
                "latest_score": round(subj_records[-1].percentage, 1),
                "previous_score": (
                    round(subj_records[-2].percentage, 1)
                    if len(subj_records) >= 2
                    else None
                ),
                "trend_delta": delta,
                "trend_direction": direction,
                "classification": cls,
                "is_weak": avg < 60.0,
                "attendance_pct": subj_att,
            }
        )

    subject_summaries.sort(key=lambda s: s["average"])

    # Group performance by topic (multi-assessment aggregation)
    by_topic = defaultdict(list)
    for r in records:
        by_topic[(r.subject_id, r.topic_id)].append(r)

    topic_summaries = []
    for (subj_id, topic_id), topic_records in by_topic.items():
        subj = topic_records[0].subject
        topic = topic_records[0].topic
        avg = round(sum(r.percentage for r in topic_records) / len(topic_records), 1)
        delta, direction = _compute_trend(topic_records)
        cls = classify_percentage(avg)
        topic_summaries.append(
            {
                "subject_id": subj_id,
                "subject_name": subj.name if subj else "Unknown",
                "subject_code": subj.code if subj else "",
                "topic_id": topic_id,
                "topic_name": topic.name if topic else "General",
                "average": avg,
                "assessment_count": len(topic_records),
                "latest_score": round(topic_records[-1].percentage, 1),
                "latest_date": topic_records[-1].test_date,
                "trend_delta": delta,
                "trend_direction": direction,
                "classification": cls,
                "is_weak": avg < 60.0,
            }
        )

    topic_summaries.sort(key=lambda t: t["average"])

    weak_subjects = [s for s in subject_summaries if s["average"] < 60.0]
    weak_topics = [t for t in topic_summaries if t["average"] < 60.0]

    # Weekly progress (group by week starting Monday)
    by_week = defaultdict(list)
    for r in records:
        d = r.test_date or date.today()
        week_start = d - timedelta(days=d.weekday())
        by_week[week_start].append(r.percentage)

    weekly_progress = []
    for week_start in sorted(by_week.keys()):
        scores = by_week[week_start]
        weekly_progress.append(
            {
                "week_start": week_start.isoformat(),
                "label": week_start.strftime("%b %d"),
                "average": round(sum(scores) / len(scores), 1),
                "count": len(scores),
            }
        )

    # Risk status from active alerts or live metrics
    active_alerts = [a for a in student.alerts if a.status == "Active"]
    if any(a.severity == "High Priority" for a in active_alerts):
        risk_status = "High Priority"
    elif any(a.severity == "Needs Attention" for a in active_alerts):
        risk_status = "Needs Attention"
    else:
        # Also reflect live status if alerts haven't been synced yet
        if overall_avg is not None and overall_avg < 40.0:
            risk_status = "High Priority"
        elif (overall_avg is not None and overall_avg < 55.0) or (
            attendance_pct is not None and attendance_pct < 75.0
        ):
            risk_status = "Needs Attention"
        else:
            risk_status = "Normal"

    return {
        "total_records": total_records,
        "overall_average": overall_avg,
        "overall_classification": overall_class,
        "overall_trend_delta": overall_delta,
        "overall_trend_direction": overall_trend,
        "attendance_percentage": attendance_pct,
        "total_classes_held": total_held,
        "total_classes_attended": total_attended,
        "subject_summaries": subject_summaries,
        "topic_summaries": topic_summaries,
        "weak_subjects": weak_subjects,
        "weak_topics": weak_topics,
        "weekly_progress": weekly_progress,
        "risk_status": risk_status,
        "active_alerts": active_alerts,
    }


def _upsert_alert(
    student_id: int,
    subject_id: int | None,
    category: str,
    severity: str,
    title: str,
    reason: str,
    latest_event_dt: datetime,
) -> None:
    """Create or update an AcademicAlert without overriding recently addressed alerts unless new evidence arrives."""
    existing_active = AcademicAlert.query.filter_by(
        student_id=student_id,
        subject_id=subject_id,
        alert_category=category,
        status="Active",
    ).first()

    if existing_active:
        existing_active.severity = severity
        existing_active.title = title
        existing_active.reason = reason
        existing_active.updated_at = datetime.utcnow()
        return

    # Check if teacher already addressed a matching alert after the latest assessment/attendance
    latest_addressed = (
        AcademicAlert.query.filter_by(
            student_id=student_id,
            subject_id=subject_id,
            alert_category=category,
            status="Addressed",
        )
        .order_by(AcademicAlert.addressed_at.desc())
        .first()
    )
    if (
        latest_addressed
        and latest_addressed.addressed_at
        and latest_event_dt <= latest_addressed.addressed_at
    ):
        return

    new_alert = AcademicAlert(
        student_id=student_id,
        subject_id=subject_id,
        alert_category=category,
        severity=severity,
        title=title,
        reason=reason,
        status="Active",
    )
    db.session.add(new_alert)


def _clear_resolved_alert(student_id: int, subject_id: int | None, category: str) -> None:
    """Mark an active alert as addressed if the student's metrics have recovered."""
    active = AcademicAlert.query.filter_by(
        student_id=student_id,
        subject_id=subject_id,
        alert_category=category,
        status="Active",
    ).all()
    for alert in active:
        alert.status = "Addressed"
        alert.teacher_note = (
            alert.teacher_note
            or "Automatically resolved after subsequent performance improvement."
        )
        alert.addressed_at = datetime.utcnow()


def evaluate_student_alerts(student) -> list:
    """Analyze performance, trends, and attendance to generate supportive academic alerts."""
    records = sorted(
        PerformanceRecord.query.filter_by(student_id=student.id).all(),
        key=lambda r: (r.test_date or date.today(), r.id or 0),
    )
    attendance_records = AttendanceRecord.query.filter_by(student_id=student.id).all()

    by_subject = defaultdict(list)
    for r in records:
        by_subject[r.subject_id].append(r)

    att_by_subj = defaultdict(lambda: {"held": 0, "attended": 0, "latest": datetime.min})
    for a in attendance_records:
        att_by_subj[a.subject_id]["held"] += a.classes_held
        att_by_subj[a.subject_id]["attended"] += a.classes_attended
        if a.created_at and a.created_at > att_by_subj[a.subject_id]["latest"]:
            att_by_subj[a.subject_id]["latest"] = a.created_at

    # Evaluate per-subject performance and trends
    active_subject_ids = set(by_subject.keys())
    for subj_id, subj_records in by_subject.items():
        subj = db.session.get(Subject, subj_id)
        subj_name = subj.name if subj else "Subject"
        scores = [r.percentage for r in subj_records]
        avg = sum(scores) / len(scores)
        low_count = sum(1 for s in scores if s < 40.0)
        latest_record = subj_records[-1]
        latest_dt = latest_record.updated_at or latest_record.created_at or datetime.utcnow()

        att_info = att_by_subj.get(subj_id)
        subj_att = (
            (att_info["attended"] / att_info["held"]) * 100
            if att_info and att_info["held"] > 0
            else None
        )

        # 1. Repeated low scores or severe subject weakness
        if low_count >= 2 or (avg < 40.0 and len(scores) >= 1):
            severity = "High Priority"
            reason = (
                f"Scored below 40% in {low_count} of {len(scores)} assessment(s) "
                f"in {subj_name} (average: {avg:.1f}%)."
            )
            if subj_att is not None and subj_att < 75.0:
                reason += f" Subject attendance is also low at {subj_att:.1f}%."
            _upsert_alert(
                student.id,
                subj_id,
                "Low Performance",
                severity,
                f"Support recommended in {subj_name}",
                reason,
                latest_dt,
            )
        elif avg < 55.0 and len(scores) >= 2:
            severity = "High Priority" if (subj_att is not None and subj_att < 65.0) else "Needs Attention"
            reason = (
                f"Average score across {len(scores)} assessments in {subj_name} "
                f"is {avg:.1f}% (below 55% threshold)."
            )
            _upsert_alert(
                student.id,
                subj_id,
                "Low Performance",
                severity,
                f"Revision support needed in {subj_name}",
                reason,
                latest_dt,
            )
        else:
            _clear_resolved_alert(student.id, subj_id, "Low Performance")

        # 2. Declining trend detection
        if len(scores) >= 2:
            prior_avg = sum(scores[:-1]) / len(scores[:-1])
            drop = prior_avg - scores[-1]
            consecutive_drop = (
                len(scores) >= 3 and scores[-1] < scores[-2] < scores[-3]
            )
            if (drop >= 15.0 and scores[-1] < 65.0) or (
                consecutive_drop and scores[-1] < 60.0
            ):
                sev = "High Priority" if scores[-1] < 40.0 else "Needs Attention"
                reason = (
                    f"Recent score in {subj_name} dropped to {scores[-1]:.1f}% "
                    f"compared to prior average of {prior_avg:.1f}% (decline of {drop:.1f}%)."
                )
                _upsert_alert(
                    student.id,
                    subj_id,
                    "Declining Trend",
                    sev,
                    f"Declining score trend in {subj_name}",
                    reason,
                    latest_dt,
                )
            else:
                _clear_resolved_alert(student.id, subj_id, "Declining Trend")

    # Clean up performance alerts if records for a subject were deleted
    existing_perf_alerts = AcademicAlert.query.filter(
        AcademicAlert.student_id == student.id,
        AcademicAlert.alert_category.in_(["Low Performance", "Declining Trend"]),
        AcademicAlert.status == "Active",
    ).all()
    for alert in existing_perf_alerts:
        if alert.subject_id not in active_subject_ids:
            _clear_resolved_alert(student.id, alert.subject_id, alert.alert_category)

    # 3. Overall attendance evaluation
    total_held = sum(a.classes_held for a in attendance_records)
    total_attended = sum(a.classes_attended for a in attendance_records)
    if total_held > 0:
        att_pct = (total_attended / total_held) * 100
        latest_att_dt = max(
            (a.created_at or datetime.utcnow() for a in attendance_records),
            default=datetime.utcnow(),
        )
        if att_pct < 75.0:
            sev = "High Priority" if att_pct < 65.0 else "Needs Attention"
            _upsert_alert(
                student.id,
                None,
                "Attendance",
                sev,
                "Low overall attendance pattern",
                f"Overall attendance is {att_pct:.1f}% ({total_attended}/{total_held} sessions), below the 75% benchmark.",
                latest_att_dt,
            )
        else:
            _clear_resolved_alert(student.id, None, "Attendance")
    else:
        _clear_resolved_alert(student.id, None, "Attendance")

    db.session.commit()
    return AcademicAlert.query.filter_by(student_id=student.id, status="Active").all()


def generate_revision_recommendations(student, persist_tasks: bool = False) -> dict:
    """Generate personalized study recommendations and a weekly revision schedule."""
    analytics = compute_student_analytics(student)
    subject_summaries = analytics["subject_summaries"]
    topic_summaries = analytics["topic_summaries"]
    pending_tasks = [t for t in student.revision_tasks if not t.is_completed]

    recommendations = []
    schedule_days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    weekly_schedule = []

    # 1. Urgent subjects (< 40%)
    critical_subjects = [s for s in subject_summaries if s["average"] < 40.0]
    revision_subjects = [s for s in subject_summaries if 40.0 <= s["average"] < 60.0]
    strong_subjects = [s for s in subject_summaries if s["average"] >= 60.0]

    for s in critical_subjects:
        weak_sub_topics = [
            t["topic_name"]
            for t in topic_summaries
            if t["subject_id"] == s["subject_id"] and t["average"] < 60.0
        ]
        topic_hint = (
            f" Focus first on: {', '.join(weak_sub_topics[:3])}."
            if weak_sub_topics
            else ""
        )
        recommendations.append(
            {
                "priority": "High",
                "title": f"Prioritize {s['subject_name']} ({s['average']}%)",
                "detail": (
                    f"Your current average in {s['subject_name']} requires immediate foundational review.{topic_hint} "
                    f"Consider requesting a peer tutor or submitting an anonymous doubt."
                ),
                "subject_id": s["subject_id"],
            }
        )

    for s in revision_subjects:
        weak_sub_topics = [
            t["topic_name"]
            for t in topic_summaries
            if t["subject_id"] == s["subject_id"] and t["average"] < 60.0
        ]
        topic_hint = (
            f" Target topics: {', '.join(weak_sub_topics[:3])}."
            if weak_sub_topics
            else ""
        )
        recommendations.append(
            {
                "priority": "Medium",
                "title": f"Revise weak {s['subject_name']} topics ({s['average']}%)",
                "detail": (
                    f"You are close to a solid understanding in {s['subject_name']}.{topic_hint} "
                    f"Practice 2–3 timed problem sets this week."
                ),
                "subject_id": s["subject_id"],
            }
        )

    for s in strong_subjects[:2]:
        recommendations.append(
            {
                "priority": "Low",
                "title": f"Continue regular {s['subject_name']} practice ({s['average']}%)",
                "detail": (
                    f"Great consistency in {s['subject_name']}! Maintain momentum with brief weekly self-quizzes "
                    f"or consider mentoring peers as a Peer Tutor."
                ),
                "subject_id": s["subject_id"],
            }
        )

    if analytics["attendance_percentage"] is not None and analytics["attendance_percentage"] < 75.0:
        recommendations.append(
            {
                "priority": "High",
                "title": f"Improve class attendance ({analytics['attendance_percentage']}%)",
                "detail": "Missing sessions makes topic gaps compound quickly. Aim to attend all upcoming lectures and review missed notes.",
                "subject_id": None,
            }
        )

    if pending_tasks:
        recommendations.append(
            {
                "priority": "Medium",
                "title": f"Complete {len(pending_tasks)} pending revision task(s)",
                "detail": "Check off your scheduled revision blocks below as you finish each topic to keep your weekly streak on track.",
                "subject_id": None,
            }
        )

    if not recommendations:
        recommendations.append(
            {
                "priority": "Low",
                "title": "Add your recent test scores to unlock tailored insights",
                "detail": "Once you log assessments across subjects and topics, EduRescue will build your personalized study plan automatically.",
                "subject_id": None,
            }
        )

    # Build weekly schedule from weak topics, then remaining subjects
    schedule_candidates = sorted(topic_summaries, key=lambda t: t["average"])
    existing_pending_titles = {
        (t.subject_id, t.topic_id, t.title)
        for t in student.revision_tasks
        if not t.is_completed
    }

    day_idx = 0
    for t in schedule_candidates:
        if t["average"] >= 80.0 and len(weekly_schedule) >= 4:
            continue
        if day_idx >= len(schedule_days):
            break
        day_name = schedule_days[day_idx]
        if t["average"] < 40.0:
            priority = "High"
            action = f"Deep-dive concept review & solved examples: {t['topic_name']}"
        elif t["average"] < 60.0:
            priority = "Medium"
            action = f"Targeted revision & practice quiz: {t['topic_name']}"
        else:
            priority = "Low"
            action = f"Quick refresher & mixed problems: {t['topic_name']}"

        weekly_schedule.append(
            {
                "day": day_name,
                "subject_id": t["subject_id"],
                "subject_name": t["subject_name"],
                "topic_id": t["topic_id"],
                "topic_name": t["topic_name"],
                "average": t["average"],
                "priority": priority,
                "title": action,
            }
        )
        day_idx += 1

        if persist_tasks and t["average"] < 75.0:
            task_key = (t["subject_id"], t["topic_id"], action)
            already_exists = any(
                (k[0] == t["subject_id"] and k[1] == t["topic_id"])
                or k[2] == action
                for k in existing_pending_titles
            )
            if not already_exists:
                due = date.today() + timedelta(days=day_idx)
                new_task = RevisionTask(
                    student_id=student.id,
                    subject_id=t["subject_id"],
                    topic_id=t["topic_id"],
                    title=action,
                    description=(
                        f"Generated from topic average of {t['average']}% across "
                        f"{t['assessment_count']} assessment(s) in {t['subject_name']}."
                    ),
                    priority=priority,
                    recommended_day=day_name,
                    due_date=due,
                    is_completed=False,
                    is_auto_generated=True,
                )
                db.session.add(new_task)
                existing_pending_titles.add(task_key)

    if persist_tasks:
        db.session.commit()

    return {
        "recommendations": recommendations,
        "weekly_schedule": weekly_schedule,
        "analytics": analytics,
    }
