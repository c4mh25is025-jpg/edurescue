from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from forms import PeerTutorRegistrationForm, TutoringRequestForm
from models import PeerTutorProfile, Subject, TutoringRequest, db
from routes import role_required
from services.analytics import compute_student_analytics

tutors_bp = Blueprint("tutors", __name__, url_prefix="/student/tutors")


@tutors_bp.route("", methods=["GET", "POST"])
@login_required
@role_required("student")
def index():
    student = current_user.student_profile
    subjects = Subject.query.order_by(Subject.name.asc()).all()

    reg_form = PeerTutorRegistrationForm(prefix="reg")
    reg_form.subject_id.choices = [(s.id, f"{s.name} ({s.code})") for s in subjects] or [
        (0, "No subjects available")
    ]

    req_form = TutoringRequestForm(prefix="req")

    if reg_form.submit.data and reg_form.validate_on_submit():
        if reg_form.subject_id.data <= 0:
            flash("Please choose a valid subject.", "danger")
            return redirect(url_for("tutors.index"))

        existing = PeerTutorProfile.query.filter_by(
            student_id=student.id, subject_id=reg_form.subject_id.data
        ).first()
        if existing:
            existing.skill_description = reg_form.skill_description.data.strip()
            existing.availability = reg_form.availability.data.strip()
            existing.is_active = True
            flash("Your peer tutor profile for this subject was updated.", "success")
        else:
            profile = PeerTutorProfile(
                student_id=student.id,
                subject_id=reg_form.subject_id.data,
                skill_description=reg_form.skill_description.data.strip(),
                availability=reg_form.availability.data.strip(),
                is_active=True,
            )
            db.session.add(profile)
            flash("You are now registered as a Peer Tutor!", "success")

        db.session.commit()
        return redirect(url_for("tutors.index"))

    if req_form.submit.data and req_form.validate_on_submit():
        tutor_profile = db.session.get(PeerTutorProfile, req_form.tutor_profile_id.data)
        if not tutor_profile or not tutor_profile.is_active:
            flash("Selected peer tutor profile is unavailable.", "danger")
            return redirect(url_for("tutors.index"))
        if tutor_profile.student_id == student.id:
            flash("You cannot send a tutoring request to yourself.", "warning")
            return redirect(url_for("tutors.index"))

        duplicate_pending = TutoringRequest.query.filter_by(
            requester_student_id=student.id,
            tutor_profile_id=tutor_profile.id,
            status="Pending",
        ).first()
        if duplicate_pending:
            flash("You already have a pending request with this peer tutor.", "info")
            return redirect(url_for("tutors.index"))

        new_req = TutoringRequest(
            requester_student_id=student.id,
            tutor_profile_id=tutor_profile.id,
            topic_focus=req_form.topic_focus.data.strip(),
            message=req_form.message.data.strip(),
            status="Pending",
        )
        db.session.add(new_req)
        db.session.commit()
        flash("Tutoring request sent!", "success")
        return redirect(url_for("tutors.index"))
    elif req_form.submit.data:
        for errs in req_form.errors.values():
            for err in errs:
                flash(err, "danger")

    filter_subject_id = request.args.get("subject_id", type=int)
    search_q = request.args.get("q", "").strip()

    analytics = compute_student_analytics(student)
    weak_subject_ids = {s["subject_id"] for s in analytics["weak_subjects"]}

    tutors_query = PeerTutorProfile.query.filter(
        PeerTutorProfile.is_active.is_(True),
        PeerTutorProfile.student_id != student.id,
    )
    if filter_subject_id:
        tutors_query = tutors_query.filter_by(subject_id=filter_subject_id)
    if search_q:
        like_pat = f"%{search_q}%"
        tutors_query = tutors_query.join(Subject).filter(
            db.or_(
                PeerTutorProfile.skill_description.ilike(like_pat),
                Subject.name.ilike(like_pat),
                Subject.code.ilike(like_pat),
            )
        )

    available_tutors = tutors_query.order_by(PeerTutorProfile.created_at.desc()).all()
    # Prioritize tutors matching student's weak subjects first
    available_tutors.sort(
        key=lambda p: (0 if p.subject_id in weak_subject_ids else 1, p.subject.name)
    )

    my_tutor_profiles = PeerTutorProfile.query.filter_by(student_id=student.id).all()
    my_profile_ids = [p.id for p in my_tutor_profiles]

    incoming_requests = (
        TutoringRequest.query.filter(
            TutoringRequest.tutor_profile_id.in_(my_profile_ids)
        )
        .order_by(TutoringRequest.created_at.desc())
        .all()
        if my_profile_ids
        else []
    )
    outgoing_requests = (
        TutoringRequest.query.filter_by(requester_student_id=student.id)
        .order_by(TutoringRequest.created_at.desc())
        .all()
    )

    return render_template(
        "student/tutors.html",
        student=student,
        subjects=subjects,
        reg_form=reg_form,
        req_form=req_form,
        available_tutors=available_tutors,
        weak_subject_ids=weak_subject_ids,
        my_tutor_profiles=my_tutor_profiles,
        incoming_requests=incoming_requests,
        outgoing_requests=outgoing_requests,
        filter_subject_id=filter_subject_id,
        search_q=search_q,
    )


@tutors_bp.route("/request/<int:req_id>/<action>", methods=["POST"])
@login_required
@role_required("student")
def update_request_status(req_id, action):
    student = current_user.student_profile
    t_req = db.session.get(TutoringRequest, req_id)
    if not t_req:
        flash("Tutoring request not found.", "danger")
        return redirect(url_for("tutors.index"))

    is_tutor = t_req.tutor_profile and t_req.tutor_profile.student_id == student.id
    is_requester = t_req.requester_student_id == student.id

    if action in ("accept", "reject", "complete") and is_tutor:
        note = request.form.get("response_note", "").strip()
        if action == "accept":
            t_req.status = "Accepted"
        elif action == "reject":
            t_req.status = "Rejected"
        elif action == "complete":
            t_req.status = "Completed"
        if note:
            t_req.tutor_response_note = note
        t_req.updated_at = datetime.utcnow()
        db.session.commit()
        flash(f"Tutoring request marked as {t_req.status}.", "success")
    elif action == "cancel" and is_requester and t_req.status == "Pending":
        db.session.delete(t_req)
        db.session.commit()
        flash("Tutoring request cancelled.", "info")
    else:
        flash("You are not authorized for that action.", "danger")

    return redirect(url_for("tutors.index"))


@tutors_bp.route("/profile/<int:profile_id>/toggle", methods=["POST"])
@login_required
@role_required("student")
def toggle_tutor_profile(profile_id):
    student = current_user.student_profile
    profile = PeerTutorProfile.query.filter_by(
        id=profile_id, student_id=student.id
    ).first_or_404()
    profile.is_active = not profile.is_active
    db.session.commit()
    flash(
        f"Peer tutor listing for {profile.subject.name} is now "
        + ("active." if profile.is_active else "paused."),
        "info",
    )
    return redirect(url_for("tutors.index"))
