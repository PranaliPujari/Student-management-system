from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Course, Faculty, Subject, Timetable
from app.utils.decorators import role_required
from app.utils.security import log_activity

timetable_bp = Blueprint("timetable", __name__, url_prefix="/timetable")

DAYS_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


@timetable_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        if current_user.role != "admin":
            return redirect(url_for("timetable.index"))
        action = request.form.get("action", "create")
        if action == "delete":
            entry_id = request.form.get("entry_id", type=int)
            entry = db.session.get(Timetable, entry_id)
            if entry:
                db.session.delete(entry)
                log_activity("DELETE_TIMETABLE", "Timetable", target_id=entry_id, details="Removed timetable slot.")
                db.session.commit()
                flash("Timetable entry deleted.", "success")
            return redirect(url_for("timetable.index"))

        subject_id = request.form.get("subject_id", type=int)
        faculty_id = request.form.get("faculty_id", type=int) or None
        day_of_week = request.form.get("day_of_week", "").strip()
        start_time = request.form.get("start_time", "").strip()
        end_time = request.form.get("end_time", "").strip()
        classroom = request.form.get("classroom", "").strip()
        academic_year = request.form.get("academic_year", "2026-2027").strip()

        subject = db.session.get(Subject, subject_id) if subject_id else None
        if not subject or day_of_week not in DAYS_ORDER or not start_time or not end_time:
            flash("Valid subject, day, start time, and end time are required.", "danger")
        else:
            slot = Timetable(
                course_id=subject.course_id,
                semester=subject.semester,
                subject_id=subject.id,
                faculty_id=faculty_id or subject.faculty_id,
                day_of_week=day_of_week,
                start_time=start_time,
                end_time=end_time,
                classroom=classroom,
                academic_year=academic_year,
            )
            db.session.add(slot)
            db.session.flush()
            log_activity("CREATE_TIMETABLE", "Timetable", target_id=slot.id, details=f"Added {subject.code} on {day_of_week} {start_time}-{end_time}.")
            db.session.commit()
            flash("Class schedule added to timetable.", "success")
        return redirect(url_for("timetable.index"))

    courses = Course.query.order_by(Course.name).all()
    subjects = Subject.query.order_by(Subject.code).all()
    faculty_list = Faculty.query.filter_by(status="active").order_by(Faculty.first_name).all()

    course_id = request.args.get("course_id", type=int)
    semester = request.args.get("semester", type=int)

    query = Timetable.query
    if current_user.role == "student" and current_user.student_profile:
        s = current_user.student_profile
        query = query.filter_by(course_id=s.course_id, semester=s.current_semester)
    elif current_user.role == "faculty" and current_user.faculty_profile:
        query = query.filter_by(faculty_id=current_user.faculty_profile.id)
    else:
        if course_id:
            query = query.filter_by(course_id=course_id)
        if semester:
            query = query.filter_by(semester=semester)

    entries = query.order_by(Timetable.start_time.asc()).all()
    by_day = {day: [] for day in DAYS_ORDER}
    for e in entries:
        if e.day_of_week in by_day:
            by_day[e.day_of_week].append(e)

    return render_template(
        "timetable/index.html",
        by_day=by_day,
        days=DAYS_ORDER,
        courses=courses,
        subjects=subjects,
        faculty_list=faculty_list,
        filters={"course_id": course_id, "semester": semester},
    )
