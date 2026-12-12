import csv
import io
import json
from datetime import datetime
from flask import Blueprint, Response, current_app, render_template
from sqlalchemy import func

from app.extensions import db
from app.models import (
    ActivityLog,
    Course,
    Department,
    Enrollment,
    Examination,
    Payment,
    Result,
    Student,
)
from app.utils.decorators import role_required
from app.utils.helpers import compute_student_attendance_stats, compute_student_fee_summary
from app.utils.security import log_activity

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def _gather_report_data():
    threshold = current_app.config.get("ATTENDANCE_ALERT_THRESHOLD", 75.0)
    students = Student.query.order_by(Student.registration_id).all()

    dept_stats = (
        db.session.query(Department.code, Department.name, func.count(Student.id))
        .outerjoin(Student, Department.id == Student.department_id)
        .group_by(Department.id, Department.code, Department.name)
        .all()
    )

    enrollment_stats = (
        db.session.query(Course.code, Course.name, func.count(func.distinct(Student.id)))
        .outerjoin(Student, Course.id == Student.course_id)
        .group_by(Course.id, Course.code, Course.name)
        .all()
    )

    attendance_report = []
    for s in students:
        stats = compute_student_attendance_stats(s.id)
        attendance_report.append({
            "student": s,
            "stats": stats,
            "low_alert": stats["total"] > 0 and stats["percentage"] < threshold,
        })

    fee_report = []
    total_billed = 0.0
    total_paid = 0.0
    total_pending = 0.0
    for s in students:
        summary = compute_student_fee_summary(s)
        total_billed += summary["total_due"]
        total_paid += summary["total_paid"]
        total_pending += summary["total_pending"]
        fee_report.append({"student": s, "summary": summary})

    exam_perf = []
    for exam in Examination.query.order_by(Examination.exam_date.desc()).all():
        results = Result.query.filter_by(examination_id=exam.id).all()
        appeared = len(results)
        passed = sum(1 for r in results if r.status == "Pass")
        avg_pct = round(sum(r.percentage for r in results) / appeared, 1) if appeared else 0.0
        exam_perf.append({
            "exam": exam,
            "appeared": appeared,
            "passed": passed,
            "pass_rate": round((passed / appeared) * 100, 1) if appeared else 0.0,
            "avg_percentage": avg_pct,
        })

    recent_payments = Payment.query.order_by(Payment.payment_date.desc()).limit(25).all()
    total_enrollments = Enrollment.query.count()

    return {
        "students": students,
        "dept_stats": dept_stats,
        "enrollment_stats": enrollment_stats,
        "attendance_report": attendance_report,
        "fee_report": fee_report,
        "total_billed": round(total_billed, 2),
        "total_paid": round(total_paid, 2),
        "total_pending": round(total_pending, 2),
        "exam_perf": exam_perf,
        "recent_payments": recent_payments,
        "total_enrollments": total_enrollments,
        "threshold": threshold,
    }


@reports_bp.route("/")
@role_required("admin", "faculty")
def index():
    data = _gather_report_data()
    return render_template("reports/index.html", **data)


@reports_bp.route("/export/<string:report_type>")
@role_required("admin", "faculty")
def export_csv(report_type):
    data = _gather_report_data()
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == "students":
        writer.writerow(["Registration ID", "Name", "Email", "Department", "Course", "Semester", "Status"])
        for s in data["students"]:
            writer.writerow([s.registration_id, s.full_name, s.email, s.department.name, s.course.name, s.current_semester, s.status])
    elif report_type == "attendance":
        writer.writerow(["Registration ID", "Student Name", "Total Classes", "Present", "Absent", "On Leave", "Percentage", "Alert"])
        for row in data["attendance_report"]:
            st = row["stats"]
            writer.writerow([
                row["student"].registration_id,
                row["student"].full_name,
                st["total"],
                st["present"],
                st["absent"],
                st["on_leave"],
                f"{st['percentage']}%",
                "LOW (<75%)" if row["low_alert"] else "OK",
            ])
    elif report_type == "fees":
        writer.writerow(["Registration ID", "Student Name", "Course", "Total Billed", "Total Paid", "Pending Balance"])
        for row in data["fee_report"]:
            sm = row["summary"]
            writer.writerow([
                row["student"].registration_id,
                row["student"].full_name,
                row["student"].course.code,
                sm["total_due"],
                sm["total_paid"],
                sm["total_pending"],
            ])
    elif report_type == "exams":
        writer.writerow(["Exam Title", "Subject", "Exam Date", "Appeared", "Passed", "Pass Rate %", "Avg Percentage %"])
        for row in data["exam_perf"]:
            writer.writerow([
                row["exam"].title,
                row["exam"].subject.code,
                row["exam"].exam_date.isoformat(),
                row["appeared"],
                row["passed"],
                row["pass_rate"],
                row["avg_percentage"],
            ])
    else:
        writer.writerow(["Error"])
        writer.writerow(["Unknown report type"])

    log_activity("EXPORT_REPORT", "Reports", target_id=report_type, details=f"Exported {report_type} CSV report.")
    db.session.commit()

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=sis_{report_type}_report.csv"},
    )


@reports_bp.route("/logs")
@role_required("admin")
def activity_logs():
    logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(200).all()
    return render_template("reports/logs.html", logs=logs)


@reports_bp.route("/backup")
@role_required("admin")
def database_backup():
    """Export a structured JSON backup of core institutional records."""
    payload = {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "departments": [{"id": d.id, "code": d.code, "name": d.name, "hod": d.head_of_department} for d in Department.query.all()],
        "courses": [{"id": c.id, "code": c.code, "name": c.name, "department_id": c.department_id} for c in Course.query.all()],
        "students": [
            {
                "registration_id": s.registration_id,
                "name": s.full_name,
                "email": s.email,
                "course_id": s.course_id,
                "semester": s.current_semester,
                "status": s.status,
            }
            for s in Student.query.all()
        ],
        "payments": [
            {
                "receipt_number": p.receipt_number,
                "student_id": p.student_id,
                "amount_paid": p.amount_paid,
                "payment_date": p.payment_date.isoformat(),
                "status": p.status,
            }
            for p in Payment.query.all()
        ],
    }
    log_activity("DATABASE_BACKUP", "System", details="Admin downloaded JSON database backup.")
    db.session.commit()

    return Response(
        json.dumps(payload, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=sis_backup.json"},
    )
