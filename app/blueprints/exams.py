from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Course, Enrollment, Examination, Result, Student, Subject
from app.utils.decorators import role_required
from app.utils.helpers import calculate_grade, parse_date
from app.utils.security import log_activity

exams_bp = Blueprint("exams", __name__, url_prefix="/exams")


@exams_bp.route("/")
@login_required
def list_exams():
    if current_user.role == "student" and current_user.student_profile:
        s = current_user.student_profile
        exams = (
            Examination.query.filter_by(course_id=s.course_id, semester=s.current_semester)
            .order_by(Examination.exam_date.desc())
            .all()
        )
    elif current_user.role == "faculty" and current_user.faculty_profile:
        subj_ids = [sub.id for sub in Subject.query.filter_by(faculty_id=current_user.faculty_profile.id).all()]
        exams = (
            Examination.query.filter(Examination.subject_id.in_(subj_ids))
            .order_by(Examination.exam_date.desc())
            .all()
            if subj_ids
            else []
        )
    else:
        exams = Examination.query.order_by(Examination.exam_date.desc()).all()

    return render_template("exams/list.html", exams=exams)


@exams_bp.route("/create", methods=["GET", "POST"])
@role_required("admin", "faculty")
def create_exam():
    courses = Course.query.order_by(Course.name).all()
    if current_user.role == "faculty" and current_user.faculty_profile:
        subjects = Subject.query.filter_by(faculty_id=current_user.faculty_profile.id).order_by(Subject.code).all()
    else:
        subjects = Subject.query.order_by(Subject.code).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        exam_type = request.form.get("exam_type", "Final").strip()
        subject_id = request.form.get("subject_id", type=int)
        exam_date = parse_date(request.form.get("exam_date"))
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()
        room = request.form.get("room", "").strip()
        max_marks = request.form.get("max_marks", type=int) or 100
        pass_marks = request.form.get("pass_marks", type=int) or 40

        subject = db.session.get(Subject, subject_id) if subject_id else None
        if not title or not subject or not exam_date:
            flash("Exam title, subject, and valid exam date are required.", "danger")
            return render_template("exams/form.html", courses=courses, subjects=subjects)

        if current_user.role == "faculty" and (not current_user.faculty_profile or subject.faculty_id != current_user.faculty_profile.id):
            abort(403)

        exam = Examination(
            title=title,
            exam_type=exam_type,
            course_id=subject.course_id,
            subject_id=subject.id,
            semester=subject.semester,
            academic_year=request.form.get("academic_year", "2026-2027").strip(),
            exam_date=exam_date,
            start_time=start_time,
            end_time=end_time,
            room=room,
            max_marks=max_marks,
            pass_marks=pass_marks,
            is_published=False,
            created_by=current_user.id,
        )
        db.session.add(exam)
        db.session.flush()
        log_activity("CREATE_EXAM", "Examinations", target_id=exam.id, details=f"Created exam '{title}' for {subject.code}.")
        db.session.commit()
        flash(f"Examination '{title}' scheduled.", "success")
        return redirect(url_for("exams.list_exams"))

    return render_template("exams/form.html", courses=courses, subjects=subjects)


@exams_bp.route("/<int:exam_id>/marks", methods=["GET", "POST"])
@role_required("admin", "faculty")
def enter_marks(exam_id):
    exam = db.session.get(Examination, exam_id)
    if not exam:
        abort(404)

    if current_user.role == "faculty":
        if not current_user.faculty_profile or exam.subject.faculty_id != current_user.faculty_profile.id:
            abort(403)

    enrollments = Enrollment.query.filter_by(subject_id=exam.subject_id, status="enrolled").all()
    students = [e.student for e in enrollments if e.student.status == "active"]
    if not students:
        students = Student.query.filter_by(
            course_id=exam.course_id,
            current_semester=exam.semester,
            status="active",
        ).order_by(Student.registration_id).all()

    existing_results = {r.student_id: r for r in Result.query.filter_by(examination_id=exam.id).all()}

    if request.method == "POST":
        saved = 0
        for student in students:
            raw_marks = request.form.get(f"marks_{student.id}", "").strip()
            if raw_marks == "":
                continue
            try:
                marks = float(raw_marks)
            except ValueError:
                flash(f"Invalid numeric marks for {student.full_name}.", "danger")
                return redirect(url_for("exams.enter_marks", exam_id=exam.id))

            if marks < 0 or marks > exam.max_marks:
                flash(f"Marks for {student.full_name} must be between 0 and {exam.max_marks}.", "danger")
                return redirect(url_for("exams.enter_marks", exam_id=exam.id))

            pct = round((marks / exam.max_marks) * 100, 2) if exam.max_marks else 0.0
            grade, status = calculate_grade(pct, marks, exam.pass_marks)
            remarks = request.form.get(f"remarks_{student.id}", "").strip()

            res = existing_results.get(student.id)
            if res:
                res.marks_obtained = marks
                res.max_marks = exam.max_marks
                res.percentage = pct
                res.grade = grade
                res.status = status
                res.remarks = remarks
                res.entered_by = current_user.id
            else:
                res = Result(
                    examination_id=exam.id,
                    student_id=student.id,
                    subject_id=exam.subject_id,
                    marks_obtained=marks,
                    max_marks=exam.max_marks,
                    percentage=pct,
                    grade=grade,
                    status=status,
                    remarks=remarks,
                    entered_by=current_user.id,
                )
                db.session.add(res)
            saved += 1

        log_activity("ENTER_MARKS", "Examinations", target_id=exam.id, details=f"Updated marks for {saved} students in '{exam.title}'.")
        db.session.commit()
        flash(f"Marks saved for {saved} student(s).", "success")
        return redirect(url_for("exams.enter_marks", exam_id=exam.id))

    return render_template("exams/marks.html", exam=exam, students=students, existing_results=existing_results)


@exams_bp.route("/<int:exam_id>/toggle-publish", methods=["POST"])
@role_required("admin", "faculty")
def toggle_publish(exam_id):
    exam = db.session.get(Examination, exam_id)
    if not exam:
        abort(404)
    if current_user.role == "faculty":
        if not current_user.faculty_profile or exam.subject.faculty_id != current_user.faculty_profile.id:
            abort(403)

    exam.is_published = not exam.is_published
    state = "published" if exam.is_published else "unpublished"
    log_activity("PUBLISH_RESULTS", "Examinations", target_id=exam.id, details=f"Results for '{exam.title}' {state}.")
    db.session.commit()
    flash(f"Results for '{exam.title}' are now {state}.", "success")
    return redirect(url_for("exams.list_exams"))


@exams_bp.route("/results")
@login_required
def results():
    if current_user.role == "student":
        student = current_user.student_profile
        if not student:
            abort(403)
        student_results = (
            Result.query.join(Examination, Result.examination_id == Examination.id)
            .filter(Result.student_id == student.id, Examination.is_published.is_(True))
            .order_by(Examination.exam_date.desc())
            .all()
        )
        return render_template("exams/results.html", results=student_results, student=student, exams=[], selected_exam_id=None)

    exam_id = request.args.get("exam_id", type=int)
    exams = Examination.query.order_by(Examination.exam_date.desc()).all()
    query = Result.query.join(Examination, Result.examination_id == Examination.id)
    if exam_id:
        query = query.filter(Result.examination_id == exam_id)
    all_results = query.order_by(Examination.exam_date.desc(), Result.percentage.desc()).all()
    return render_template("exams/results.html", results=all_results, student=None, exams=exams, selected_exam_id=exam_id)
