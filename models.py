from datetime import datetime, date
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

teacher_classes = db.Table(
    "teacher_classes",
    db.Column(
        "teacher_id", db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column(
        "class_id", db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), primary_key=True
    ),
)

teacher_subjects = db.Table(
    "teacher_subjects",
    db.Column(
        "teacher_id", db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column(
        "subject_id", db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), primary_key=True
    ),
)


class User(UserMixin, db.Model):
    """Core authentication user model supporting Student, Teacher, and Admin roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # student, teacher, admin
    is_approved = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student_profile = db.relationship(
        "Student", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    teacher_profile = db.relationship(
        "Teacher", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    doubt_answers = db.relationship(
        "DoubtAnswer", back_populates="answered_by", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def get_id(self) -> str:
        return str(self.id)

    @property
    def is_student(self) -> bool:
        return self.role == "student"

    @property
    def is_teacher(self) -> bool:
        return self.role == "teacher"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class ClassGroup(db.Model):
    """Academic class / cohort model."""

    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False, default="Computer Science")
    academic_year = db.Column(db.String(30), nullable=False, default="2026-27")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    students = db.relationship("Student", back_populates="class_group")
    subjects = db.relationship("Subject", back_populates="class_group")
    teachers = db.relationship(
        "Teacher", secondary=teacher_classes, back_populates="assigned_classes"
    )

    def __repr__(self) -> str:
        return f"<ClassGroup {self.name}>"


class Student(db.Model):
    """Student academic profile linked to a User and ClassGroup."""

    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    class_id = db.Column(
        db.Integer, db.ForeignKey("classes.id", ondelete="SET NULL"), nullable=True
    )
    roll_number = db.Column(db.String(40), unique=True, nullable=False)
    semester = db.Column(db.String(30), nullable=False, default="Semester 4")
    bio = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="student_profile")
    class_group = db.relationship("ClassGroup", back_populates="students")

    performance_records = db.relationship(
        "PerformanceRecord",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="PerformanceRecord.test_date.desc()",
    )
    attendance_records = db.relationship(
        "AttendanceRecord",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="AttendanceRecord.attendance_date.desc()",
    )
    alerts = db.relationship(
        "AcademicAlert",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="AcademicAlert.created_at.desc()",
    )
    doubts = db.relationship(
        "AnonymousDoubt",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="AnonymousDoubt.created_at.desc()",
    )
    tutor_profiles = db.relationship(
        "PeerTutorProfile", back_populates="student", cascade="all, delete-orphan"
    )
    sent_tutoring_requests = db.relationship(
        "TutoringRequest",
        back_populates="requester",
        cascade="all, delete-orphan",
        order_by="TutoringRequest.created_at.desc()",
    )
    revision_tasks = db.relationship(
        "RevisionTask",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="RevisionTask.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<Student {self.roll_number}>"


class Teacher(db.Model):
    """Teacher profile linked to a User and assigned Classes / Subjects."""

    __tablename__ = "teachers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id = db.Column(db.String(40), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False, default="Computer Science")
    specialization = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="teacher_profile")
    assigned_classes = db.relationship(
        "ClassGroup", secondary=teacher_classes, back_populates="teachers"
    )
    assigned_subjects = db.relationship(
        "Subject", secondary=teacher_subjects, back_populates="teachers"
    )
    addressed_alerts = db.relationship(
        "AcademicAlert", back_populates="addressed_by_teacher"
    )

    def __repr__(self) -> str:
        return f"<Teacher {self.employee_id}>"


class Subject(db.Model):
    """Academic subject model."""

    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(30), unique=True, nullable=False)
    class_id = db.Column(
        db.Integer, db.ForeignKey("classes.id", ondelete="SET NULL"), nullable=True
    )
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    class_group = db.relationship("ClassGroup", back_populates="subjects")
    topics = db.relationship(
        "Topic", back_populates="subject", cascade="all, delete-orphan"
    )
    assessments = db.relationship(
        "Assessment", back_populates="subject", cascade="all, delete-orphan"
    )
    performance_records = db.relationship(
        "PerformanceRecord", back_populates="subject", cascade="all, delete-orphan"
    )
    attendance_records = db.relationship(
        "AttendanceRecord", back_populates="subject", cascade="all, delete-orphan"
    )
    alerts = db.relationship(
        "AcademicAlert", back_populates="subject", cascade="all, delete-orphan"
    )
    doubts = db.relationship(
        "AnonymousDoubt", back_populates="subject", cascade="all, delete-orphan"
    )
    tutor_profiles = db.relationship(
        "PeerTutorProfile", back_populates="subject", cascade="all, delete-orphan"
    )
    revision_tasks = db.relationship(
        "RevisionTask", back_populates="subject", cascade="all, delete-orphan"
    )
    teachers = db.relationship(
        "Teacher", secondary=teacher_subjects, back_populates="assigned_subjects"
    )

    def __repr__(self) -> str:
        return f"<Subject {self.code}: {self.name}>"


class Topic(db.Model):
    """Topic within a subject for granular knowledge gap detection."""

    __tablename__ = "topics"
    __table_args__ = (
        db.UniqueConstraint("subject_id", "name", name="uq_topic_subject_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    subject = db.relationship("Subject", back_populates="topics")
    assessments = db.relationship("Assessment", back_populates="topic")
    performance_records = db.relationship(
        "PerformanceRecord", back_populates="topic", cascade="all, delete-orphan"
    )
    revision_tasks = db.relationship("RevisionTask", back_populates="topic")

    def __repr__(self) -> str:
        return f"<Topic {self.name}>"


class Assessment(db.Model):
    """Assessment metadata (quizzes, unit tests, midterms, assignments)."""

    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    topic_id = db.Column(
        db.Integer, db.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(120), nullable=False)
    assessment_type = db.Column(db.String(40), nullable=False, default="Unit Test")
    max_marks = db.Column(db.Float, nullable=False, default=100.0)
    assessment_date = db.Column(db.Date, nullable=False, default=date.today)
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    subject = db.relationship("Subject", back_populates="assessments")
    topic = db.relationship("Topic", back_populates="assessments")
    performance_records = db.relationship(
        "PerformanceRecord", back_populates="assessment", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Assessment {self.title}>"


class PerformanceRecord(db.Model):
    """Student score record for an assessment/topic."""

    __tablename__ = "performance_records"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    assessment_id = db.Column(
        db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    topic_id = db.Column(
        db.Integer, db.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False
    )
    marks_obtained = db.Column(db.Float, nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    test_date = db.Column(db.Date, nullable=False, default=date.today)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    student = db.relationship("Student", back_populates="performance_records")
    assessment = db.relationship("Assessment", back_populates="performance_records")
    subject = db.relationship("Subject", back_populates="performance_records")
    topic = db.relationship("Topic", back_populates="performance_records")

    def __repr__(self) -> str:
        return f"<PerformanceRecord student={self.student_id} pct={self.percentage:.1f}%>"


class AttendanceRecord(db.Model):
    """Attendance tracking record per student and subject."""

    __tablename__ = "attendance_records"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    classes_held = db.Column(db.Integer, nullable=False, default=1)
    classes_attended = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), nullable=False, default="Present")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="attendance_records")
    subject = db.relationship("Subject", back_populates="attendance_records")

    @property
    def attendance_percentage(self) -> float:
        if self.classes_held <= 0:
            return 0.0
        return round((self.classes_attended / self.classes_held) * 100, 1)

    def __repr__(self) -> str:
        return f"<AttendanceRecord student={self.student_id} {self.classes_attended}/{self.classes_held}>"


class AcademicAlert(db.Model):
    """Early academic difficulty indicator for supportive teacher follow-up."""

    __tablename__ = "academic_alerts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=True
    )
    alert_category = db.Column(db.String(50), nullable=False, default="Performance")
    severity = db.Column(db.String(30), nullable=False, default="Needs Attention")  # Normal, Needs Attention, High Priority
    title = db.Column(db.String(160), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Active")  # Active, Addressed
    addressed_by_teacher_id = db.Column(
        db.Integer, db.ForeignKey("teachers.id", ondelete="SET NULL"), nullable=True
    )
    teacher_note = db.Column(db.Text, nullable=True)
    addressed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    student = db.relationship("Student", back_populates="alerts")
    subject = db.relationship("Subject", back_populates="alerts")
    addressed_by_teacher = db.relationship("Teacher", back_populates="addressed_alerts")

    def __repr__(self) -> str:
        return f"<AcademicAlert {self.severity}: {self.title}>"


class AnonymousDoubt(db.Model):
    """Student academic doubt with optional identity protection."""

    __tablename__ = "anonymous_doubts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    topic_name = db.Column(db.String(120), nullable=False)
    question = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(db.String(20), nullable=False, default="Pending")  # Pending, Answered, Resolved
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    student = db.relationship("Student", back_populates="doubts")
    subject = db.relationship("Subject", back_populates="doubts")
    answers = db.relationship(
        "DoubtAnswer",
        back_populates="doubt",
        cascade="all, delete-orphan",
        order_by="DoubtAnswer.created_at.asc()",
    )

    def __repr__(self) -> str:
        return f"<AnonymousDoubt {self.id} ({self.status})>"


class DoubtAnswer(db.Model):
    """Teacher response to a student doubt."""

    __tablename__ = "doubt_answers"

    id = db.Column(db.Integer, primary_key=True)
    doubt_id = db.Column(
        db.Integer, db.ForeignKey("anonymous_doubts.id", ondelete="CASCADE"), nullable=False
    )
    answered_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    answer_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    doubt = db.relationship("AnonymousDoubt", back_populates="answers")
    answered_by = db.relationship("User", back_populates="doubt_answers")

    def __repr__(self) -> str:
        return f"<DoubtAnswer doubt={self.doubt_id}>"


class PeerTutorProfile(db.Model):
    """Peer tutor registration for students excelling in a subject."""

    __tablename__ = "peer_tutor_profiles"
    __table_args__ = (
        db.UniqueConstraint("student_id", "subject_id", name="uq_tutor_student_subject"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    skill_description = db.Column(db.Text, nullable=False)
    availability = db.Column(db.String(120), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="tutor_profiles")
    subject = db.relationship("Subject", back_populates="tutor_profiles")
    requests = db.relationship(
        "TutoringRequest",
        back_populates="tutor_profile",
        cascade="all, delete-orphan",
        order_by="TutoringRequest.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<PeerTutorProfile student={self.student_id} subject={self.subject_id}>"


class TutoringRequest(db.Model):
    """Peer tutoring request between a student needing help and a peer tutor."""

    __tablename__ = "tutoring_requests"

    id = db.Column(db.Integer, primary_key=True)
    requester_student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    tutor_profile_id = db.Column(
        db.Integer, db.ForeignKey("peer_tutor_profiles.id", ondelete="CASCADE"), nullable=False
    )
    topic_focus = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default="Pending"
    )  # Pending, Accepted, Rejected, Completed
    tutor_response_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    requester = db.relationship("Student", back_populates="sent_tutoring_requests")
    tutor_profile = db.relationship("PeerTutorProfile", back_populates="requests")

    def __repr__(self) -> str:
        return f"<TutoringRequest {self.id} ({self.status})>"


class RevisionTask(db.Model):
    """Personalized or custom revision planner task for a student."""

    __tablename__ = "revision_tasks"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id = db.Column(
        db.Integer, db.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(20), nullable=False, default="Medium")  # High, Medium, Low
    recommended_day = db.Column(db.String(30), nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    is_auto_generated = db.Column(db.Boolean, nullable=False, default=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="revision_tasks")
    subject = db.relationship("Subject", back_populates="revision_tasks")
    topic = db.relationship("Topic", back_populates="revision_tasks")

    def __repr__(self) -> str:
        return f"<RevisionTask {self.title} completed={self.is_completed}>"
