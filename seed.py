import sys
from datetime import date, datetime, timedelta

from app import create_app
from models import (
    AcademicAlert,
    AnonymousDoubt,
    Assessment,
    AttendanceRecord,
    ClassGroup,
    DoubtAnswer,
    PeerTutorProfile,
    PerformanceRecord,
    Student,
    Subject,
    Teacher,
    Topic,
    TutoringRequest,
    User,
    db,
)
from services.analytics import evaluate_student_alerts, generate_revision_recommendations


def seed_database(reset: bool = False) -> None:
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
            db.create_all()
        else:
            db.create_all()
            if User.query.first() is not None:
                print(
                    "Database already contains data. Run 'python seed.py --reset' to rebuild sample data."
                )
                return

        today = date.today()

        # 1. Classes
        cse_class = ClassGroup(
            name="B.Tech CSE - Sem 4",
            department="Computer Science & Engineering",
            academic_year="2026-27",
        )
        ece_class = ClassGroup(
            name="B.Tech ECE - Sem 4",
            department="Electronics & Communication",
            academic_year="2026-27",
        )
        db.session.add_all([cse_class, ece_class])
        db.session.flush()

        # 2. Subjects
        math = Subject(
            name="Engineering Mathematics",
            code="MA301",
            class_id=cse_class.id,
            description="Linear algebra, differential equations, and transforms.",
        )
        dsa = Subject(
            name="Data Structures & Algorithms",
            code="CS401",
            class_id=cse_class.id,
            description="Trees, graphs, dynamic programming, and complexity analysis.",
        )
        dbms = Subject(
            name="Database Management Systems",
            code="CS402",
            class_id=cse_class.id,
            description="Relational algebra, normalization, SQL, and transactions.",
        )
        os_subj = Subject(
            name="Operating Systems",
            code="CS403",
            class_id=cse_class.id,
            description="Process scheduling, deadlocks, and virtual memory.",
        )
        physics = Subject(
            name="Applied Physics & Signals",
            code="PH301",
            class_id=ece_class.id,
            description="Semiconductor physics, wave optics, and signal systems.",
        )
        db.session.add_all([math, dsa, dbms, os_subj, physics])
        db.session.flush()

        # 3. Topics
        topics_map = {}
        topic_defs = [
            (math, ["Differential Equations", "Eigenvalues & Matrices", "Laplace Transforms"]),
            (dsa, ["Trees & Graphs", "Dynamic Programming", "Recursion & Backtracking"]),
            (dbms, ["Normalization", "SQL Joins & Subqueries", "Transactions & Indexing"]),
            (os_subj, ["CPU Scheduling", "Deadlocks", "Memory Paging"]),
            (physics, ["Semiconductor Junctions", "Fourier Signals", "Optics & Lasers"]),
        ]
        for subj, names in topic_defs:
            for t_name in names:
                t = Topic(subject_id=subj.id, name=t_name)
                db.session.add(t)
                topics_map[(subj.code, t_name)] = t
        db.session.flush()

        # 4. Admin
        admin_user = User(
            full_name="Dr. Vikramaditya Rao",
            email="admin@edurescue.edu",
            role="admin",
            is_approved=True,
            is_active=True,
        )
        admin_user.set_password("Admin@123")
        db.session.add(admin_user)

        # 5. Teachers (3 approved + 1 pending)
        teacher_specs = [
            (
                "Prof. Meera Krishnan",
                "prof.meera@edurescue.edu",
                "FAC-101",
                "Mathematics & Computing",
                "Applied Mathematics & DBMS",
                True,
                [cse_class, ece_class],
                [math, dbms],
            ),
            (
                "Prof. Rajesh Kulkarni",
                "prof.rajesh@edurescue.edu",
                "FAC-102",
                "Computer Science",
                "Algorithms & Operating Systems",
                True,
                [cse_class],
                [dsa, os_subj],
            ),
            (
                "Prof. Ananya Deshmukh",
                "prof.ananya@edurescue.edu",
                "FAC-103",
                "Applied Sciences",
                "Physics & Signal Processing",
                True,
                [ece_class],
                [physics, math],
            ),
            (
                "Prof. Siddharth Bose",
                "pending.teacher@edurescue.edu",
                "FAC-104",
                "Computer Science",
                "Distributed Systems",
                False,
                [],
                [],
            ),
        ]

        teachers_list = []
        for name, email, emp_id, dept, spec, approved, cls_list, subj_list in teacher_specs:
            u = User(
                full_name=name,
                email=email,
                role="teacher",
                is_approved=approved,
                is_active=True,
            )
            u.set_password("Teacher@123")
            db.session.add(u)
            db.session.flush()

            t = Teacher(
                user_id=u.id,
                employee_id=emp_id,
                department=dept,
                specialization=spec,
                assigned_classes=cls_list,
                assigned_subjects=subj_list,
            )
            db.session.add(t)
            teachers_list.append(t)
        db.session.flush()

        # 6. Students (12 students across varied performance profiles)
        student_specs = [
            ("Aarav Sharma", "aarav.sharma@edurescue.edu", "CS24-001", cse_class, "Semester 4"),
            ("Priya Nair", "priya.nair@edurescue.edu", "CS24-002", cse_class, "Semester 4"),
            ("Rohan Verma", "rohan.verma@edurescue.edu", "CS24-003", cse_class, "Semester 4"),
            ("Diya Patel", "diya.patel@edurescue.edu", "CS24-004", cse_class, "Semester 4"),
            ("Sneha Kapoor", "sneha.kapoor@edurescue.edu", "CS24-005", cse_class, "Semester 4"),
            ("Vikram Singh", "vikram.singh@edurescue.edu", "CS24-006", cse_class, "Semester 4"),
            ("Ishaan Malhotra", "ishaan.malhotra@edurescue.edu", "CS24-007", cse_class, "Semester 4"),
            ("Neha Gupta", "neha.gupta@edurescue.edu", "CS24-008", cse_class, "Semester 4"),
            ("Kabir Das", "kabir.das@edurescue.edu", "EC24-001", ece_class, "Semester 4"),
            ("Arjun Reddy", "arjun.reddy@edurescue.edu", "EC24-002", ece_class, "Semester 4"),
            ("Tara Menon", "tara.menon@edurescue.edu", "EC24-003", ece_class, "Semester 4"),
            ("Kiran Joshi", "kiran.joshi@edurescue.edu", "EC24-004", ece_class, "Semester 4"),
        ]

        students_by_email = {}
        for name, email, roll, cls_grp, sem in student_specs:
            u = User(
                full_name=name,
                email=email,
                role="student",
                is_approved=True,
                is_active=True,
            )
            u.set_password("Student@123")
            db.session.add(u)
            db.session.flush()

            st = Student(
                user_id=u.id,
                class_id=cls_grp.id,
                roll_number=roll,
                semester=sem,
            )
            db.session.add(st)
            students_by_email[email] = st
        db.session.flush()

        def add_perf(student_email, subj, topic_name, title, a_type, obt, max_m, days_ago, notes=None):
            st = students_by_email[student_email]
            topic = topics_map[(subj.code, topic_name)]
            t_date = today - timedelta(days=days_ago)
            assm = Assessment(
                subject_id=subj.id,
                topic_id=topic.id,
                title=title,
                assessment_type=a_type,
                max_marks=float(max_m),
                assessment_date=t_date,
            )
            db.session.add(assm)
            db.session.flush()
            rec = PerformanceRecord(
                student_id=st.id,
                assessment_id=assm.id,
                subject_id=subj.id,
                topic_id=topic.id,
                marks_obtained=float(obt),
                max_marks=float(max_m),
                percentage=round((obt / max_m) * 100.0, 2),
                test_date=t_date,
                notes=notes,
            )
            db.session.add(rec)

        def add_att(student_email, subj, held, attended, days_ago):
            st = students_by_email[student_email]
            status = "Present" if attended == held else ("Absent" if attended == 0 else "Partial")
            db.session.add(
                AttendanceRecord(
                    student_id=st.id,
                    subject_id=subj.id,
                    attendance_date=today - timedelta(days=days_ago),
                    classes_held=held,
                    classes_attended=attended,
                    status=status,
                )
            )

        # Aarav Sharma: Demo student — High Priority in Math (<40% repeated), Needs Revision in DBMS, Strong in DSA
        add_perf("aarav.sharma@edurescue.edu", math, "Differential Equations", "Quiz 1", "Quiz", 18, 50, 28, "Struggled with integrating factors")
        add_perf("aarav.sharma@edurescue.edu", math, "Differential Equations", "Unit Test 1", "Unit Test", 32, 100, 14, "Need practice on 2nd order ODEs")
        add_perf("aarav.sharma@edurescue.edu", math, "Laplace Transforms", "Quiz 2", "Quiz", 19, 50, 5)
        add_perf("aarav.sharma@edurescue.edu", dbms, "Normalization", "Lab Quiz 1", "Quiz", 24, 50, 21)
        add_perf("aarav.sharma@edurescue.edu", dbms, "SQL Joins & Subqueries", "Midterm", "Midterm", 48, 100, 9)
        add_perf("aarav.sharma@edurescue.edu", dsa, "Trees & Graphs", "Quiz 1", "Quiz", 41, 50, 25)
        add_perf("aarav.sharma@edurescue.edu", dsa, "Dynamic Programming", "Unit Test 1", "Unit Test", 86, 100, 10)
        add_perf("aarav.sharma@edurescue.edu", os_subj, "CPU Scheduling", "Assignment 1", "Assignment", 36, 50, 7)
        add_att("aarav.sharma@edurescue.edu", math, 20, 13, 4)
        add_att("aarav.sharma@edurescue.edu", dsa, 20, 18, 4)
        add_att("aarav.sharma@edurescue.edu", dbms, 16, 12, 4)

        # Priya Nair: Strong overall, Peer Tutor in Math & DSA
        add_perf("priya.nair@edurescue.edu", math, "Differential Equations", "Quiz 1", "Quiz", 46, 50, 28)
        add_perf("priya.nair@edurescue.edu", math, "Eigenvalues & Matrices", "Unit Test 1", "Unit Test", 91, 100, 14)
        add_perf("priya.nair@edurescue.edu", dsa, "Trees & Graphs", "Unit Test 1", "Unit Test", 88, 100, 18)
        add_perf("priya.nair@edurescue.edu", dsa, "Dynamic Programming", "Midterm", "Midterm", 92, 100, 6)
        add_perf("priya.nair@edurescue.edu", dbms, "Normalization", "Midterm", "Midterm", 78, 100, 9)
        add_att("priya.nair@edurescue.edu", math, 20, 19, 3)
        add_att("priya.nair@edurescue.edu", dsa, 20, 20, 3)

        # Rohan Verma: Strong in DBMS & OS, Peer Tutor
        add_perf("rohan.verma@edurescue.edu", dbms, "Normalization", "Quiz 1", "Quiz", 44, 50, 22)
        add_perf("rohan.verma@edurescue.edu", dbms, "Transactions & Indexing", "Midterm", "Midterm", 89, 100, 8)
        add_perf("rohan.verma@edurescue.edu", os_subj, "Deadlocks", "Unit Test 1", "Unit Test", 85, 100, 12)
        add_perf("rohan.verma@edurescue.edu", math, "Eigenvalues & Matrices", "Unit Test 1", "Unit Test", 64, 100, 14)
        add_att("rohan.verma@edurescue.edu", dbms, 16, 15, 3)

        # Diya Patel: Declining trend in DSA & OS
        add_perf("diya.patel@edurescue.edu", dsa, "Recursion & Backtracking", "Quiz 1", "Quiz", 41, 50, 27)
        add_perf("diya.patel@edurescue.edu", dsa, "Trees & Graphs", "Unit Test 1", "Unit Test", 62, 100, 15)
        add_perf("diya.patel@edurescue.edu", dsa, "Dynamic Programming", "Midterm", "Midterm", 38, 100, 4)
        add_perf("diya.patel@edurescue.edu", os_subj, "Memory Paging", "Quiz 1", "Quiz", 26, 50, 8)
        add_att("diya.patel@edurescue.edu", dsa, 20, 14, 2)

        # Sneha Kapoor: Consistently good/strong
        add_perf("sneha.kapoor@edurescue.edu", math, "Laplace Transforms", "Unit Test 1", "Unit Test", 76, 100, 16)
        add_perf("sneha.kapoor@edurescue.edu", dsa, "Trees & Graphs", "Unit Test 1", "Unit Test", 82, 100, 11)
        add_perf("sneha.kapoor@edurescue.edu", os_subj, "CPU Scheduling", "Midterm", "Midterm", 90, 100, 5)
        add_att("sneha.kapoor@edurescue.edu", os_subj, 18, 17, 2)

        # Vikram Singh: Needs attention in DBMS + Low attendance
        add_perf("vikram.singh@edurescue.edu", dbms, "SQL Joins & Subqueries", "Quiz 1", "Quiz", 17, 50, 20)
        add_perf("vikram.singh@edurescue.edu", dbms, "Transactions & Indexing", "Midterm", "Midterm", 35, 100, 6)
        add_perf("vikram.singh@edurescue.edu", os_subj, "Deadlocks", "Unit Test 1", "Unit Test", 58, 100, 11)
        add_att("vikram.singh@edurescue.edu", dbms, 20, 11, 2)

        # Ishaan Malhotra: Needs revision in Math & OS
        add_perf("ishaan.malhotra@edurescue.edu", math, "Eigenvalues & Matrices", "Quiz 1", "Quiz", 24, 50, 19)
        add_perf("ishaan.malhotra@edurescue.edu", math, "Differential Equations", "Unit Test 1", "Unit Test", 51, 100, 7)
        add_perf("ishaan.malhotra@edurescue.edu", os_subj, "Memory Paging", "Quiz 1", "Quiz", 28, 50, 5)
        add_att("ishaan.malhotra@edurescue.edu", math, 16, 13, 3)

        # Neha Gupta: Strong in DBMS, Good in DSA
        add_perf("neha.gupta@edurescue.edu", dbms, "Normalization", "Midterm", "Midterm", 84, 100, 12)
        add_perf("neha.gupta@edurescue.edu", dsa, "Recursion & Backtracking", "Unit Test 1", "Unit Test", 72, 100, 6)
        add_att("neha.gupta@edurescue.edu", dbms, 16, 15, 2)

        # ECE students
        add_perf("kabir.das@edurescue.edu", physics, "Semiconductor Junctions", "Unit Test 1", "Unit Test", 89, 100, 18)
        add_perf("kabir.das@edurescue.edu", physics, "Fourier Signals", "Midterm", "Midterm", 91, 100, 6)
        add_att("kabir.das@edurescue.edu", physics, 20, 19, 2)

        add_perf("arjun.reddy@edurescue.edu", physics, "Fourier Signals", "Quiz 1", "Quiz", 16, 50, 20)
        add_perf("arjun.reddy@edurescue.edu", physics, "Optics & Lasers", "Midterm", "Midterm", 34, 100, 5)
        add_att("arjun.reddy@edurescue.edu", physics, 20, 12, 2)

        add_perf("tara.menon@edurescue.edu", physics, "Semiconductor Junctions", "Quiz 1", "Quiz", 34, 50, 17)
        add_perf("tara.menon@edurescue.edu", physics, "Optics & Lasers", "Midterm", "Midterm", 66, 100, 7)
        add_att("tara.menon@edurescue.edu", physics, 18, 16, 3)

        add_perf("kiran.joshi@edurescue.edu", physics, "Fourier Signals", "Unit Test 1", "Unit Test", 52, 100, 12)
        add_perf("kiran.joshi@edurescue.edu", physics, "Optics & Lasers", "Quiz 2", "Quiz", 27, 50, 4)
        add_att("kiran.joshi@edurescue.edu", physics, 18, 15, 3)

        db.session.commit()

        # 7. Run Early Academic Warning Engine & Revision Engine across seeded students
        for st in students_by_email.values():
            evaluate_student_alerts(st)

        # Mark one alert for Ishaan as addressed to demonstrate workflow
        ishaan = students_by_email["ishaan.malhotra@edurescue.edu"]
        ishaan_alert = AcademicAlert.query.filter_by(student_id=ishaan.id).first()
        if ishaan_alert:
            ishaan_alert.status = "Addressed"
            ishaan_alert.addressed_by_teacher_id = teachers_list[0].id
            ishaan_alert.teacher_note = "Met during office hours; shared extra matrix practice sheet."
            ishaan_alert.addressed_at = datetime.utcnow()
            db.session.commit()

        # Generate initial revision tasks for Aarav
        generate_revision_recommendations(
            students_by_email["aarav.sharma@edurescue.edu"], persist_tasks=True
        )

        # 8. Anonymous Doubts & Answers
        d1 = AnonymousDoubt(
            student_id=students_by_email["aarav.sharma@edurescue.edu"].id,
            subject_id=math.id,
            topic_name="Differential Equations",
            question="When solving a non-homogeneous 2nd order ODE, how do I choose the trial particular solution if the RHS overlaps with the complementary function?",
            is_anonymous=True,
            status="Pending",
        )
        d2 = AnonymousDoubt(
            student_id=students_by_email["aarav.sharma@edurescue.edu"].id,
            subject_id=dbms.id,
            topic_name="Normalization",
            question="What is the quickest way to distinguish BCNF from 3NF when given functional dependencies?",
            is_anonymous=True,
            status="Answered",
        )
        d3 = AnonymousDoubt(
            student_id=students_by_email["diya.patel@edurescue.edu"].id,
            subject_id=dsa.id,
            topic_name="Dynamic Programming",
            question="How do I convert a top-down memoized recursion for Knapsack into a bottom-up 1D DP table?",
            is_anonymous=True,
            status="Resolved",
        )
        d4 = AnonymousDoubt(
            student_id=students_by_email["arjun.reddy@edurescue.edu"].id,
            subject_id=physics.id,
            topic_name="Fourier Signals",
            question="Why does the Fourier transform of a rectangular pulse produce a sinc function?",
            is_anonymous=False,
            status="Pending",
        )
        db.session.add_all([d1, d2, d3, d4])
        db.session.flush()

        db.session.add_all(
            [
                DoubtAnswer(
                    doubt_id=d2.id,
                    answered_by_user_id=teachers_list[0].user_id,
                    answer_text="In 3NF, a non-prime attribute cannot depend transitively on a key (RHS can be a prime attribute). In BCNF, the LHS of EVERY non-trivial FD X -> Y must be a superkey.",
                ),
                DoubtAnswer(
                    doubt_id=d3.id,
                    answered_by_user_id=teachers_list[1].user_id,
                    answer_text="Iterate weights backwards from capacity W down to w[i] in the inner loop so each item is only counted once per state transition.",
                ),
            ]
        )

        # 9. Peer Tutor Profiles & Requests
        tp1 = PeerTutorProfile(
            student_id=students_by_email["priya.nair@edurescue.edu"].id,
            subject_id=math.id,
            skill_description="Differential Equations, Integrating Factors, Laplace Transforms, and Eigenvalues.",
            availability="Mon & Wed 5:00 PM - 6:30 PM",
            is_active=True,
        )
        tp2 = PeerTutorProfile(
            student_id=students_by_email["priya.nair@edurescue.edu"].id,
            subject_id=dsa.id,
            skill_description="Graph Traversals (BFS/DFS), Shortest Paths, and Dynamic Programming patterns.",
            availability="Sat 10:00 AM - 12:00 PM",
            is_active=True,
        )
        tp3 = PeerTutorProfile(
            student_id=students_by_email["rohan.verma@edurescue.edu"].id,
            subject_id=dbms.id,
            skill_description="ER modeling, Normalization up to BCNF, complex SQL joins, and indexing.",
            availability="Tue & Thu 6:00 PM - 7:30 PM",
            is_active=True,
        )
        tp4 = PeerTutorProfile(
            student_id=students_by_email["sneha.kapoor@edurescue.edu"].id,
            subject_id=os_subj.id,
            skill_description="CPU scheduling algorithms, Banker's algorithm, and virtual memory paging.",
            availability="Fri 4:00 PM - 5:30 PM",
            is_active=True,
        )
        tp5 = PeerTutorProfile(
            student_id=students_by_email["kabir.das@edurescue.edu"].id,
            subject_id=physics.id,
            skill_description="Semiconductor diodes, Fourier transforms, and wave interference problems.",
            availability="Wed & Fri 5:30 PM - 7:00 PM",
            is_active=True,
        )
        db.session.add_all([tp1, tp2, tp3, tp4, tp5])
        db.session.flush()

        db.session.add_all(
            [
                TutoringRequest(
                    requester_student_id=students_by_email["aarav.sharma@edurescue.edu"].id,
                    tutor_profile_id=tp1.id,
                    topic_focus="2nd Order Differential Equations",
                    message="Hi Priya, I scored low on ODEs in Unit Test 1. Could we review 4-5 solved examples on Monday?",
                    status="Accepted",
                    tutor_response_note="Sure Aarav! Meet in Library Study Room 2 at 5:15 PM.",
                ),
                TutoringRequest(
                    requester_student_id=students_by_email["vikram.singh@edurescue.edu"].id,
                    tutor_profile_id=tp3.id,
                    topic_focus="SQL Joins & Normalization",
                    message="Need help understanding multi-table joins before the next quiz.",
                    status="Pending",
                ),
            ]
        )

        db.session.commit()
        print("EduRescue database seeded successfully with 12 students, 4 teachers, 1 admin, and sample analytics!")


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    seed_database(reset=reset_flag)
