from datetime import date
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class LoginForm(FlaskForm):
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email is required."),
            Regexp(EMAIL_REGEX, message="Please enter a valid email address."),
        ],
    )
    password = PasswordField(
        "Password", validators=[DataRequired(message="Password is required.")]
    )
    remember = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class RegisterForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email is required."),
            Regexp(EMAIL_REGEX, message="Please enter a valid email address."),
            Length(max=150),
        ],
    )
    role = SelectField(
        "Account Role",
        choices=[
            ("student", "Student"),
            ("teacher", "Teacher (Requires Admin Approval)"),
        ],
        validators=[DataRequired()],
    )
    class_id = SelectField("Class / Cohort", coerce=int, validators=[Optional()])
    roll_number = StringField("Roll Number (Students)", validators=[Optional(), Length(max=40)])
    semester = StringField("Semester (Students)", validators=[Optional(), Length(max=30)])
    employee_id = StringField("Employee ID (Teachers)", validators=[Optional(), Length(max=40)])
    department = StringField("Department", validators=[Optional(), Length(max=100)])
    specialization = StringField("Specialization (Teachers)", validators=[Optional(), Length(max=120)])
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=6, message="Password must be at least 6 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")


class PerformanceForm(FlaskForm):
    subject_id = SelectField("Subject", coerce=int, validators=[Optional()])
    new_subject_name = StringField(
        "Or New Subject Name", validators=[Optional(), Length(max=100)]
    )
    topic_name = StringField(
        "Topic Name",
        validators=[
            DataRequired(message="Topic name is required."),
            Length(min=2, max=120),
        ],
    )
    test_name = StringField(
        "Test / Assessment Name",
        validators=[
            DataRequired(message="Test name is required."),
            Length(min=2, max=120),
        ],
    )
    assessment_type = SelectField(
        "Assessment Type",
        choices=[
            ("Unit Test", "Unit Test"),
            ("Quiz", "Quiz"),
            ("Assignment", "Assignment"),
            ("Midterm", "Midterm"),
            ("Lab Exam", "Lab Exam"),
        ],
        default="Unit Test",
    )
    max_marks = FloatField(
        "Maximum Marks",
        validators=[
            DataRequired(message="Maximum marks are required."),
            NumberRange(min=1, max=1000, message="Maximum marks must be between 1 and 1000."),
        ],
    )
    marks_obtained = FloatField(
        "Marks Obtained",
        validators=[
            NumberRange(min=0, message="Marks obtained cannot be negative."),
        ],
    )
    test_date = DateField(
        "Test Date",
        default=date.today,
        validators=[DataRequired(message="Test date is required.")],
    )
    notes = TextAreaField("Reflection / Notes", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Save Performance Record")

    def validate_marks_obtained(self, field):
        if field.data is None:
            raise ValidationError("Marks obtained are required.")
        if field.data < 0:
            raise ValidationError("Marks obtained cannot be negative.")
        if self.max_marks.data is not None and field.data > self.max_marks.data:
            raise ValidationError("Marks obtained cannot exceed maximum marks.")


class AttendanceForm(FlaskForm):
    subject_id = SelectField(
        "Subject",
        coerce=int,
        validators=[DataRequired(message="Please select a subject.")],
    )
    attendance_date = DateField(
        "Date",
        default=date.today,
        validators=[DataRequired(message="Attendance date is required.")],
    )
    classes_held = IntegerField(
        "Sessions Held",
        default=1,
        validators=[
            DataRequired(),
            NumberRange(min=1, max=50, message="Sessions held must be at least 1."),
        ],
    )
    classes_attended = IntegerField(
        "Sessions Attended",
        default=1,
        validators=[
            NumberRange(min=0, max=50, message="Sessions attended cannot be negative."),
        ],
    )
    submit = SubmitField("Log Attendance")

    def validate_classes_attended(self, field):
        if field.data is None:
            raise ValidationError("Sessions attended is required.")
        if self.classes_held.data is not None and field.data > self.classes_held.data:
            raise ValidationError("Sessions attended cannot exceed sessions held.")


class DoubtForm(FlaskForm):
    subject_id = SelectField(
        "Subject",
        coerce=int,
        validators=[DataRequired(message="Please select a subject.")],
    )
    topic_name = StringField(
        "Topic",
        validators=[
            DataRequired(message="Please specify the topic."),
            Length(min=2, max=120),
        ],
    )
    question = TextAreaField(
        "Your Question",
        validators=[
            DataRequired(message="Please describe your doubt."),
            Length(min=10, max=2000, message="Please write at least 10 characters."),
        ],
    )
    is_anonymous = BooleanField("Submit Anonymously (Protect my identity)", default=True)
    submit = SubmitField("Submit Doubt")


class DoubtAnswerForm(FlaskForm):
    answer_text = TextAreaField(
        "Your Answer",
        validators=[
            DataRequired(message="Answer cannot be empty."),
            Length(min=5, max=3000),
        ],
    )
    mark_resolved = BooleanField("Mark doubt as Resolved", default=True)
    submit = SubmitField("Post Response")


class PeerTutorRegistrationForm(FlaskForm):
    subject_id = SelectField(
        "Subject You Can Tutor",
        coerce=int,
        validators=[DataRequired(message="Please select a subject.")],
    )
    skill_description = TextAreaField(
        "Topics & Strengths",
        validators=[
            DataRequired(message="Describe what topics you can help with."),
            Length(min=10, max=600),
        ],
    )
    availability = StringField(
        "Availability Schedule",
        validators=[
            DataRequired(message="Enter your weekly availability."),
            Length(min=3, max=120),
        ],
    )
    submit = SubmitField("Register as Peer Tutor")


class TutoringRequestForm(FlaskForm):
    tutor_profile_id = IntegerField("Tutor Profile", validators=[DataRequired()])
    topic_focus = StringField(
        "Topic You Need Help With",
        validators=[DataRequired(message="Topic is required."), Length(min=2, max=120)],
    )
    message = TextAreaField(
        "Message to Peer Tutor",
        validators=[
            DataRequired(message="Please include a brief note."),
            Length(min=5, max=600),
        ],
    )
    submit = SubmitField("Send Tutoring Request")


class RevisionTaskForm(FlaskForm):
    subject_id = SelectField("Subject", coerce=int, validators=[Optional()])
    title = StringField(
        "Revision Task",
        validators=[DataRequired(message="Task title is required."), Length(min=3, max=160)],
    )
    description = TextAreaField("Study Notes / Goal", validators=[Optional(), Length(max=500)])
    priority = SelectField(
        "Priority",
        choices=[("High", "High"), ("Medium", "Medium"), ("Low", "Low")],
        default="Medium",
    )
    recommended_day = SelectField(
        "Target Day",
        choices=[
            ("Monday", "Monday"),
            ("Tuesday", "Tuesday"),
            ("Wednesday", "Wednesday"),
            ("Thursday", "Thursday"),
            ("Friday", "Friday"),
            ("Saturday", "Saturday"),
            ("Sunday", "Sunday"),
        ],
        default="Monday",
    )
    due_date = DateField("Due Date", validators=[Optional()])
    submit = SubmitField("Add Revision Task")


class ClassGroupForm(FlaskForm):
    name = StringField(
        "Class Name",
        validators=[DataRequired(), Length(min=2, max=100)],
    )
    department = StringField(
        "Department",
        validators=[DataRequired(), Length(min=2, max=100)],
    )
    academic_year = StringField(
        "Academic Year",
        validators=[DataRequired(), Length(min=4, max=30)],
        default="2026-27",
    )
    submit = SubmitField("Create Class")


class SubjectForm(FlaskForm):
    name = StringField(
        "Subject Name",
        validators=[DataRequired(), Length(min=2, max=100)],
    )
    code = StringField(
        "Subject Code",
        validators=[DataRequired(), Length(min=2, max=30)],
    )
    class_id = SelectField("Assign to Class", coerce=int, validators=[Optional()])
    description = TextAreaField("Description", validators=[Optional(), Length(max=400)])
    submit = SubmitField("Create Subject")


class TeacherAssignmentForm(FlaskForm):
    class_ids = SelectMultipleField("Assigned Classes", coerce=int, validators=[Optional()])
    subject_ids = SelectMultipleField("Assigned Subjects", coerce=int, validators=[Optional()])
    submit = SubmitField("Update Assignments")

class ResetPasswordForm(FlaskForm):
    email = StringField(
        "Registered Email Address",
        validators=[
            DataRequired(message="Email is required."),
            Regexp(EMAIL_REGEX, message="Please enter a valid email address."),
        ],
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=6, message="Password must be at least 6 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")