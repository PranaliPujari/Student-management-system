from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Course, Department, Enrollment, Faculty, Student, Subject
from app.utils.decorators import role_required
from app.utils.security import log_activity

academics_bp = Blueprint("academics", __name__, url_prefix="/academics")


@academics_bp.route("/departments", methods=["GET", "POST"])
@role_required("admin")
def departments():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            code = request.form.get("code", "").strip().upper()
            name = request.form.get("name", "").strip()
            hod = request.form.get("head_of_department", "").strip()
            desc = request.form.get("description", "").strip()
            if not code or not name:
                flash("Department code and name are required.", "danger")
            elif Department.query.filter((Department.code == code) | (Department.name == name)).first():
                flash("Department code or name already exists.", "danger")
            else:
                dept = Department(code=code, name=name, head_of_department=hod, description=desc)
                db.session.add(dept)
                db.session.flush()
                log_activity("CREATE_DEPARTMENT", "Academics", target_id=code, details=f"Created department {name}.")
                db.session.commit()
                flash(f"Department '{name}' created.", "success")
        elif action == "update":
            dept_id = request.form.get("dept_id", type=int)
            dept = db.session.get(Department, dept_id)
            if dept:
                dept.code = request.form.get("code", dept.code).strip().upper()
                dept.name = request.form.get("name", dept.name).strip()
                dept.head_of_department = request.form.get("head_of_department", "").strip()
                dept.description = request.form.get("description", "").strip()
                log_activity("UPDATE_DEPARTMENT", "Academics", target_id=dept.code, details=f"Updated department {dept.name}.")
                db.session.commit()
                flash(f"Department '{dept.name}' updated.", "success")
        return redirect(url_for("academics.departments"))

    all_depts = Department.query.order_by(Department.name).all()
    return render_template("academics/departments.html", departments=all_depts)


@academics_bp.route("/courses", methods=["GET", "POST"])
@role_required("admin")
def courses():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            code = request.form.get("code", "").strip().upper()
            name = request.form.get("name", "").strip()
            dept_id = request.form.get("department_id", type=int)
            duration = request.form.get("duration_semesters", type=int) or 6
            acad_year = request.form.get("academic_year", "2026-2027").strip()
            desc = request.form.get("description", "").strip()

            if not code or not name or not dept_id:
                flash("Course code, name, and department are required.", "danger")
            elif Course.query.filter_by(code=code).first():
                flash("Course code already exists.", "danger")
            else:
                course = Course(
                    code=code,
                    name=name,
                    department_id=dept_id,
                    duration_semesters=duration,
                    academic_year=acad_year,
                    description=desc,
                )
                db.session.add(course)
                db.session.flush()
                log_activity("CREATE_COURSE", "Academics", target_id=code, details=f"Created course {name}.")
                db.session.commit()
                flash(f"Course '{name}' created.", "success")
        elif action == "update":
            course_id = request.form.get("course_id", type=int)
            course = db.session.get(Course, course_id)
            if course:
                course.name = request.form.get("name", course.name).strip()
                course.department_id = request.form.get("department_id", type=int) or course.department_id
                course.duration_semesters = request.form.get("duration_semesters", type=int) or course.duration_semesters
                course.academic_year = request.form.get("academic_year", course.academic_year).strip()
                course.description = request.form.get("description", "").strip()
                log_activity("UPDATE_COURSE", "Academics", target_id=course.code, details=f"Updated course {course.name}.")
                db.session.commit()
                flash(f"Course '{course.name}' updated.", "success")
        return redirect(url_for("academics.courses"))

    all_courses = Course.query.order_by(Course.code).all()
    all_depts = Department.query.order_by(Department.name).all()
    return render_template("academics/courses.html", courses=all_courses, departments=all_depts)


@academics_bp.route("/subjects", methods=["GET", "POST"])
@role_required("admin")
def subjects():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            code = request.form.get("code", "").strip().upper()
            name = request.form.get("name", "").strip()
            course_id = request.form.get("course_id", type=int)
            semester = request.form.get("semester", type=int) or 1
            credits = request.form.get("credits", type=int) or 3
            faculty_id = request.form.get("faculty_id", type=int) or None
            max_marks = request.form.get("max_marks", type=int) or 100
            pass_marks = request.form.get("pass_marks", type=int) or 40

            if not code or not name or not course_id:
                flash("Subject code, name, and course are required.", "danger")
            elif Subject.query.filter_by(code=code).first():
                flash("Subject code already exists.", "danger")
            else:
                subj = Subject(
                    code=code,
                    name=name,
                    course_id=course_id,
                    semester=semester,
                    credits=credits,
                    faculty_id=faculty_id,
                    max_marks=max_marks,
                    pass_marks=pass_marks,
                )
                db.session.add(subj)
                db.session.flush()
                log_activity("CREATE_SUBJECT", "Academics", target_id=code, details=f"Created subject {name}.")
                db.session.commit()
                flash(f"Subject '{code} - {name}' added.", "success")
        elif action == "assign_faculty":
            subj_id = request.form.get("subject_id", type=int)
            faculty_id = request.form.get("faculty_id", type=int) or None
            subj = db.session.get(Subject, subj_id)
            if subj:
                subj.faculty_id = faculty_id
                log_activity("ASSIGN_SUBJECT_FACULTY", "Academics", target_id=subj.code, details=f"Assigned faculty ID {faculty_id} to {subj.code}.")
                db.session.commit()
                flash(f"Faculty assignment updated for {subj.code}.", "success")
        return redirect(url_for("academics.subjects"))

    all_subjects = Subject.query.order_by(Subject.course_id, Subject.semester, Subject.code).all()
    all_courses = Course.query.order_by(Course.name).all()
    all_faculty = Faculty.query.filter_by(status="active").order_by(Faculty.first_name).all()
    return render_template(
        "academics/subjects.html",
        subjects=all_subjects,
        courses=all_courses,
        faculty_list=all_faculty,
    )


@academics_bp.route("/enrollments", methods=["GET", "POST"])
@role_required("admin")
def enrollments():
    if request.method == "POST":
        student_id = request.form.get("student_id", type=int)
        subject_id = request.form.get("subject_id", type=int)
        academic_year = request.form.get("academic_year", "2026-2027").strip()
        student = db.session.get(Student, student_id)
        subject = db.session.get(Subject, subject_id)

        if not student or not subject:
            flash("Invalid student or subject selected.", "danger")
        else:
            try:
                enr = Enrollment(
                    student_id=student.id,
                    course_id=subject.course_id,
                    subject_id=subject.id,
                    semester=subject.semester,
                    academic_year=academic_year,
                )
                db.session.add(enr)
                db.session.flush()
                log_activity("ENROLL_STUDENT", "Academics", target_id=student.registration_id, details=f"Enrolled {student.registration_id} in {subject.code}.")
                db.session.commit()
                flash(f"Enrolled {student.full_name} in {subject.code}.", "success")
            except IntegrityError:
                db.session.rollback()
                flash("Student is already enrolled in that subject for this academic year.", "warning")
        return redirect(url_for("academics.enrollments"))

    all_enrollments = Enrollment.query.order_by(Enrollment.enrolled_at.desc()).all()
    students = Student.query.filter_by(status="active").order_by(Student.first_name).all()
    subjects = Subject.query.order_by(Subject.code).all()
    return render_template(
        "academics/enrollments.html",
        enrollments=all_enrollments,
        students=students,
        subjects=subjects,
    )
