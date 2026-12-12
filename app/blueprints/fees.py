from datetime import date
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Course, Fee, Payment, Student
from app.utils.decorators import role_required
from app.utils.helpers import compute_student_fee_summary, generate_receipt_number, parse_date
from app.utils.security import log_activity

fees_bp = Blueprint("fees", __name__, url_prefix="/fees")


@fees_bp.route("/structures", methods=["GET", "POST"])
@role_required("admin")
def structures():
    if request.method == "POST":
        course_id = request.form.get("course_id", type=int)
        semester = request.form.get("semester", type=int) or 1
        academic_year = request.form.get("academic_year", "2026-2027").strip()
        title = request.form.get("title", "").strip()
        due_date = parse_date(request.form.get("due_date"))
        description = request.form.get("description", "").strip()
        try:
            amount = float(request.form.get("amount", 0))
        except ValueError:
            amount = 0

        if not course_id or not title or amount <= 0:
            flash("Course, fee title, and positive amount are required.", "danger")
        else:
            fee = Fee(
                course_id=course_id,
                semester=semester,
                academic_year=academic_year,
                title=title,
                amount=amount,
                due_date=due_date,
                description=description,
            )
            db.session.add(fee)
            db.session.flush()
            log_activity("CREATE_FEE_STRUCTURE", "Fees", target_id=fee.id, details=f"Added fee '{title}' (${amount:.2f}).")
            db.session.commit()
            flash(f"Fee structure '{title}' added.", "success")
        return redirect(url_for("fees.structures"))

    fees = Fee.query.order_by(Fee.course_id, Fee.semester).all()
    courses = Course.query.order_by(Course.name).all()
    return render_template("fees/structures.html", fees=fees, courses=courses)


@fees_bp.route("/payments", methods=["GET", "POST"])
@login_required
def payments():
    if current_user.role == "student":
        student = current_user.student_profile
        if not student:
            abort(403)
        fee_summary = compute_student_fee_summary(student)
        student_payments = Payment.query.filter_by(student_id=student.id).order_by(Payment.payment_date.desc()).all()
        return render_template(
            "fees/payments.html",
            payments=student_payments,
            fee_summary=fee_summary,
            student=student,
            students=[],
            fees=[],
        )

    if current_user.role != "admin":
        abort(403)

    if request.method == "POST":
        student_id = request.form.get("student_id", type=int)
        fee_id = request.form.get("fee_id", type=int)
        method = request.form.get("payment_method", "Cash").strip()
        payment_date = parse_date(request.form.get("payment_date"), default=date.today())
        txn_ref = request.form.get("transaction_ref", "").strip()
        notes = request.form.get("notes", "").strip()
        try:
            amount_paid = float(request.form.get("amount_paid", 0))
        except ValueError:
            amount_paid = 0

        student = db.session.get(Student, student_id) if student_id else None
        fee = db.session.get(Fee, fee_id) if fee_id else None
        if not student or not fee or amount_paid <= 0:
            flash("Valid student, fee item, and positive payment amount are required.", "danger")
            return redirect(url_for("fees.payments"))

        already_paid = sum(
            float(p.amount_paid) for p in Payment.query.filter_by(student_id=student.id, fee_id=fee.id).all()
        )
        new_total = already_paid + amount_paid
        status = "Paid" if new_total >= float(fee.amount) else "Partial"

        receipt_no = generate_receipt_number()
        payment = Payment(
            student_id=student.id,
            fee_id=fee.id,
            receipt_number=receipt_no,
            amount_paid=amount_paid,
            payment_method=method,
            payment_date=payment_date,
            transaction_ref=txn_ref,
            status=status,
            recorded_by=current_user.id,
            notes=notes,
        )
        db.session.add(payment)
        db.session.flush()
        log_activity(
            "RECORD_PAYMENT",
            "Fees",
            target_id=receipt_no,
            details=f"Recorded payment {receipt_no} of ${amount_paid:.2f} for {student.registration_id}.",
        )
        db.session.commit()
        flash(f"Payment recorded. Receipt #{receipt_no} generated.", "success")
        return redirect(url_for("fees.receipt", payment_id=payment.id))

    all_payments = Payment.query.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    students = Student.query.filter_by(status="active").order_by(Student.registration_id).all()
    fees = Fee.query.order_by(Fee.course_id, Fee.semester).all()
    return render_template(
        "fees/payments.html",
        payments=all_payments,
        students=students,
        fees=fees,
        student=None,
        fee_summary=None,
    )


@fees_bp.route("/receipt/<int:payment_id>")
@login_required
def receipt(payment_id):
    payment = db.session.get(Payment, payment_id)
    if not payment:
        abort(404)
    if current_user.role == "student" and (not current_user.student_profile or current_user.student_profile.id != payment.student_id):
        abort(403)
    if current_user.role == "faculty":
        abort(403)
    return render_template("fees/receipt.html", payment=payment)
