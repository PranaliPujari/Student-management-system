import os
import uuid
from datetime import datetime, date
from flask import current_app
from werkzeug.utils import secure_filename

from app.models import Attendance, Fee, Payment, Student, Faculty


def save_uploaded_file(file_storage, folder_key: str, allowed_extensions: set) -> str | None:
    """Validate and save an uploaded file, returning its relative static path."""
    if not file_storage or not file_storage.filename:
        return None
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in allowed_extensions:
        raise ValueError(f"File type .{ext} is not permitted.")

    target_dir = current_app.config[folder_key]
    os.makedirs(target_dir, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:12]}_{filename}"
    full_path = os.path.join(target_dir, unique_name)
    file_storage.save(full_path)

    sub_folder = "photos" if folder_key == "PHOTO_UPLOAD_FOLDER" else "documents"
    return f"uploads/{sub_folder}/{unique_name}"


def generate_student_registration_id() -> str:
    """Generate a unique student registration ID like SIS-2026-0001."""
    year = datetime.utcnow().year
    prefix = f"SIS-{year}-"
    existing = (
        Student.query.filter(Student.registration_id.like(f"{prefix}%"))
        .order_by(Student.id.desc())
        .all()
    )
    max_seq = 0
    for s in existing:
        try:
            seq = int(s.registration_id.split("-")[-1])
            max_seq = max(max_seq, seq)
        except ValueError:
            continue
    return f"{prefix}{max_seq + 1:04d}"


def generate_faculty_employee_id() -> str:
    """Generate a unique faculty employee ID like FAC-2026-001."""
    year = datetime.utcnow().year
    prefix = f"FAC-{year}-"
    existing = (
        Faculty.query.filter(Faculty.employee_id.like(f"{prefix}%"))
        .order_by(Faculty.id.desc())
        .all()
    )
    max_seq = 0
    for f in existing:
        try:
            seq = int(f.employee_id.split("-")[-1])
            max_seq = max(max_seq, seq)
        except ValueError:
            continue
    return f"{prefix}{max_seq + 1:03d}"


def generate_receipt_number() -> str:
    """Generate a unique payment receipt number like RCP-2026-0001."""
    year = datetime.utcnow().year
    prefix = f"RCP-{year}-"
    existing = (
        Payment.query.filter(Payment.receipt_number.like(f"{prefix}%"))
        .order_by(Payment.id.desc())
        .all()
    )
    max_seq = 0
    for p in existing:
        try:
            seq = int(p.receipt_number.split("-")[-1])
            max_seq = max(max_seq, seq)
        except ValueError:
            continue
    return f"{prefix}{max_seq + 1:04d}"


def calculate_grade(percentage: float, marks_obtained: float, pass_marks: float) -> tuple[str, str]:
    """Return (grade, status) from percentage and pass_marks."""
    if marks_obtained < pass_marks:
        return "F", "Fail"
    if percentage >= 90:
        return "A+", "Pass"
    if percentage >= 80:
        return "A", "Pass"
    if percentage >= 70:
        return "B+", "Pass"
    if percentage >= 60:
        return "B", "Pass"
    if percentage >= 50:
        return "C", "Pass"
    return "D", "Pass"


def compute_student_attendance_stats(student_id: int, subject_id: int | None = None) -> dict:
    """Calculate total classes, present, absent, on leave, and attendance percentage."""
    query = Attendance.query.filter_by(student_id=student_id)
    if subject_id is not None:
        query = query.filter_by(subject_id=subject_id)
    records = query.all()
    total = len(records)
    present = sum(1 for r in records if r.status == "Present")
    absent = sum(1 for r in records if r.status == "Absent")
    on_leave = sum(1 for r in records if r.status == "On Leave")
    # Present + On Leave or Present only: standard SIS counts Present out of total (or Present / total)
    percentage = round((present / total) * 100, 1) if total > 0 else 0.0
    return {
        "total": total,
        "present": present,
        "absent": absent,
        "on_leave": on_leave,
        "percentage": percentage,
    }


def compute_student_fee_summary(student: Student) -> dict:
    """Compute fee breakdown, total billed, total paid, and pending balance for a student."""
    fees = Fee.query.filter_by(course_id=student.course_id).order_by(Fee.semester.asc()).all()
    payments = Payment.query.filter_by(student_id=student.id).all()

    paid_by_fee = {}
    for p in payments:
        paid_by_fee[p.fee_id] = paid_by_fee.get(p.fee_id, 0.0) + float(p.amount_paid)

    items = []
    total_due = 0.0
    total_paid = 0.0
    for fee in fees:
        if fee.semester <= student.current_semester:
            paid = round(paid_by_fee.get(fee.id, 0.0), 2)
            balance = round(max(0.0, float(fee.amount) - paid), 2)
            total_due += float(fee.amount)
            total_paid += paid
            status = "Paid" if balance == 0 else ("Partial" if paid > 0 else "Pending")
            items.append({
                "fee": fee,
                "paid": paid,
                "balance": balance,
                "status": status,
            })

    return {
        "items": items,
        "total_due": round(total_due, 2),
        "total_paid": round(total_paid, 2),
        "total_pending": round(max(0.0, total_due - total_paid), 2),
    }


def parse_date(value: str | None, default: date | None = None) -> date | None:
    if not value:
        return default
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return default
