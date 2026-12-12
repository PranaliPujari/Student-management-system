from datetime import date, timedelta
from app.extensions import db
from app.models import (
    ActivityLog,
    Announcement,
    Attendance,
    Course,
    Department,
    Enrollment,
    Examination,
    Faculty,
    Fee,
    Payment,
    Result,
    Student,
    Subject,
    Timetable,
    User,
)
from app.utils.helpers import calculate_grade


def seed_database() -> None:
    """Populate initial realistic institutional data if database is empty."""
    if User.query.first() is not None:
        return

    # 1. Admin user
    admin = User(username="admin", email="admin@techconnect.edu", role="admin", is_active=True)
    admin.set_password("Admin@123")
    db.session.add(admin)

    # 2. Departments
    dept_cs = Department(
        code="CS",
        name="Computer Science & Engineering",
        head_of_department="Dr. Elena Vance",
        description="Software engineering, artificial intelligence, and systems architecture.",
    )
    dept_ba = Department(
        code="BA",
        name="Business Administration",
        head_of_department="Prof. Marcus Thorne",
        description="Management, finance, marketing, and organizational leadership.",
    )
    dept_ec = Department(
        code="EC",
        name="Electronics & Communication",
        head_of_department="Dr. Priya Nair",
        description="Embedded systems, VLSI, signal processing, and telecommunications.",
    )
    db.session.add_all([dept_cs, dept_ba, dept_ec])
    db.session.flush()

    # 3. Courses
    course_bscs = Course(
        code="BSCS",
        name="B.Sc. Computer Science",
        department_id=dept_cs.id,
        duration_semesters=6,
        academic_year="2026-2027",
        description="Undergraduate degree in computing and software development.",
    )
    course_bba = Course(
        code="BBA",
        name="Bachelor of Business Administration",
        department_id=dept_ba.id,
        duration_semesters=6,
        academic_year="2026-2027",
        description="Undergraduate business management program.",
    )
    course_btech_ec = Course(
        code="BTEC",
        name="B.Tech. Electronics",
        department_id=dept_ec.id,
        duration_semesters=8,
        academic_year="2026-2027",
        description="Engineering degree in electronics and embedded computing.",
    )
    db.session.add_all([course_bscs, course_bba, course_btech_ec])
    db.session.flush()

    # 4. Faculty users & profiles
    fac1_user = User(username="elena.vance", email="elena.vance@techconnect.edu", role="faculty", is_active=True)
    fac1_user.set_password("Faculty@123")
    fac2_user = User(username="marcus.thorne", email="marcus.thorne@techconnect.edu", role="faculty", is_active=True)
    fac2_user.set_password("Faculty@123")
    fac3_user = User(username="priya.nair", email="priya.nair@techconnect.edu", role="faculty", is_active=True)
    fac3_user.set_password("Faculty@123")
    db.session.add_all([fac1_user, fac2_user, fac3_user])
    db.session.flush()

    fac1 = Faculty(
        user_id=fac1_user.id,
        employee_id="FAC-2026-001",
        first_name="Elena",
        last_name="Vance",
        email="elena.vance@techconnect.edu",
        phone="+1-555-201-1001",
        designation="Professor & HOD",
        qualification="Ph.D. Computer Science",
        department_id=dept_cs.id,
        joining_date=date(2021, 8, 15),
        status="active",
    )
    fac2 = Faculty(
        user_id=fac2_user.id,
        employee_id="FAC-2026-002",
        first_name="Marcus",
        last_name="Thorne",
        email="marcus.thorne@techconnect.edu",
        phone="+1-555-201-1002",
        designation="Associate Professor",
        qualification="MBA, Ph.D. Finance",
        department_id=dept_ba.id,
        joining_date=date(2022, 1, 10),
        status="active",
    )
    fac3 = Faculty(
        user_id=fac3_user.id,
        employee_id="FAC-2026-003",
        first_name="Priya",
        last_name="Nair",
        email="priya.nair@techconnect.edu",
        phone="+1-555-201-1003",
        designation="Assistant Professor",
        qualification="M.Tech, Ph.D. Electronics",
        department_id=dept_ec.id,
        joining_date=date(2023, 6, 5),
        status="active",
    )
    db.session.add_all([fac1, fac2, fac3])
    db.session.flush()

    # 5. Subjects
    subj_ds = Subject(code="CS301", name="Data Structures & Algorithms", course_id=course_bscs.id, semester=3, credits=4, faculty_id=fac1.id, max_marks=100, pass_marks=40)
    subj_db = Subject(code="CS302", name="Database Management Systems", course_id=course_bscs.id, semester=3, credits=4, faculty_id=fac1.id, max_marks=100, pass_marks=40)
    subj_web = Subject(code="CS303", name="Web Application Engineering", course_id=course_bscs.id, semester=3, credits=3, faculty_id=fac3.id, max_marks=100, pass_marks=40)
    subj_fin = Subject(code="BA201", name="Corporate Finance", course_id=course_bba.id, semester=2, credits=4, faculty_id=fac2.id, max_marks=100, pass_marks=40)
    subj_mkt = Subject(code="BA202", name="Marketing Strategy", course_id=course_bba.id, semester=2, credits=3, faculty_id=fac2.id, max_marks=100, pass_marks=40)
    subj_es = Subject(code="EC301", name="Embedded Systems", course_id=course_btech_ec.id, semester=3, credits=4, faculty_id=fac3.id, max_marks=100, pass_marks=40)
    db.session.add_all([subj_ds, subj_db, subj_web, subj_fin, subj_mkt, subj_es])
    db.session.flush()

    # 6. Students
    student_specs = [
        ("aarav.sharma", "Aarav", "Sharma", "aarav.sharma@student.edu", "SIS-2026-0001", dept_cs.id, course_bscs.id, 3, "Male", "+1-555-301-1101", "Rajesh Sharma"),
        ("sophia.chen", "Sophia", "Chen", "sophia.chen@student.edu", "SIS-2026-0002", dept_cs.id, course_bscs.id, 3, "Female", "+1-555-301-1102", "Wei Chen"),
        ("liam.patel", "Liam", "Patel", "liam.patel@student.edu", "SIS-2026-0003", dept_cs.id, course_bscs.id, 3, "Male", "+1-555-301-1103", "Neha Patel"),
        ("maya.brooks", "Maya", "Brooks", "maya.brooks@student.edu", "SIS-2026-0004", dept_ba.id, course_bba.id, 2, "Female", "+1-555-301-1104", "David Brooks"),
        ("noah.kim", "Noah", "Kim", "noah.kim@student.edu", "SIS-2026-0005", dept_ec.id, course_btech_ec.id, 3, "Male", "+1-555-301-1105", "Min-Jae Kim"),
    ]

    students = []
    for idx, (uname, fn, ln, email, reg_id, d_id, c_id, sem, gender, phone, guardian) in enumerate(student_specs):
        u = User(username=uname, email=email, role="student", is_active=True)
        u.set_password("Student@123")
        db.session.add(u)
        db.session.flush()

        s = Student(
            user_id=u.id,
            registration_id=reg_id,
            first_name=fn,
            last_name=ln,
            email=email,
            phone=phone,
            date_of_birth=date(2005, 3 + idx, 10 + idx),
            gender=gender,
            address=f"{100 + idx * 14} University Ave, TechCity",
            guardian_name=guardian,
            guardian_phone=f"+1-555-401-110{idx + 1}",
            department_id=d_id,
            course_id=c_id,
            current_semester=sem,
            academic_year="2026-2027",
            admission_date=date(2025, 8, 1),
            status="active",
        )
        db.session.add(s)
        students.append(s)
    db.session.flush()

    # 7. Enrollments
    cs_subjects = [subj_ds, subj_db, subj_web]
    for s in students[:3]:
        for subj in cs_subjects:
            db.session.add(Enrollment(student_id=s.id, course_id=s.course_id, subject_id=subj.id, semester=3, academic_year="2026-2027"))
    for subj in [subj_fin, subj_mkt]:
        db.session.add(Enrollment(student_id=students[3].id, course_id=course_bba.id, subject_id=subj.id, semester=2, academic_year="2026-2027"))
    db.session.add(Enrollment(student_id=students[4].id, course_id=course_btech_ec.id, subject_id=subj_es.id, semester=3, academic_year="2026-2027"))
    db.session.flush()

    # 8. Attendance records over recent days
    today = date.today()
    for day_offset in range(1, 9):
        att_date = today - timedelta(days=day_offset)
        for s_idx, s in enumerate(students[:3]):
            for subj in cs_subjects:
                # Give Liam Patel lower attendance to trigger the <75% attendance alert demo
                if s_idx == 2 and day_offset % 2 == 0:
                    st_val = "Absent"
                elif s_idx == 1 and day_offset == 3:
                    st_val = "On Leave"
                else:
                    st_val = "Present"
                db.session.add(Attendance(
                    student_id=s.id,
                    subject_id=subj.id,
                    faculty_id=subj.faculty_id,
                    date=att_date,
                    status=st_val,
                    updated_by=admin.id,
                ))

    # 9. Examinations & Results
    exam_ds = Examination(
        title="Mid-Semester Examination - CS301",
        exam_type="Midterm",
        course_id=course_bscs.id,
        subject_id=subj_ds.id,
        semester=3,
        academic_year="2026-2027",
        exam_date=today - timedelta(days=15),
        start_time="09:30",
        end_time="12:30",
        room="Hall A-101",
        max_marks=100,
        pass_marks=40,
        is_published=True,
        created_by=fac1_user.id,
    )
    exam_db = Examination(
        title="Mid-Semester Examination - CS302",
        exam_type="Midterm",
        course_id=course_bscs.id,
        subject_id=subj_db.id,
        semester=3,
        academic_year="2026-2027",
        exam_date=today - timedelta(days=12),
        start_time="09:30",
        end_time="12:30",
        room="Hall A-102",
        max_marks=100,
        pass_marks=40,
        is_published=True,
        created_by=fac1_user.id,
    )
    exam_web = Examination(
        title="Final Theory Exam - CS303",
        exam_type="Final",
        course_id=course_bscs.id,
        subject_id=subj_web.id,
        semester=3,
        academic_year="2026-2027",
        exam_date=today + timedelta(days=10),
        start_time="10:00",
        end_time="13:00",
        room="Lab B-204",
        max_marks=100,
        pass_marks=40,
        is_published=False,
        created_by=fac3_user.id,
    )
    db.session.add_all([exam_ds, exam_db, exam_web])
    db.session.flush()

    sample_marks = [
        (exam_ds, students[0], 88),
        (exam_ds, students[1], 93),
        (exam_ds, students[2], 64),
        (exam_db, students[0], 82),
        (exam_db, students[1], 79),
        (exam_db, students[2], 35),
    ]
    for ex, st, m in sample_marks:
        pct = round((m / ex.max_marks) * 100, 2)
        grade, status = calculate_grade(pct, m, ex.pass_marks)
        db.session.add(Result(
            examination_id=ex.id,
            student_id=st.id,
            subject_id=ex.subject_id,
            marks_obtained=m,
            max_marks=ex.max_marks,
            percentage=pct,
            grade=grade,
            status=status,
            entered_by=fac1_user.id,
        ))

    # 10. Fee Structures & Payments
    fee_bscs_tuition = Fee(
        course_id=course_bscs.id,
        semester=3,
        academic_year="2026-2027",
        title="Semester 3 Tuition & Lab Fee",
        amount=2500.00,
        due_date=today + timedelta(days=20),
        description="Standard semester tuition and computing lab access fee.",
    )
    fee_bscs_exam = Fee(
        course_id=course_bscs.id,
        semester=3,
        academic_year="2026-2027",
        title="Semester 3 Examination Fee",
        amount=250.00,
        due_date=today + timedelta(days=15),
        description="End-term examination registration fee.",
    )
    fee_bba_tuition = Fee(
        course_id=course_bba.id,
        semester=2,
        academic_year="2026-2027",
        title="Semester 2 Tuition Fee",
        amount=2200.00,
        due_date=today + timedelta(days=25),
        description="Business administration semester tuition.",
    )
    fee_ec_tuition = Fee(
        course_id=course_btech_ec.id,
        semester=3,
        academic_year="2026-2027",
        title="Semester 3 Engineering Tuition",
        amount=2800.00,
        due_date=today + timedelta(days=20),
        description="Electronics engineering tuition and hardware lab fee.",
    )
    db.session.add_all([fee_bscs_tuition, fee_bscs_exam, fee_bba_tuition, fee_ec_tuition])
    db.session.flush()

    db.session.add_all([
        Payment(
            student_id=students[0].id,
            fee_id=fee_bscs_tuition.id,
            receipt_number="RCP-2026-0001",
            amount_paid=2500.00,
            payment_method="Bank Transfer",
            payment_date=today - timedelta(days=10),
            transaction_ref="TXN-984310",
            status="Paid",
            recorded_by=admin.id,
            notes="Full semester tuition cleared.",
        ),
        Payment(
            student_id=students[1].id,
            fee_id=fee_bscs_tuition.id,
            receipt_number="RCP-2026-0002",
            amount_paid=1500.00,
            payment_method="Card",
            payment_date=today - timedelta(days=5),
            transaction_ref="TXN-984522",
            status="Partial",
            recorded_by=admin.id,
            notes="First installment paid.",
        ),
        Payment(
            student_id=students[3].id,
            fee_id=fee_bba_tuition.id,
            receipt_number="RCP-2026-0003",
            amount_paid=2200.00,
            payment_method="Bank Transfer",
            payment_date=today - timedelta(days=7),
            transaction_ref="TXN-984419",
            status="Paid",
            recorded_by=admin.id,
            notes="Paid in full.",
        ),
    ])

    # 11. Timetable
    db.session.add_all([
        Timetable(course_id=course_bscs.id, semester=3, subject_id=subj_ds.id, faculty_id=fac1.id, day_of_week="Monday", start_time="09:00", end_time="10:30", classroom="Room 301", academic_year="2026-2027"),
        Timetable(course_id=course_bscs.id, semester=3, subject_id=subj_db.id, faculty_id=fac1.id, day_of_week="Tuesday", start_time="11:00", end_time="12:30", classroom="Room 302", academic_year="2026-2027"),
        Timetable(course_id=course_bscs.id, semester=3, subject_id=subj_web.id, faculty_id=fac3.id, day_of_week="Wednesday", start_time="14:00", end_time="15:30", classroom="Lab B-204", academic_year="2026-2027"),
        Timetable(course_id=course_bscs.id, semester=3, subject_id=subj_ds.id, faculty_id=fac1.id, day_of_week="Thursday", start_time="09:00", end_time="10:30", classroom="Room 301", academic_year="2026-2027"),
        Timetable(course_id=course_bscs.id, semester=3, subject_id=subj_web.id, faculty_id=fac3.id, day_of_week="Friday", start_time="10:30", end_time="12:00", classroom="Lab B-204", academic_year="2026-2027"),
        Timetable(course_id=course_bba.id, semester=2, subject_id=subj_fin.id, faculty_id=fac2.id, day_of_week="Monday", start_time="10:00", end_time="11:30", classroom="Room 105", academic_year="2026-2027"),
        Timetable(course_id=course_bba.id, semester=2, subject_id=subj_mkt.id, faculty_id=fac2.id, day_of_week="Wednesday", start_time="11:30", end_time="13:00", classroom="Room 105", academic_year="2026-2027"),
        Timetable(course_id=course_btech_ec.id, semester=3, subject_id=subj_es.id, faculty_id=fac3.id, day_of_week="Tuesday", start_time="09:30", end_time="11:00", classroom="EC Lab 1", academic_year="2026-2027"),
    ])

    # 12. Announcements
    db.session.add_all([
        Announcement(
            title="Mid-Semester Examination Results Published",
            content="Results for CS301 and CS302 mid-semester examinations are now available on your student portal.",
            category="Examination",
            target_role="student",
            created_by=admin.id,
        ),
        Announcement(
            title="Semester Fee Payment Deadline Reminder",
            content="Students with pending semester tuition or examination fees are requested to clear dues before the due date.",
            category="Fee",
            target_role="student",
            created_by=admin.id,
        ),
        Announcement(
            title="Faculty Academic Review Meeting",
            content="All department faculty members are invited to the Academic Quality Review on Friday at 3:00 PM in Conference Hall.",
            category="Academic",
            target_role="faculty",
            created_by=admin.id,
        ),
        Announcement(
            title="Welcome to SIMS v1.0",
            content="Our centralized Student Information Management System (SIMS) is live for attendance, examinations, timetable, and fee management.",
            category="General",
            target_role="all",
            created_by=admin.id,
        ),
    ])

    # 13. Initial Activity Log
    db.session.add(ActivityLog(
        user_id=admin.id,
        action="SYSTEM_SEEDED",
        module="System",
        details="Initialized default departments, courses, faculty, students, and academic records.",
        ip_address="127.0.0.1",
    ))

    db.session.commit()
