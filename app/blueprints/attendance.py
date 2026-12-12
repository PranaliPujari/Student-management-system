from datetime import date
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Attendance, Enrollment, Student, Subject
from app.utils.decorators import role_required
from app.utils.helpers import compute_student_attendance_stats, parse_date
from app.utils.security import log_activity

attendance_bp = Blueprint("attendance", __name__, url_prefix="/attendance")


def _get_accessible_subjects():
    if current_user.role == "admin":
        return Subject.query.order_by(Subject.code).all()
    if current_user.role == "faculty" and current_user.faculty_profile:
        return Subject.query.filter_by(faculty_id=current_user.faculty_profile.id).order_by(Subject.code).all()
    return []


@attendance_bp.route("/mark", methods=["GET", "POST"])
@role_required("admin", "faculty")
def mark_attendance():
    subjects = _get_accessible_subjects()
    selected_subject_id = request.values.get("subject_id", type=int) or (subjects[0].id if subjects else None)
    att_date = parse_date(request.values.get("date"), default=date.today())

    subject = db.session.get(Subject, selected_subject_id) if selected_subject_id else None
    if subject and current_user.role == "faculty":
        if not current_user.faculty_profile or subject.faculty_id != current_user.faculty_profile.id:
            abort(403)

    enrolled_students = []
    existing_map = {}
    if subject:
        enrollments = Enrollment.query.filter_by(subject_id=subject.id, status="enrolled").all()
        enrolled_students = [e.student for e in enrollments if e.student.status == "active"]
        if not enrolled_students:
            # Fallback to active students in matching course & semester
            enrolled_students = Student.query.filter_by(
                course_id=subject.course_id,
                current_semester=subject.semester,
                status="active",
            ).order_by(Student.registration_id).all()

        existing = Attendance.query.filter_by(subject_id=subject.id, date=att_date).all()
        existing_map = {rec.student_id: rec for rec in existing}

    if request.method == "POST" and subject:
        faculty_id = current_user.faculty_profile.id if current_user.faculty_profile else subject.faculty_id
        saved_count = 0
        for student in enrolled_students:
            status_val = request.form.get(f"status_{student.id}")
            if status_val not in ("Present", "Absent", "On Leave"):
                continue
            remarks = request.form.get(f"remarks_{student.id}", "").strip()
            record = existing_map.get(student.id)
            if record:
                record.status = status_val
                record.remarks = remarks
                record.updated_by = current_user.id
            else:
                record = Attendance(
                    student_id=student.id,
                    subject_id=subject.id,
                    faculty_id=faculty_id,
                    date=att_date,
                    status=status_val,
                    remarks=remarks,
                    updated_by=current_user.id,
                )
                db.session.add(record)
            saved_count += 1

        log_activity(
            "MARK_ATTENDANCE",
            "Attendance",
            target_id=f"{subject.code}:{att_date}",
            details=f"Recorded/updated attendance for {saved_count} students in {subject.code} on {att_date}.",
        )
        db.session.commit()
        flash(f"Attendance saved for {subject.code} on {att_date} ({saved_count} records).", "success")
        return redirect(url_for("attendance.mark_attendance", subject_id=subject.id, date=att_date.isoformat()))

    return render_template(
        "attendance/mark.html",
        subjects=subjects,
        selected_subject=subject,
        att_date=att_date,
        students=enrolled_students,
        existing_map=existing_map,
    )


@attendance_bp.route("/view")
@login_required
def view_attendance():
    threshold = current_app.config.get("ATTENDANCE_ALERT_THRESHOLD", 75.0)
    if current_user.role == "student":
        student = current_user.student_profile
        if not student:
            abort(403)
        enrollments = Enrollment.query.filter_by(student_id=student.id).all()
        subject_rows = [
            {"subject": e.subject, "stats": compute_student_attendance_stats(student.id, e.subject_id)}
            for e in enrollments
        ]
        overall = compute_student_attendance_stats(student.id)
        recent_records = (
            Attendance.query.filter_by(student_id=student.id)
            .order_by(Attendance.date.desc())
            .limit(40)
            .all()
        )
        return render_template(
            "attendance/view.html",
            student=student,
            overall=overall,
            subject_rows=subject_rows,
            recent_records=recent_records,
            threshold=threshold,
            students=[],
        )

    # Admin / Faculty view
    students = Student.query.filter_by(status="active").order_by(Student.registration_id).all()
    selected_student_id = request.args.get("student_id", type=int) or (students[0].id if students else None)
    student = db.session.get(Student, selected_student_id) if selected_student_id else None

    overall = compute_student_attendance_stats(student.id) if student else None
    subject_rows = []
    recent_records = []
    if student:
        enrollments = Enrollment.query.filter_by(student_id=student.id).all()
        subject_rows = [
            {"subject": e.subject, "stats": compute_student_attendance_stats(student.id, e.subject_id)}
            for e in enrollments
        ]
        recent_records = (
            Attendance.query.filter_by(student_id=student.id)
            .order_by(Attendance.date.desc())
            .limit(40)
            .all()
        )

    return render_template(
        "attendance/view.html",
        student=student,
        students=students,
        overall=overall,
        subject_rows=subject_rows,
        recent_records=recent_records,
        threshold=threshold,
    )
