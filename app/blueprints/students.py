from datetime import date
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Course, Department, Enrollment, Examination, Result, Student, Subject, User
from app.utils.decorators import role_required
from app.utils.helpers import (
    compute_student_attendance_stats,
    compute_student_fee_summary,
    generate_student_registration_id,
    parse_date,
    save_uploaded_file,
)
from app.utils.security import log_activity

students_bp = Blueprint("students", __name__, url_prefix="/students")


@students_bp.route("/")
@role_required("admin", "faculty")
def list_students():
    search = request.args.get("q", "").strip()
    dept_id = request.args.get("department_id", type=int)
    course_id = request.args.get("course_id", type=int)
    status = request.args.get("status", "").strip()

    query = Student.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Student.registration_id.ilike(like),
                Student.first_name.ilike(like),
                Student.last_name.ilike(like),
                Student.email.ilike(like),
            )
        )
    if dept_id:
        query = query.filter_by(department_id=dept_id)
    if course_id:
        query = query.filter_by(course_id=course_id)
    if status in ("active", "inactive"):
        query = query.filter_by(status=status)

    students = query.order_by(Student.created_at.desc()).all()
    departments = Department.query.order_by(Department.name).all()
    courses = Course.query.order_by(Course.name).all()

    return render_template(
        "students/list.html",
        students=students,
        departments=departments,
        courses=courses,
        filters={"q": search, "department_id": dept_id, "course_id": course_id, "status": status},
    )


