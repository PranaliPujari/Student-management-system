from datetime import date
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Department, Faculty, Subject, Timetable, User
from app.utils.decorators import role_required
from app.utils.helpers import generate_faculty_employee_id, parse_date, save_uploaded_file
from app.utils.security import log_activity

faculty_bp = Blueprint("faculty", __name__, url_prefix="/faculty")


@faculty_bp.route("/")
@role_required("admin", "faculty")
def list_faculty():
    search = request.args.get("q", "").strip()
    dept_id = request.args.get("department_id", type=int)

    query = Faculty.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Faculty.employee_id.ilike(like),
                Faculty.first_name.ilike(like),
                Faculty.last_name.ilike(like),
                Faculty.email.ilike(like),
            )
        )
    if dept_id:
        query = query.filter_by(department_id=dept_id)

    members = query.order_by(Faculty.created_at.desc()).all()
    departments = Department.query.order_by(Department.name).all()
    return render_template(
        "faculty/list.html",
        members=members,
        departments=departments,
        filters={"q": search, "department_id": dept_id},
    )


@faculty_bp.route("/create", methods=["GET", "POST"])
@role_required("admin")
def create_faculty():
    departments = Department.query.order_by(Department.name).all()
    subjects = Subject.query.order_by(Subject.code).all()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip() or email.split("@")[0]
        password = request.form.get("password", "").strip() or "Faculty@123"
        department_id = request.form.get("department_id", type=int)

        if not all([first_name, last_name, email, department_id]):
            flash("First name, last name, email, and department are required.", "danger")
            return render_template("faculty/form.html", member=None, departments=departments, subjects=subjects)

        if User.query.filter((User.email == email) | (User.username == username)).first() or Faculty.query.filter_by(email=email).first():
            flash("Email or username already exists.", "danger")
            return render_template("faculty/form.html", member=None, departments=departments, subjects=subjects)

        try:
            photo_path = save_uploaded_file(
                request.files.get("photo"),
                "PHOTO_UPLOAD_FOLDER",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("faculty/form.html", member=None, departments=departments, subjects=subjects)

        user = User(username=username, email=email, role="faculty", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        emp_id = generate_faculty_employee_id()
        member = Faculty(
            user_id=user.id,
            employee_id=emp_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=request.form.get("phone", "").strip(),
            designation=request.form.get("designation", "").strip(),
            qualification=request.form.get("qualification", "").strip(),
            department_id=department_id,
            joining_date=parse_date(request.form.get("joining_date"), default=date.today()),
            photo_path=photo_path,
            status="active",
        )
        db.session.add(member)
        db.session.flush()

        subject_ids = request.form.getlist("subject_ids", type=int)
        for sid in subject_ids:
            subj = db.session.get(Subject, sid)
            if subj:
                subj.faculty_id = member.id

        log_activity(
            "CREATE_FACULTY",
            "Faculty",
            target_id=emp_id,
            details=f"Added faculty member {member.full_name} ({emp_id}).",
        )
        db.session.commit()
        flash(f"Faculty member {member.full_name} added ({emp_id}).", "success")
        return redirect(url_for("faculty.view_faculty", faculty_id=member.id))

    return render_template("faculty/form.html", member=None, departments=departments, subjects=subjects)


@faculty_bp.route("/<int:faculty_id>")
@login_required
def view_faculty(faculty_id):
    member = db.session.get(Faculty, faculty_id)
    if not member:
        abort(404)
    assigned_subjects = Subject.query.filter_by(faculty_id=member.id).all()
    timetable_entries = Timetable.query.filter_by(faculty_id=member.id).all()
    return render_template(
        "faculty/profile.html",
        member=member,
        assigned_subjects=assigned_subjects,
        timetable_entries=timetable_entries,
    )


@faculty_bp.route("/<int:faculty_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_faculty(faculty_id):
    member = db.session.get(Faculty, faculty_id)
    if not member:
        abort(404)
    departments = Department.query.order_by(Department.name).all()
    subjects = Subject.query.order_by(Subject.code).all()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        department_id = request.form.get("department_id", type=int)

        if not all([first_name, last_name, email, department_id]):
            flash("Required fields cannot be empty.", "danger")
            return render_template("faculty/form.html", member=member, departments=departments, subjects=subjects)

        if Faculty.query.filter(Faculty.email == email, Faculty.id != member.id).first():
            flash("Another faculty member already uses this email.", "danger")
            return render_template("faculty/form.html", member=member, departments=departments, subjects=subjects)

        try:
            photo_path = save_uploaded_file(
                request.files.get("photo"),
                "PHOTO_UPLOAD_FOLDER",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("faculty/form.html", member=member, departments=departments, subjects=subjects)

        member.first_name = first_name
        member.last_name = last_name
        member.email = email
        member.user.email = email
        member.phone = request.form.get("phone", "").strip()
        member.designation = request.form.get("designation", "").strip()
        member.qualification = request.form.get("qualification", "").strip()
        member.department_id = department_id
        member.joining_date = parse_date(request.form.get("joining_date"), default=member.joining_date)
        if photo_path:
            member.photo_path = photo_path

        # Update teaching assignments
        selected_ids = set(request.form.getlist("subject_ids", type=int))
        for subj in subjects:
            if subj.id in selected_ids:
                subj.faculty_id = member.id
            elif subj.faculty_id == member.id:
                subj.faculty_id = None

        log_activity(
            "UPDATE_FACULTY",
            "Faculty",
            target_id=member.employee_id,
            details=f"Updated faculty profile for {member.full_name} ({member.employee_id}).",
        )
        db.session.commit()
        flash("Faculty profile and teaching assignments updated.", "success")
        return redirect(url_for("faculty.view_faculty", faculty_id=member.id))

    return render_template("faculty/form.html", member=member, departments=departments, subjects=subjects)


@faculty_bp.route("/<int:faculty_id>/toggle-status", methods=["POST"])
@role_required("admin")
def toggle_status(faculty_id):
    member = db.session.get(Faculty, faculty_id)
    if not member:
        abort(404)

    if member.status == "active":
        member.status = "inactive"
        member.user.is_active = False
    else:
        member.status = "active"
        member.user.is_active = True

    log_activity(
        "TOGGLE_FACULTY_STATUS",
        "Faculty",
        target_id=member.employee_id,
        details=f"Set {member.employee_id} status to {member.status}.",
    )
    db.session.commit()
    flash(f"Faculty member {member.full_name} is now {member.status}.", "success")
    return redirect(url_for("faculty.list_faculty"))
