from datetime import date
from flask import Blueprint, current_app, render_template
from flask_login import current_user, login_required
from sqlalchemy import func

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
)
from app.utils.helpers import compute_student_attendance_stats, compute_student_fee_summary

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


@dashboard_bp.route("/")
@login_required
def home():
    if current_user.role == "admin":
        return _admin_dashboard()
    if current_user.role == "faculty":
        return _faculty_dashboard()
    return _student_dashboard()


def _admin_dashboard():
    total_students = Student.query.count()
    active_students = Student.query.filter_by(status="active").count()
    total_faculty = Faculty.query.count()
    total_departments = Department.query.count()
    total_courses = Course.query.count()

    total_att = Attendance.query.count()
    present_att = Attendance.query.filter_by(status="Present").count()
    overall_attendance = round((present_att / total_att) * 100, 1) if total_att else 0.0

    total_collected = float(db.session.query(func.coalesce(func.sum(Payment.amount_paid), 0.0)).scalar() or 0.0)
    # Expected fees across active students up to their current semester
    total_expected = 0.0
    for student in Student.query.filter_by(status="active").all():
        for fee in Fee.query.filter_by(course_id=student.course_id).all():
            if fee.semester <= student.current_semester:
                total_expected += float(fee.amount)
    total_pending = round(max(0.0, total_expected - total_collected), 2)

    dept_rows = (
        db.session.query(Department.name, func.count(Student.id))
        .outerjoin(Student, Department.id == Student.department_id)
        .group_by(Department.id, Department.name)
        .all()
    )
    dept_labels = [row[0] for row in dept_rows]
    dept_counts = [row[1] for row in dept_rows]

    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(6).all()
    announcements = Announcement.query.filter_by(is_active=True).order_by(Announcement.created_at.desc()).limit(4).all()

    return render_template(
        "dashboard/admin.html",
        total_students=total_students,
        active_students=active_students,
        total_faculty=total_faculty,
        total_departments=total_departments,
        total_courses=total_courses,
        overall_attendance=overall_attendance,
        total_collected=round(total_collected, 2),
        total_pending=total_pending,
        dept_labels=dept_labels,
        dept_counts=dept_counts,
        recent_students=recent_students,
        recent_logs=recent_logs,
        announcements=announcements,
    )


def _faculty_dashboard():
    faculty = current_user.faculty_profile
    assigned_subjects = Subject.query.filter_by(faculty_id=faculty.id).all() if faculty else []
    subject_ids = [s.id for s in assigned_subjects]

    enrolled_count = (
        db.session.query(func.count(func.distinct(Enrollment.student_id)))
        .filter(Enrollment.subject_id.in_(subject_ids))
        .scalar()
        if subject_ids
        else 0
    )

    upcoming_exams = (
        Examination.query.filter(
            Examination.subject_id.in_(subject_ids),
            Examination.exam_date >= date.today(),
        )
        .order_by(Examination.exam_date.asc())
        .limit(5)
        .all()
        if subject_ids
        else []
    )

    all_exams = (
        Examination.query.filter(Examination.subject_id.in_(subject_ids))
        .order_by(Examination.exam_date.desc())
        .limit(6)
        .all()
        if subject_ids
        else []
    )

    timetable_entries = (
        Timetable.query.filter_by(faculty_id=faculty.id)
        .order_by(Timetable.start_time.asc())
        .all()
        if faculty
        else []
    )

    announcements = (
        Announcement.query.filter(
            Announcement.is_active.is_(True),
            Announcement.target_role.in_(["all", "faculty"]),
        )
        .order_by(Announcement.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "dashboard/faculty.html",
        faculty=faculty,
        assigned_subjects=assigned_subjects,
        enrolled_count=enrolled_count,
        upcoming_exams=upcoming_exams,
        all_exams=all_exams,
        timetable_entries=timetable_entries,
        announcements=announcements,
    )


def _student_dashboard():
    student = current_user.student_profile
    if not student:
        return render_template("dashboard/student.html", student=None)

    att_stats = compute_student_attendance_stats(student.id)
    threshold = current_app.config.get("ATTENDANCE_ALERT_THRESHOLD", 75.0)
    low_attendance = att_stats["total"] > 0 and att_stats["percentage"] < threshold

    # Subject-wise attendance
    enrollments = Enrollment.query.filter_by(student_id=student.id, status="enrolled").all()
    subject_attendance = []
    for enr in enrollments:
        stats = compute_student_attendance_stats(student.id, enr.subject_id)
        subject_attendance.append({"subject": enr.subject, "stats": stats})

    # Published results only
    published_results = (
        Result.query.join(Examination, Result.examination_id == Examination.id)
        .filter(Result.student_id == student.id, Examination.is_published.is_(True))
        .order_by(Examination.exam_date.desc())
        .all()
    )

    upcoming_exams = (
        Examination.query.filter(
            Examination.course_id == student.course_id,
            Examination.semester == student.current_semester,
            Examination.exam_date >= date.today(),
        )
        .order_by(Examination.exam_date.asc())
        .limit(5)
        .all()
    )

    timetable_entries = (
        Timetable.query.filter_by(
            course_id=student.course_id,
            semester=student.current_semester,
        )
        .order_by(Timetable.start_time.asc())
        .all()
    )

    fee_summary = compute_student_fee_summary(student)

    announcements = (
        Announcement.query.filter(
            Announcement.is_active.is_(True),
            Announcement.target_role.in_(["all", "student"]),
        )
        .order_by(Announcement.created_at.desc())
        .limit(6)
        .all()
    )

    return render_template(
        "dashboard/student.html",
        student=student,
        att_stats=att_stats,
        low_attendance=low_attendance,
        threshold=threshold,
        subject_attendance=subject_attendance,
        published_results=published_results,
        upcoming_exams=upcoming_exams,
        timetable_entries=timetable_entries,
        fee_summary=fee_summary,
        announcements=announcements,
    )