@students_bp.route("/create", methods=["GET", "POST"])
@role_required("admin")
def create_student():
    departments = Department.query.order_by(Department.name).all()
    courses = Course.query.order_by(Course.name).all()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip() or email.split("@")[0]
        password = request.form.get("password", "").strip() or "Student@123"
        department_id = request.form.get("department_id", type=int)
        course_id = request.form.get("course_id", type=int)
        current_semester = request.form.get("current_semester", type=int) or 1
        academic_year = request.form.get("academic_year", "2026-2027").strip()

        if not all([first_name, last_name, email, department_id, course_id]):
            flash("First name, last name, email, department, and course are required.", "danger")
            return render_template("students/form.html", student=None, departments=departments, courses=courses)

        if User.query.filter((User.email == email) | (User.username == username)).first() or Student.query.filter_by(email=email).first():
            flash("A user or student with this email or username already exists.", "danger")
            return render_template("students/form.html", student=None, departments=departments, courses=courses)

        try:
            photo_path = save_uploaded_file(
                request.files.get("photo"),
                "PHOTO_UPLOAD_FOLDER",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
            doc_path = save_uploaded_file(
                request.files.get("document"),
                "DOCUMENT_UPLOAD_FOLDER",
                current_app.config["ALLOWED_DOC_EXTENSIONS"],
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("students/form.html", student=None, departments=departments, courses=courses)

        user = User(username=username, email=email, role="student", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        reg_id = generate_student_registration_id()
        student = Student(
            user_id=user.id,
            registration_id=reg_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=request.form.get("phone", "").strip(),
            date_of_birth=parse_date(request.form.get("date_of_birth")),
            gender=request.form.get("gender", "").strip(),
            address=request.form.get("address", "").strip(),
            guardian_name=request.form.get("guardian_name", "").strip(),
            guardian_phone=request.form.get("guardian_phone", "").strip(),
            department_id=department_id,
            course_id=course_id,
            current_semester=current_semester,
            academic_year=academic_year,
            admission_date=parse_date(request.form.get("admission_date"), default=date.today()),
            photo_path=photo_path,
            document_path=doc_path,
            status="active",
        )
        db.session.add(student)
        db.session.flush()

        # Auto-enroll in subjects matching course & semester
        subjects = Subject.query.filter_by(course_id=course_id, semester=current_semester).all()
        for subj in subjects:
            db.session.add(
                Enrollment(
                    student_id=student.id,
                    course_id=course_id,
                    subject_id=subj.id,
                    semester=current_semester,
                    academic_year=academic_year,
                )
            )

        log_activity(
            "CREATE_STUDENT",
            "Students",
            target_id=reg_id,
            details=f"Registered student {student.full_name} ({reg_id}).",
        )
        db.session.commit()
        flash(f"Student {student.full_name} registered with ID {reg_id}.", "success")
        return redirect(url_for("students.view_student", student_id=student.id))

    return render_template("students/form.html", student=None, departments=departments, courses=courses)


@students_bp.route("/<int:student_id>")
@login_required
def view_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    if current_user.role == "student" and (not current_user.student_profile or current_user.student_profile.id != student.id):
        abort(403)

    att_stats = compute_student_attendance_stats(student.id)
    enrollments = Enrollment.query.filter_by(student_id=student.id).all()
    subject_attendance = [
        {"subject": enr.subject, "stats": compute_student_attendance_stats(student.id, enr.subject_id)}
        for enr in enrollments
    ]

    results_query = Result.query.join(Examination, Result.examination_id == Examination.id).filter(
        Result.student_id == student.id
    )
    if current_user.role == "student":
        results_query = results_query.filter(Examination.is_published.is_(True))
    results = results_query.order_by(Examination.exam_date.desc()).all()

    fee_summary = compute_student_fee_summary(student)

    return render_template(
        "students/profile.html",
        student=student,
        att_stats=att_stats,
        subject_attendance=subject_attendance,
        enrollments=enrollments,
        results=results,
        fee_summary=fee_summary,
    )


@students_bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)
    departments = Department.query.order_by(Department.name).all()
    courses = Course.query.order_by(Course.name).all()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        department_id = request.form.get("department_id", type=int)
        course_id = request.form.get("course_id", type=int)

        if not all([first_name, last_name, email, department_id, course_id]):
            flash("Required fields cannot be empty.", "danger")
            return render_template("students/form.html", student=student, departments=departments, courses=courses)

        dup = Student.query.filter(Student.email == email, Student.id != student.id).first()
        if dup:
            flash("Another student already uses that email address.", "danger")
            return render_template("students/form.html", student=student, departments=departments, courses=courses)

        try:
            photo_path = save_uploaded_file(
                request.files.get("photo"),
                "PHOTO_UPLOAD_FOLDER",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
            doc_path = save_uploaded_file(
                request.files.get("document"),
                "DOCUMENT_UPLOAD_FOLDER",
                current_app.config["ALLOWED_DOC_EXTENSIONS"],
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("students/form.html", student=student, departments=departments, courses=courses)

        student.first_name = first_name
        student.last_name = last_name
        student.email = email
        student.user.email = email
        student.phone = request.form.get("phone", "").strip()
        student.date_of_birth = parse_date(request.form.get("date_of_birth"), default=student.date_of_birth)
        student.gender = request.form.get("gender", "").strip()
        student.address = request.form.get("address", "").strip()
        student.guardian_name = request.form.get("guardian_name", "").strip()
        student.guardian_phone = request.form.get("guardian_phone", "").strip()
        student.department_id = department_id
        student.course_id = course_id
        student.current_semester = request.form.get("current_semester", type=int) or student.current_semester
        student.academic_year = request.form.get("academic_year", student.academic_year).strip()
        if photo_path:
            student.photo_path = photo_path
        if doc_path:
            student.document_path = doc_path

        log_activity(
            "UPDATE_STUDENT",
            "Students",
            target_id=student.registration_id,
            details=f"Updated profile for {student.full_name} ({student.registration_id}).",
        )
        db.session.commit()
        flash("Student profile updated successfully.", "success")
        return redirect(url_for("students.view_student", student_id=student.id))

    return render_template("students/form.html", student=student, departments=departments, courses=courses)


@students_bp.route("/<int:student_id>/toggle-status", methods=["POST"])
@role_required("admin")
def toggle_status(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    if student.status == "active":
        student.status = "inactive"
        student.user.is_active = False
    else:
        student.status = "active"
        student.user.is_active = True

    log_activity(
        "TOGGLE_STUDENT_STATUS",
        "Students",
        target_id=student.registration_id,
        details=f"Set {student.registration_id} status to {student.status}.",
    )
    db.session.commit()
    flash(f"Student {student.full_name} is now {student.status}.", "success")
    return redirect(request.referrer or url_for("students.list_students"))
